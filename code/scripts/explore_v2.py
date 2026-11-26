"""探索性分析 v2（repro/EXPLORATORY_PLAN_v2.md，提交 e18840a 之后运行）。零成本：不调用任何付费 API。
用法: python scripts/explore_v2.py prep | A | B | C | D | E | F | figures | all
- 只写入 results_v2/、logs/、STATUS.md；研究 1 的缓存（results/cache）只读。
- 每项完成即保存 CSV + Markdown 摘要，记 logs/run_log.txt，git 提交；已完成的项目按“代码 + 项目名”的哈希跳过。
"""
import csv, json, math, random, statistics, subprocess, sys, time, os
from collections import defaultdict
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
import features as F
import analysis as A1                     # 研究 1 的工具函数（inventory、auroc、holm、parent_scores、emb_cache 等）
sys.path.insert(0, str(Path(os.environ.get('LIAOZHAI_STUDY', 'liaozhai_study')) / 'scripts'))
from scope_filter import filter_for_giles

R = C.ROOT; OUT = R / 'results_v2'; FIG = OUT / 'figures'; CACHE2 = OUT / 'cache'; CACHE1 = R / 'results' / 'cache'
for d in (OUT, FIG, CACHE2): d.mkdir(parents=True, exist_ok=True)
SEED = 20261124; NBOOT = 10000; MODELS = A1.MODELS; MID = A1.MID; RUNS = A1.RUNS
BASE = A1.BASE; SYS = A1.SYS; MAIN = A1.MAIN; MAIR = A1.MAIR; FOLDS = A1.cfg2['cv']['folds']
SYS_A = ['S1', 'S2', 'S3', 'S4', 'S5', 'SPAR']
FEATS = F.A + F.B
CORPUS = A1.CORPUS
man = list(csv.DictReader(open(CORPUS / 'MANIFEST.csv', encoding='utf-8-sig')))
G19 = sorted(r['文件名'].split('/')[1][:-4] for r in man if r['文件名'].startswith('giles/') and r['分组'] == 'Giles对比子库（方案B）')
CODE_SHA = C.sha256_file(Path(__file__))
LOGF = R / 'logs' / 'run_log.txt'


# ---------- 记录与断点 ----------
def done_marker(item): return CACHE2 / f'done_{item}_{CODE_SHA[:12]}.json'


def finish(item, outputs, t0, summary_lines):
    C.write_atomic(OUT / f'{item}_summary.md', '\n'.join(summary_lines) + '\n')
    C.append_line(LOGF, f'{C.iso(C.utcnow())} v2 item {item}: outputs {", ".join(outputs + [f"{item}_summary.md"])}; {time.time() - t0:.0f}s')
    json.dump({'item': item, 'utc': C.iso(C.utcnow()), 'outputs': outputs}, open(done_marker(item), 'w'))
    subprocess.run(['git', '-C', str(R), 'add', '-A'], check=True)
    subprocess.run(['git', '-C', str(R), '-c', 'user.name=Lelezhao', '-c', 'user.email=355891474+lelezhao956-wq@users.noreply.github.com', 'commit', '-q', '-m',
                    f'v2 exploratory item {item} done\n\nOutputs: {", ".join(outputs)} (results_v2/).\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'])


def write_csv(name, rows):
    with open(OUT / name, 'w', newline='', encoding='utf-8') as f: csv.writer(f).writerows(rows)
    return name


# ---------- 文本、特征、文本表示（新文本写入 results_v2/cache） ----------
def item(group, model, system, run, story, path, tag='main'):
    return {'group': group, 'model': model, 'system': system, 'run': run, 'story': story, 'path': Path(path), 'sha': C.sha256_file(path), 'tag': tag}


def load_feat1(variant):
    out = {}
    for r in csv.DictReader(open(CACHE1 / f'features_{variant}.csv', encoding='utf-8')):
        out[r['sha']] = {k: (float(v) if v not in ('', 'nan') else float('nan')) for k, v in r.items() if k != 'sha'}
    return out


def features_for(items, variant='orig'):
    f1 = load_feat1(variant); p2 = CACHE2 / f'features_{variant}.csv'; f2 = {}
    if p2.exists():
        for r in csv.DictReader(open(p2, encoding='utf-8')):
            f2[r['sha']] = {k: (float(v) if v not in ('', 'nan') else float('nan')) for k, v in r.items() if k != 'sha'}
    todo = {it['sha']: it for it in items if it['sha'] not in f1 and it['sha'] not in f2}
    t0 = time.time()
    for i, it in enumerate(todo.values()):
        f = F.compute(it['path'].read_text(encoding='utf-8'), merge=(variant == 'merged'), semantic=(variant == 'orig'))
        f2[it['sha']] = {k: f[k] for k in FEATS + ['_words', '_sentences', '_paragraphs']}
        if (i + 1) % 100 == 0: print(f'  v2 features {variant}: {i + 1}/{len(todo)} ({time.time() - t0:.0f}s)', flush=True)
    if todo:
        cols = ['sha'] + FEATS + ['_words', '_sentences', '_paragraphs']
        with open(p2, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, cols); w.writeheader(); w.writerows({'sha': k, **v} for k, v in f2.items())
    return {**f1, **f2}


