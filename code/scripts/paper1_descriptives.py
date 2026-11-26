"""Descriptive numbers quoted in the paper 1 rewrite (no model is run; reads saved scores only).
Outputs (numbers only, no text) go to results_v6/descriptives/:
  giles_per_story_loto.csv   - Supplementary Table S4 (v5 LOTO, held-out Giles)
  case_study_laoshan.csv     - Section 6.6 scores for 07_劳山道士
  giles_spacing_counts.csv   - Section 4.1 / v6b spacing counts
"""
import json, hashlib, glob, os, re, csv, statistics as st
os.chdir(os.path.join(os.path.dirname(__file__), '..'))
OUT = 'results_v6/descriptives'
m = {}
for r in ['results_v4/cache/texts/mt_filtered', 'results_v4/cache', 'liaozhai_study/corpus/v1.0/giles']:
    for p in glob.glob(r + '/**/*.txt', recursive=True):
        m.setdefault(hashlib.sha256(open(p, 'rb').read()).hexdigest(), p)
key = lambda p: re.sub(r'^\d+_', '', os.path.basename(p)[:-4])
f1 = json.load(open('results_v5/f1_predictions.json'))['predictions_machine_probability']['loto_Giles']
ii = json.load(open('results_v5/iii_predictions.json'))['predictions']['loto_Giles']   # P(human)
z = json.load(open('results_v5/cache/z12_scores_by_sha.json'))
rows = {}
for k, v in f1.items():
    p = m[k]; s = key(p); r = rows.setdefault(s, {'h': None, 'f': [], 'i': [], 'l': [], 'sys': []})
    if '/giles/' in p:
        r['h'] = dict(ft=v, hy=1 - ii[k], ll=z[k]['z1_mean_logprob'], words=len(open(p).read().split()))
    else:
        r['f'].append(v); r['i'].append(1 - ii[k]); r['l'].append(z[k]['z1_mean_logprob']); r['sys'].append(p.split('/')[-2])
with open(f'{OUT}/giles_per_story_loto.csv', 'w', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(['story', 'giles_words', 'ft_pmachine_human', 'ft_pmachine_machine_min', 'ft_human_below_all_machine',
                'hybrid_pmachine_human', 'hybrid_pmachine_machine_median', 'loglik_human', 'loglik_machine_median', 'n_machine'])
    for s, r in sorted(rows.items()):
        h = r['h']
        w.writerow([s, h['words'], round(h['ft'], 4), round(min(r['f']), 4), h['ft'] < min(r['f']),
                    round(h['hy'], 4), round(st.median(r['i']), 4), round(h['ll'], 4), round(st.median(r['l']), 4), len(r['f'])])
s = '劳山道士'; r = rows[s]
with open(f'{OUT}/case_study_laoshan.csv', 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(['text', 'ft_pmachine', 'hybrid_pmachine', 'loglik'])
    w.writerow(['Giles 1916', r['h']['ft'], r['h']['hy'], r['h']['ll']])
    hq = hashlib.sha256(open('results_v4/cache/texts/mt_filtered/gpt-5.5_S1_run1/劳山道士.txt', 'rb').read()).hexdigest()
    w.writerow(['gpt-5.5_S1_run1 (identical text to gpt-5.5_S5_run1)', f1[hq], 1 - ii[hq], z[hq]['z1_mean_logprob']])
    w.writerow(['machine min / median / median', min(r['f']), st.median(r['i']), st.median(r['l'])])
pat = {'space_before_punct': r'\s[;:?!,.](?=\s|$|")', 'space_after_open_quote': r'(?:^|\s)["“]\s+\w', 'space_before_close_quote': r'\w[,.?!]?\s+["”](?=\s|$)',
       'space_before_colon_semicolon_q_excl': r'\s[;:?!]'}
with open(f'{OUT}/giles_spacing_counts.csv', 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(['corpus', 'n_files'] + list(pat) + ['all_colon_semicolon_q_excl'])
    for name, g in [('giles', 'liaozhai_study/corpus/v1.0/giles/*.txt'), ('zhang_lcc', 'liaozhai_study/corpus/v1.0/dzwk/*.txt'),
                    ('machine_all', 'results_v4/cache/texts/mt_filtered/*/*.txt')]:
        fs = glob.glob(g); txt = [open(p).read() for p in fs]
        w.writerow([name, len(fs)] + [sum(len(re.findall(v, t)) for t in txt) for v in pat.values()] + [sum(len(re.findall(r'[;:?!]', t)) for t in txt)])
print('written', os.listdir(OUT))

# Section 6.6: the Laoshan Giles version across all FT-RoBERTa fits with Giles held out
# (v5 fit = Table 7; v6 fits = Table 9). Numbers only.
f6 = json.load(open('results_v6/cache/f1v6_fits.json'))
gsha = hashlib.sha256(open(glob.glob('liaozhai_study/corpus/v1.0/giles/*劳山道士*.txt')[0], 'rb').read()).hexdigest()
msha = {hashlib.sha256(open(p, 'rb').read()).hexdigest() for p in glob.glob('results_v4/cache/texts/mt_filtered/*/劳山道士.txt')}
with open(f'{OUT}/case_study_laoshan_fits.csv', 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(['fit', 'input', 'giles_pmachine', 'machine_min_pmachine', 'giles_below_all_machine', 'flagged_at_0.5'])
    fits = [('v5 seed20261124 (Table 7)', 'original', f1)] + [(k, k.split('-')[0], f6[k]['pmachine_full']) for k in f6 if k.endswith('-Giles')]
    for name, inp, pm in fits:
        g, mm = pm[gsha], min(pm[h] for h in msha)
        w.writerow([name, inp, round(g, 4), round(mm, 4), g < mm, g > 0.5])
