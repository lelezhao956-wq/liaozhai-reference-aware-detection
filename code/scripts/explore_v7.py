#!/usr/bin/env python3
"""v7 reviewer-driven analyses (exploratory; plan repro/EXPLORATORY_PLAN_v7.md committed before running).

Stages:  a | b | c | final        (add --smoke for a tiny end-to-end test written to results_v7/smoke/)
- a     : A1 shared-story translator pairs, A2 triage utility, A3 simple baselines, A4 deduplication,
          A5 per-fit FT-RoBERTa statistics (+ MPS/CPU determinism diagnostic), A6 Step 1 per translator.
          Reads saved scores only (A5 diagnostic trains 20 steps, twice per device).
- b     : B1 Hybrid (i/ii/iii) under LOTO on normalised texts (norm, normp); features/embeddings recomputed.
- c     : C1 FT-RoBERTa LOTO trained on S1-S3 machine texts + CPU control trained on S1-S5; Hybrid S1-S3;
          C2 nested out-of-sample threshold calibration (12 combinations, < 10 training human texts = not estimable).
- final : C1/C2 tables and SUMMARY skeleton numbers.
Nothing in results_v2 ... results_v6 or the corpora is modified; all outputs go to results_v7/.
"""
from __future__ import annotations
import argparse, csv, hashlib, itertools, json, math, re, sys, time
from collections import defaultdict
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import explore_v6 as V6
V5, V4 = V6.V5, V6.V4
V2, A1 = V5.V2, V4.A1

SEED = 20261124
OUT = ROOT / 'results_v7'
SMOKE = False
NAMES = {'Z1a': 'LogLik', 'Z1b': 'LogRank', 'Z2': 'Fast-DetectGPT', 'Z3': 'Binoculars', 'P2': 'OpenAI-RoBERTa', 'F1': 'FT-RoBERTa', 'iii': 'Hybrid'}
TRS = ['Zhang', 'Mair', 'Minford', 'Giles']
log = V6.log


def out_dir():
    d = OUT / ('smoke' if SMOKE else '')
    (d / 'cache').mkdir(parents=True, exist_ok=True)
    return d