def emb_for(items):
    z = np.load(CACHE1 / 'embeddings_mpnet.npz', allow_pickle=True); e1 = dict(zip(z['sha'], z['emb']))
    todo = [it for it in items if it['sha'] not in e1]
    if todo:
        saved = A1.CACHE; A1.CACHE = CACHE2                         # 新文本的文本表示写入 results_v2/cache
        try: e2 = A1.emb_cache(todo)
        finally: A1.CACHE = saved
        e1.update(e2)
    return e1


def main_items():
    return A1.inventory(MAIN)


def strip_labels_text(p): return '\n\n'.join(F.paragraphs(Path(p).read_text(encoding='utf-8')))


def giles_items():
    """Giles 人工译文（19 篇）+ 按 scope_filter 剔除评语段的机译。"""
    d = CACHE2 / 'texts' / 'giles_mt'; out = []
    for st in G19:
        out.append(item('HUMAN', 'GILES', 'HUMAN', 0, st, CORPUS / 'giles' / f'{st}.txt', 'giles'))
        for m in MODELS:
            for s in SYS[m]:
                for r in RUNS:
                    src = A1.text_path(m, s, r, st); t = strip_labels_text(src)
                    ft = filter_for_giles(t.replace('\n\n', '\n'), st.split('_', 1)[1], 'ai', str(CORPUS / 'MANIFEST.csv'))
                    p = d / f'{MID[m]}_{s}_run{r}' / f'{st.split("_", 1)[1]}.txt'
                    if not p.exists() or p.read_text(encoding='utf-8') != ft: C.write_atomic(p, ft)
                    out.append(item('MT', m, s, r, st, p, 'giles'))
    return out


def trunc_items(n=300):
    d = CACHE2 / 'texts' / f'trunc{n}'; out = []
    def cut(text):
        paras = F.paragraphs(text); res = []; left = n
        for p in paras:
            w = p.split()
            if left <= 0: break
            res.append(' '.join(w[:left])); left -= len(w[:left])
        return '\n\n'.join(res) + '\n'
    for it in main_items():
        name = 'HUMAN' if it['group'] == 'HUMAN' else f'{MID[it["model"]]}_{it["system"]}_run{it["run"]}'
        p = d / name / f'{it["story"].split("_", 1)[1]}.txt'; t = cut(it['path'].read_text(encoding='utf-8'))
        if not p.exists() or p.read_text(encoding='utf-8') != t: C.write_atomic(p, t)
        out.append(item(it['group'], it['model'], it['system'], it['run'], it['story'], p, 'trunc'))
    return out


def mair_items(): return [dict(it, tag='mair') for it in A1.inventory(MAIR)]


# ---------- 检测器 ----------
def design(items, feats, emb, det, mu=None, sd=None):
    Xf = np.array([[feats[it['sha']][f] for f in FEATS] for it in items], dtype=float)
    if mu is None:
        mu = np.nanmean(Xf, axis=0); sd = np.nanstd(Xf, axis=0); sd[sd == 0] = 1
    Xf = np.where(np.isnan(Xf), mu, Xf); Xf = (Xf - mu) / sd
    if det == 'i': return np.array([emb[it['sha']] for it in items]), mu, sd
    if det == 'ii': return Xf, mu, sd
    return np.hstack([np.array([emb[it['sha']] for it in items]), Xf]), mu, sd


def fit_predict(train, test, feats, emb, det):
    from sklearn.linear_model import LogisticRegression
    X, mu, sd = design(train, feats, emb, det); y = np.array([1 if it['group'] == 'HUMAN' else 0 for it in train])
    clf = LogisticRegression(C=1.0, class_weight='balanced', random_state=SEED, max_iter=2000).fit(X, y)
    Xt, _, _ = design(test, feats, emb, det, mu, sd)
    return clf, mu, sd, clf.predict_proba(Xt)[:, 1]


