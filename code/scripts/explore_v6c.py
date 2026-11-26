"""v6c (plan repro/EXPLORATORY_PLAN_v6c.md): retrospective application of Algorithm 1, step 1
(per-translator direction condition) to the four zero-shot scores. Reads saved scores only."""
import csv, json, os, collections
import numpy as np
os.chdir(os.path.join(os.path.dirname(__file__), '..'))
SEED, B = 20261124, 10000
BASE = {'S1', 'S2', 'S3', 'S4', 'S5'}
rows = list(csv.DictReader(open('results_v5/z12_scores.csv')))
zsha = json.load(open('results_v5/cache/z12_scores_by_sha.json'))
byval = {repr(v['z1_mean_logprob']): s for s, v in zsha.items()}
z3 = json.load(open('results_v6/cache/z3_binoculars_by_sha.json'))
recs = []
for r in rows:
    sha = byval[repr(float(r['z1_mean_logprob']))]
    human = r['system'] == 'HUMAN'
    strat = None if human else r['system'].split('/')[1]
    b = z3.get(sha, {}).get('binoculars')
    # oriented so that larger = more human (pre-specified directions, Section 3.3)
    recs.append(dict(story=r['text_id'], human=human, tr=r['translator'] if human else None, strat=strat,
                     s={'LogLik': -float(r['z1_mean_logprob']), 'LogRank': float(r['z1_mean_logrank']),
                        'Fast-DetectGPT': -float(r['z2_fast_detect_gpt']), 'Binoculars': b}))
TR = collections.defaultdict(set)
for x in recs:
    if x['human']: TR[x['tr']].add(x['story'])

def auroc(h, m):
    h, m = np.asarray(h, float), np.asarray(m, float)
    allv = np.concatenate([h, m]); order = allv.argsort(kind='mergesort')
    ranks = np.empty(len(allv)); sv = allv[order]
    i = 0
    while i < len(sv):
        j = i
        while j + 1 < len(sv) and sv[j + 1] == sv[i]: j += 1
        ranks[order[i:j + 1]] = (i + j) / 2 + 1; i = j + 1
    return (ranks[:len(h)].sum() - len(h) * (len(h) + 1) / 2) / (len(h) * len(m))

def boot(test, key, sign):
    st = sorted({x['story'] for x in test}); idx = {s: i for i, s in enumerate(st)}
    hs = collections.defaultdict(list); ms = collections.defaultdict(list)
    for x in test: (hs if x['human'] else ms)[x['story']].append(sign * x['s'][key])
    rng = np.random.default_rng(SEED); out = []
    for _ in range(B):
        samp = rng.integers(0, len(st), len(st))
        h = [v for k in samp for v in hs[st[k]]]; m = [v for k in samp for v in ms[st[k]]]
        out.append(auroc(h, m))
    return np.percentile(out, [2.5, 97.5])

ref = {}
for r in csv.DictReader(open('results_v5/metrics.csv')):
    if r['condition'].startswith('loto_') and r['method'] in ('Z1a', 'Z1b', 'Z2'):
        ref[(r['condition'][5:], {'Z1a': 'LogLik', 'Z1b': 'LogRank', 'Z2': 'Fast-DetectGPT'}[r['method']])] = float(r['AUROC'])
for r in csv.DictReader(open('results_v6/f1_z3_metrics_loto.csv')):
    if r['method'] == 'Z3_binoculars': ref[(r['held_out'], 'Binoculars')] = float(r['AUROC'])

out = [['held_out', 'score', 'per_training_translator_AUROC', 'rule_outcome', 'test_AUROC_used_direction', 'lo', 'hi', 'test_AUROC_prespecified', 'n_human_test', 'n_machine_test']]
for t in ['Zhang', 'Mair', 'Minford', 'Giles']:
    S = TR[t]; train_st = set().union(*[TR[u] for u in TR if u != t]) - S
    test = [x for x in recs if x['story'] in S and ((x['human'] and x['tr'] == t) or not x['human'])]
    for key in ['LogLik', 'LogRank', 'Fast-DetectGPT', 'Binoculars']:
        per = {}
        for u in TR:
            if u == t: continue
            su = TR[u] & train_st
            if not su: continue
            h = [x['s'][key] for x in recs if x['human'] and x['tr'] == u and x['story'] in su]
            m = [x['s'][key] for x in recs if not x['human'] and x['strat'] in BASE and x['story'] in su]
            per[u] = auroc(h, m)
        above = [a > 0.5 for a in per.values()]
        outcome = 'keep' if all(above) else ('reverse' if not any(above) else 'reject (mixed)')
        h = [x['s'][key] for x in test if x['human']]; m = [x['s'][key] for x in test if not x['human']]
        pre = auroc(h, m)
        assert abs(pre - ref[(t, key)]) < 1e-9, (t, key, pre, ref[(t, key)])
        sign = -1.0 if outcome == 'reverse' else 1.0
        used = auroc([sign * v for v in h], [sign * v for v in m]); lo, hi = boot(test, key, sign)
        out.append([t, key, '; '.join(f'{u} {a:.3f}' for u, a in per.items()), outcome, round(used, 4), round(lo, 4), round(hi, 4), round(pre, 4), len(h), len(m)])
        print(out[-1])
with open('results_v6/descriptives/algorithm1_step1_direction.csv', 'w', newline='') as fh:
    csv.writer(fh).writerows(out)
