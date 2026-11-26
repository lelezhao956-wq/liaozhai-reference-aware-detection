"""v6e: score Hybrid's cross-strategy predictions that v5 generated but never evaluated (key mismatch).
Plan: repro/EXPLORATORY_PLAN_v6e.md. No model is run."""
import csv, sys, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R / 'scripts')); sys.path.insert(1, str(R / 'liaozhai_study' / 'scripts'))  # explore_v2 expects $LIAOZHAI_STUDY; use the repo copy
import numpy as np
import explore_v5 as V5
t0 = time.time()
out_in = R / 'results_v5'; out = R / 'results_v6'
V5.records, V5.SCORES = V5._load_method_scores(out_in)
assert 'strategy' in V5.SCORES['iii'], 'Hybrid strategy predictions missing'
V5.SCORES['iii']['cross_strategy'] = V5.SCORES['iii']['strategy']      # the only change: map the v5 key
conds = {k: v for k, v in V5._conditions(V5.records).items() if k.startswith('cross_strategy_')}
old = {(r['condition'], r['method']): float(r['AUROC']) for r in csv.DictReader(open(out_in / 'metrics.csv'))}
import tempfile, shutil
tmp = Path(tempfile.mkdtemp())
(tmp / 'cache').mkdir()
for f in ('z12_scores_by_sha.json', 'p2_by_sha.json'): shutil.copy(out_in / 'cache' / f, tmp / 'cache' / f)
for f in ('f1_predictions.json', 'iii_predictions.json'): shutil.copy(out_in / f, tmp / f)
orig_conditions = V5._conditions
V5._conditions = lambda rows: conds
orig_load = V5._load_method_scores
V5._load_method_scores = lambda d: (V5.records, V5.SCORES)
V5.compare(out_dir=tmp)
m = list(csv.DictReader(open(tmp / 'metrics.csv'))); d = list(csv.DictReader(open(tmp / 'delta_auroc.csv')))
for r in m:
    if r['method'] != 'iii':
        assert abs(float(r['AUROC']) - old[(r['condition'], r['method'])]) < 1e-9, ('mismatch', r['condition'], r['method'])
with open(out / 'cross_strategy_hybrid_metrics.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(m[0])); w.writeheader(); w.writerows(m)
with open(out / 'cross_strategy_hybrid_paired.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(d[0])); w.writeheader(); w.writerows(d)
print('done in', round(time.time() - t0), 's')
for r in m:
    if r['method'] in ('iii', 'F1'): print(r['condition'], r['method'], round(float(r['AUROC']), 3), round(float(r['AUROC_lo']), 3), round(float(r['AUROC_hi']), 3), round(float(r['AUPRC']), 3))