def cv_predict(items, feats, emb, det, train_filter, stories=MAIN, folds=FOLDS):
    """以篇为单位 5 折：每折用构建集中满足 train_filter 的文本训练，预测留出篇的全部文本。返回 {idx: P(人工)}。"""
    P = {}
    for k, test in enumerate(folds):
        test = [s for s in test if s in stories]
        if not test: continue
        tr = [it for it in items if it['story'] in stories and it['story'] not in test and train_filter(it)]
        te_idx = [i for i, it in enumerate(items) if it['story'] in test]
        _, _, _, p = fit_predict(tr, [items[i] for i in te_idx], feats, emb, det)
        for i, pp in zip(te_idx, p): P[i] = pp
    return P


BOOT = np.random.default_rng(SEED).integers(0, len(MAIN), size=(NBOOT, len(MAIN)))


def boot_idx(stories):
    """以篇为单位的 bootstrap 抽样（固定种子；篇数不同时按该篇目列表重新生成）。"""
    if len(stories) == len(MAIN): return BOOT
    return np.random.default_rng(SEED).integers(0, len(stories), size=(NBOOT, len(stories)))


def au_story(pos, neg, stories, b=None):
    """pos/neg：{篇: [分数...]}；stories：篇目列表（可重复，用于 bootstrap）。"""
    pv = np.array([x for s in stories for x in pos.get(s, [])]); nv = np.array([x for s in stories for x in neg.get(s, [])])
    return A1.auroc(pv, nv) if len(pv) and len(nv) else float('nan')


def au_ci(pos, neg, stories):
    pt = au_story(pos, neg, stories); bi = boot_idx(stories)
    bs = np.array([au_story(pos, neg, [stories[j] for j in row]) for row in bi])
    lo, hi = np.nanpercentile(bs, [2.5, 97.5]); return pt, lo, hi, bs


def delta_ci(pos1, neg1, pos2, neg2, stories):
    pt = au_story(pos1, neg1, stories) - au_story(pos2, neg2, stories); bi = boot_idx(stories)
    bs = np.array([au_story(pos1, neg1, ss) - au_story(pos2, neg2, ss) for ss in ([stories[j] for j in row] for row in bi)])
    lo, hi = np.nanpercentile(bs, [2.5, 97.5]); p = min(1.0, 2 * min(np.mean(bs >= 0), np.mean(bs <= 0)))
    return pt, lo, hi, p


def group_scores(items, P, sel):
    d = defaultdict(list)
    for i, it in enumerate(items):
        if i in P and sel(it): d[it['story']].append(P[i])
    return d


# ---------- 共享：主设置的三种检测器预测（A、B、D、E 共用；缓存） ----------
def main_predictions():
    p = CACHE2 / f'main_predictions_{CODE_SHA[:12]}.json'
    items = main_items()
    if p.exists():
        d = json.load(open(p)); return items, {det: {int(k): v for k, v in d[det].items()} for det in d}
    feats = features_for(items, 'orig'); emb = emb_for(items)
    base = lambda it: it['group'] == 'HUMAN' or it['system'] in BASE
    out = {det: cv_predict(items, feats, emb, det, base) for det in ('i', 'ii', 'iii')}
    json.dump({det: {str(k): float(v) for k, v in out[det].items()} for det in out}, open(p, 'w')); return items, out


# ---------- A ----------
def comet_story(which):
    sc, miss = A1.parent_scores(CACHE1 / ('kiwi_scores.csv' if which == 'kiwi' else 'comet_ref_scores.csv'), CACHE1 / ('kiwi_subsegments.jsonl' if which == 'kiwi' else 'comet_subsegments.jsonl'))
    d = defaultdict(list)
    for r in csv.DictReader(open(CACHE1 / ('kiwi_keys.csv' if which == 'kiwi' else 'comet_keys.csv'), encoding='utf-8')):
        if r['id'] in sc: d[(r['model'], r['system'], int(r['run']), r['story'])].append(sc[r['id']])
    return {k: statistics.mean(v) for k, v in d.items()}


def cost_table(items, feats):
    calls = [json.loads(l) for l in open(R / 'logs' / 'calls.jsonl', encoding='utf-8')]
    cost = defaultdict(float); secs = defaultdict(float); n = defaultdict(int); nbatch = defaultdict(int)
    for c in calls:
        if c['stage'] not in ('full', 'stage2') or not c.get('ok'): continue
        s = 'S5' if c['system'] == 'S5cal' else c['system']; k = (c['model_key'], s)
        cost[k] += c.get('cost_usd', 0); n[k] += 1
        if c.get('seconds'): secs[k] += c['seconds']
        else: nbatch[k] += 1
    words = defaultdict(int); ntexts = defaultdict(int)
    for it in A1.inventory(MAIN) + A1.inventory(MAIR):
        if it['group'] == 'MT': words[(it['model'], it['system'])] += int(feats[it['sha']]['_words']); ntexts[(it['model'], it['system'])] += 1
    T = {}
    for m in MODELS:
        for s in SYS[m]:
            draft = s not in ('S1', 'S4')
            c = cost[(m, s)] + (cost[(m, 'S1')] if draft else 0); sc = secs[(m, s)] + (secs[(m, 'S1')] if draft else 0)
            nc = n[(m, s)] + (n[(m, 'S1')] if draft else 0); nb = nbatch[(m, s)] + (nbatch[(m, 'S1')] if draft else 0)
            T[(m, s)] = {'cost_per_1k': 1000 * c / words[(m, s)], 'cost_total': c, 'sec_per_1k': (1000 * sc / words[(m, s)]) if nb == 0 else float('nan'),
                         'sync_sec': sc, 'batch_calls': nb, 'calls_per_text': nc / ntexts[(m, s)], 'words': words[(m, s)]}
    return T