def wcsv(name, rows):
    with open(out_dir() / name, 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerows(rows)
    log(f'wrote {name} ({len(rows) - 1} rows)')


def holm(ps):
    return A1.holm(list(ps))


def pval(ds):
    ds = np.asarray(ds); B = len(ds)
    return max(2 * min((ds <= 0).mean(), (ds >= 0).mean()), 1 / (B + 1))


def auroc_ci(score, rows):
    """AUROC with the same story bootstrap as V4.metrics_ci (AUROC only, faster)."""
    hs, ms, st = V6.split(score, rows); pv, nv = V4._vals(hs, ms, st); b = []
    for idx in V4.boot(st):
        ss = [st[j] for j in idx]; p2, n2 = V4._vals(hs, ms, ss)
        if len(p2) and len(n2): b.append(A1.auroc(p2, n2))
    return {'AUROC': A1.auroc(pv, nv), 'AUROC_lo': np.percentile(b, 2.5), 'AUROC_hi': np.percentile(b, 97.5), 'n_human': len(pv), 'n_MT': len(nv), 'n_stories': len(st)}


def auroc_pt(score, rows):
    hs, ms, st = V6.split(score, rows); return A1.auroc(*V4._vals(hs, ms, st))


def load_all():
    rows = V6.all_rows()
    _, method = V5._load_method_scores(V5.OUT)
    z3c = json.loads((V6.OUT / 'cache' / 'z3_binoculars_by_sha.json').read_text())
    method['Z3'] = {k: v['binoculars'] for k, v in z3c.items() if k != '_meta' and v.get('binoculars') is not None}
    return rows, method


def v5_f1_pmachine():
    return json.loads((V5.OUT / 'f1_predictions.json').read_text())['predictions_machine_probability']


def v6_fits():
    return json.loads((V6.OUT / 'cache' / 'f1v6_fits.json').read_text())


def ft_fits():
    """FT-RoBERTa LOTO fits: name -> {r: {'pm': {sha: p_machine}, 'train_h': [...] or None, 'device': ...}}."""
    v5p = v5_f1_pmachine(); fits = {'v5_original_s20261124': {}}
    dev5 = json.loads((V5.OUT / 'f1_predictions.json').read_text())['device']
    for r in TRS:
        fits['v5_original_s20261124'][r] = {'pm': v5p[f'loto_{r}'], 'train_h': None, 'device': dev5}
    for tag, f in v6_fits().items():
        fits.setdefault(f"v6_{f['kind']}_s{f['seed']}", {})[f['held_out']] = {'pm': f['pmachine_full'], 'train_h': f['train_human_pmachine'], 'device': f['device']}
    return fits


# ============================================================== A1
def _auroc_sets(h, m, ss):
    pv = np.array([x for s in ss for x in h.get(s, [])]); nv = np.array([x for s in ss for x in m.get(s, [])])
    return A1.auroc(pv, nv) if len(pv) and len(nv) else np.nan


def a1(rows, method):
    out = [['score', 'translator_A', 'translator_B', 'n_shared_stories', 'n_machine', 'AUROC_A', 'AUROC_A_lo', 'AUROC_A_hi', 'AUROC_B', 'AUROC_B_lo', 'AUROC_B_hi',
            'delta_AUROC_A_minus_B', 'delta_lo', 'delta_hi', 'p_two_sided', 'p_holm_within_score', 'n_boot']]
    for key in ('Z1a', 'Z1b', 'Z2', 'Z3'):
        sc = method[key]; block = []
        for A, B in itertools.combinations(TRS, 2):
            S = sorted(set(V4.TR[A]) & set(V4.TR[B]))
            if not S: continue
            hA, hB, m = defaultdict(list), defaultdict(list), defaultdict(list)
            for r in rows:
                if r['story'] not in S or sc.get(r['sha']) is None: continue
                v = float(sc[r['sha']])
                if r['group'] == 'HUMAN':
                    if r['translator'] == A: hA[r['story']].append(v)
                    elif r['translator'] == B: hB[r['story']].append(v)
                else: m[r['story']].append(v)
            aA, aB = _auroc_sets(hA, m, S), _auroc_sets(hB, m, S); bA, bB = [], []
            for idx in V4.boot(S):
                ss = [S[j] for j in idx]; bA.append(_auroc_sets(hA, m, ss)); bB.append(_auroc_sets(hB, m, ss))
            bA, bB = np.array(bA), np.array(bB); ok = ~np.isnan(bA) & ~np.isnan(bB); d = bA[ok] - bB[ok]
            block.append([NAMES[key], A, B, len(S), sum(len(v) for v in m.values()), aA, np.percentile(bA[ok], 2.5), np.percentile(bA[ok], 97.5),
                          aB, np.percentile(bB[ok], 2.5), np.percentile(bB[ok], 97.5), aA - aB, np.percentile(d, 2.5), np.percentile(d, 97.5), pval(d), None, int(ok.sum())])
        for row, ph in zip(block, holm([b[14] for b in block])): row[15] = ph
        out += block
    wcsv('A1_shared_story_pairs.csv', out)


# ============================================================== A2
KS, PIS, QS = (0.10, 0.20, 0.30), (0.05, 0.10, 0.25, 0.50), (0.05, 0.10, 0.25)
NREP = 1000


def _cohort_draw(rng, units, n_m):
    """units: list of (human_ps list, machine_ps list). Stratified machine draw: cycle through a random permutation of units."""
    order = rng.permutation(len(units)); used = defaultdict(set); picks = []
    for i in range(n_m):
        u = order[i % len(order)]; pool = [j for j in range(len(units[u][1])) if j not in used[u]]
        j = int(rng.choice(pool)); used[u].add(j); picks.append(units[u][1][j])
    return picks


def _triage_stats(rng, units, pis):
    hum = [p for u in units for p in u[0]]; n_h = len(hum); res = {}
    for pi in pis:
        n_m = int(round(n_h * pi / (1 - pi))); acc = defaultdict(list)
        for _ in range(NREP):
            mts = _cohort_draw(rng, units, n_m)
            p = np.array(hum + mts); lab = np.r_[np.zeros(n_h), np.ones(n_m)]
            order = np.lexsort((rng.random(len(p)), -p)); N = len(p)
            for k in KS:
                nr = math.ceil(k * N); rev = lab[order[:nr]]
                acc[(k, 'machine_recall')].append(rev.sum() / n_m if n_m else np.nan)
                acc[(k, 'human_share_of_reviewed')].append((nr - rev.sum()) / nr)
                acc[(k, 'human_texts_reviewed')].append((nr - rev.sum()) / n_h)
        for k in KS:
            res[(pi, k)] = {'n_h': n_h, 'n_m': n_m, 'N': n_h + n_m, 'n_review': math.ceil(k * (n_h + n_m)),
                            **{mt: (np.nanmean(v), np.nanpercentile(v, 2.5), np.nanpercentile(v, 97.5)) for (kk, mt), v in acc.items() if kk == k}}
    return res


def a2(rows):
    fits = {k: v for k, v in ft_fits().items() if k.startswith('v5_') or k.startswith('v6_raw')}
    tri = [['fit', 'cohort', 'prevalence_pi', 'review_budget_k', 'n_human', 'n_machine', 'cohort_size', 'n_reviewed',
            'machine_recall_mean', 'machine_recall_q2.5', 'machine_recall_q97.5', 'human_share_of_reviewed_mean', 'q2.5', 'q97.5',
            'human_texts_reviewed_mean', 'q2.5', 'q97.5', 'note']]
    sl = [['fit', 'held_out', 'q_percentile_cutoff', 'machine_recall', 'lo', 'hi', 'human_false_alarm', 'lo', 'hi', 'human_percentile_median', 'n_human', 'n_machine', 'n_stories']]
    for fname, fr in fits.items():
        allunits = []
        for r in TRS:
            _, te = V6.loto_sets(rows, r); pm = fr[r]['pm']
            H, M = defaultdict(list), defaultdict(list)
            for x in te:
                if x['sha'] in pm: (H if x['group'] == 'HUMAN' else M)[x['story']].append(float(pm[x['sha']]))
            st = sorted(s for s in H if M.get(s)); units = [(H[s], M[s]) for s in st]; allunits += units
            rng = np.random.default_rng(SEED)
            for (pi, k), v in _triage_stats(rng, units, PIS).items():
                tri.append([fname, r, pi, k, v['n_h'], v['n_m'], v['N'], v['n_review'], *v['machine_recall'], *v['human_share_of_reviewed'], *v['human_texts_reviewed'], ''])
            # story-level rule
            def pct(x, ref):
                ref = np.asarray(ref); return (ref < x).mean() + 0.5 * (ref == x).mean()
            hp = {s: [pct(h, M[s]) for h in H[s]] for s in st}
            mp = {s: [pct(M[s][i], M[s][:i] + M[s][i + 1:]) for i in range(len(M[s]))] for s in st}
            BI = V4.boot(st)
            for q in QS:
                mf = np.array([np.sum(np.array(mp[s]) >= q) for s in st]); mn = np.array([len(mp[s]) for s in st])
                hf = np.array([np.sum(np.array(hp[s]) >= q) for s in st]); hn = np.array([len(hp[s]) for s in st])
                rc, fa = mf.sum() / mn.sum(), hf.sum() / hn.sum()
                br = mf[BI].sum(1) / mn[BI].sum(1); bf = hf[BI].sum(1) / hn[BI].sum(1)
                sl.append([fname, r, q, rc, np.percentile(br, 2.5), np.percentile(br, 97.5), fa, np.percentile(bf, 2.5), np.percentile(bf, 97.5),
                           float(np.median([x for s in st for x in hp[s]])), sum(len(H[s]) for s in st), sum(len(M[s]) for s in st), len(st)])
        rng = np.random.default_rng(SEED)
        for (pi, k), v in _triage_stats(rng, allunits, PIS).items():
            tri.append([fname, 'mixed_all_translators', pi, k, v['n_h'], v['n_m'], v['N'], v['n_review'], *v['machine_recall'], *v['human_share_of_reviewed'], *v['human_texts_reviewed'],
                        'approximation: each translator scored by its own LOTO fold model (different models, different probability scales)'])
        log(f'A2 {fname} done')
    wcsv('A2_triage.csv', tri); wcsv('A2_story_level_triage.csv', sl)


# ============================================================== A3
WORD = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?")
SENT = re.compile(r'[.!?]+["\'”’»)\]]*(?:\s+|$)')


def simple_feats(text):
    t = re.sub(r'\s+([.!?;:,])', r'\1', text)
    nw = len(WORD.findall(t)); sents = [s for s in SENT.split(t) if WORD.search(s)]
    w = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", text); first = [x.lower() for x in w[:V6.TRUNC]]
    return {'word_count': float(nw), 'mean_sentence_length': nw / max(1, len(sents)), 'type_token_ratio_first300': len(set(first)) / len(first) if first else np.nan}


def _orient(sc, train):
    hs, ms, st = V6.split(sc, train); au = A1.auroc(*V4._vals(hs, ms, st))
    return au, (1.0 if au >= 0.5 else -1.0)


def common_sample(rows, method, t):
    cond = f'cross_translator_{t}'; base = V5._conditions(rows)[cond]
    return [r for r in base if all(r['sha'] in method[m] for m in ('Z1a', 'Z1b', 'Z2', 'P2')) and r['sha'] in method['F1'].get(cond, {}) and r['sha'] in method['iii'].get(cond, {})]


def protocols(rows, method):
    """(table, condition, [(train_rows, test_rows), ...]) for Tables 5, 6, 7."""
    zh = lambda r: r['group'] == 'HUMAN' and r.get('translator') == 'Zhang'
    P = []
    folds = []
    for fold in V4.FOLDS:
        fold = set(fold)
        tr = [r for r in rows if r['story'] in V4.MAIN and r['story'] not in fold and (zh(r) or (r['group'] != 'HUMAN' and r['system'] in V4.BASE))]
        te = [r for r in rows if r['story'] in fold and (zh(r) or r['group'] != 'HUMAN')]
        folds.append((tr, te))
    P.append(('Table 5', 'same_reference', folds))
    for src, tgt in (('openai', 'deepseek'), ('deepseek', 'openai')):
        fl = []
        for fold in V4.FOLDS:
            fold = set(fold)
            tr = [r for r in rows if r['story'] in V4.MAIN and r['story'] not in fold and (zh(r) or (r['group'] != 'HUMAN' and r['model'] == src and r['system'] in V4.BASE))]
            te = [r for r in rows if r['story'] in fold and (zh(r) or (r['group'] != 'HUMAN' and r['model'] == tgt))]
            fl.append((tr, te))
        P.append(('Table 5', f'cross_model_true_{src}->{tgt}', fl))
    for t in ('Minford', 'Giles'):
        cs = {r['sha'] + r['story'] + r.get('translator', '') for r in common_sample(rows, method, t)}; fl = []
        for fold, (tr, _) in zip(V4.FOLDS, folds):
            te = [r for r in rows if r['story'] in set(fold) and ((r['group'] == 'HUMAN' and r.get('translator') == t) or r['group'] != 'HUMAN')
                  and r['sha'] + r['story'] + r.get('translator', '') in cs]
            if te: fl.append((tr, te))
        P.append(('Table 6', f'cross_translator_{t}_common_sample', fl))
    for t in TRS:
        P.append(('Table 7', f'loto_{t}', [V6.loto_sets(rows, t)]))
    return P


def a3(rows, method):
    sf = {}
    for r in rows:
        if r['sha'] not in sf: sf[r['sha']] = simple_feats(V6.text_of(r))
    out = [['table', 'condition', 'baseline', 'direction_by_fold (+1 larger=human)', 'train_AUROC_by_fold', 'folds_agree', 'AUROC', 'AUROC_lo', 'AUROC_hi', 'n_human', 'n_MT', 'n_stories']]
    for table, cond, fl in protocols(rows, method):
        for b in ('word_count', 'mean_sentence_length', 'type_token_ratio_first300'):
            sc = {k: v[b] for k, v in sf.items()}; oriented = {}; dirs, taus = [], []; test_all = []
            for tr, te in fl:
                au, sg = _orient(sc, tr); dirs.append(int(sg)); taus.append(round(au, 4))
                for r in te: oriented[r['sha']] = sg * sc[r['sha']]
                test_all += te
            m = auroc_ci(oriented, test_all)
            out.append([table, cond, b, ';'.join(map(str, dirs)), ';'.join(map(str, taus)), len(set(dirs)) == 1, m['AUROC'], m['AUROC_lo'], m['AUROC_hi'], m['n_human'], m['n_MT'], m['n_stories']])
    wcsv('A3_simple_baselines.csv', out)


# ============================================================== A4
def dedup(test):
    seen = set(); out = []
    for r in test:   # rows are in canonical order: humans, then story x model(openai, deepseek) x system x run
        if r['group'] != 'HUMAN':
            if r['sha'] in seen: continue
            seen.add(r['sha'])
        out.append(r)
    return out


def a4(rows, method):
    ref5 = {(r['condition'], r['method']): float(r['AUROC']) for r in csv.DictReader(open(V5.OUT / 'metrics.csv'))}
    refa = {(r['condition'], r['method']): float(r['AUROC']) for r in csv.DictReader(open(V5.OUT / 'audit_common_sample.csv'))}
    refx = {(r['direction'], r['method']): float(r['AUROC']) for r in csv.DictReader(open(V6.OUT / 'cross_model_true.csv'))}
    refz = {r['held_out']: float(r['AUROC']) for r in csv.DictReader(open(V6.OUT / 'f1_z3_metrics_loto.csv')) if r['method'] == 'Z3_binoculars'}
    d6 = json.loads((V6.OUT / 'cache' / 'f1v6d_fits.json').read_text())
    cond = V5._conditions(rows)
    jobs = []   # (table, condition, method, scores, test, reference AUROC)
    for m in ('Z1a', 'Z1b', 'Z2', 'P2', 'F1', 'iii'):
        sc = method[m] if m in ('Z1a', 'Z1b', 'Z2', 'P2') else method[m]['same_reference']
        jobs.append(('Table 5', 'same_reference', m, sc, cond['same_reference'], ref5[('same_reference', m)]))
    for src, tgt in (('openai', 'deepseek'), ('deepseek', 'openai')):
        te = [r for r in rows if r['story'] in V4.MAIN and ((r['group'] == 'HUMAN' and r.get('translator') == 'Zhang') or (r['group'] != 'HUMAN' and r['model'] == tgt))]
        f1 = {}
        for f in d6.values():
            if f['src'] == src: f1.update({k: 1 - v for k, v in f['pmachine'].items()})
        for m in ('Z1a', 'Z1b', 'Z2', 'P2', 'F1', 'iii'):
            sc = {'F1': f1, 'iii': method['iii'][f'cross_model_{src}']}.get(m, method[m])
            jobs.append(('Table 5', f'cross_model_true_{src}->{tgt}', m, sc, te, refx[(f'{src}->{tgt}', NAMES[m])]))
    for t in ('Minford', 'Giles'):
        te = common_sample(rows, method, t); c = f'cross_translator_{t}'
        for m in ('Z1a', 'Z1b', 'Z2', 'P2', 'F1', 'iii'):
            sc = method[m] if m in ('Z1a', 'Z1b', 'Z2', 'P2') else method[m][c]
            jobs.append(('Table 6', c + '_common_sample', m, sc, te, refa[(c, m)]))
    for t in TRS:
        c = f'loto_{t}'
        for m in ('Z1a', 'Z1b', 'Z2', 'Z3', 'P2', 'F1', 'iii'):
            sc = method[m] if m in ('Z1a', 'Z1b', 'Z2', 'Z3', 'P2') else method[m][c]
            jobs.append(('Table 7', c, m, sc, cond[c], refz[t] if m == 'Z3' else ref5[(c, m)]))
    out = [['table', 'condition', 'detector', 'AUROC_original', 'AUROC_dedup', 'AUROC_dedup_lo', 'AUROC_dedup_hi', 'delta_dedup_minus_original', 'n_MT_original', 'n_MT_dedup', 'n_human', 'n_stories']]
    for table, c, m, sc, te, ref in jobs:
        full = auroc_pt(sc, te); nfull = sum(1 for r in te if r['group'] != 'HUMAN' and sc.get(r['sha']) is not None)
        assert abs(full - ref) < 1e-9, (table, c, m, full, ref)
        dd = auroc_ci(sc, dedup(te))
        out.append([table, c, NAMES[m], full, dd['AUROC'], dd['AUROC_lo'], dd['AUROC_hi'], dd['AUROC'] - full, nfull, dd['n_MT'], dd['n_human'], dd['n_stories']])
    wcsv('A4_dedup.csv', out)


# ============================================================== A5
def a5(rows):
    ref6 = {(r['held_out'], r['variant']): float(r['AUROC']) for r in csv.DictReader(open(V6.OUT / 'f1_z3_metrics_loto.csv')) if r['method'] == 'F1'}
    ref5 = {r['condition'][5:]: float(r['AUROC']) for r in csv.DictReader(open(V5.OUT / 'metrics.csv')) if r['method'] == 'F1' and r['condition'].startswith('loto_')}
    out = [['fit', 'device', 'held_out', 'AUROC', 'AUROC_lo', 'AUROC_hi', 'step2_pass_this_translator (lo>0.5)', 'step2_pass_all_four',
            'FA_at_0.5', 'FA_0.5_lo', 'FA_0.5_hi', 'machine_recall_at_0.5', 'calibrated_threshold', 'FA_calibrated', 'FA_cal_lo', 'FA_cal_hi', 'machine_recall_calibrated', 'n_human', 'n_MT']]
    for fname, fr in ft_fits().items():
        block = []
        for r in TRS:
            _, te = V6.loto_sets(rows, r); f = fr[r]; m = auroc_ci({k: 1 - v for k, v in f['pm'].items()}, te)
            ref = ref5[r] if fname.startswith('v5') else ref6[(r, fname[3:].replace('_s', '_seed') + '_full')]
            assert abs(m['AUROC'] - ref) < 1e-9, (fname, r, m['AUROC'], ref)
            o = V6.oprate(f['pm'], te, 0.5)
            if f['train_h']:
                thr = float(np.percentile(f['train_h'], 95)); oc = V6.oprate(f['pm'], te, thr)
                cal = [thr, oc['human_flagged'], oc['human_flagged_lo'], oc['human_flagged_hi'], oc['machine_flagged']]
            else:
                cal = ['not computable (training-human predictions not saved in v5)', '', '', '', '']
            block.append([fname, f['device'], r, m['AUROC'], m['AUROC_lo'], m['AUROC_hi'], m['AUROC_lo'] > 0.5, None,
                          o['human_flagged'], o['human_flagged_lo'], o['human_flagged_hi'], o['machine_flagged'], *cal, m['n_human'], m['n_MT']])
        allp = all(b[6] for b in block)
        for b in block: b[7] = allp
        out += block
    wcsv('A5_ft_fits.csv', out)


def determinism_diag(rows, steps=20):
    """Same seed, same 20-step training, run twice per device: are the losses and weights identical?"""
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification, get_linear_schedule_with_warmup
    tok = AutoTokenizer.from_pretrained(V5.F1_MODEL, revision=V5.F1_REVISION, local_files_only=True)
    tr, _ = V6.loto_sets(rows, 'Zhang')
    rng0 = np.random.default_rng(SEED)
    hb = [(ids, 1) for r in tr if r['group'] == 'HUMAN' for ids in V5.token_blocks(V6.text_of(r), tok)]
    mb = [(ids, 0) for r in tr if r['group'] != 'HUMAN' for ids in V5.token_blocks(V6.text_of(r), tok)]
    if len(mb) > 3 * len(hb): mb = [mb[i] for i in sorted(rng0.choice(len(mb), 3 * len(hb), replace=False))]
    ex = hb + mb; res = {}
    devs = ['cpu'] + (['mps'] if torch.backends.mps.is_available() else [])
    for dev in devs:
        for rep in (1, 2):
            rng = np.random.default_rng(SEED); torch.manual_seed(SEED)
            model = AutoModelForSequenceClassification.from_pretrained(V5.F1_MODEL, revision=V5.F1_REVISION, num_labels=2, ignore_mismatched_sizes=True, local_files_only=True).to(dev)
            opt = torch.optim.AdamW(model.parameters(), lr=2e-5, weight_decay=.01)
            total = math.ceil(len(ex) / 8) * 3; sch = get_linear_schedule_with_warmup(opt, math.ceil(total * .1), total); pad = tok.pad_token_id or 0
            model.train(); order = rng.permutation(len(ex)); losses = []
            for j in range(0, steps * 8, 8):
                b = [ex[k] for k in order[j:j + 8]]; mx = max(len(z[0]) for z in b)
                ids = torch.tensor([z[0] + [pad] * (mx - len(z[0])) for z in b], device=dev); mask = (ids != pad).long()
                lab = torch.tensor([z[1] for z in b], device=dev); opt.zero_grad()
                loss = model(input_ids=ids, attention_mask=mask, labels=lab).loss; loss.backward(); opt.step(); sch.step(); losses.append(loss.item())
            w = torch.cat([p.detach().float().flatten().cpu() for p in model.parameters()])
            res[f'{dev}_run{rep}'] = {'losses': losses, 'param_sha256': hashlib.sha256(w.numpy().tobytes()).hexdigest(), 'param_abs_sum': float(w.abs().sum())}
            del model, opt
            log(f'determinism {dev} run{rep} done')
    return res


def a5_note(rows):
    diag = determinism_diag(rows, 2 if SMOKE else 20)
    (out_dir() / 'cache' / 'A5_determinism.json').write_text(json.dumps(diag, indent=1))
    env5 = (ROOT / 'repro' / 'environment.txt').read_text(encoding='utf-8'); env6 = (ROOT / 'repro' / 'environment_v6.txt').read_text(encoding='utf-8')
    pick = lambda e: {l.split('==')[0].lower().replace('-', '_'): l.split('==')[1] for l in e.splitlines() if '==' in l}
    p5, p6 = pick(env5), pick(env6); libs = ['torch', 'transformers', 'tokenizers', 'numpy']
    v5meta = {m['fit']: m for m in json.loads((V5.OUT / 'f1_predictions.json').read_text())['fit_metadata']}
    v6f = v6_fits()
    lines = ['# A5：FT-RoBERTa 同一种子不能复现的原因核查（v7，探索性）', '',
             '## 1. 代码路径对比（scripts/explore_v5.py `f1()` 与 scripts/explore_v6.py `stage_f1()`）',
             '- 训练集构造：两者的 LOTO 训练集条件相同（训练故事 = 其余译者的故事减去目标译者的故事；人工 = 非目标译者；机器 = S1–S5），行的顺序都来自 `explore_v5.input_rows()`。',
             '- 文本读取：v5 `r["path"].read_text()`，v6 `Path(r["path"]).read_text()`，内容相同。',
             '- 随机流：两者都在每次拟合开始时 `np.random.default_rng(20261124)`，先做 3:1 欠采样 `rng.choice`，再每轮 `rng.permutation`；`torch.manual_seed(20261124)` 都在加载模型之前调用。',
             '- 超参数相同（3 轮、2e-5、AdamW wd 0.01、batch 8、10% warmup、512-token 分块）。',
             '- 不同之处：v5 在同一进程中先完成了 main、cross-model、cross-strategy 等 21 次拟合，LOTO 拟合排在最后；v6 每次拟合在新的循环中进行（同样在拟合前重设种子）。v6 另外对截断文本和训练人工文本打分，但这发生在训练之后，不影响训练。', '',
             '## 2. 块数核对（训练数据是否相同）', '| 留出译者 | v5 人工块 | v5 机器块 | v6 s20261124 人工块 | v6 机器块 |', '|---|---|---|---|---|']
    for r in TRS:
        a = v5meta.get(f'loto-{r}', {}); b = v6f.get(f'raw-s20261124-{r}', {})
        lines.append(f"| {r} | {a.get('human_blocks')} | {a.get('machine_blocks')} | {b.get('human_blocks')} | {b.get('machine_blocks')} |")
    lines += ['', '## 3. 设备与库版本',
              f"- v5 设备：{json.loads((V5.OUT / 'f1_predictions.json').read_text())['device']}；v6 raw-s20261124 设备：{', '.join(sorted({v6f[f'raw-s20261124-{r}']['device'] for r in TRS}))}。",
              '- 库版本（repro/environment.txt 与 environment_v6.txt）：' + '；'.join(f'{k} {p5.get(k)} / {p6.get(k)}' for k in libs), '',
              '## 4. 设备确定性诊断（同一种子、同一数据、20 个优化步，各重复两次）', '| 运行 | 前 3 步损失 | 第 20 步损失 | 参数 SHA-256（前 16 位） |', '|---|---|---|---|']
    for k, v in diag.items():
        lines.append(f"| {k} | {', '.join(f'{x:.6f}' for x in v['losses'][:3])} | {v['losses'][-1]:.6f} | {v['param_sha256'][:16]} |")
    same = lambda d: diag.get(f'{d}_run1', {}).get('param_sha256') == diag.get(f'{d}_run2', {}).get('param_sha256')
    lines += ['', f"- CPU 两次运行参数完全相同：{same('cpu')}", f"- MPS 两次运行参数完全相同：{same('mps') if 'mps_run1' in diag else '未运行（无 MPS）'}", '',
              '## 5. 结论', '（由 final 阶段之后人工核对填写，见 results_v7/SUMMARY.md 的 A5 段。）']
    (out_dir() / 'A5_reproducibility_note.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    log('A5 note written')


# ============================================================== A6
def a6(rows, method):
    ref = {}
    for r in csv.DictReader(open(V6.OUT / 'descriptives' / 'algorithm1_step1_direction.csv')):
        ref[(r['held_out'], r['score'])] = (r['rule_outcome'], {p.split(' ')[0]: float(p.split(' ')[1]) for p in r['per_training_translator_AUROC'].split('; ')})
    key = {'LogLik': 'Z1a', 'LogRank': 'Z1b', 'Fast-DetectGPT': 'Z2', 'Binoculars': 'Z3'}
    out = [['held_out', 'score', 'training_translator', 'n_human', 'n_machine', 'AUROC_prespecified_direction', 'step1_outcome_for_this_fold']]
    for t in TRS:
        tr, _ = V6.loto_sets(rows, t)
        for name, k in key.items():
            outcome, per = ref[(t, name)]; mine = {}
            for u in TRS:
                if u == t: continue
                su = {r['story'] for r in tr if r['group'] == 'HUMAN' and r['translator'] == u}
                if not su: continue
                h = [method[k][r['sha']] for r in tr if r['group'] == 'HUMAN' and r['translator'] == u]
                m = [method[k][r['sha']] for r in tr if r['group'] != 'HUMAN' and r['story'] in su]
                mine[u] = (A1.auroc(np.array(h, float), np.array(m, float)), len(h), len(m))
            assert set(mine) == set(per) and all(abs(round(mine[u][0], 3) - per[u]) < 1.5e-3 for u in per), (t, name, mine, per)
            above = [v[0] > 0.5 for v in mine.values()]
            mine_out = 'keep' if all(above) else ('reverse' if not any(above) else 'reject (mixed)')
            assert mine_out == outcome, (t, name, mine_out, outcome)
            for u, (au, nh, nm) in mine.items(): out.append([t, name, u, nh, nm, au, outcome])
    wcsv('A6_step1_per_translator.csv', out)


def stage_a():
    t0 = time.time(); rows, method = load_all()
    a6(rows, method); a1(rows, method); a4(rows, method); a5(rows); a3(rows, method); a2(rows)
    a5_note(rows)
    log(f'stage a done in {time.time() - t0:.0f}s')


# ============================================================== B1
def _norm_items(items, variant):
    # per paragraph, keeping paragraph breaks (plan v7, B1; researcher's decision before commit)
    f = {'norm': V6.normalise, 'normp': V6.normalise_punct}[variant]; d = out_dir() / 'cache' / 'texts' / variant; d.mkdir(parents=True, exist_ok=True); out = []
    for it in items:
        txt = '\n'.join(f(p) for p in V2.F.paragraphs(it['path'].read_text(encoding='utf-8'))) + '\n'
        p = d / f"{it['sha']}.txt"
        if not p.exists(): p.write_text(txt, encoding='utf-8')
        n = dict(it); n['orig_sha'] = it['sha']; n['path'] = p; n['sha'] = hashlib.sha256(p.read_bytes()).hexdigest(); out.append(n)
    return out


def _feats_v7(items):
    p = out_dir() / 'cache' / 'features_normalised.csv'; have = V4._load_csv(p)
    todo = {it['sha']: it for it in items if it['sha'] not in have}; t0 = time.time()
    for i, it in enumerate(todo.values()):
        f = V2.F.compute(it['path'].read_text(encoding='utf-8')); have[it['sha']] = {k: f[k] for k in V4.FEATS + ['_words', '_sentences', '_paragraphs']}
        if (i + 1) % 100 == 0:
            log(f'  B1 features {i + 1}/{len(todo)}; ETA {(time.time() - t0) / (i + 1) * (len(todo) - i - 1) / 60:.0f} min')
            _save_feats(p, have)
    if todo: _save_feats(p, have)
    return have


def _save_feats(p, have):
    cols = ['sha'] + V4.FEATS + ['_words', '_sentences', '_paragraphs']
    with open(p, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows({'sha': k, **v} for k, v in have.items())


def _embs_v7(items):
    saved = A1.CACHE; A1.CACHE = out_dir() / 'cache'
    try: return A1.emb_cache(items)
    finally: A1.CACHE = saved


def _loto_items(t, sys_of=None):
    tr_st = sorted({s for tt, ss in V4.TR.items() if tt != t for s in ss} - set(V4.TR[t]))
    tr = [V4.human(tt, s) for tt, ss in V4.TR.items() if tt != t for s in ss if s in tr_st] + V4.machine(tr_st, sys_of or V4.BASE_SYS)
    te = [V4.human(t, s) for s in V4.TR[t]] + V4.machine(V4.TR[t], V4.ALL_SYS)
    if SMOKE:
        keep = lambda it: it['group'] == 'HUMAN' or (it['system'] in ('S1', 'S2') and str(it['run']) == '1')
        tr, te = [x for x in tr if keep(x)], [x for x in te if keep(x)]
    return tr, te


def _orig_feats_nowrite(items):
    """Original-text features/embeddings from the v1-v4 caches; refuses to compute (results_v4 is read-only)."""
    have = {}
    for p in (ROOT / 'results' / 'cache' / 'features_orig.csv', ROOT / 'results_v2' / 'cache' / 'features_orig.csv', ROOT / 'results_v3' / 'cache' / 'features_orig.csv', V4.CACHE4 / 'features_orig.csv'):
        have.update(V4._load_csv(p))
    emb = {}
    for p in (ROOT / 'results' / 'cache' / 'embeddings_mpnet.npz', ROOT / 'results_v2' / 'cache' / 'embeddings_mpnet.npz', ROOT / 'results_v3' / 'cache' / 'embeddings_mpnet.npz', V4.CACHE4 / 'embeddings_mpnet.npz'):
        if p.exists(): z = np.load(p, allow_pickle=True); emb.update(dict(zip(z['sha'], z['emb'])))
    miss = [it['sha'] for it in items if it['sha'] not in have or it['sha'] not in emb]
    assert not miss, f'{len(miss)} original-text items lack cached features/embeddings'
    return have, emb


def stage_b():
    t0 = time.time(); rows, method = load_all(); d = out_dir()
    ref = {(r['held_out'], r['detector']): float(r['AUROC']) for r in csv.DictReader(open(V6.OUT / 'hybrid_ablation_loto.csv'))}
    sets = {t: _loto_items(t) for t in TRS}
    allitems = list({it['sha']: it for t in TRS for it in sets[t][0] + sets[t][1]}.values())
    fo, eo = _orig_feats_nowrite(allitems)
    orig = {}
    for t in TRS:
        tr, te = sets[t]
        for det in ('i', 'ii', 'iii'):
            _, _, _, pp = V2.fit_predict(tr, te, fo, eo, det); orig[(t, det)] = {it['sha']: float(p) for it, p in zip(te, pp)}
            if not SMOKE: assert abs(V6.metr(orig[(t, det)], te)['AUROC'] - ref[(t, det)]) < 1e-9, (t, det)
    if not SMOKE:
        for t in TRS:
            v5 = method['iii'][f'loto_{t}']; te = sets[t][1]
            assert abs(V6.metr(v5, te)['AUROC'] - V6.metr(orig[(t, 'iii')], te)['AUROC']) < 1e-9, ('iii v5 vs refit', t)
    out = [['variant', 'held_out', 'detector', 'AUROC', 'AUROC_lo', 'AUROC_hi', 'AUPRC', 'AUPRC_lo', 'AUPRC_hi', 'AUROC_original_text', 'delta_vs_original', 'delta_lo', 'delta_hi', 'p_two_sided', 'p_holm_over_4_folds', 'n_human', 'n_MT', 'n_stories']]
    sent = [['variant', 'giles_texts', 'sentences_total', 'sentences_median']]
    gil = [it for it in allitems if it['group'] == 'HUMAN' and it.get('translator') == 'Giles']
    sent.append(['original', len(gil), sum(fo[it['sha']]['_sentences'] for it in gil), float(np.median([fo[it['sha']]['_sentences'] for it in gil]))])
    for variant in ('norm', 'normp'):
        nitems = _norm_items(allitems, variant); mp = {it['orig_sha']: it for it in nitems}
        log(f'B1 {variant}: computing features for {len(nitems)} texts'); fx = _feats_v7(nitems); ex = _embs_v7(nitems)
        ng = [mp[it['sha']] for it in gil]
        sent.append([variant, len(ng), sum(fx[it['sha']]['_sentences'] for it in ng), float(np.median([fx[it['sha']]['_sentences'] for it in ng]))])
        for det in ('i', 'ii', 'iii'):
            block = []
            for t in TRS:
                tr, te = sets[t]; ntr = [mp[it['sha']] for it in tr]; nte = [mp[it['sha']] for it in te]
                _, _, _, pp = V2.fit_predict(ntr, nte, fx, ex, det)
                sc = {it['orig_sha']: float(p) for it, p in zip(nte, pp)}   # keyed by original sha -> paired with original text
                m = V6.metr(sc, te); p = V6.paired(sc, orig[(t, det)], te); mo = V6.metr(orig[(t, det)], te)
                block.append([variant, t, det, m['AUROC'], m['AUROC_lo'], m['AUROC_hi'], m['AUPRC'], m['AUPRC_lo'], m['AUPRC_hi'], mo['AUROC'], p['delta'], p['lo'], p['hi'], p['p_two_sided'], None, m['n_human'], m['n_MT'], m['n_stories']])
            for row, ph in zip(block, holm([b[13] for b in block])): row[14] = ph
            out += block
        log(f'B1 {variant} done')
    wcsv('B1_hybrid_normalised_loto.csv', out); wcsv('B1_giles_sentence_counts.csv', sent)
    log(f'stage b done in {time.time() - t0:.0f}s')


# ============================================================== C
def fit_ft(train, score_sets, device, seed=SEED):
    """Same procedure as explore_v6.stage_f1 (raw text); returns {set_name: {sha: p_machine}} or lists for training humans."""
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification, get_linear_schedule_with_warmup
    tok = AutoTokenizer.from_pretrained(V5.F1_MODEL, revision=V5.F1_REVISION, local_files_only=True)
    rng = np.random.default_rng(seed)
    hb = [(ids, 1) for r in train if r['group'] == 'HUMAN' for ids in V5.token_blocks(V6.text_of(r), tok)]
    mb = [(ids, 0) for r in train if r['group'] != 'HUMAN' for ids in V5.token_blocks(V6.text_of(r), tok)]
    cap = 3 * len(hb)
    if len(mb) > cap: mb = [mb[i] for i in sorted(rng.choice(len(mb), cap, replace=False))]
    ex = hb + mb; torch.manual_seed(seed)
    model = AutoModelForSequenceClassification.from_pretrained(V5.F1_MODEL, revision=V5.F1_REVISION, num_labels=2, ignore_mismatched_sizes=True, local_files_only=True).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-5, weight_decay=.01)
    epochs = 1 if SMOKE else 3; total = 1 if SMOKE else max(1, math.ceil(len(ex) / 8) * epochs)
    sch = get_linear_schedule_with_warmup(opt, math.ceil(total * .1), total); pad = tok.pad_token_id or 0
    model.train()
    for ep in range(epochs):
        order = rng.permutation(len(ex))
        for j in range(0, len(order), 8):
            b = [ex[k] for k in order[j:j + 8]]; mx = max(len(z[0]) for z in b)
            ids = torch.tensor([z[0] + [pad] * (mx - len(z[0])) for z in b], device=device); mask = (ids != pad).long()
            lab = torch.tensor([z[1] for z in b], device=device); opt.zero_grad()
            model(input_ids=ids, attention_mask=mask, labels=lab).loss.backward(); opt.step(); sch.step()
            if SMOKE: break
        if SMOKE: break
    model.eval()
    def pm(text):
        vals, wts = [], []
        for ids in V5.token_blocks(text, tok):
            with torch.no_grad(): vals.append(torch.softmax(model(torch.tensor([ids], device=device)).logits.float(), -1)[0, 0].item())
            wts.append(max(1, len(tok.decode(ids, skip_special_tokens=True).split())))
        return float(np.average(vals, weights=wts)) if vals else float('nan')
    res = {name: {r['sha']: pm(V6.text_of(r)) for r in rs} for name, rs in score_sets.items()}
    meta = {'human_blocks': len(hb), 'machine_blocks': len(mb), 'train_human_texts': sum(r['group'] == 'HUMAN' for r in train),
            'train_machine_texts': sum(r['group'] != 'HUMAN' for r in train), 'train_stories': len({r['story'] for r in train}), 'device': device}
    del model, opt, sch
    return res, meta


def c1_sets(rows, t, systems):
    tr, te = V6.loto_sets(rows, t)
    tr = [r for r in tr if r['group'] == 'HUMAN' or r['system'] in systems]
    return tr, te


def c2_sets(rows, r_, c):
    u, v = [t for t in TRS if t not in (r_, c)]; S = lambda t: set(V4.TR[t])
    T = (S(u) | S(v)) - (S(r_) | S(c))
    tr = [x for x in rows if x['story'] in T and ((x['group'] == 'HUMAN' and x['translator'] in (u, v)) or (x['group'] != 'HUMAN' and x['system'] in V4.BASE))]
    cal = [x for x in rows if x['group'] == 'HUMAN' and x['translator'] == c and x['story'] in S(c) - S(r_)]
    _, te = V6.loto_sets(rows, r_)
    return tr, cal, te, (u, v), T


def stage_c(device='cpu'):
    rows, _ = load_all(); cp = out_dir() / 'cache' / 'c_fits.json'
    done = json.loads(cp.read_text()) if cp.exists() else {}
    jobs = []
    for t in TRS:
        jobs.append((f'c1-S1S3-cpu-{t}', 'c1', t, ('S1', 'S2', 'S3')))
    for t in TRS:
        jobs.append((f'c1-S1S5-cpu-{t}', 'c1', t, tuple(V4.BASE)))
    for r_ in TRS:
        for c in TRS:
            if c != r_: jobs.append((f'c2-{r_}-cal{c}', 'c2', r_, c))
    if SMOKE: jobs = [jobs[0], [j for j in jobs if j[0] == 'c2-Mair-calMinford'][0]]
    for tag, kind, a, b in jobs:
        if tag in done: continue
        t0 = time.time()
        if kind == 'c1':
            tr, te = c1_sets(rows, a, b)
            if SMOKE: tr = [x for x in tr if x['group'] == 'HUMAN'][:3] + [x for x in tr if x['group'] != 'HUMAN'][:9]; te = te[:5] + [x for x in te if x['group'] == 'HUMAN'][:2]
            res, meta = fit_ft(tr, {'test': te, 'train_human': [x for x in tr if x['group'] == 'HUMAN']}, device)
            done[tag] = {'kind': kind, 'held_out': a, 'train_systems': list(b), **meta, 'pm_test': res['test'], 'train_human_pm': list(res['train_human'].values())}
        else:
            tr, cal, te, uv, T = c2_sets(rows, a, b); nh = sum(x['group'] == 'HUMAN' for x in tr)
            info = {'kind': kind, 'held_out': a, 'calibration_translator': b, 'training_translators': list(uv), 'train_stories': len(T), 'train_human_texts': nh, 'calibration_texts': len(cal)}
            if nh < 10:
                done[tag] = {**info, 'status': 'not estimable (< 10 training human texts); not fitted'}
                cp.write_text(json.dumps(done)); log(f'{tag}: not estimable ({nh} training human texts)'); continue
            if SMOKE: tr = [x for x in tr if x['group'] == 'HUMAN'][:3] + [x for x in tr if x['group'] != 'HUMAN'][:9]; te = te[:5] + [x for x in te if x['group'] == 'HUMAN'][:2]
            res, meta = fit_ft(tr, {'test': te, 'cal': cal}, device)
            done[tag] = {**info, 'status': 'fitted', **meta, 'pm_test': res['test'], 'pm_cal': res['cal']}
        done[tag]['seconds'] = round(time.time() - t0)
        cp.write_text(json.dumps(done)); log(f'{tag} done in {time.time() - t0:.0f}s')
    log('stage c fits done')


def stage_final():
    rows, method = load_all(); d = out_dir(); fits = json.loads((d / 'cache' / 'c_fits.json').read_text()); v6f = v6_fits()
    op6 = defaultdict(list)
    for r in csv.DictReader(open(V6.OUT / 'operating_points_v6.csv')):
        if r['rule'].startswith('training-human'): op6[r['held_out']].append(float(r['human_flagged']))
    # ---- C1
    c1 = [['fit', 'held_out', 'train_machine_systems', 'device', 'AUROC', 'AUROC_lo', 'AUROC_hi', 'comparison', 'delta_AUROC', 'delta_lo', 'delta_hi', 'p_two_sided',
           'threshold_rule', 'threshold', 'FA', 'FA_lo', 'FA_hi', 'machine_recall_all', 'machine_recall_by_strategy', 'n_human', 'n_MT', 'human_blocks', 'machine_blocks', 'seconds']]
    for t in TRS:
        _, te = V6.loto_sets(rows, t)
        a, b = fits.get(f'c1-S1S3-cpu-{t}'), fits.get(f'c1-S1S5-cpu-{t}')
        v6 = {k: 1 - v for k, v in v6f[f'raw-s20261124-{t}']['pmachine_full'].items()}
        for name, f in (('FT S1-S3 (CPU)', a), ('FT S1-S5 control (CPU)', b)):
            if not f: continue
            sc = {k: 1 - v for k, v in f['pm_test'].items()}; m = V6.metr(sc, te)
            comps = [('vs v6 raw-s20261124 (MPS, S1-S5)', v6)] + ([('vs S1-S5 control (CPU)', {k: 1 - v for k, v in b['pm_test'].items()})] if (f is a and b) else [])
            thr_cal = float(np.percentile(f['train_human_pm'], 95))
            for cname, other in comps:
                p = V6.paired(sc, other, te)
                for rule, th in (('0.5', 0.5), ('training-human 95th percentile', thr_cal)):
                    o = V6.oprate(f['pm_test'], te, th); bys = defaultdict(list)
                    for x in te:
                        if x['group'] != 'HUMAN': bys[x['system']].append(f['pm_test'][x['sha']] > th)
                    c1.append([name, t, ';'.join(f['train_systems']), f['device'], m['AUROC'], m['AUROC_lo'], m['AUROC_hi'], cname, p['delta'], p['lo'], p['hi'], p['p_two_sided'],
                               rule, th, o['human_flagged'], o['human_flagged_lo'], o['human_flagged_hi'], o['machine_flagged'], '; '.join(f'{s} {np.mean(v):.3f}' for s, v in sorted(bys.items())),
                               m['n_human'], m['n_MT'], f['human_blocks'], f['machine_blocks'], f.get('seconds')])
        # Hybrid S1-S3 (original text, cached features; no fitting of neural models)
        tr_i, te_i = _loto_items(t, lambda mdl: ['S1', 'S2', 'S3'])
        fo, eo = _orig_feats_nowrite(tr_i + te_i)
        _, _, _, pp = V2.fit_predict(tr_i, te_i, fo, eo, 'iii'); sc = {it['sha']: float(p) for it, p in zip(te_i, pp)}
        m = V6.metr(sc, te); p = V6.paired(sc, method['iii'][f'loto_{t}'], te); o = V6.oprate({k: 1 - v for k, v in sc.items()}, te, 0.5)
        c1.append(['Hybrid S1-S3', t, 'S1;S2;S3', 'cpu', m['AUROC'], m['AUROC_lo'], m['AUROC_hi'], 'vs Hybrid S1-S5 (results_v5 loto)', p['delta'], p['lo'], p['hi'], p['p_two_sided'],
                   '0.5', 0.5, o['human_flagged'], o['human_flagged_lo'], o['human_flagged_hi'], o['machine_flagged'], '', m['n_human'], m['n_MT'], '', '', ''])
    wcsv('C1_train_S1_S3.csv', c1)
    # ---- C2
    c2 = [['held_out_r', 'calibration_translator_c', 'training_translators', 'train_stories', 'train_human_texts', 'calibration_texts', 'status', 'threshold_tau',
           'AUROC', 'AUROC_lo', 'AUROC_hi', 'FA', 'FA_lo', 'FA_hi', 'machine_recall', 'n_human_test', 'n_MT_test', 'human_blocks', 'machine_blocks', 'seconds']]
    summ = [['held_out_r', 'n_estimable_c', 'max_FA_over_estimable_c', 'step3_pass_beta_0.05', 'step3_pass_beta_0.10', 'step3_pass_beta_0.20', 'v6_in_sample_calibrated_FA_range (Table 9B)']]
    for r_ in TRS:
        _, te = V6.loto_sets(rows, r_); fas = []
        for c in TRS:
            if c == r_: continue
            f = fits.get(f'c2-{r_}-cal{c}')
            if f is None: continue
            base = [r_, c, '+'.join(f['training_translators']), f['train_stories'], f['train_human_texts'], f['calibration_texts'], f['status']]
            if f['status'] != 'fitted':
                c2.append(base + [''] * 13); continue
            tau = float(np.percentile(list(f['pm_cal'].values()), 95)); m = V6.metr({k: 1 - v for k, v in f['pm_test'].items()}, te); o = V6.oprate(f['pm_test'], te, tau)
            fas.append(o['human_flagged'])
            c2.append(base + [tau, m['AUROC'], m['AUROC_lo'], m['AUROC_hi'], o['human_flagged'], o['human_flagged_lo'], o['human_flagged_hi'], o['machine_flagged'], m['n_human'], m['n_MT'],
                              f['human_blocks'], f['machine_blocks'], f.get('seconds')])
        mx = max(fas) if fas else None
        summ.append([r_, len(fas), mx if fas else 'none estimable'] + [(mx <= beta) if fas else 'cannot be assessed' for beta in (0.05, 0.10, 0.20)]
                    + [f'{min(op6[r_]):.3f}-{max(op6[r_]):.3f}' if op6[r_] else ''])
    wcsv('C2_nested_calibration.csv', c2 + [[]] + summ)


def main():
    global SMOKE
    ap = argparse.ArgumentParser(); ap.add_argument('stage', choices=['a', 'b', 'c', 'final']); ap.add_argument('--smoke', action='store_true'); ap.add_argument('--device', default='cpu')
    a = ap.parse_args(); SMOKE = a.smoke; V6.SMOKE = False   # V6 helpers always use the full data; smoke only shrinks v7 work
    {'a': stage_a, 'b': stage_b, 'c': lambda: stage_c(a.device), 'final': stage_final}[a.stage]()


if __name__ == '__main__':
    main()
