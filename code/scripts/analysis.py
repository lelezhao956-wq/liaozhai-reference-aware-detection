"""正式分析（预注册 + 修订 1–3 + 分析计划补充）。先用“打乱系统标签”的假数据完整试跑，代码提交后才在真实数据上运行。
用法:
  python scripts/analysis.py cache                 # 计算并缓存特征（原口径 + 分词修正口径）、文本表示、COMET 片段清单（只依赖文本，与标签无关）
  python scripts/analysis.py run --shuffle         # 假数据试跑：在每个（模型, 篇, 运行）内打乱机译系统标签 → results_dryrun/
  python scripts/analysis.py run                   # 真实数据 → results/
参考型 COMET 由 scripts/comet_score.py 在 .venv_comet 中计算（读 results/cache/comet_segments.jsonl，写 comet_ref_scores.csv）。
COMET-Kiwi（需 Hugging Face 授权，token 在 .env 的 HF_TOKEN）由 comet_score.py kiwi 计算；分数缺失时分析停止，不跳过。
"""
import argparse, csv, json, math, random, statistics, sys, time
from collections import defaultdict
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
import features as F
import stage2 as S

R = C.ROOT; CACHE = R / 'results' / 'cache'; CACHE.mkdir(parents=True, exist_ok=True)
cfg1, cfg2 = S.cfg1, S.cfg2; CORPUS = cfg1['_corpus']
MID = S.MID; MODELS = ['openai', 'deepseek']
BASE = ['S1', 'S2', 'S3', 'S4', 'S5']
SYS = {'openai': BASE + ['SPAR'], 'deepseek': BASE + ['SPAR', 'SPAR_q50', 'SPAR_q90']}
MAIN = S.MAIN; MAIR = cfg2['cv']['mair_stories']; RUNS = [1, 2, 3]
MPNET = ('sentence-transformers/all-mpnet-base-v2', 'e8c3b32edf5434bc2275fc9bab85f82640a19130')
SEED = 20261124; NBOOT = 10000


def text_path(model, system, run, story):
    v = 'outputs_v1.0' if system in ('S1', 'S2', 'S3') else 'outputs_v2.0'
    return R / v / f'{MID[model]}_{system}_run{run}' / f'{story.split("_", 1)[1]}.txt'


def inventory(stories):
    items = [{'group': 'HUMAN', 'model': 'HUMAN', 'system': 'HUMAN', 'run': 0, 'story': st, 'path': CORPUS / 'dzwk' / f'{st}.txt'} for st in stories]
    for m in MODELS:
        for s in SYS[m]:
            for r in RUNS:
                for st in stories:
                    items.append({'group': 'MT', 'model': m, 'system': s, 'run': r, 'story': st, 'path': text_path(m, s, r, st)})
    for it in items: it['sha'] = C.sha256_file(it['path'])
    return items