def item_A():
    t0 = time.time(); items, P = main_predictions(); feats = features_for(items, 'orig')
    hum = group_scores(items, P['i'], lambda it: it['group'] == 'HUMAN')
    kiwi = comet_story('kiwi'); ref = comet_story('ref'); costs = cost_table(items, feats)
    rows = [['model', 'system', 'AUROC_det_i', 'AUROC_CI_lo', 'AUROC_CI_hi', 'COMET_Kiwi', 'COMET_ref', 'cost_USD_per_1k_words', 'seconds_per_1k_words (sync only)', 'API_calls_per_text', 'batch_calls']]
    cmp = [['model', 'metric', 'comparison', 'delta (system − S4)', 'CI_lo', 'CI_hi', 'p_boot', 'p_Holm (family: metric × model, 5 comparisons)']]
    pts = []
    def story_mean(d, m, s): return {st: statistics.mean(d[(m, s, r, st)] for r in RUNS) for st in MAIN if all((m, s, r, st) in d for r in RUNS)}
    for m in MODELS:
        neg = {s: group_scores(items, P['i'], lambda it, s=s: it['group'] == 'MT' and it['model'] == m and it['system'] == s) for s in SYS_A}
        for s in SYS_A:
            pt, lo, hi, _ = au_ci(hum, neg[s], MAIN); k = statistics.mean(story_mean(kiwi, m, s).values()); rf = statistics.mean(story_mean(ref, m, s).values()); c = costs[(m, s)]
            rows.append([MID[m], s, f'{pt:.4f}', f'{lo:.4f}', f'{hi:.4f}', f'{k:.4f}', f'{rf:.4f}', f'{c["cost_per_1k"]:.4f}', 'NA (Batch)' if math.isnan(c['sec_per_1k']) else f'{c["sec_per_1k"]:.1f}', f'{c["calls_per_text"]:.2f}', c['batch_calls']])
            pts.append((m, s, c['cost_per_1k'], pt, k))
        for metric in ('AUROC', 'COMET-Kiwi', 'COMET-ref'):
            fam = []
            for s in ['S1', 'S2', 'S3', 'S5', 'SPAR']:
                if metric == 'AUROC': pt, lo, hi, p = delta_ci(hum, neg[s], hum, neg['S4'], MAIN)
                else:
                    d = kiwi if metric == 'COMET-Kiwi' else ref; a = story_mean(d, m, s); b = story_mean(d, m, 'S4')
                    common_st = [st for st in MAIN if st in a and st in b]          # 参考型 COMET 只覆盖有 1:k 对齐段落的篇目
                    arr = np.array([a[st] - b[st] for st in common_st]); bs = arr[boot_idx(common_st)].mean(axis=1); pt = arr.mean(); lo, hi = np.percentile(bs, [2.5, 97.5]); p = min(1.0, 2 * min((bs >= 0).mean(), (bs <= 0).mean()))
                fam.append([MID[m], metric + (f' (n={len(common_st)} stories)' if metric != 'AUROC' else ''), f'{s} − S4', pt, lo, hi, p])
            for r, q in zip(fam, A1.holm([x[6] for x in fam])): cmp.append([*r[:3], f'{r[3]:+.4f}', f'{r[4]:+.4f}', f'{r[5]:+.4f}', f'{r[6]:.4f}', f'{q:.4f}'])
    write_csv('A_systems.csv', rows); write_csv('A_vs_S4.csv', cmp)
    json.dump([{'model': m, 'system': s, 'cost_per_1k': c, 'auroc': a, 'kiwi': k} for m, s, c, a, k in pts], open(OUT / 'A_points.json', 'w'))
    # 判定 A
    ok = {}
    for m in MODELS:
        cs4 = costs[(m, 'S4')]['cost_per_1k']; c1 = all(costs[(m, s)]['cost_per_1k'] > cs4 for s in ('S2', 'S3', 'S5', 'SPAR'))
        sig_au = [r for r in cmp[1:] if r[0] == MID[m] and r[1] == 'AUROC' and r[2].split(' ')[0] in ('S2', 'S3', 'S5', 'SPAR') and float(r[7]) < 0.05 and float(r[3]) < 0]
        sig_k = [r for r in cmp[1:] if r[0] == MID[m] and r[1].startswith('COMET-Kiwi') and r[2].split(' ')[0] in ('S2', 'S3', 'S5', 'SPAR') and float(r[7]) < 0.05 and float(r[3]) > 0]
        ok[m] = (c1, not sig_au, not sig_k)
    strong = all(all(v) for v in ok.values())
    lines = ['# A. 多步骤流程是否划算（探索性）', '', f'判定（计划第六部分）：**{"A 强" if strong else "A 弱"}**'] + \
            [f'- {MID[m]}：多步骤（S2、S3、S5、SPAR）每千词成本都高于 S4：{"是" if v[0] else "否"}；人译相似度（AUROC）相对 S4 无显著提升：{"是" if v[1] else "否"}；质量（COMET-Kiwi）相对 S4 无显著提升：{"是" if v[2] else "否"}' for m, v in ok.items()] + \
            ['', '术语：AUROC 衡量 human-likeness（越低越像人译），不代表 translation quality；质量见 COMET-Kiwi 与参考型 COMET。', '表：A_systems.csv、A_vs_S4.csv。']
    json.dump({'strong': strong, 'detail': {MID[m]: v for m, v in ok.items()}}, open(OUT / 'A_verdict.json', 'w'))
    finish('A', ['A_systems.csv', 'A_vs_S4.csv', 'A_points.json', 'A_verdict.json'], t0, lines)


