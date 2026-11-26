"""Regenerate every results table of the paper 1 rewrite from saved result files (no model is run).
Writes CSV files to papers/paper1/rewrite/tables/. Each table lists its source files in a header comment row."""
import csv, os, shutil
os.chdir(os.path.join(os.path.dirname(__file__), '..'))
OUT = 'papers/paper1/rewrite/tables'
NAME = {'Z1a': 'LogLik', 'Z1b': 'LogRank', 'Z2': 'Fast-DetectGPT', 'Z3_binoculars': 'Binoculars', 'P2': 'OpenAI-RoBERTa', 'F1': 'FT-RoBERTa', 'iii': 'Hybrid'}
ORDER = ['LogLik', 'LogRank', 'Fast-DetectGPT', 'Binoculars', 'OpenAI-RoBERTa', 'FT-RoBERTa', 'Hybrid']
f3 = lambda x: f'{float(x):.3f}'
ci = lambda a, lo, hi: f'{f3(a)} [{f3(lo)}, {f3(hi)}]'
def pfmt(p):
    p = float(p); return '<0.001' if p < 0.001 else f'{p:.3f}'
def write(name, src, header, rows):
    with open(f'{OUT}/{name}.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow([f'# source: {src}']); w.writerow(header); w.writerows(rows)
M = list(csv.DictReader(open('results_v5/metrics.csv')))
D = {(r['condition'], r['method']): r for r in csv.DictReader(open('results_v5/delta_auroc.csv'))}
met = lambda r: [ci(r['AUROC'], r['AUROC_lo'], r['AUROC_hi']), ci(r['AUPRC'], r['AUPRC_lo'], r['AUPRC_hi'])]
# Table 5
rows = [['Same reference', NAME[r['method']]] + met(r) for r in M if r['condition'] == 'same_reference']
lab = {'openai->deepseek': 'GPT-5.5 -> DeepSeek-V4-Pro', 'deepseek->openai': 'DeepSeek-V4-Pro -> GPT-5.5'}
rows += [[lab[r['direction']], r['method']] + met(r) for r in csv.DictReader(open('results_v6/cross_model_true.csv'))]
write('table5_single_reference', 'results_v5/metrics.csv (same_reference); results_v6/cross_model_true.csv (v6d)', ['condition', 'detector', 'AUROC [95% CI]', 'AUPRC [95% CI]'], rows)
# Table 6
rows = [[r['condition'].replace('cross_translator_', ''), NAME[r['method']]] + [ci(r['AUROC'], r['AUROC_lo'], r['AUROC_hi']), ci(r['AUPRC'], r['AUPRC_lo'], r['AUPRC_hi'])] +
        ([ci(r['delta_AUROC_method_minus_iii'], r['delta_CI_lo'], r['delta_CI_hi']), pfmt(r['p_holm'])] if r['method'] != 'iii' else ['-', '-']) + [r['n_human'], r['n_MT'], r['n_stories']]
        for r in csv.DictReader(open('results_v5/audit_common_sample.csv'))]
write('table6_cross_translator_common', 'results_v5/audit_common_sample.csv', ['test translator', 'detector', 'AUROC [95% CI]', 'AUPRC [95% CI]', 'dAUROC vs Hybrid [95% CI]', 'Holm p', 'n_human', 'n_machine', 'n_stories'], rows)
# Table 7
z3 = {r['held_out']: r for r in csv.DictReader(open('results_v6/f1_z3_metrics_loto.csv')) if r['method'] == 'Z3_binoculars'}
z3p = {r['held_out']: r for r in csv.DictReader(open('results_v6/paired_vs_iii_loto.csv')) if r['method_a'] == 'Z3_binoculars'}
rows = []
for t in ['Zhang', 'Mair', 'Minford', 'Giles']:
    block = {}
    for r in M:
        if r['condition'] == f'loto_{t}':
            d = D.get((r['condition'], r['method']))
            block[NAME[r['method']]] = met(r) + ([ci(d['delta_AUROC_method_minus_iii'], d['CI_lo'], d['CI_hi']), pfmt(d['p_holm'])] if d else ['-', '-'])
    b, p = z3[t], z3p[t]
    block['Binoculars'] = [ci(b['AUROC'], b['AUROC_lo'], b['AUROC_hi']), ci(b['AUPRC'], b['AUPRC_lo'], b['AUPRC_hi']), ci(p['delta_AUROC'], p['lo'], p['hi']), pfmt(p['p_two_sided_unadjusted']) + ' (unadjusted)']
    rows += [[t, k] + block[k] for k in ORDER]
write('table7_loto', 'results_v5/metrics.csv, results_v5/delta_auroc.csv (loto_*); results_v6/f1_z3_metrics_loto.csv, results_v6/paired_vs_iii_loto.csv (Binoculars)',
      ['held-out translator', 'detector', 'AUROC [95% CI]', 'AUPRC [95% CI]', 'dAUROC vs Hybrid [95% CI]', 'p (Holm unless stated)'], rows)
# Table 8
ab = {(r['held_out'], r['detector']): r for r in csv.DictReader(open('results_v6/hybrid_ablation_loto.csv'))}
rows = [[t] + [ci(ab[(t, v)]['AUROC'], ab[(t, v)]['AUROC_lo'], ab[(t, v)]['AUROC_hi']) for v in ('i', 'ii', 'iii')] for t in ['Zhang', 'Mair', 'Minford', 'Giles']]
write('table8_hybrid_ablation', 'results_v6/hybrid_ablation_loto.csv', ['held-out translator', 'embedding only', 'features only', 'embedding + features (Hybrid)'], rows)
# Supplementary S1: cross-strategy and within-model (v5 'cross_model_*' were within-model; see repro/EXPLORATORY_PLAN_v6d.md)
rows = []
for r in M:
    c = r['condition']
    if c.startswith('cross_strategy_'): continue   # taken from results_v6 (v6e) below, which adds Hybrid
    if c.startswith('cross_model_'): rows.append(['Within-model: ' + {'cross_model_openai': 'GPT-5.5', 'cross_model_deepseek': 'DeepSeek-V4-Pro'}[c], NAME[r['method']]] + met(r))
CSD = {(r['condition'], r['method']): r for r in csv.DictReader(open('results_v6/cross_strategy_hybrid_paired.csv'))}
for r in csv.DictReader(open('results_v6/cross_strategy_hybrid_metrics.csv')):
    c = r['condition']; d = CSD.get((c, r['method']))
    rows.append(['Cross-strategy: S1 -> ' + c[len('cross_strategy_'):], NAME[r['method']]] + met(r)
                + ([ci(d['delta_AUROC_method_minus_iii'], d['CI_lo'], d['CI_hi']), pfmt(d['p_holm'])] if d else ['-', '-']))
rows = [r + ['', ''] if len(r) == 4 else r for r in rows]
write('tableS1_cross_strategy_within_model', 'results_v5/metrics.csv (cross_model_* relabelled within-model); results_v6/cross_strategy_hybrid_metrics.csv and _paired.csv (v6e, cross-strategy incl. Hybrid)', ['condition', 'detector', 'AUROC [95% CI]', 'AUPRC [95% CI]', 'dAUROC vs Hybrid [95% CI] (cross-strategy only)', 'Holm p'], rows)
# S2
rows = [[NAME[r['method']]] + met(r) + ([ci(D[('cross_translator_Mair', r['method'])]['delta_AUROC_method_minus_iii'], D[('cross_translator_Mair', r['method'])]['CI_lo'], D[('cross_translator_Mair', r['method'])]['CI_hi']), pfmt(D[('cross_translator_Mair', r['method'])]['p_holm'])] if r['method'] != 'iii' else ['-', '-']) + [r['n_human'], r['n_MT']]
        for r in M if r['condition'] == 'cross_translator_Mair']
write('tableS2_cross_translator_mair', 'results_v5/metrics.csv, results_v5/delta_auroc.csv (cross_translator_Mair)', ['detector', 'AUROC [95% CI]', 'AUPRC [95% CI]', 'dAUROC vs Hybrid [95% CI]', 'Holm p', 'n_human', 'n_machine'], rows)
shutil.copy('results_v6/loto_training_composition.csv', f'{OUT}/tableS3_loto_training_composition.csv')
shutil.copy('results_v6/descriptives/giles_per_story_loto.csv', f'{OUT}/tableS4_giles_per_story.csv')
print(sorted(os.listdir(OUT)))
# Table 9 (FT-RoBERTa under LOTO): Panel A robustness, Panel B operating points
F = list(csv.DictReader(open('results_v6/f1_z3_metrics_loto.csv'))); O = list(csv.DictReader(open('results_v6/operating_points_v6.csv')))
rng = lambda v: f'{min(v):.3f}-{max(v):.3f}'
rows = []
for t in ['Zhang', 'Mair', 'Minford', 'Giles']:
    g = lambda var: [x for x in F if x['held_out'] == t and x['variant'] == var][0]
    raw = [float(x['AUROC']) for x in F if x['held_out'] == t and x['variant'].startswith('raw') and x['variant'].endswith('full')]
    tr = [float(x['AUROC']) for x in F if x['held_out'] == t and x['variant'].startswith('raw') and x['variant'].endswith('trunc300')]
    n, p = g('norm_seed20261124_full'), g('normp_seed20261124_full')
    o = g('raw_seed20261124_full')
    rows.append([t, ci(o['AUROC'], o['AUROC_lo'], o['AUROC_hi']), ci(n['AUROC'], n['AUROC_lo'], n['AUROC_hi']), ci(p['AUROC'], p['AUROC_lo'], p['AUROC_hi']), rng(raw), rng(tr)])
write('table9A_ft_roberta_robustness', 'results_v6/f1_z3_metrics_loto.csv', ['held-out translator', 'original text, seed 20261124', 'normalisation 1: quotes, dashes, diacritics', 'normalisation 2: also punctuation/quotation spacing', 'original text, 3 seeds (range)', 'first 300 words, 3 seeds (range)'], rows)
rows = []
for t in ['Zhang', 'Mair', 'Minford', 'Giles']:
    sel = lambda rule, k: [float(x[k]) for x in O if x['held_out'] == t and x['rule'] == rule]
    d, c = 'default p_machine>0.5', 'training-human 95th percentile'
    rows.append([t, rng(sel(d, 'human_flagged')), rng(sel(d, 'machine_flagged')), rng(sel(c, 'threshold')), rng(sel(c, 'human_flagged')), rng(sel(c, 'machine_flagged'))])
write('table9B_ft_roberta_operating_points', 'results_v6/operating_points_v6.csv (5 fits per held-out translator)', ['held-out translator', 'human flagged @0.5', 'machine flagged @0.5', 'calibrated threshold', 'human flagged @calibrated', 'machine flagged @calibrated'], rows)
print('table 9 written')

# Table 10: zero-shot direction calibration (pre-specified, pooled, Algorithm 1 step 1)
NZ = {'Z1a': 'LogLik', 'Z1b': 'LogRank', 'Z2': 'Fast-DetectGPT', 'Z3_binoculars': 'Binoculars'}
PO = {}
for f in ['results_v6/zero_shot_calibrated_direction_loto.csv', 'results_v6/z3_calibrated_direction_loto.csv']:
    for r in csv.DictReader(open(f)): PO[(r['held_out'], NZ[r['method']])] = r
S1 = {(r['held_out'], r['score']): r for r in csv.DictReader(open('results_v6/descriptives/algorithm1_step1_direction.csv'))}
rows = []
for t in ['Zhang', 'Mair', 'Minford', 'Giles']:
    for k in ['LogLik', 'LogRank', 'Fast-DetectGPT', 'Binoculars']:
        p, s1 = PO[(t, k)], S1[(t, k)]
        pool = ('reversed' if p['direction_used'] == 'reversed' else 'kept') + ': ' + ci(p['test_AUROC'], p['test_AUROC_lo'], p['test_AUROC_hi'])
        st1 = 'rejected' if s1['rule_outcome'].startswith('reject') else 'reversed: ' + ci(s1['test_AUROC_used_direction'], s1['lo'], s1['hi'])
        rows.append([t, k, f3(s1['test_AUROC_prespecified']), pool, st1])
write('table10_zero_shot_direction', 'results_v6/zero_shot_calibrated_direction_loto.csv, results_v6/z3_calibrated_direction_loto.csv, results_v6/descriptives/algorithm1_step1_direction.csv',
      ['held-out translator', 'score', 'pre-specified direction', 'pooled calibration', 'Algorithm 1 step 1'], rows)
print('table 10 written')
