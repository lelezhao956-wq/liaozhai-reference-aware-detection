"""探索性分析 v3：跨译者验证（repro/EXPLORATORY_PLAN_v3.md，提交 92b57fc 之后运行）。零成本。
用法: python scripts/explore_v3.py 1 | 2 | 3 | 4 | 5 | figures | all
- 读：研究 1 缓存（results/cache）与 v2 缓存（results_v2/cache），只读；新计算写入 results_v3/cache（含人工译文，不进 git）。
- 检测器 (i)(ii)(iii) 的定义沿用 scripts/explore_v2.py（design、fit_predict）。
"""
import csv, json, math, statistics, subprocess, sys, time
from collections import defaultdict
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
import features as F
import explore_v2 as E2
A1 = E2.A1
from scope_filter import filter_for_giles

R = C.ROOT; OUT = R / 'results_v3'; FIG = OUT / 'figures'; CACHE3 = OUT / 'cache'
for d in (OUT, FIG, CACHE3): d.mkdir(parents=True, exist_ok=True)
SEED = 20261124; NBOOT = 10000; MODELS = A1.MODELS; MID = A1.MID; RUNS = A1.RUNS; BASE = A1.BASE; SYS = A1.SYS
MAIN = A1.MAIN; MAIR = A1.MAIR; FOLDS = E2.FOLDS; FEATS = E2.FEATS; CORPUS = E2.CORPUS
GILES = sorted(r['文件名'].split('/')[1][:-4] for r in E2.man if r['文件名'].startswith('giles/'))      # 22 篇
G19 = E2.G19; G_MAIR = [s for s in GILES if s in MAIR]                                                    # 3 篇
CODE_SHA = C.sha256_file(Path(__file__)); LOGF = R / 'logs' / 'run_log.txt'
MANP = str(CORPUS / 'MANIFEST.csv')
def nm(st): return st.split('_', 1)[1]


# ---------- 缓存（v1、v2 只读；新文本写 v3） ----------
def _load_csv(p):
    out = {}
    if p.exists():
        for r in csv.DictReader(open(p, encoding='utf-8')):
            out[r['sha']] = {k: (float(v) if v not in ('', 'nan') else float('nan')) for k, v in r.items() if k != 'sha'}
    return out


def feats(items):
    have = {**_load_csv(R / 'results' / 'cache' / 'features_orig.csv'), **_load_csv(R / 'results_v2' / 'cache' / 'features_orig.csv')}
    p3 = CACHE3 / 'features_orig.csv'; f3 = _load_csv(p3)
    todo = {it['sha']: it for it in items if it['sha'] not in have and it['sha'] not in f3}
    for it in todo.values():
        f = F.compute(it['path'].read_text(encoding='utf-8')); f3[it['sha']] = {k: f[k] for k in FEATS + ['_words', '_sentences', '_paragraphs']}
    if todo:
        cols = ['sha'] + FEATS + ['_words', '_sentences', '_paragraphs']
        with open(p3, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, cols); w.writeheader(); w.writerows({'sha': k, **v} for k, v in f3.items())
    return {**have, **f3}


def embs(items):
    out = {}
    for p in (R / 'results' / 'cache' / 'embeddings_mpnet.npz', R / 'results_v2' / 'cache' / 'embeddings_mpnet.npz'):
        if p.exists(): z = np.load(p, allow_pickle=True); out.update(dict(zip(z['sha'], z['emb'])))
    todo = [it for it in items if it['sha'] not in out]
    if todo:
        saved = A1.CACHE; A1.CACHE = CACHE3
        try: out.update(A1.emb_cache(todo))
        finally: A1.CACHE = saved
    return out


# ---------- 文本集合 ----------
def mt_items(stories, systems_of, filtered=False):
    out = []
    for st in stories:
        for m in MODELS:
            for s in systems_of(m):
                for r in RUNS:
                    if filtered: p = E2.CACHE2 / 'texts' / 'giles_mt' / f'{MID[m]}_{s}_run{r}' / f'{nm(st)}.txt'
                    else: p = A1.text_path(m, s, r, st)
                    if filtered and not p.exists():
                        t = filter_for_giles('\n'.join(F.paragraphs(A1.text_path(m, s, r, st).read_text(encoding='utf-8'))), nm(st), 'ai', MANP)
                        p = CACHE3 / 'texts' / 'giles_mt' / f'{MID[m]}_{s}_run{r}' / f'{nm(st)}.txt'; C.write_atomic(p, t)
                    out.append(E2.item('MT', m, s, r, st, p))
    return out