# ---------- B ----------
def item_B():
    t0 = time.time(); items, P = main_predictions(); feats = features_for(items, 'orig'); emb = emb_for(items)
    hum = {det: group_scores(items, P[det], lambda it: it['group'] == 'HUMAN') for det in P}
    allmt = {det: group_scores(items, P[det], lambda it: it['group'] == 'MT') for det in P}
    rows = [['setting', 'detector', 'test set', 'AUROC', 'CI_lo', 'CI_hi', 'n_human_texts', 'n_MT_texts']]
    for det in ('i', 'ii', 'iii'):
        pt, lo, hi, _ = au_ci(hum[det], allmt[det], MAIN); rows.append(['main (train S1–S5 both models)', det, 'all MT systems, both models', f'{pt:.4f}', f'{lo:.4f}', f'{hi:.4f}', 35, sum(len(v) for v in allmt[det].values())])
        for m in MODELS:
            for s in SYS[m]:
                neg = group_scores(items, P[det], lambda it, m=m, s=s: it['group'] == 'MT' and it['model'] == m and it['system'] == s)
                pt, lo, hi, _ = au_ci(hum[det], neg, MAIN); rows.append(['main', det, f'{MID[m]} {s}', f'{pt:.4f}', f'{lo:.4f}', f'{hi:.4f}', 35, 105])
    dl = [['comparison', 'ΔAUROC', 'CI_lo', 'CI_hi', 'p_boot']]
    for a, b in (('iii', 'i'), ('iii', 'ii')):
        pt, lo, hi, p = delta_ci(hum[a], allmt[a], hum[b], allmt[b], MAIN); dl.append([f'({a}) − ({b})', f'{pt:+.4f}', f'{lo:+.4f}', f'{hi:+.4f}', f'{p:.4f}'])
    # 跨模型迁移
    tr_rows = [['transfer', 'detector', 'test set', 'AUROC', 'CI_lo', 'CI_hi']]
    for src_m, tgt_m in (('openai', 'deepseek'), ('deepseek', 'openai')):
        for det in ('i', 'ii', 'iii'):
            Pm = cv_predict(items, feats, emb, det, lambda it, sm=src_m: it['group'] == 'HUMAN' or (it['model'] == sm and it['system'] in BASE))
            h = group_scores(items, Pm, lambda it: it['group'] == 'HUMAN'); n = group_scores(items, Pm, lambda it, tm=tgt_m: it['group'] == 'MT' and it['model'] == tm)
            pt, lo, hi, _ = au_ci(h, n, MAIN); tr_rows.append([f'cross-model {MID[src_m]} → {MID[tgt_m]}', det, f'{MID[tgt_m]} all systems', f'{pt:.4f}', f'{lo:.4f}', f'{hi:.4f}'])
    # 跨策略迁移
    for det in ('i', 'ii', 'iii'):
        Ps = cv_predict(items, feats, emb, det, lambda it: it['group'] == 'HUMAN' or it['system'] == 'S1')
        h = group_scores(items, Ps, lambda it: it['group'] == 'HUMAN')
        for s in ['S2', 'S3', 'S4', 'S5', 'SPAR', 'SPAR_q50', 'SPAR_q90']:
            n = group_scores(items, Ps, lambda it, s=s: it['group'] == 'MT' and it['system'] == s)
            pt, lo, hi, _ = au_ci(h, n, MAIN); tr_rows.append(['cross-strategy (train S1 only)', det, s + (' (DeepSeek only)' if s.startswith('SPAR_') else ' (both models)'), f'{pt:.4f}', f'{lo:.4f}', f'{hi:.4f}'])
    # 置换重要性
    from sklearn.metrics import roc_auc_score
    rng = np.random.default_rng(SEED); imp = defaultdict(list)
    base_f = lambda it: it['group'] == 'HUMAN' or it['system'] in BASE
    for det in ('ii', 'iii'):
        for k, test in enumerate(FOLDS):
            tr = [it for it in items if it['story'] not in test and base_f(it)]; te = [it for it in items if it['story'] in test]
            clf, mu, sd, p = fit_predict(tr, te, feats, emb, det); X, _, _ = design(te, feats, emb, det, mu, sd); y = np.array([1 if it['group'] == 'HUMAN' else 0 for it in te])
            b0 = roc_auc_score(y, clf.predict_proba(X)[:, 1]); off = 0 if det == 'ii' else 768
            groups = [(f, [off + j]) for j, f in enumerate(FEATS)] + ([('embedding (768-d block)', list(range(768)))] if det == 'iii' else [])
            for name, cols in groups:
                for _ in range(20):
                    Xp = X.copy(); perm = rng.permutation(len(Xp)); Xp[:, cols] = X[perm][:, cols]
                    imp[(det, name)].append(b0 - roc_auc_score(y, clf.predict_proba(Xp)[:, 1]))
    ir = [['detector', 'feature', 'mean AUROC drop', 'sd']] + sorted([[d, n, f'{statistics.mean(v):.4f}', f'{statistics.stdev(v):.4f}'] for (d, n), v in imp.items()], key=lambda r: (r[0], -float(r[2])))
    write_csv('B_detectors.csv', rows); write_csv('B_delta.csv', dl); write_csv('B_transfer.csv', tr_rows); write_csv('B_permutation_importance.csv', ir)
    finish('B', ['B_detectors.csv', 'B_delta.csv', 'B_transfer.csv', 'B_permutation_importance.csv'], t0,
           ['# B. 混合检测器（探索性）', '', '主设置：与研究 1 相同（训练 S1–S5，以篇为单位 5 折）。主 AUROC 为人工译文对全部机译系统。', '表：B_detectors.csv、B_delta.csv、B_transfer.csv、B_permutation_importance.csv。判定见总结（与 E 的跨译者结果合并判定）。'])


