"""探索性分析 v4（repro/EXPLORATORY_PLAN_v4.md，提交 5b2d747 之后运行）。零成本。
用法: python scripts/explore_v4.py 1 | 2 | 3 | 4 | 5 | all | verdicts
- 全部跨译者分析在无评语范围内进行（机译、文库、v1.0 Mair 用 scope_filter；v1.1 Mair 用 MANIFEST 评语段编号；Minford、Giles 不处理）。
- 读：v1/v2/v3 缓存只读；新文本与特征、向量写 results_v4/cache（含人工译文，不进 git）。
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
from sklearn.metrics import average_precision_score

R = C.ROOT; OUT = R / 'results_v4'; FIG = OUT / 'figures'; CACHE4 = OUT / 'cache'
for d in (OUT, FIG, CACHE4): d.mkdir(parents=True, exist_ok=True)
SEED = 20261124; NBOOT = 10000; MODELS = A1.MODELS; MID = A1.MID; RUNS = A1.RUNS; BASE = A1.BASE; SYS = A1.SYS
FEATS = E2.FEATS; FOLDS = E2.FOLDS; MAIN = A1.MAIN; MAIR8 = A1.MAIR
V10 = A1.CORPUS; V11 = V10.parent / 'v1.1'; MANP = str(V10 / 'MANIFEST.csv')
man11 = list(csv.DictReader(open(V11 / 'MANIFEST.csv', encoding='utf-8-sig')))
def sid(name): return [s for s in [x['id'] for x in A1.cfg1['stories']] if s.endswith('_' + name)][0]
MAIR_NEW = sorted(sid(r['篇名']) for r in man11 if r['子库'] == 'mair1989')
MINF = sorted(sid(r['篇名']) for r in man11 if r['子库'] == 'minford')
GILES = sorted(sid(r['篇名']) for r in man11 if r['子库'] == 'giles')
TR = {'Zhang': list(MAIN), 'Mair': sorted(MAIR8 + MAIR_NEW), 'Minford': MINF, 'Giles': GILES}
YEAR = {'Zhang': '1997/2007', 'Mair': '1989', 'Minford': '2006', 'Giles': '1916'}
LOGF = R / 'logs' / 'run_log.txt'
def nm(st): return st.split('_', 1)[1]


# ---------- 文本（无评语范围） ----------
def _write(rel, text):
    p = CACHE4 / 'texts' / rel
    if not p.exists() or p.read_text(encoding='utf-8') != text: C.write_atomic(p, text)
    return p


def human(tr, st):
    if tr == 'Giles': p = V10 / 'giles' / f'{st}.txt'
    elif tr == 'Minford': p = V11 / 'minford' / f'{st}.txt'
    elif tr == 'Mair' and st in MAIR_NEW:
        row = [r for r in man11 if r['子库'] == 'mair1989' and r['篇名'] == nm(st)][0]
        drop = {int(x) for x in row['评语段编号'].split(';') if x}
        paras = [x for x in (V11 / 'mair1989' / f'{st}.txt').read_text(encoding='utf-8').splitlines() if x.strip()]
        p = _write(f'mair_new_filtered/{nm(st)}.txt', '\n'.join(x for k, x in enumerate(paras, 1) if k not in drop) + '\n')
    else:   # 文库或 v1.0 Mair：scope_filter(dzwk)
        p = _write(f'dzwk_filtered/{nm(st)}.txt', filter_for_giles((V10 / 'dzwk' / f'{st}.txt').read_text(encoding='utf-8'), nm(st), 'dzwk', MANP))
    it = E2.item('HUMAN', tr.upper(), 'HUMAN', 0, st, p); it['translator'] = tr; return it


def machine(stories, systems_of):
    out = []
    for st in stories:
        for m in MODELS:
            for s in systems_of(m):
                for r in RUNS:
                    t = filter_for_giles('\n'.join(F.paragraphs(A1.text_path(m, s, r, st).read_text(encoding='utf-8'))), nm(st), 'ai', MANP)
                    out.append(E2.item('MT', m, s, r, st, _write(f'mt_filtered/{MID[m]}_{s}_run{r}/{nm(st)}.txt', t)))
    return out


BASE_SYS = lambda m: BASE
ALL_SYS = lambda m: SYS[m]


# ---------- 缓存 ----------
def _load_csv(p):
    out = {}
    if p.exists():
        for r in csv.DictReader(open(p, encoding='utf-8')): out[r['sha']] = {k: (float(v) if v not in ('', 'nan') else float('nan')) for k, v in r.items() if k != 'sha'}
    return out


def feats(items):
    have = {}
    for p in (R / 'results' / 'cache' / 'features_orig.csv', R / 'results_v2' / 'cache' / 'features_orig.csv', R / 'results_v3' / 'cache' / 'features_orig.csv'): have.update(_load_csv(p))
    p4 = CACHE4 / 'features_orig.csv'; f4 = _load_csv(p4)
    todo = {it['sha']: it for it in items if it['sha'] not in have and it['sha'] not in f4}
    for i, it in enumerate(todo.values()):
        f = F.compute(it['path'].read_text(encoding='utf-8')); f4[it['sha']] = {k: f[k] for k in FEATS + ['_words', '_sentences', '_paragraphs']}
        if (i + 1) % 100 == 0: print(f'  v4 features {i + 1}/{len(todo)}', flush=True)
    if todo:
        cols = ['sha'] + FEATS + ['_words', '_sentences', '_paragraphs']
        with open(p4, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, cols); w.writeheader(); w.writerows({'sha': k, **v} for k, v in f4.items())
    return {**have, **f4}


def embs(items):
    out = {}
    for p in (R / 'results' / 'cache' / 'embeddings_mpnet.npz', R / 'results_v2' / 'cache' / 'embeddings_mpnet.npz', R / 'results_v3' / 'cache' / 'embeddings_mpnet.npz'):
        if p.exists(): z = np.load(p, allow_pickle=True); out.update(dict(zip(z['sha'], z['emb'])))
    todo = [it for it in items if it['sha'] not in out]
    if todo:
        saved = A1.CACHE; A1.CACHE = CACHE4
        try: out.update(A1.emb_cache(todo))
        finally: A1.CACHE = saved
    return out


# ---------- 统计 ----------
def boot(stories): return np.random.default_rng(SEED).integers(0, len(stories), size=(NBOOT, len(stories)))


def _vals(hum, neg, ss):
    return np.array([x for s in ss for x in hum.get(s, [])]), np.array([x for s in ss for x in neg.get(s, [])])


def metrics_ci(hum, neg, stories):
    pv, nv = _vals(hum, neg, stories); y = np.r_[np.ones(len(pv)), np.zeros(len(nv))]
    au = A1.auroc(pv, nv); ap = average_precision_score(y, np.r_[pv, nv]); ba, bp = [], []
    for row in boot(stories):
        ss = [stories[j] for j in row]; p2, n2 = _vals(hum, neg, ss)
        if len(p2) and len(n2): ba.append(A1.auroc(p2, n2)); bp.append(average_precision_score(np.r_[np.ones(len(p2)), np.zeros(len(n2))], np.r_[p2, n2]))
    return {'AUROC': au, 'AUROC_lo': np.percentile(ba, 2.5), 'AUROC_hi': np.percentile(ba, 97.5), 'AUPRC': ap, 'AUPRC_lo': np.percentile(bp, 2.5), 'AUPRC_hi': np.percentile(bp, 97.5),
            'prevalence': len(pv) / (len(pv) + len(nv)), 'n_human': len(pv), 'n_MT': len(nv), 'n_stories': len(stories)}


def dz_ci(a, b, ss, ci=True):
    d = np.array([a[s] - b[s] for s in ss]); sd = d.std(ddof=1)
    pt = d.mean() / sd if sd > 0 else float('nan')
    if not ci: return pt, float('nan'), float('nan')
    bs = [d[r].mean() / d[r].std(ddof=1) for r in boot(ss) if d[r].std(ddof=1) > 0]
    return pt, *np.percentile(bs, [2.5, 97.5])


def finish(item, outputs, t0, lines):
    C.write_atomic(OUT / f'{item}_summary.md', '\n'.join(lines) + '\n')
    C.append_line(LOGF, f'{C.iso(C.utcnow())} v4 item {item}: outputs {", ".join(outputs + [f"{item}_summary.md"])}; {time.time() - t0:.0f}s')
    subprocess.run(['git', '-C', str(R), 'add', '-A'], check=True)
    subprocess.run(['git', '-C', str(R), '-c', 'user.name=Lelezhao', '-c', 'user.email=355891474+lelezhao956-wq@users.noreply.github.com', 'commit', '-q', '-m',
                    f'v4 exploratory item {item} done\n\nOutputs: {", ".join(outputs)} (results_v4/).\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'])


def wcsv(name, rows):
    with open(OUT / name, 'w', newline='', encoding='utf-8') as f: csv.writer(f).writerows(rows)
    return name


MROW = ['AUROC', 'AUROC_lo', 'AUROC_hi', 'AUPRC', 'AUPRC_lo', 'AUPRC_hi', 'prevalence', 'n_stories', 'n_human', 'n_MT']
def fmt(m): return [f'{m[k]:.4f}' if isinstance(m[k], float) else m[k] for k in MROW]


# ---------- V4-1 跨译者 ----------
def cross_translator(tr_map, tag):
    zh = [human('Zhang', s) for s in MAIN]; mt_tr = machine(MAIN, BASE_SYS); train_all = zh + mt_tr
    tests = {t: [human(t, s) for s in ss] + machine(ss, ALL_SYS) for t, ss in tr_map.items()}
    allit = train_all + [x for v in tests.values() for x in v]; fx = feats(allit); ex = embs(allit)
    res = {}; preds = {}
    for det in ('i', 'ii', 'iii'):
        for t, items in tests.items():
            hs, ns = defaultdict(list), defaultdict(list)
            for k, test in enumerate(FOLDS + [None]):
                if k < 5: te = [it for it in items if it['story'] in test]; tr = [it for it in train_all if it['story'] not in test]
                else: te = [it for it in items if it['story'] not in MAIN]; tr = train_all
                if not te: continue
                _, _, _, p = E2.fit_predict(tr, te, fx, ex, det)
                for it, pp in zip(te, p):
                    (hs if it['group'] == 'HUMAN' else ns)[it['story']].append(pp)
                    if it['group'] == 'HUMAN': preds[(t, det, it['story'])] = float(pp)
            res[(t, det)] = metrics_ci(hs, ns, tr_map[t])
    return res, preds


def item1():
    t0 = time.time(); res, preds = cross_translator(TR, 'main')
    rows = [['test translator', 'year', 'detector'] + MROW] + [[t, YEAR[t], d] + fmt(m) for (t, d), m in res.items()]
    wcsv('V4-1_cross_translator.csv', rows); json.dump({f'{t}|{d}': m for (t, d), m in res.items()}, open(OUT / 'V4-1.json', 'w'))
    json.dump({f'{t}|{d}|{s}': v for (t, d, s), v in preds.items()}, open(OUT / 'V4-1_human_preds.json', 'w'))
    finish('V4-1', ['V4-1_cross_translator.csv', 'V4-1.json', 'V4-1_human_preds.json'], t0, ['# V4-1 跨译者测试（无评语范围；训练：文库对 S1–S5）', ''] +
           [f'- {t}（{YEAR[t]}，{m["n_stories"]} 篇）/ ({d})：AUROC {m["AUROC"]:.3f} [{m["AUROC_lo"]:.3f}, {m["AUROC_hi"]:.3f}]；AUPRC {m["AUPRC"]:.3f} [{m["AUPRC_lo"]:.3f}, {m["AUPRC_hi"]:.3f}]（正类比例 {m["prevalence"]:.3f}）' for (t, d), m in res.items()])


# ---------- V4-2 年代与译者 ----------
def gaps_and_pairs(tr_map):
    H = {t: {s: human(t, s) for s in ss} for t, ss in tr_map.items()}
    allst = sorted({s for ss in tr_map.values() for s in ss}); M = machine(allst, lambda m: ['S1'])
    fx = feats([x for v in H.values() for x in v.values()] + M)
    rows = [['translator', 'model', 'feature', 'd_z (S1 − human)', 'CI_lo', 'CI_hi', 'n_stories']]; prof = defaultdict(dict)
    for t, hv in H.items():
        for m in MODELS + ['avg']:
            mv = defaultdict(list)
            for it in M:
                if it['story'] in hv and (m == 'avg' or it['model'] == m): mv[it['story']].append(fx[it['sha']])
            for f in FEATS:
                a = {s: statistics.mean(v[f] for v in mv[s] if not math.isnan(v[f])) for s in hv if any(not math.isnan(v[f]) for v in mv[s])}
                b = {s: fx[hv[s]['sha']][f] for s in hv if not math.isnan(fx[hv[s]['sha']][f])}; ss = sorted(set(a) & set(b))
                if len(ss) < 3: continue
                pt, lo, hi = dz_ci(a, b, ss); rows.append([t, MID.get(m, 'both models (avg)'), f, f'{pt:+.3f}', f'{lo:+.3f}', f'{hi:+.3f}', len(ss)])
                if m == 'avg': prof[t][f] = pt
    pr = [['pair', 'feature', 'd_z (second − first)', 'CI_lo', 'CI_hi', 'n_stories', 'note']]; pairmean = {}
    names = list(tr_map)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a_, b_ = names[i], names[j]; ss = sorted(set(tr_map[a_]) & set(tr_map[b_])); dl = []
            for f in FEATS:
                s2 = [s for s in ss if not math.isnan(fx[H[a_][s]['sha']][f]) and not math.isnan(fx[H[b_][s]['sha']][f])]
                if len(s2) < 3: continue
                ci = len(s2) >= 8
                pt, lo, hi = dz_ci({s: fx[H[b_][s]['sha']][f] for s in s2}, {s: fx[H[a_][s]['sha']][f] for s in s2}, s2, ci)
                pr.append([f'{a_}–{b_}', f, f'{pt:+.3f}', '' if not ci else f'{lo:+.3f}', '' if not ci else f'{hi:+.3f}', len(s2), '' if ci else 'descriptive only (n<8)']); dl.append(abs(pt))
            if dl: pairmean[f'{a_}–{b_}'] = (statistics.mean(dl), len(ss))
    from scipy.stats import spearmanr
    summ = [['comparison', 'mean |d| over features', 'n_stories / note']]
    for t in tr_map: summ.append([f'human–machine gap ({t}, {YEAR[t]})', f'{statistics.mean(abs(v) for v in prof[t].values()):.3f}', len(tr_map[t])])
    for k, (v, n) in pairmean.items(): summ.append([f'human–human ({k})', f'{v:.3f}', n])
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a_, b_ = names[i], names[j]; fs = [f for f in FEATS if f in prof[a_] and f in prof[b_]]
            summ.append([f'gap profile {a_} vs {b_}', f'same sign {sum(np.sign(prof[a_][f]) == np.sign(prof[b_][f]) for f in fs)}/{len(fs)}; Spearman rho {spearmanr([prof[a_][f] for f in fs], [prof[b_][f] for f in fs]).correlation:+.2f}', ''])
    return rows, pr, summ, prof


def item2():
    t0 = time.time(); rows, pr, summ, prof = gaps_and_pairs(TR)
    wcsv('V4-2_gaps.csv', rows); wcsv('V4-2_pairs.csv', pr); wcsv('V4-2_summary.csv', summ); json.dump(prof, open(OUT / 'V4-2_profiles.json', 'w'))
    finish('V4-2', ['V4-2_gaps.csv', 'V4-2_pairs.csv', 'V4-2_summary.csv'], t0, ['# V4-2 年代与译者（无评语范围）', ''] + [' | '.join(map(str, r)) for r in summ])


# ---------- V4-3 留一译者 ----------
def loto(tr_map):
    res = {}; rows = [['test translator', 'detector'] + MROW + ['train_stories', 'train_human_texts', 'train_MT_texts']]
    for T, tst in tr_map.items():
        tr_st = sorted({s for t, ss in tr_map.items() if t != T for s in ss} - set(tst))
        tr = [human(t, s) for t, ss in tr_map.items() if t != T for s in ss if s in tr_st] + machine(tr_st, BASE_SYS)
        te = [human(T, s) for s in tst] + machine(tst, ALL_SYS); fx = feats(tr + te); ex = embs(tr + te)
        for det in ('i', 'ii', 'iii'):
            _, _, _, p = E2.fit_predict(tr, te, fx, ex, det); hs, ns = defaultdict(list), defaultdict(list)
            for it, pp in zip(te, p): (hs if it['group'] == 'HUMAN' else ns)[it['story']].append(pp)
            m = metrics_ci(hs, ns, tst); res[(T, det)] = m
            rows.append([T + (' (low power; reported separately)' if T == 'Zhang' else ''), det] + fmt(m) + [len(tr_st), sum(it['group'] == 'HUMAN' for it in tr), sum(it['group'] == 'MT' for it in tr)])
    return res, rows


def item3():
    t0 = time.time(); res, rows = loto(TR)
    wcsv('V4-3_loto.csv', rows); json.dump({f'{t}|{d}': m for (t, d), m in res.items()}, open(OUT / 'V4-3.json', 'w'))
    finish('V4-3', ['V4-3_loto.csv', 'V4-3.json'], t0, ['# V4-3 留一译者测试（训练与测试篇目不重叠；无评语范围）', '“测试文库”组低功效，单独报告。', ''] +
           [f'- 测试 {t} / ({d})：AUROC {m["AUROC"]:.3f} [{m["AUROC_lo"]:.3f}, {m["AUROC_hi"]:.3f}]；AUPRC {m["AUPRC"]:.3f}；训练 {r[-3]} 篇' for ((t, d), m), r in zip(res.items(), rows[1:])])


# ---------- V4-4 四方逐篇（描述性） ----------
def item4():
    t0 = time.time(); S7 = sorted(set.intersection(*[set(v) for v in TR.values()]))
    H = {t: {s: human(t, s) for s in S7} for t in TR}; M = machine(S7, lambda m: ['S1', 'S4'])
    allit = [x for v in H.values() for x in v.values()] + M; fx = feats(allit); ex = embs(allit)
    preds = json.load(open(OUT / 'V4-1_human_preds.json'))
    rows = [['story', 'text', 'P(human) det iii (V4-1)'] + FEATS]
    drows = [['story', 'pair', 'embedding distance (1 − cos)']]
    for s in S7:
        for t in TR: rows.append([nm(s), t, f'{preds.get(f"{t}|iii|{s}", float("nan")):.3f}'] + [f'{fx[H[t][s]["sha"]][f]:.4f}' for f in FEATS])
        for sysn in ('S1', 'S4'):
            vs = [fx[it['sha']] for it in M if it['story'] == s and it['system'] == sysn]
            rows.append([nm(s), f'machine {sysn} (mean of 2 models × 3 runs)', ''] + [f'{statistics.mean(v[f] for v in vs if not math.isnan(v[f])):.4f}' for f in FEATS])
        names = list(TR)
        for i in range(len(names)):
            for j in range(i + 1, len(names)): drows.append([nm(s), f'{names[i]}–{names[j]}', f'{1 - float(np.dot(ex[H[names[i]][s]["sha"]], ex[H[names[j]][s]["sha"]])):.4f}'])
            for sysn in ('S1', 'S4'):
                dd = [1 - float(np.dot(ex[H[names[i]][s]['sha']], ex[it['sha']])) for it in M if it['story'] == s and it['system'] == sysn]
                drows.append([nm(s), f'{names[i]}–machine {sysn}', f'{statistics.mean(dd):.4f}'])
    wcsv('V4-4_four_way_features.csv', rows); wcsv('V4-4_four_way_distances.csv', drows)
    agg = defaultdict(list)
    for r in drows[1:]: agg[r[1]].append(float(r[2]))
    finish('V4-4', ['V4-4_four_way_features.csv', 'V4-4_four_way_distances.csv'], t0, ['# V4-4 四方逐篇比较（描述性，n = 7）', f'篇目：{"、".join(nm(s) for s in S7)}', '', '平均文本表示距离（7 篇）：'] +
           [f'- {k}：{statistics.mean(v):.4f}' for k, v in sorted(agg.items(), key=lambda x: statistics.mean(x[1]))])


# ---------- V4-5 OCR 敏感性 ----------
def item5():
    t0 = time.time(); TRs = {**TR, 'Mair': sorted(MAIR8)}
    res1, _ = cross_translator({'Mair': TRs['Mair']}, 'ocr')
    rows, pr, summ, prof = gaps_and_pairs(TRs)
    res3, rows3 = loto(TRs)
    out = [['analysis', 'detector / item'] + MROW]
    for (t, d), m in res1.items(): out.append(['V4-1 Mair (v1.0 8 only)', d] + fmt(m))
    for (t, d), m in res3.items(): out.append([f'V4-3 test {t} (Mair = v1.0 8 only)', d] + fmt(m))
    wcsv('V4-5_ocr_sensitivity_auroc.csv', out); wcsv('V4-5_ocr_sensitivity_gaps_summary.csv', summ); wcsv('V4-5_ocr_sensitivity_pairs.csv', pr)
    json.dump({'V4-1': {f'{t}|{d}': m for (t, d), m in res1.items()}, 'V4-3': {f'{t}|{d}': m for (t, d), m in res3.items()}}, open(OUT / 'V4-5.json', 'w'))
    finish('V4-5', ['V4-5_ocr_sensitivity_auroc.csv', 'V4-5_ocr_sensitivity_gaps_summary.csv', 'V4-5_ocr_sensitivity_pairs.csv'], t0,
           ['# V4-5 OCR 敏感性分析（排除 v1.1 新增的 8 篇 OCR 篇目，Mair 只用 v1.0 的 8 篇）', ''] + [f'- {r[0]} / ({r[1]})：AUROC {r[2]} [{r[3]}, {r[4]}]' for r in out[1:] if 'Mair' in r[0] or r[1] == 'iii'])


# ---------- V4-6 文本范围对照（计划补充 1，敏感性） ----------
def item6():
    t0 = time.time(); G19 = E2.G19
    res, _ = cross_translator({'Giles': G19, 'Mair': sorted(MAIR8)}, 'scope')
    v3 = {}
    for name, f, key in (('Giles', 'results_v3/1_giles_robustness.json', None), ('Mair', 'results_v3/2_mair.json', None)):
        d = json.load(open(R / f)); v3.update({(name, k): v for k, v in d.items()})
    rows = [['test (v3 design)', 'detector', 'v3 AUROC (original scope)', 'v3 CI'] + [f'v4-scope {k}' for k in MROW]]
    for (t, d), m in res.items():
        o = v3[(t, d)]; rows.append([f'{t} ({len(G19) if t == "Giles" else 8} stories)', d, f'{o[0]:.4f}', f'[{o[1]:.4f}, {o[2]:.4f}]'] + fmt(m))
    wcsv('V4-6_scope_comparison.csv', rows); json.dump({f'{t}|{d}': m for (t, d), m in res.items()}, open(OUT / 'V4-6.json', 'w'))
    finish('V4-6', ['V4-6_scope_comparison.csv', 'V4-6.json'], t0, ['# V4-6 文本范围对照（敏感性分析；计划补充 1）', 'v3 的原始数值不改；此处在 v4 的无评语范围内按 v3 设计重算。', ''] +
           [f'- {r[0]} / ({r[1]})：v3 {r[2]} {r[3]} → v4 范围 {r[4]} [{r[5]}, {r[6]}]' for r in rows[1:]])


def verdicts():
    r1 = json.load(open(OUT / 'V4-1.json')); r3 = json.load(open(OUT / 'V4-3.json')); r5 = json.load(open(OUT / 'V4-5.json'))
    v = {'跨译者失效成立': r1['Giles|iii']['AUROC_hi'] < 0.5 and r1['Mair|iii']['AUROC'] < 0.75,
         'Minford（0.75 阈值，另行报告）AUROC': round(r1['Minford|iii']['AUROC'], 3),
         '留一译者方法有效': all(r3[f'{t}|iii']['AUROC'] >= 0.75 for t in ('Giles', 'Mair', 'Minford')),
         'OCR 敏感性：跨译者失效成立': r1['Giles|iii']['AUROC_hi'] < 0.5 and r5['V4-1']['Mair|iii']['AUROC'] < 0.75,
         'OCR 敏感性：留一译者方法有效': all(r5['V4-3'][f'{t}|iii']['AUROC'] >= 0.75 for t in ('Giles', 'Mair', 'Minford'))}
    json.dump(v, open(OUT / 'verdicts.json', 'w'), ensure_ascii=False, indent=1); return v


if __name__ == '__main__':
    a = sys.argv[1]; todo = ['1', '2', '3', '4', '5', '6'] if a == 'all' else ([] if a == 'verdicts' else [a])
    for it in todo: print('running', it, flush=True); {'1': item1, '2': item2, '3': item3, '4': item4, '5': item5, '6': item6}[it]()
    if a in ('all', 'verdicts'): print(verdicts())