def human_items(translator, stories, filtered=False):
    out = []
    for st in stories:
        if translator == 'giles': p = CORPUS / 'giles' / f'{st}.txt'
        else:
            p = CORPUS / 'dzwk' / f'{st}.txt'
            if filtered:
                t = filter_for_giles(p.read_text(encoding='utf-8'), nm(st), 'dzwk', MANP)
                q = CACHE3 / 'texts' / f'{translator}_filtered' / f'{nm(st)}.txt'
                if not q.exists() or q.read_text(encoding='utf-8') != t: C.write_atomic(q, t)
                p = q
        it = E2.item('HUMAN', translator.upper(), 'HUMAN', 0, st, p); it['translator'] = translator; out.append(it)
    return out


BASE_SYS = lambda m: BASE
ALL_SYS = lambda m: SYS[m]


# ---------- 统计 ----------
def boot(stories): return np.random.default_rng(SEED).integers(0, len(stories), size=(NBOOT, len(stories)))


def au_ci(hum, neg, stories):
    pt = E2.au_story(hum, neg, stories); bs = np.array([E2.au_story(hum, neg, [stories[j] for j in row]) for row in boot(stories)])
    return pt, *np.nanpercentile(bs, [2.5, 97.5])


def perm_p(hum, neg, stories):
    pv = np.array([x for s in stories for x in hum.get(s, [])]); nv = np.array([x for s in stories for x in neg.get(s, [])])
    obs = A1.auroc(pv, nv); allv = np.r_[pv, nv]; rng = np.random.default_rng(SEED); n1 = len(pv); null = np.empty(NBOOT)
    for i in range(NBOOT):
        perm = rng.permutation(allv); null[i] = A1.auroc(perm[:n1], perm[n1:])
    return float(np.mean(np.abs(null - 0.5) >= abs(obs - 0.5)))


def by_story(items, P, sel):
    d = defaultdict(list)
    for it, p in zip(items, P):
        if sel(it): d[it['story']].append(p)
    return d


def dz_ci(a, b, stories):
    d = np.array([a[s] - b[s] for s in stories]); pt = d.mean() / d.std(ddof=1) if d.std(ddof=1) > 0 else float('nan')
    bs = [d[r].mean() / d[r].std(ddof=1) for r in boot(stories) if d[r].std(ddof=1) > 0]
    return pt, *np.percentile(bs, [2.5, 97.5])


def finish(item, outputs, t0, lines):
    C.write_atomic(OUT / f'{item}_summary.md', '\n'.join(lines) + '\n')
    C.append_line(LOGF, f'{C.iso(C.utcnow())} v3 item {item}: outputs {", ".join(outputs + [f"{item}_summary.md"])}; {time.time() - t0:.0f}s')
    subprocess.run(['git', '-C', str(R), 'add', '-A'], check=True)
    subprocess.run(['git', '-C', str(R), '-c', 'user.name=Lelezhao', '-c', 'user.email=355891474+lelezhao956-wq@users.noreply.github.com', 'commit', '-q', '-m',
                    f'v3 exploratory item {item} done\n\nOutputs: {", ".join(outputs)} (results_v3/).\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'])


def wcsv(name, rows):
    with open(OUT / name, 'w', newline='', encoding='utf-8') as f: csv.writer(f).writerows(rows)
    return name