# ---------- C ----------
def item_C():
    t0 = time.time(); items = main_items(); fo = features_for(items, 'orig'); fm = features_for(items, 'merged')
    rows = [['tokenization', 'model', 'system', 'feature', 'mean_system', 'mean_human', "Cohen's d_z", 'CI_lo', 'CI_hi']]; elev = {}
    for variant, fx in (('original', fo), ('corrected', fm)):
        H = {it['story']: fx[it['sha']] for it in items if it['group'] == 'HUMAN'}
        for m in MODELS:
            for s in SYS[m]:
                sm = defaultdict(list)
                for it in items:
                    if it['group'] == 'MT' and it['model'] == m and it['system'] == s: sm[it['story']].append(fx[it['sha']])
                flags = []
                for f in ('mean_word_length', 'low_frequency_word_ratio', 'readability', 'MTLD'):
                    a = np.array([statistics.mean(v[f] for v in sm[st]) for st in MAIN]); b = np.array([H[st][f] for st in MAIN]); d = a - b
                    dzv = d.mean() / d.std(ddof=1); bs = np.array([d[r].mean() / d[r].std(ddof=1) for r in BOOT]); lo, hi = np.percentile(bs, [2.5, 97.5])
                    rows.append([variant, MID[m], s, f, f'{a.mean():.4f}', f'{b.mean():.4f}', f'{dzv:+.3f}', f'{lo:+.3f}', f'{hi:+.3f}'])
                    want = -1 if f == 'readability' else 1; flags.append(lo > 0 if want == 1 else hi < 0)
                elev[(variant, m, s)] = all(flags)
    allp = all(elev.values())
    write_csv('C_register.csv', rows)
    lines = ['# C. 语域抬高（探索性）', '', f'判定规则（计划 C）：四项方向都成立且 CI 不含 0 记为“存在”。**所有系统、两个模型、两种分词口径都存在：{"是" if allp else "否"}**。']
    lines += [f'- {v} / {MID[m]} / {s}：{"存在" if ok else "不完全成立"}' for (v, m, s), ok in elev.items() if not ok] or ['- （全部存在）']
    finish('C', ['C_register.csv'], t0, lines + ['表：C_register.csv。'])