# ---------- 缓存：特征、文本表示、COMET 片段 ----------
def feat_cache(items, variant):
    p = CACHE / f'features_{variant}.csv'; have = {}
    if p.exists():
        for r in csv.DictReader(open(p, encoding='utf-8')): have[r['sha']] = r
    todo = [it for it in items if it['sha'] not in have]; t0 = time.time()
    for i, it in enumerate(todo):
        f = F.compute(it['path'].read_text(encoding='utf-8'), merge=(variant == 'merged'), semantic=(variant == 'orig'))
        have[it['sha']] = {'sha': it['sha'], **{k: f[k] for k in F.A + F.B + ['_words', '_sentences', '_paragraphs']}}
        if (i + 1) % 100 == 0: print(f'  features {variant}: {i + 1}/{len(todo)} ({time.time() - t0:.0f}s)', flush=True)
    cols = ['sha'] + F.A + F.B + ['_words', '_sentences', '_paragraphs']
    with open(p, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(have.values())
    return {k: {c: float(v[c]) if c != 'sha' and v[c] not in ('', 'nan') else (float('nan') if c != 'sha' else v[c]) for c in cols} for k, v in have.items()}


def emb_cache(items):
    p = CACHE / 'embeddings_mpnet.npz'; have = {}
    if p.exists():
        z = np.load(p, allow_pickle=True); have = dict(zip(z['sha'], z['emb']))
    todo = [it for it in items if it['sha'] not in have]
    if todo:
        import torch
        from sentence_transformers import SentenceTransformer
        dev = 'mps' if torch.backends.mps.is_available() else 'cpu'
        model = SentenceTransformer(MPNET[0], revision=MPNET[1], device=dev); tok = model.tokenizer
        for it in todo:
            chunks = []
            for para in F.paragraphs(it['path'].read_text(encoding='utf-8')):
                if len(tok.encode(para)) <= 384: chunks.append(para); continue
                cur = ''
                for sen in [x.text for x in F.nlp()(para).sents]:
                    if cur and len(tok.encode(cur + ' ' + sen)) > 384: chunks.append(cur); cur = sen
                    else: cur = (cur + ' ' + sen).strip()
                if cur: chunks.append(cur)
            e = model.encode(chunks, batch_size=32, show_progress_bar=False, normalize_embeddings=True).mean(axis=0)
            have[it['sha']] = e / np.linalg.norm(e)
        np.savez(p, sha=np.array(list(have)), emb=np.array(list(have.values())))
    return have


def comet_segments(items):
    """参考型 COMET 片段：原文段落 ↔ 机译段落 ↔ 对齐的人工译文段落组（只用 1:k 对齐的原文段落）。按 (src, mt, ref) 去重。"""
    seg = {}; keys = []
    for it in items:
        if it['group'] != 'MT': continue
        st = it['story']; src, _ = C.source_paras(cfg1, st); hp = S.human_paras(st)
        al = {si[0]: ' '.join(hp[x] for x in hi) for si, hi in S.align(st) if len(si) == 1}
        mp = F.paragraphs(it['path'].read_text(encoding='utf-8'))
        for k, ref in al.items():
            if k < len(mp):
                h = C.sha256_text(src[k] + '\x00' + mp[k] + '\x00' + ref)
                seg[h] = {'id': h, 'src': src[k], 'mt': mp[k], 'ref': ref}
                keys.append({'model': it['model'], 'system': it['system'], 'run': it['run'], 'story': st, 'para': k + 1, 'id': h})
    # COMET-Kiwi（无参考）：全部原文段落 ↔ 机译段落，按 (src, mt) 去重
    kseg = {}; kkeys = []
    for it in items:
        if it['group'] != 'MT': continue
        src, _ = C.source_paras(cfg1, it['story']); mp = F.paragraphs(it['path'].read_text(encoding='utf-8'))
        for k in range(min(len(src), len(mp))):
            h = C.sha256_text(src[k] + '\x00' + mp[k]); kseg[h] = {'id': h, 'src': src[k], 'mt': mp[k]}
            kkeys.append({'model': it['model'], 'system': it['system'], 'run': it['run'], 'story': it['story'], 'para': k + 1, 'id': h})
    with open(CACHE / 'kiwi_segments.jsonl', 'w', encoding='utf-8') as f:
        for v in kseg.values(): f.write(json.dumps(v, ensure_ascii=False) + '\n')
    with open(CACHE / 'kiwi_keys.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, ['model', 'system', 'run', 'story', 'para', 'id']); w.writeheader(); w.writerows(kkeys)
    print(f'  COMET-Kiwi 片段：{len(kkeys)} 个（去重后 {len(kseg)} 个）')
    with open(CACHE / 'comet_segments.jsonl', 'w', encoding='utf-8') as f:
        for v in seg.values(): f.write(json.dumps(v, ensure_ascii=False) + '\n')
    with open(CACHE / 'comet_keys.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, ['model', 'system', 'run', 'story', 'para', 'id']); w.writeheader(); w.writerows(keys)
    print(f'  COMET 片段：{len(keys)} 个（去重后 {len(seg)} 个）')


# ---------- COMET 超长片段切分（ANALYSIS_PLAN_ADDENDUM 补充 3 第 2 节） ----------
import re as _re
def _zh_sents(t): return [x for x in _re.findall(r'[^。！？]*[。！？]+[”」’]*|[^。！？]+$', t) if x.strip()]
def _en_sents(t): return [x.text.strip() for x in F.nlp()(t).sents if x.text.strip()]


def _cut(sents, lens, n):
    """在句子边界上按累计长度比例切成 n 份（取最接近 k/n 的边界）。"""
    tot = sum(lens); cum = np.cumsum(lens); cuts = []
    for k in range(1, n):
        b = int(np.argmin(np.abs(cum - tot * k / n))) + 1; cuts.append(b)
    cuts = sorted(set(min(max(1, c), len(sents) - 1) for c in cuts)) if len(sents) > 1 else []
    idx = [0] + cuts + [len(sents)]
    return [' '.join(sents[a:b]) if not any('\u4e00' <= ch <= '\u9fff' for ch in ''.join(sents)) else ''.join(sents[a:b]) for a, b in zip(idx, idx[1:]) if b > a]


def split_segments():
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained('xlm-roberta-large'); L = lambda t: len(tok.encode(t, add_special_tokens=False))
    stats = {}
    for which, src_f, out_f in (('kiwi', 'kiwi_segments.jsonl', 'kiwi_subsegments.jsonl'), ('ref', 'comet_segments.jsonl', 'comet_subsegments.jsonl')):
        fits = (lambda p: L(p['src']) + L(p['mt']) + 4 <= 512) if which == 'kiwi' else (lambda p: max(L(p['src']), L(p['mt']), L(p['ref'])) + 2 <= 512)
        n_long = n_still = 0; subs = []
        for l in open(CACHE / src_f, encoding='utf-8'):
            seg = json.loads(l)
            if fits(seg): subs.append({**seg, 'sid': seg['id'], 'parent': seg['id'], 'weight': L(seg['mt'])}); continue
            n_long += 1
            zs, ms = _zh_sents(seg['src']), _en_sents(seg['mt']); rs = _en_sents(seg['ref']) if which == 'ref' else None
            best = None
            for n in range(2, max(len(zs), len(ms)) + 1):
                parts_z = _cut(zs, [L(x) for x in zs], n); parts_m = _cut(ms, [L(x) for x in ms], n)
                parts_r = _cut(rs, [L(x) for x in rs], n) if rs else None
                k = min(len(parts_z), len(parts_m), len(parts_r) if parts_r else 99)
                if k < n: continue
                cand = [{'src': parts_z[i], 'mt': parts_m[i], **({'ref': parts_r[i]} if parts_r else {})} for i in range(n)]
                best = cand
                if all(fits(c) for c in cand): break
            if best is None: best = [{k2: seg[k2] for k2 in ('src', 'mt', 'ref') if k2 in seg}]
            if not all(fits(c) for c in best): n_still += 1
            for i, c in enumerate(best): subs.append({**c, 'sid': f'{seg["id"]}#{i}', 'parent': seg['id'], 'weight': L(c['mt'])})
        with open(CACHE / out_f, 'w', encoding='utf-8') as f:
            for x in subs: f.write(json.dumps({'id': x['sid'], **x}, ensure_ascii=False) + '\n')
        stats[which] = {'超长片段（去重后）': n_long, '切分后仍有子片段超长': n_still, '子片段总数': len(subs)}
        print(which, stats[which], flush=True)
    json.dump(stats, open(CACHE / 'split_stats.json', 'w', encoding='utf-8'), ensure_ascii=False)


def parent_scores(sub_scores_csv, sub_file):
    """段落得分 = 各子片段按子片段译文 token 数加权的平均。"""
    sc = {r['id']: float(r['score']) for r in csv.DictReader(open(sub_scores_csv, encoding='utf-8'))}
    num = defaultdict(float); den = defaultdict(float); missing = 0
    for l in open(sub_file, encoding='utf-8'):
        x = json.loads(l)
        if x['id'] not in sc: missing += 1; continue
        num[x['parent']] += x['weight'] * sc[x['id']]; den[x['parent']] += x['weight']
    return {k: num[k] / den[k] for k in num if den[k] > 0}, missing


# ---------- 统计工具 ----------
def auroc(pos, neg):
    """AUROC（正类 = 人工译文得分更高的概率）；按秩计算，并列取平均。"""
    x = np.concatenate([pos, neg]); r = np.argsort(np.argsort(x, kind='mergesort'), kind='mergesort').astype(float) + 1
    # 并列平均秩
    vals, inv, cnt = np.unique(x, return_inverse=True, return_counts=True)
    if (cnt > 1).any():
        sums = np.zeros(len(vals)); np.add.at(sums, inv, r); r = (sums / cnt)[inv]
    n1, n0 = len(pos), len(neg)
    return (r[:n1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def holm(pvals):
    idx = sorted(range(len(pvals)), key=lambda i: pvals[i]); adj = [0.0] * len(pvals); run = 0.0
    for rank, i in enumerate(idx):
        run = max(run, min(1.0, (len(pvals) - rank) * pvals[i])); adj[i] = run
    return adj


def dz(a, b):
    d = np.array(a) - np.array(b); sd = d.std(ddof=1)
    return float(d.mean() / sd) if sd > 0 else float('nan')


def mixed(df_rows, y, factor, ref, groups='story'):
    """线性混合模型：y ~ factor（参照水平 ref），随机效应为篇；运行编号作为篇内方差成分（若有多次运行）。
    不在公式里用 C()，以免与本模块的 common 别名冲突；用有序分类变量指定参照水平。"""
    import pandas as pd, statsmodels.formula.api as smf, warnings
    df = pd.DataFrame(df_rows)
    lv = [ref] + sorted(set(df[factor]) - {ref}); df[factor] = pd.Categorical(df[factor], categories=lv)
    df['runs'] = df['run'].astype(str)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        md = smf.mixedlm(f'{y} ~ {factor}', df, groups=df[groups], re_formula='1', vc_formula={'runs': '0 + runs'} if df['runs'].nunique() > 1 else None)
        try: res = md.fit(reml=True, method='lbfgs')
        except Exception: res = md.fit(reml=True, method='powell')
    return res


# ---------- 主分析 ----------
def run(shuffle, out):
    t0 = time.time(); out.mkdir(parents=True, exist_ok=True); rng = random.Random(SEED)
    items = inventory(MAIN); items_mair = inventory(MAIR)
    fo = feat_cache(items + items_mair, 'orig'); fm = feat_cache(items + items_mair, 'merged'); emb = emb_cache(items)
    # 打乱标签：在每个（模型, 篇, 运行）内把机译文本重新分配给该模型的各系统
    relabel = {}
    for m in MODELS:
        for st in MAIN + MAIR:
            for r in RUNS:
                ss = SYS[m][:]; perm = ss[:]
                if shuffle: rng.shuffle(perm)
                for a, b in zip(ss, perm): relabel[(m, a, r, st)] = b
    def lab(it): return it['system'] if it['group'] == 'HUMAN' else relabel[(it['model'], it['system'], it['run'], it['story'])]
    T = []                                                  # 分析表：每个文本一行（标签可能已打乱）
    for it in items + items_mair:
        T.append({**{k: it[k] for k in ('group', 'model', 'run', 'story', 'sha')}, 'system': lab(it), 'mair': it['story'] in MAIR})
    rep = {'mode': 'dryrun_shuffled_labels' if shuffle else 'real', 'nboot': NBOOT, 'seed': SEED, 'sections': []}
    def section(title, prereg, kind, lines, table=None, name=None):
        rep['sections'].append({'title': title, 'prereg': prereg, 'kind': kind, 'lines': lines, 'table': name})
        if table is not None:
            with open(out / f'{name}.csv', 'w', newline='', encoding='utf-8') as f:
                w = csv.writer(f); w.writerows(table)

    # ===== 1. 主要终点：分类器 AUROC（修订 1） =====
    folds = cfg2['cv']['folds']; scores = {}
    from sklearn.linear_model import LogisticRegression
    for k, test in enumerate(folds):
        tr = [x for x in T if not x['mair'] and x['story'] not in test and (x['group'] == 'HUMAN' or x['system'] in BASE)]
        X = np.array([emb[x['sha']] for x in tr]); y = np.array([1 if x['group'] == 'HUMAN' else 0 for x in tr])
        clf = LogisticRegression(C=1.0, class_weight='balanced', random_state=SEED, max_iter=2000).fit(X, y)
        te = [x for x in T if not x['mair'] and x['story'] in test]
        for x, p in zip(te, clf.predict_proba(np.array([emb[x['sha']] for x in te]))[:, 1]): scores[(x['model'], x['system'], x['run'], x['story'])] = p
    hum = {st: scores[('HUMAN', 'HUMAN', 0, st)] for st in MAIN}
    def au(m, s, stories):
        pos = np.array([hum[st] for st in stories])
        neg = np.array([scores[(mm, s, r, st)] for st in stories for r in RUNS for mm in ([m] if m != 'both' else MODELS) if (mm, s, r, st) in scores])
        return auroc(pos, neg) if len(neg) else float('nan')
    tab = [['模型', '系统', 'AUROC（人工 vs 该系统，五折留出合并）', 'n_人工', 'n_机译']]
    for m in MODELS + ['both']:
        for s in (SYS[m] if m != 'both' else BASE + ['SPAR']):
            tab.append([m if m != 'both' else '两模型合并', s, f'{au(m, s, MAIN):.4f}', 35, 35 * 3 * (2 if m == 'both' else 1)])
    # ΔAUROC SPAR − S4 及 SPAR − 各基线：以篇为单位 bootstrap
    brng = np.random.default_rng(SEED); res_rows = [['模型', '比较', 'ΔAUROC（点估计）', '95% CI 下限', '95% CI 上限', '双侧 p（bootstrap）', '判定']]
    boot_idx = brng.integers(0, len(MAIN), size=(NBOOT, len(MAIN)))
    prim = {}
    for m in MODELS + ['both']:
        for b in BASE:
            pt = au(m, 'SPAR', MAIN) - au(m, b, MAIN); bs = np.empty(NBOOT)
            for i in range(NBOOT):
                sts = [MAIN[j] for j in boot_idx[i]]; bs[i] = au(m, 'SPAR', sts) - au(m, b, sts)
            lo, hi = np.percentile(bs, [2.5, 97.5]); p = min(1.0, 2 * min((bs >= 0).mean(), (bs <= 0).mean()))
            verdict = 'SPAR 显著更难区分' if hi < 0 else ('SPAR 显著更易区分' if lo > 0 else '无显著差异')
            res_rows.append([m if m != 'both' else '两模型合并', f'SPAR − {b}', f'{pt:+.4f}', f'{lo:+.4f}', f'{hi:+.4f}', f'{p:.4f}', verdict])
            if b == 'S4': prim[m] = (pt, lo, hi, p, verdict)
    section('主要终点：人译与机译分类器的 AUROC（SPAR 对比 S4）', '修订 1 第 2 节；预注册第 7 节第 3 条', '主要',
            [f'{("两模型合并" if m == "both" else MID[m])}：ΔAUROC(SPAR−S4) = {v[0]:+.4f}，95% CI [{v[1]:+.4f}, {v[2]:+.4f}]，p = {v[3]:.4f} → {v[4]}' for m, v in prim.items()]
            + ['分类器：all-mpnet-base-v2（固定版本）整篇表示 + L2 逻辑回归（C=1，class_weight=balanced），只用基线系统 S1–S5 的输出和人工译文训练，以篇为单位 5 折交叉验证；SPAR 不参与训练。',
               f'bootstrap：以篇为单位重抽样 {NBOOT} 次，种子 {SEED}。'], tab, 'primary_auroc_by_system')
    section('预注册判定标准 3：SPAR 的 AUROC 是否低于各基线', '预注册第 7 节第 3 条；修订 1、2（S4、S5 定义）', '主要（判定标准）', ['见表：SPAR − 各基线的 ΔAUROC 与 95% CI。'], res_rows, 'primary_delta_auroc')

    # ===== 2. 次要：B 组风格距离 =====
    def feats(x, fx): return fx[x['sha']]
    main_T = [x for x in T if not x['mair']]
    def corr(fx, a, b):
        v = [(feats(x, fx)[a], feats(x, fx)[b]) for x in main_T if not math.isnan(feats(x, fx)[a]) and not math.isnan(feats(x, fx)[b])]
        return float(np.corrcoef(np.array(v).T)[0, 1])
    cm = [['B 组特征'] + F.A + ['最大 |r|', '是否剔除']]; Bkeep = []
    for b in F.B:
        rs = [corr(fo, a, b) for a in F.A]; mx = max(abs(r) for r in rs); cm.append([b] + [f'{r:+.3f}' for r in rs] + [f'{mx:.3f}', '是' if mx >= 0.7 else '否'])
        if mx < 0.7: Bkeep.append(b)
    section('B 组特征剔除规则（A、B 两组相关矩阵）', '预注册第 4.2 节', '规则执行', [f'保留的 B 组特征：{", ".join(Bkeep)}（共 {len(Bkeep)} 项）；剔除：{", ".join(sorted(set(F.B) - set(Bkeep))) or "无"}。相关矩阵基于主库 35 篇的人工译文和全部系统的机译文本。'], cm, 'B_exclusion_correlations')
    def distances(fx, feats_list, stories):
        H = {x['story']: feats(x, fx) for x in T if x['group'] == 'HUMAN' and x['story'] in stories}
        mu_sd = {f: (statistics.mean(H[s][f] for s in stories if not math.isnan(H[s][f])), statistics.pstdev([H[s][f] for s in stories if not math.isnan(H[s][f])])) for f in feats_list}
        D = []
        for x in T:
            if x['group'] != 'MT' or x['story'] not in stories: continue
            v = feats(x, fx); z = [((v[f] - H[x['story']][f]) / mu_sd[f][1]) ** 2 for f in feats_list if mu_sd[f][1] and not math.isnan(v[f]) and not math.isnan(H[x['story']][f])]
            D.append({'model': x['model'], 'system': x['system'], 'run': x['run'], 'story': x['story'], 'dist': math.sqrt(statistics.mean(z)) if z else float('nan')})
        return D
    def compare(D, ref, others, label_prefix, holm_family):
        rows = []; pv = []
        for m in MODELS:
            sub = [d for d in D if d['model'] == m and d['system'] in [ref] + others and not math.isnan(d['dist'])]
            res = mixed(sub, 'dist', 'system', ref)
            for o in others:
                key = f'system[T.{o}]'; est = float(res.params.get(key, float('nan'))); p = float(res.pvalues.get(key, float('nan')))
                a = [statistics.mean(d['dist'] for d in sub if d['system'] == ref and d['story'] == st) for st in sorted({d['story'] for d in sub})]
                b = [statistics.mean(d['dist'] for d in sub if d['system'] == o and d['story'] == st) for st in sorted({d['story'] for d in sub})]
                rows.append([MID[m], f'{ref} vs {o}', f'{statistics.mean(a):.4f}', f'{statistics.mean(b):.4f}', f'{-est:+.4f}', f'{p:.4g}', f'{dz(a, b):+.3f}']); pv.append(p)
        adj = holm(pv)
        return [[*r[:6], f'{q:.4g}', r[6]] for r, q in zip(rows, adj)]
    D = distances(fo, Bkeep, MAIN)
    hdr = ['模型', '比较', f'均值({{a}})', '均值(比较对象)', '差值（a − 比较对象，混合模型）', 'p（Wald）', 'p（Holm）', "Cohen's d_z（a − 比较对象，以篇配对）"]
    t2 = [['模型', '比较', '均值(SPAR)', '均值(比较对象)', '差值 SPAR − 比较对象（混合模型）', 'p（Wald）', 'p（Holm，6 个比较）', "Cohen's d_z（SPAR − 比较对象）"]] + compare(D, 'SPAR', ['S3', 'S4', 'S5'], 'SPAR', 6)
    crit2 = []
    for r in t2[1:]:
        if r[1] in ('SPAR vs S3', 'SPAR vs S4', 'SPAR vs S5'):
            ok = float(r[6]) < 0.05 and float(r[4]) < 0 and -float(r[7]) >= 0.2
            crit2.append(f'{r[0]} {r[1]}：差值 {r[4]}，Holm p = {r[6]}，d_z = {r[7]} → {"达到" if ok else "未达到"}（需显著缩小且 d ≥ 0.2）')
    section('次要指标：B 组风格距离（SPAR 对比 S3、S4、S5）', '修订 1（原主要终点降为次要）；预注册第 5 节；第 7 节第 2 条', '次要', crit2 + ['混合模型：dist ~ 系统，随机效应为篇，运行编号为嵌套在篇内的方差成分，不先取平均；d_z 以篇为单位配对（篇内先取 3 次运行平均，仅用于效应量）。'], t2, 'secondary_style_distance_SPAR')
    t3 = [['模型', '比较', '均值(S1)', '均值(比较对象)', '差值 S1 − 比较对象（混合模型）', 'p（Wald）', 'p（Holm，4 个比较）', "Cohen's d_z（S1 − 比较对象）"]] + compare(D, 'S1', ['S2', 'S3'], 'S1', 4)
    section('次要指标：S2、S3 相对 S1 的 B 组风格距离（RQ2、H2）', '预注册 RQ2、H2；第 4.3 节', '次要', ['见表。正的差值表示 S1 距离更大（S2/S3 缩小了距离）。'], t3, 'secondary_style_distance_S1_S2_S3')
    t4 = [['模型', '系统', 'B 组距离均值', '标准差', 'n']]
    for m in MODELS:
        for s in SYS[m]:
            v = [d['dist'] for d in D if d['model'] == m and d['system'] == s and not math.isnan(d['dist'])]
            t4.append([MID[m], s, f'{statistics.mean(v):.4f}', f'{statistics.stdev(v):.4f}', len(v)])
    section('次要指标：各系统的 B 组风格距离', '预注册第 4.3 节', '次要（描述）', ['见表。'], t4, 'secondary_style_distance_by_system')
    # H1：S1 与人工译文在 B 组各特征上的差异（混合模型，Holm）
    h1 = [['模型', '特征', '人工均值', 'S1 均值', '差值（S1 − 人工）', 'p（Wald）', 'p（Holm）', "d_z"]]; pv = []; rows = []
    for m in MODELS:
        for f in F.B:
            sub = [{'story': x['story'], 'run': x['run'], 'y': feats(x, fo)[f], 'g': 'S1' if x['group'] == 'MT' else 'H'} for x in main_T
                   if (x['group'] == 'HUMAN' or (x['model'] == m and x['system'] == 'S1')) and not math.isnan(feats(x, fo)[f])]
            res = mixed(sub, 'y', 'g', 'H'); key = 'g[T.S1]'
            hs = {d['story']: d['y'] for d in sub if d['g'] == 'H'}; ss = defaultdict(list)
            for d in sub:
                if d['g'] == 'S1': ss[d['story']].append(d['y'])
            sts = sorted(set(hs) & set(ss)); a = [statistics.mean(ss[s]) for s in sts]; b = [hs[s] for s in sts]
            rows.append([MID[m], f, f'{statistics.mean(b):.4f}', f'{statistics.mean(a):.4f}', f'{float(res.params[key]):+.4f}', f'{float(res.pvalues[key]):.4g}', f'{dz(a, b):+.3f}']); pv.append(float(res.pvalues[key]))
    for r, q in zip(rows, holm(pv)): h1.append([*r[:6], f'{q:.4g}', r[6]])
    section('H1：S1 与人工译文在 B 组各特征上的差异', '预注册 H1（方向为期望，双侧检验）', '次要', ['混合模型 y ~ 组别（人工/S1），随机效应为篇（S1 的运行编号为篇内方差成分）；Holm 校正覆盖 2 个模型 × 5 项特征。'], h1, 'secondary_H1_B_features')

    # ===== 3. 参考型 COMET =====
    cs = CACHE / 'comet_ref_scores.csv'; ck = CACHE / 'comet_keys.csv'
    if cs.exists() and ck.exists():
        sc, miss_ref = parent_scores(cs, CACHE / 'comet_subsegments.jsonl')
        story = defaultdict(list)
        for r in csv.DictReader(open(ck, encoding='utf-8')):
            if r['id'] in sc and r['story'] in MAIN:
                key = (r['model'], relabel[(r['model'], r['system'], int(r['run']), r['story'])], int(r['run']), r['story']); story[key].append(sc[r['id']])
        st_mean = {k: statistics.mean(v) for k, v in story.items()}
        tc = [['模型', '系统', '参考型 COMET 均值（篇 × 运行）', 'n']]
        for m in MODELS:
            for s in SYS[m]:
                v = [x for k, x in st_mean.items() if k[0] == m and k[1] == s]; tc.append([MID[m], s, f'{statistics.mean(v):.4f}', len(v)])
        tcmp = [['模型', '比较', 'Δ参考型 COMET（SPAR − 比较对象）', '95% CI 下限', '95% CI 上限']]
        for m in MODELS:
            for b in ('S3', 'S4', 'S5'):
                per = {st: statistics.mean(st_mean[(m, 'SPAR', r, st)] for r in RUNS) - statistics.mean(st_mean[(m, b, r, st)] for r in RUNS) for st in MAIN
                       if all((m, x, r, st) in st_mean for x in ('SPAR', b) for r in RUNS)}
                arr = np.array([per[s] for s in sorted(per)]); bs = arr[boot_idx[:, :len(arr)] % len(arr)].mean(axis=1)
                tcmp.append([MID[m], f'SPAR − {b}', f'{arr.mean():+.4f}', f'{np.percentile(bs, 2.5):+.4f}', f'{np.percentile(bs, 97.5):+.4f}'])
        section('次要指标：参考型 COMET（Unbabel/wmt22-comet-da，以文库人工译文为参考）', '预注册第 4.3 节；config/features_v1.0.yaml', '次要',
                ['段落级打分（原文段落 ↔ 机译段落 ↔ 对齐的人工段落组，只用 1:k 对齐的段落），篇内取平均。SPAR 与比较对象之差以篇为单位 bootstrap。'], tc + [[]] + tcmp, 'secondary_comet_ref')
    else:
        section('次要指标：参考型 COMET', '预注册第 4.3 节', '次要', ['尚未计算（缺少 comet_ref_scores.csv）。'])
    ks = CACHE / 'kiwi_scores.csv'; kk = CACHE / 'kiwi_keys.csv'
    if not (ks.exists() and kk.exists()):
        raise SystemExit('COMET-Kiwi 分数缺失：质量非劣效判定依赖它，按研究者要求停止，不跳过')
    ksc, miss_k = parent_scores(ks, CACHE / 'kiwi_subsegments.jsonl')
    if miss_k: raise SystemExit(f'COMET-Kiwi 子片段分数缺失 {miss_k} 个')
    kst = defaultdict(list)
    for r in csv.DictReader(open(kk, encoding='utf-8')):
        if r['story'] in MAIN:
            if r['id'] not in ksc: raise SystemExit(f'COMET-Kiwi 分数不完整：缺 {r["id"]}')
            kst[(r['model'], relabel[(r['model'], r['system'], int(r['run']), r['story'])], int(r['run']), r['story'])].append(ksc[r['id']])
    kmean = {k: statistics.mean(v) for k, v in kst.items()}
    tk = [['模型', '系统', 'COMET-Kiwi 均值（篇 × 运行）', 'n']]
    for m in MODELS:
        for s in SYS[m]:
            v = [x for k, x in kmean.items() if k[0] == m and k[1] == s]; tk.append([MID[m], s, f'{statistics.mean(v):.4f}', len(v)])
    tni = [['模型', '比较', 'ΔCOMET-Kiwi（SPAR − 比较对象）', '95% CI 下限', '95% CI 上限', '非劣效界值', '判定']]; ni_lines = []
    for m in MODELS + ['both']:
        for b in ('S1', 'S3', 'S4', 'S5'):
            ms_ = MODELS if m == 'both' else [m]
            per = [statistics.mean(kmean[(mm, 'SPAR', r, st)] - kmean[(mm, b, r, st)] for mm in ms_ for r in RUNS) for st in MAIN]
            arr = np.array(per); bs = arr[boot_idx].mean(axis=1); lo, hi = np.percentile(bs, [2.5, 97.5])
            ok = lo >= -0.01
            tni.append([m if m != 'both' else '两模型合并', f'SPAR − {b}', f'{arr.mean():+.4f}', f'{lo:+.4f}', f'{hi:+.4f}', '−0.01', '非劣效成立' if ok else '非劣效不成立'])
            if b in ('S3', 'S4', 'S5'): ni_lines.append(f'{"两模型合并" if m == "both" else MID[m]} SPAR − {b}：Δ = {arr.mean():+.4f}，95% CI [{lo:+.4f}, {hi:+.4f}] → {"非劣效成立" if ok else "非劣效不成立"}')
    section('质量非劣效：COMET-Kiwi（SPAR 对比 S3、S4、S5）', '预注册第 7 节第 1 条；config/features_v1.0.yaml（Unbabel/wmt22-cometkiwi-da@1ad78519）', '主要（判定标准）',
            ni_lines + ['段落级打分（原文段落 ↔ 机译段落，不需要参考译文），篇内取平均；以篇为单位 bootstrap（3 次运行先取篇内平均），判定：95% CI 下限 ≥ −0.01。'], tk + [[]] + tni, 'criterion1_kiwi_noninferiority')

    # ===== 4. 次要：每千词成本与耗时（按真实系统，不受打乱影响的描述） =====
    calls = [json.loads(l) for l in open(R / 'logs' / 'calls.jsonl', encoding='utf-8')]
    cost = defaultdict(float); secs = defaultdict(float); nb = defaultdict(int)
    sysmap = {'S5cal': 'S5'}
    for c in calls:
        if c['stage'] not in ('full', 'stage2') or not c.get('ok'): continue
        s = sysmap.get(c['system'], c['system']); cost[(c['model_key'], s)] += c.get('cost_usd', 0)
        if c.get('seconds'): secs[(c['model_key'], s)] += c['seconds']
        else: nb[(c['model_key'], s)] += 1
    words = defaultdict(int)
    for it in items + items_mair:
        if it['group'] == 'MT': words[(it['model'], it['system'])] += int(fo[it['sha']]['_words'])
    tcost = [['模型', '系统', '本系统新增费用（美元）', '含 S1 初稿的总费用', '终稿总词数', '每千词费用（含初稿）', '普通调用耗时合计（秒）', 'Batch 调用数（无单次耗时）']]
    for m in MODELS:
        for s in SYS[m]:
            inc = cost[(m, s)]; tot = inc + (cost[(m, 'S1')] if s != 'S1' and s != 'S4' else 0)
            tcost.append([MID[m], s, f'{inc:.2f}', f'{tot:.2f}', words[(m, s)], f'{1000 * tot / max(1, words[(m, s)]):.4f}', f'{secs[(m, s)]:.0f}', nb[(m, s)]])
    section('次要指标：每千词成本与耗时', '预注册第 4.3 节', '次要（描述）', ['费用取自逐次调用的 usage 记录（第一阶段全量与第二阶段，含 S5 阈值校准；不含试跑、归档和被取代的调用以外的重复）。S2、S3、S5、SPAR 以 S1 初稿为基础，“含 S1 初稿的总费用”加上了 S1 的费用；Batch 调用没有单次耗时。'], tcost, 'secondary_cost_time')

    # ===== 5. 探索性分析 =====
    # 5a 分词敏感性（ANALYSIS_PLAN_ADDENDUM 补充 2）
    ta = [['口径', '模型', '特征', "S1 − 人工 配对 d_z"]]
    for variant, fx in (('原口径', fo), ('修正口径', fm)):
        for m in MODELS:
            for f in F.A:
                hs = {x['story']: feats(x, fx)[f] for x in main_T if x['group'] == 'HUMAN'}
                ss = defaultdict(list)
                for x in main_T:
                    if x['group'] == 'MT' and x['model'] == m and x['system'] == 'S1': ss[x['story']].append(feats(x, fx)[f])
                sts = sorted(set(hs) & set(ss)); ta.append([variant, MID[m], f, f'{dz([statistics.mean(ss[s]) for s in sts], [hs[s] for s in sts]):+.3f}'])
    Dm = distances({k: {**v, 'adjacent_sentence_semantic_similarity': fo[k]['adjacent_sentence_semantic_similarity']} for k, v in fm.items()}, Bkeep, MAIN)
    tb = [['模型', '比较', '均值(SPAR)', '均值(比较对象)', '差值 SPAR − 比较对象（混合模型）', 'p（Wald）', 'p（Holm）', "d_z"]] + compare(Dm, 'SPAR', ['S3', 'S4', 'S5'], 'SPAR', 6)
    section('探索性：分词敏感性分析（缩写并回前词、连字符词算一个词）', 'ANALYSIS_PLAN_ADDENDUM.md 补充 2；审查待办 1', '探索性（敏感性）',
            ['A 组 S1 − 人工的 d 在两种口径下的比较见表 exploratory_tokenization_A；B 组风格距离的主要比较（修正口径）见表 exploratory_tokenization_distance。SPAR 的 D 与触发比例的重算见下一节。语义相似度不受分词影响，沿用原值。'], ta, 'exploratory_tokenization_A')
    section('探索性：分词敏感性——B 组风格距离（修正口径）', 'ANALYSIS_PLAN_ADDENDUM.md 补充 2', '探索性（敏感性）', ['见表。'], tb, 'exploratory_tokenization_distance')
    # SPAR 的 D 在修正口径下（用修正口径的人工画像、权重、阈值），比较 S1 初稿与 SPAR 终稿
    td = [['口径', '模型', 'S1 初稿超过 τ 的比例', 'SPAR 终稿超过 τ 的比例', 'D 均值（S1 初稿）', 'D 均值（SPAR 终稿）']]
    for variant, fx in (('原口径', fo), ('修正口径', fm)):
        for m in MODELS:
            trig = [0, 0]; dvals = [[], []]
            for k, test in enumerate(folds):
                cons = [s for j, f in enumerate(folds) if j != k for s in f]
                H = {x['story']: feats(x, fx) for x in main_T if x['group'] == 'HUMAN'}
                S1v = defaultdict(list)
                for x in main_T:
                    if x['group'] == 'MT' and x['model'] == m and x['system'] == 'S1' and x['story'] in cons: S1v[x['story']].append(feats(x, fx))
                mu = {f: statistics.mean(H[s][f] for s in cons) for f in F.A}; sd = {f: statistics.stdev(H[s][f] for s in cons) for f in F.A}
                d = {f: abs(dz([statistics.mean(v[f] for v in S1v[s]) for s in cons], [H[s][f] for s in cons])) for f in F.A}; w = {f: d[f] / sum(d.values()) for f in F.A}
                dev = lambda v: math.sqrt(sum(w[f] * ((v[f] - mu[f]) / sd[f]) ** 2 for f in F.A))
                hd = sorted(dev(H[s]) for s in cons); tau = hd[min(len(hd) - 1, math.ceil(0.75 * len(hd)) - 1)]
                for x in main_T:
                    if x['group'] == 'MT' and x['model'] == m and x['story'] in test and x['system'] in ('S1', 'SPAR'):
                        i = 0 if x['system'] == 'S1' else 1; dv = dev(feats(x, fx)); dvals[i].append(dv); trig[i] += dv > tau
            n = len(dvals[0])
            td.append([variant, MID[m], f'{trig[0] / n:.2%}', f'{trig[1] / max(1, len(dvals[1])):.2%}', f'{statistics.mean(dvals[0]):.3f}', f'{statistics.mean(dvals[1]):.3f}'])
    section('探索性：分词敏感性——SPAR 的加权偏离度 D 与触发比例', 'ANALYSIS_PLAN_ADDENDUM.md 补充 2', '探索性（敏感性）', ['两种口径下各自重建人工画像、权重和 τ（第 75 百分位，每折只用构建集），比较 S1 初稿与 SPAR 终稿的 D。'], td, 'exploratory_tokenization_SPAR_D')
    # 5b SPAR 阈值敏感性（DeepSeek）
    te_ = [['系统', 'AUROC（DeepSeek）', 'B 组距离均值']]
    for s in ('SPAR_q50', 'SPAR', 'SPAR_q90'):
        v = [d['dist'] for d in D if d['model'] == 'deepseek' and d['system'] == s]; te_.append([s, f'{au("deepseek", s, MAIN):.4f}', f'{statistics.mean(v):.4f}'])
    section('探索性：SPAR 触发阈值的敏感性（DeepSeek，第 50/75/90 百分位）', '修订 2 第 3 节', '探索性', ['见表。SPAR 即第 75 百分位（主实验）。'], te_, 'exploratory_tau_sensitivity')
    # 5c Mair 8 篇
    Dmair = distances(fo, Bkeep, MAIR)
    tm = [['模型', '系统', 'B 组距离均值（Mair 8 篇）']]
    for m in MODELS:
        for s in ('S1', 'S4', 'S5', 'SPAR'):
            v = [d['dist'] for d in Dmair if d['model'] == m and d['system'] == s and not math.isnan(d['dist'])]; tm.append([MID[m], s, f'{statistics.mean(v):.4f}'])
    section('探索性：Mair 8 篇（译者敏感性）', '预注册第 6 节', '探索性', ['Mair 8 篇不在交叉验证折内（SPAR 与 S4 的构建集为主库 35 篇），只做描述，不做检验。'], tm, 'exploratory_mair')
    section('探索性：Giles 子库、切换目标风格', '预注册第 6 节', '探索性', ['本次未执行（需要另行设计和数据准备）。'])

    # ===== 图 =====
    try:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        plt.rcParams['font.sans-serif'] = ['Arial Unicode MS', 'PingFang SC', 'DejaVu Sans']
        fig, ax = plt.subplots(1, 2, figsize=(11, 4))
        for i, m in enumerate(MODELS):
            ss = SYS[m]; ax[0].plot(ss, [au(m, s, MAIN) for s in ss], marker='o', label=MID[m])
            ax[1].plot(ss, [statistics.mean(d['dist'] for d in D if d['model'] == m and d['system'] == s) for s in ss], marker='o', label=MID[m])
        ax[0].set_title('AUROC (human vs system) — lower = harder to tell apart\n[Amendment 1 primary endpoint]'); ax[1].set_title('B-group style distance to human\n[secondary, prereg 4.3]')
        for a in ax: a.legend(); a.tick_params(axis='x', rotation=30)
        fig.tight_layout(); fig.savefig(out / 'fig_auroc_distance_by_system.png', dpi=150); plt.close(fig)
    except Exception as e:
        print('figure skipped:', e)

    # ===== 报告 =====
    L = [f'# 正式分析结果（{"假数据试跑：系统标签已打乱" if shuffle else "真实数据"}）', '',
         f'生成时间：{C.myt(C.utcnow()).strftime("%Y-%m-%d %H:%M")}（马来西亚时间）；analysis.py SHA-256 {C.sha256_file(Path(__file__))[:16]}…；bootstrap {NBOOT} 次，种子 {SEED}。',
         '每一节标注对应的预注册条目和分析性质（主要 / 次要 / 探索性）。探索性分析不作确证性结论。', '']
    for kind in ('主要', '主要（判定标准）', '规则执行', '次要', '次要（描述）', '探索性（敏感性）', '探索性'):
        for sct in [s for s in rep['sections'] if s['kind'] == kind]:
            L += [f'## [{sct["kind"]}] {sct["title"]}', f'- 对应条目：{sct["prereg"]}'] + [f'- {x}' for x in sct['lines']] + ([f'- 表：`{sct["table"]}.csv`'] if sct['table'] else []) + ['']
    C.write_atomic(out / 'REPORT.md', '\n'.join(L) + '\n')
    json.dump(rep, open(out / 'report_sections.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'done in {time.time() - t0:.0f}s → {out}')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('cmd'); ap.add_argument('--shuffle', action='store_true'); ap.add_argument('--nboot', type=int, default=NBOOT)
    a = ap.parse_args()
    globals()['NBOOT'] = a.nboot
    if a.cmd == 'cache':
        items = inventory(MAIN) + inventory(MAIR); print('texts', len(items))
        feat_cache(items, 'orig'); feat_cache(items, 'merged'); emb_cache(inventory(MAIN)); comet_segments(inventory(MAIN)); split_segments()
    elif a.cmd == 'split': split_segments()
    elif a.cmd == 'run':
        run(a.shuffle, R / ('results_dryrun' if a.shuffle else 'results'))


if __name__ == '__main__':
    main()