# ---------- 1. Giles 稳健性（重算 v2 的跨译者测试） ----------
def item1():
    t0 = time.time(); tr_all = A1.inventory(MAIN); tr_all = [E2.item(it['group'], it['model'], it['system'], it['run'], it['story'], it['path']) for it in tr_all]
    gi = human_items('giles', G19) + mt_items(G19, ALL_SYS, filtered=True)
    fx = feats(tr_all + gi); ex = embs(tr_all + gi)
    base = lambda it: it['group'] == 'HUMAN' or it['system'] in BASE
    rows = [['detector', 'AUROC (Giles 1916 as human class)', 'CI_lo', 'CI_hi', 'permutation p (10,000; two-sided vs 0.5)', 'n_human (stories)', 'n_MT_texts']]; res = {}
    for det in ('i', 'ii', 'iii'):
        hs = defaultdict(list); ns = defaultdict(list)
        for k, test in enumerate(FOLDS):
            tr = [it for it in tr_all if it['story'] not in test and base(it)]; te = [it for it in gi if it['story'] in test]
            if not te: continue
            _, _, _, p = E2.fit_predict(tr, te, fx, ex, det)
            for it, pp in zip(te, p): (hs if it['group'] == 'HUMAN' else ns)[it['story']].append(pp)
        pt, lo, hi = au_ci(hs, ns, G19); pp = perm_p(hs, ns, G19); res[det] = (pt, lo, hi, pp)
        rows.append([det, f'{pt:.4f}', f'{lo:.4f}', f'{hi:.4f}', f'{pp:.4g}', len(hs), sum(map(len, ns.values()))])
    wcsv('1_giles_robustness.csv', rows); json.dump(res, open(OUT / '1_giles_robustness.json', 'w'))
    finish('1', ['1_giles_robustness.csv'], t0, ['# 1. Giles 跨译者结果的统计稳健性（探索性）', '', 'n = 19 篇人工译文（Giles 1916）；置换检验未考虑同篇机译之间的相关。'] +
           [f'- 检测器 ({d})：AUROC {v[0]:.3f}，95% CI [{v[1]:.3f}, {v[2]:.3f}]，置换 p = {v[3]:.4g}' for d, v in res.items()])


# ---------- 2. Mair ----------
def item2():
    t0 = time.time(); tr_all = [E2.item(it['group'], it['model'], it['system'], it['run'], it['story'], it['path']) for it in A1.inventory(MAIN)]
    mi = human_items('mair', MAIR) + mt_items(MAIR, ALL_SYS); fx = feats(tr_all + mi); ex = embs(tr_all + mi)
    tr = [it for it in tr_all if it['group'] == 'HUMAN' or it['system'] in BASE]
    rows = [['detector', 'AUROC (Mair as human class)', 'CI_lo', 'CI_hi', 'permutation p', 'n_human (stories)', 'n_MT_texts', 'n_train_texts']]; res = {}
    for det in ('i', 'ii', 'iii'):
        _, _, _, p = E2.fit_predict(tr, mi, fx, ex, det)
        hs = by_story(mi, p, lambda it: it['group'] == 'HUMAN'); ns = by_story(mi, p, lambda it: it['group'] == 'MT')
        pt, lo, hi = au_ci(hs, ns, MAIR); pp = perm_p(hs, ns, MAIR); res[det] = (pt, lo, hi, pp)
        rows.append([det, f'{pt:.4f}', f'{lo:.4f}', f'{hi:.4f}', f'{pp:.4g}', len(hs), sum(map(len, ns.values())), len(tr)])
    wcsv('2_mair.csv', rows); json.dump(res, open(OUT / '2_mair.json', 'w'))
    finish('2', ['2_mair.csv'], t0, ['# 2. Mair 跨译者测试（探索性）', '', '训练：文库 35 篇对 S1–S5；测试：Mair 8 篇对全部机译系统。n = 8 篇人工译文。'] +
           [f'- 检测器 ({d})：AUROC {v[0]:.3f}，95% CI [{v[1]:.3f}, {v[2]:.3f}]，置换 p = {v[3]:.4g}' for d, v in res.items()])