# ---------- D ----------
def item_D():
    from scipy.stats import spearmanr
    t0 = time.time(); items, P = main_predictions(); kiwi = comet_story('kiwi'); ref = comet_story('ref')
    recs = [(it['model'], it['story'], 1 - P['iii'][i], kiwi.get((it['model'], it['system'], it['run'], it['story'])), ref.get((it['model'], it['system'], it['run'], it['story'])))
            for i, it in enumerate(items) if it['group'] == 'MT' and i in P['iii']]
    json.dump(recs, open(OUT / 'D_points.json', 'w'))
    rows = [['model', 'metric', 'Spearman rho (vs P(machine), detector iii)', 'CI_lo', 'CI_hi', 'n_texts']]
    for m in MODELS + ['both']:
        sub = [r for r in recs if m == 'both' or r[0] == m]; by = defaultdict(list)
        for r in sub: by[r[1]].append(r)
        for j, name in ((3, 'COMET-Kiwi'), (4, 'COMET-ref')):
            xs = [r for r in sub if r[j] is not None]; rho = spearmanr([r[2] for r in xs], [r[j] for r in xs]).correlation; bs = []
            for row in BOOT:
                ss = [x for k in row for x in by[MAIN[k]] if x[j] is not None]; bs.append(spearmanr([x[2] for x in ss], [x[j] for x in ss]).correlation)
            lo, hi = np.percentile(bs, [2.5, 97.5]); rows.append([MID.get(m, 'both models'), name, f'{rho:+.3f}', f'{lo:+.3f}', f'{hi:+.3f}', len(xs)])
    write_csv('D_blindspot.csv', rows)
    finish('D', ['D_blindspot.csv', 'D_points.json'], t0, ['# D. 指标盲区（探索性）', '', '每份机译文本的 COMET 分数与检测器 (iii) 的机译概率之间的 Spearman 相关；以篇为单位 bootstrap。表：D_blindspot.csv。'])


# ---------- E ----------
def item_E():
    t0 = time.time(); items, P = main_predictions(); feats = features_for(items, 'orig'); emb = emb_for(items)
    gi = giles_items(); mi = mair_items(); ti = trunc_items(300)
    fg = features_for(gi, 'orig'); eg = emb_for(gi); fmi = features_for(mi, 'orig'); emi = emb_for(mi); ft = features_for(ti, 'orig'); et = emb_for(ti)
    allf = {**feats, **fg, **fmi, **ft}; alle = {**emb, **eg, **emi, **et}
    base = lambda it: it['group'] == 'HUMAN' or it['system'] in BASE
    rows = [['test', 'detector', 'AUROC', 'CI_lo', 'CI_hi', 'n_human_texts', 'n_MT_texts', 'note']]
    for det in ('i', 'ii', 'iii'):
        # 跨译者：Giles（19 篇，5 折，测试留出篇中属于 G19 的篇目）
        hs = defaultdict(list); ns = defaultdict(list)
        for k, test in enumerate(FOLDS):
            tr = [it for it in items if it['story'] not in test and base(it)]
            te = [it for it in gi if it['story'] in test]
            if not te: continue
            _, _, _, p = fit_predict(tr, te, allf, alle, det)
            for it, pp in zip(te, p): (hs if it['group'] == 'HUMAN' else ns)[it['story']].append(pp)
        pt, lo, hi, _ = au_ci(hs, ns, G19); rows.append(['cross-translator: Giles 1916 (human class replaced)', det, f'{pt:.4f}', f'{lo:.4f}', f'{hi:.4f}', len(hs), sum(map(len, ns.values())), 'MT filtered by scope_filter'])
        # 跨译者：Mair 夫妇（8 篇，训练用主库全部 35 篇）
        tr = [it for it in items if base(it)]; _, _, _, p = fit_predict(tr, mi, allf, alle, det)
        hs = defaultdict(list); ns = defaultdict(list)
        for it, pp in zip(mi, p): (hs if it['group'] == 'HUMAN' else ns)[it['story']].append(pp)
        pt, lo, hi, _ = au_ci(hs, ns, MAIR); rows.append(['cross-translator: Mair (8 stories)', det, f'{pt:.4f}', f'{lo:.4f}', f'{hi:.4f}', len(hs), sum(map(len, ns.values())), 'train on all 35 main stories'])
        # 长度对照：前 300 词
        Pt = cv_predict(ti, allf, alle, det, base); h = group_scores(ti, Pt, lambda it: it['group'] == 'HUMAN'); n = group_scores(ti, Pt, lambda it: it['group'] == 'MT')
        h0 = group_scores(items, P[det], lambda it: it['group'] == 'HUMAN'); n0 = group_scores(items, P[det], lambda it: it['group'] == 'MT')
        pt, lo, hi, _ = au_ci(h, n, MAIN); d, dlo, dhi, dp = delta_ci(h, n, h0, n0, MAIN)
        rows.append(['length control: first 300 words', det, f'{pt:.4f}', f'{lo:.4f}', f'{hi:.4f}', 35, sum(map(len, n.values())), f'Δ vs full length {d:+.4f} [{dlo:+.4f}, {dhi:+.4f}]'])
    write_csv('E_shortcuts.csv', rows)
    finish('E', ['E_shortcuts.csv'], t0, ['# E. 捷径检验（探索性）', '', '跨译者（Giles 19 篇、Mair 8 篇）与长度对照（前 300 词）。模型身份与提示策略捷径见 B_transfer.csv。表：E_shortcuts.csv。'])


# ---------- F ----------
def item_F():
    t0 = time.time(); gi = giles_items(); fg = features_for(gi, 'orig'); eg = emb_for(gi)
    foldsG = [[s for s in f if s in G19] for f in FOLDS]
    rows = [['human reference', 'detector', 'system / test set', 'AUROC', 'CI_lo', 'CI_hi', 'n_human', 'n_MT']]
    Pi = cv_predict(gi, fg, eg, 'i', lambda it: it['group'] == 'HUMAN' or it['system'] in BASE, stories=G19, folds=foldsG)
    h = group_scores(gi, Pi, lambda it: it['group'] == 'HUMAN')
    for m in MODELS:
        for s in SYS_A:
            n = group_scores(gi, Pi, lambda it, m=m, s=s: it['group'] == 'MT' and it['model'] == m and it['system'] == s)
            pt, lo, hi, _ = au_ci(h, n, G19); rows.append(['Giles 1916 (19 stories)', 'i', f'{MID[m]} {s}', f'{pt:.4f}', f'{lo:.4f}', f'{hi:.4f}', len(h), sum(map(len, n.values()))])
    Piii = cv_predict(gi, fg, eg, 'iii', lambda it: it['group'] == 'HUMAN' or it['system'] in BASE, stories=G19, folds=foldsG)
    h = group_scores(gi, Piii, lambda it: it['group'] == 'HUMAN'); n = group_scores(gi, Piii, lambda it: it['group'] == 'MT')
    pt, lo, hi, _ = au_ci(h, n, G19); rows.append(['Giles 1916 (19 stories)', 'iii', 'all MT systems, both models', f'{pt:.4f}', f'{lo:.4f}', f'{hi:.4f}', len(h), sum(map(len, n.values()))])
    write_csv('F_giles.csv', rows)
    finish('F', ['F_giles.csv'], t0, ['# F. 公开数据验证：Giles 1916（探索性）', '', '来源：H. A. Giles, Strange Stories from a Chinese Studio, 3rd ed. revised, Kelly & Walsh 1916（公有领域）；Internet Archive strangestoriesf01gilegoog（hOCR），处理流程见 corpus/v1.0/VERSION.txt 与 corpus_qc_report.md。',
                                             f'篇目：方案 B 的 Giles 对比子库 {len(G19)} 篇；机译按 scope_filter 剔除评语段。人工类只有 {len(G19)} 篇，CI 较宽。表：F_giles.csv。'])


def main():
    order = ['prep', 'A', 'B', 'C', 'D', 'E', 'F']
    todo = order if sys.argv[1] == 'all' else [sys.argv[1]]
    for it in todo:
        if it == 'prep':
            t0 = time.time(); items = main_items(); features_for(items, 'orig'); features_for(items, 'merged'); emb_for(items); main_predictions()
            gi = giles_items(); features_for(gi, 'orig'); emb_for(gi); mi = mair_items(); features_for(mi, 'orig'); emb_for(mi); ti = trunc_items(300); features_for(ti, 'orig'); emb_for(ti)
            C.append_line(LOGF, f'{C.iso(C.utcnow())} v2 prep done ({time.time() - t0:.0f}s): giles {len(gi)}, mair {len(mi)}, trunc {len(ti)} texts'); continue
        if done_marker(it).exists(): print(f'skip {it} (done, hash {CODE_SHA[:12]})'); continue
        print('running', it, flush=True); {'A': item_A, 'B': item_B, 'C': item_C, 'D': item_D, 'E': item_E, 'F': item_F}[it]()


if __name__ == '__main__':
    main()