# ---------- 3. 年代与译者 ----------
def item3():
    t0 = time.time()
    groups = {'zhang': (human_items('zhang', MAIN), mt_items(MAIN, lambda m: ['S1'])),
              'mair': (human_items('mair', MAIR), mt_items(MAIR, lambda m: ['S1'])),
              'giles': (human_items('giles', GILES), mt_items(GILES, lambda m: ['S1'], filtered=True))}
    allit = [x for h, m in groups.values() for x in h + m]
    zf = human_items('zhang', G19, filtered=True); mf = human_items('mair', G_MAIR, filtered=True); gh = human_items('giles', GILES)
    fx = feats(allit + zf + mf + gh)
    rows = [['translator', 'model', 'feature', "d_z (S1 − human)", 'CI_lo', 'CI_hi', 'n_stories']]; prof = defaultdict(dict)
    for tname, (H, M) in groups.items():
        hv = {it['story']: fx[it['sha']] for it in H}; sts = sorted(hv)
        for m in MODELS + ['avg']:
            mv = defaultdict(list)
            for it in M:
                if m == 'avg' or it['model'] == m: mv[it['story']].append(fx[it['sha']])
            for f in FEATS:
                a = {s: statistics.mean(v[f] for v in mv[s] if not math.isnan(v[f])) for s in sts if any(not math.isnan(v[f]) for v in mv[s])}
                b = {s: hv[s][f] for s in sts if not math.isnan(hv[s][f])}; ss = sorted(set(a) & set(b))
                if len(ss) < 3: continue
                pt, lo, hi = dz_ci(a, b, ss); rows.append([tname, MID.get(m, 'both models (avg)'), f, f'{pt:+.3f}', f'{lo:+.3f}', f'{hi:+.3f}', len(ss)])
                if m == 'avg': prof[tname][f] = pt
    # 配对：文库↔Giles（19 篇，过滤）；Mair↔Giles（3 篇，描述）
    pr = [['comparison', 'feature', 'effect', 'CI_lo', 'CI_hi', 'n_stories', 'note']]
    gv = {it['story']: fx[it['sha']] for it in gh}; zv = {it['story']: fx[it['sha']] for it in zf}; mv3 = {it['story']: fx[it['sha']] for it in mf}
    hh = {}
    for f in FEATS:
        a = {s: gv[s][f] for s in G19 if not math.isnan(gv[s][f]) and not math.isnan(zv[s][f])}; b = {s: zv[s][f] for s in a}
        pt, lo, hi = dz_ci(a, b, sorted(a)); pr.append(['Giles − Zhang (paired, filtered)', f, f'd_z {pt:+.3f}', f'{lo:+.3f}', f'{hi:+.3f}', len(a), '']); hh[('giles-zhang', f)] = pt
        md = statistics.mean(gv[s][f] - mv3[s][f] for s in G_MAIR if not math.isnan(gv[s][f]) and not math.isnan(mv3[s][f]))
        pr.append(['Giles − Mair (paired, filtered)', f, f'mean diff {md:+.4f}', '', '', len(G_MAIR), 'descriptive only (n=3)'])
        zh = [fx[it['sha']][f] for it in groups['zhang'][0] if not math.isnan(fx[it['sha']][f])]; mr = [fx[it['sha']][f] for it in groups['mair'][0] if not math.isnan(fx[it['sha']][f])]
        sp = math.sqrt(((len(zh) - 1) * statistics.variance(zh) + (len(mr) - 1) * statistics.variance(mr)) / (len(zh) + len(mr) - 2))
        d = (statistics.mean(mr) - statistics.mean(zh)) / sp; pr.append(['Mair − Zhang (unpaired, different stories)', f, f"Cohen's d {d:+.3f}", '', '', f'{len(mr)} vs {len(zh)}', 'confounded by story content']); hh[('mair-zhang', f)] = d
    from scipy.stats import spearmanr
    summ = [['comparison', 'mean |d| over 14 features', 'note']]
    for t in ('zhang', 'mair', 'giles'): summ.append([f'human–machine gap ({t})', f'{statistics.mean(abs(v) for v in prof[t].values()):.3f}', 'S1 vs human, both-model average'])
    for k in ('giles-zhang', 'mair-zhang'): summ.append([f'human–human ({k})', f'{statistics.mean(abs(v) for (kk, f), v in hh.items() if kk == k):.3f}', 'paired d_z' if k == 'giles-zhang' else 'unpaired d'])
    agree = []
    for a, b in (('zhang', 'mair'), ('zhang', 'giles'), ('mair', 'giles')):
        fs = [f for f in FEATS if f in prof[a] and f in prof[b]]; same = sum(np.sign(prof[a][f]) == np.sign(prof[b][f]) for f in fs)
        rho = spearmanr([prof[a][f] for f in fs], [prof[b][f] for f in fs]).correlation; agree.append([f'gap profile {a} vs {b}', f'same sign {same}/{len(fs)}; Spearman rho {rho:+.2f}', ''])
    wcsv('3_translator_gaps.csv', rows); wcsv('3_translator_pairs.csv', pr); wcsv('3_summary_table.csv', summ + agree)
    json.dump({t: prof[t] for t in prof}, open(OUT / '3_gap_profiles.json', 'w'))
    finish('3', ['3_translator_gaps.csv', '3_translator_pairs.csv', '3_summary_table.csv'], t0,
           ['# 3. 区分年代和译者（探索性）', '', '各译者的人机差距（S1 − 人工，两模型平均的 d_z）、译者之间的差异，以及两者的对比见表。年代：Giles 1916；Mair 1989、文库 1997（据外部书目，待核实）。文库↔Mair 为非配对比较，受篇目内容影响；Mair↔Giles 只有 3 篇，只作描述。'] + [' | '.join(r) for r in summ + agree])


# ---------- 4. 留一译者（篇目不重叠） ----------
def item4():
    t0 = time.time()
    z_ng = [s for s in MAIN if s not in GILES]; m_ng = [s for s in MAIR if s not in GILES]; g_nm = [s for s in GILES if s not in MAIR]; g_nz = [s for s in GILES if s not in MAIN]
    groups = {
        'test Giles': (human_items('zhang', z_ng) + human_items('mair', m_ng) + mt_items(z_ng + m_ng, BASE_SYS), human_items('giles', GILES) + mt_items(GILES, ALL_SYS, filtered=True), GILES),
        'test Mair': (human_items('zhang', MAIN) + human_items('giles', g_nm) + mt_items(MAIN, BASE_SYS), human_items('mair', MAIR) + mt_items(MAIR, ALL_SYS), MAIR),
        'test Zhang (low power; reported separately)': (human_items('giles', g_nz) + human_items('mair', MAIR) + mt_items(MAIR, BASE_SYS), human_items('zhang', MAIN) + mt_items(MAIN, ALL_SYS), MAIN)}
    rows = [['group', 'detector', 'AUROC', 'CI_lo', 'CI_hi', 'train_stories', 'train_human_texts', 'train_MT_texts', 'test_stories', 'test_human_texts', 'test_MT_texts']]; res = {}
    for g, (tr, te, sts) in groups.items():
        fx = feats(tr + te); ex = embs(tr + te)
        for det in ('i', 'ii', 'iii'):
            _, _, _, p = E2.fit_predict(tr, te, fx, ex, det)
            hs = by_story(te, p, lambda it: it['group'] == 'HUMAN'); ns = by_story(te, p, lambda it: it['group'] == 'MT')
            pt, lo, hi = au_ci(hs, ns, sts); res[(g, det)] = (pt, lo, hi)
            rows.append([g, det, f'{pt:.4f}', f'{lo:.4f}', f'{hi:.4f}', len({it['story'] for it in tr}), sum(it['group'] == 'HUMAN' for it in tr), sum(it['group'] == 'MT' for it in tr),
                         len(sts), sum(it['group'] == 'HUMAN' for it in te), sum(it['group'] == 'MT' for it in te)])
    wcsv('4_leave_one_translator_out.csv', rows); json.dump({f'{g}|{d}': v for (g, d), v in res.items()}, open(OUT / '4_loto.json', 'w'))
    finish('4', ['4_leave_one_translator_out.csv'], t0, ['# 4. 留一译者测试（训练与测试篇目不重叠；探索性）', '', '“测试文库”组训练集只有 8 篇，低统计功效，只作参考，不参与判定。'] +
           [f'- {g} / ({d})：AUROC {v[0]:.3f} [{v[1]:.3f}, {v[2]:.3f}]' for (g, d), v in res.items()])


# ---------- 5. S4 模仿检验 ----------
def item5():
    t0 = time.time()
    zf = human_items('zhang', G19, filtered=True); zall = human_items('zhang', MAIN); gh = human_items('giles', G19)
    mtf = mt_items(G19, lambda m: ['S1', 'S4'], filtered=True); mtu = mt_items(MAIN, lambda m: ['S1', 'S4'])
    allit = zf + zall + gh + mtf + mtu; fx = feats(allit); ex = embs(allit)
    sd = {f: statistics.pstdev([fx[it['sha']][f] for it in zall if not math.isnan(fx[it['sha']][f])]) for f in FEATS}
    def edist(a, b): return 1 - float(np.dot(ex[a['sha']], ex[b['sha']]))
    def sdist(a, b):
        z = [((fx[a['sha']][f] - fx[b['sha']][f]) / sd[f]) ** 2 for f in FEATS if sd[f] and not math.isnan(fx[a['sha']][f]) and not math.isnan(fx[b['sha']][f])]
        return math.sqrt(statistics.mean(z))
    rows = [['model', 'reference', 'stories', 'metric', 'mean dist S1', 'mean dist S4', 'Δ (S4 − S1)', 'CI_lo', 'CI_hi', 'p_boot', 'n_stories']]; res = {}
    for m in MODELS:
        for ref, H, M, sts in (('Zhang (filtered)', zf, mtf, G19), ('Giles 1916', gh, mtf, G19), ('Zhang (all 35, unfiltered; supplementary)', zall, mtu, MAIN)):
            hv = {it['story']: it for it in H}
            for metric, fn in (('embedding distance (1 − cos)', edist), ('style distance (14 features)', sdist)):
                d = {}
                for s in ('S1', 'S4'):
                    d[s] = {st: statistics.mean(fn(it, hv[st]) for it in M if it['model'] == m and it['system'] == s and it['story'] == st) for st in sts}
                arr = np.array([d['S4'][st] - d['S1'][st] for st in sts]); bs = arr[boot(sts)].mean(axis=1); lo, hi = np.percentile(bs, [2.5, 97.5])
                p = min(1.0, 2 * min((bs >= 0).mean(), (bs <= 0).mean())); res[(m, ref, metric)] = (arr.mean(), lo, hi, p)
                rows.append([MID[m], ref, f'{len(sts)}', metric, f'{statistics.mean(d["S1"].values()):.4f}', f'{statistics.mean(d["S4"].values()):.4f}', f'{arr.mean():+.4f}', f'{lo:+.4f}', f'{hi:+.4f}', f'{p:.4f}', len(sts)])
    wcsv('5_s4_imitation.csv', rows); json.dump({'|'.join(k): v for k, v in res.items()}, open(OUT / '5_s4_imitation.json', 'w'))
    finish('5', ['5_s4_imitation.csv'], t0, ['# 5. S4 模仿检验（探索性）', '', '主要指标为文本表示距离（1 − cos）；风格距离作补充。19 篇为文库与 Giles 共有的篇目（均按 scope_filter 过滤）。'] +
           [f'- {MID[m]} / {ref} / {metric}：Δ(S4−S1) = {v[0]:+.4f} [{v[1]:+.4f}, {v[2]:+.4f}]' for (m, ref, metric), v in res.items()])


def verdicts():
    r1 = json.load(open(OUT / '1_giles_robustness.json')); r2 = json.load(open(OUT / '2_mair.json')); r4 = json.load(open(OUT / '4_loto.json')); r5 = json.load(open(OUT / '5_s4_imitation.json'))
    v1 = r1['iii'][2] < 0.5 and r2['iii'][0] < 0.75
    v2 = r4['test Giles|iii'][0] >= 0.75 and r4['test Mair|iii'][0] >= 0.75
    v3 = all(r5[f'{m}|Zhang (filtered)|embedding distance (1 − cos)'][2] < 0 and r5[f'{m}|Giles 1916|embedding distance (1 − cos)'][2] >= 0 for m in MODELS)
    return {'跨译者失效成立': v1, '留一译者方法有效': v2, 'S4 模仿成立': v3}


if __name__ == '__main__':
    todo = ['1', '2', '3', '4', '5'] if sys.argv[1] == 'all' else ([] if sys.argv[1] == 'verdicts' else [sys.argv[1]])
    for it in todo:
        print('running', it, flush=True); {'1': item1, '2': item2, '3': item3, '4': item4, '5': item5}[it]()
    if sys.argv[1] in ('all', 'verdicts'): print(verdicts())
