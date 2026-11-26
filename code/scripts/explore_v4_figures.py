"""v4 图（PDF + 300 dpi PNG；Okabe–Ito；英文坐标轴）。只读 results_v4/。"""
import csv, json
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
R = Path(__file__).resolve().parent.parent; OUT = R / 'results_v4'; FIG = OUT / 'figures'; FIG.mkdir(exist_ok=True)
OI = ['#0072B2', '#D55E00', '#009E73', '#E69F00', '#CC79A7']; plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9})
def save(fig, n): fig.tight_layout(); fig.savefig(FIG / f'{n}.pdf'); fig.savefig(FIG / f'{n}.png', dpi=300); plt.close(fig)
DET = {'i': '(i) embedding', 'ii': '(ii) style features', 'iii': '(iii) hybrid'}
TRL = {'Zhang': 'Zhang et al.\n(1997/2007)', 'Mair': 'Mair & Mair\n(1989)', 'Minford': 'Minford\n(2006)', 'Giles': 'Giles\n(1916)'}
r1 = json.load(open(OUT / 'V4-1.json')); r3 = json.load(open(OUT / 'V4-3.json'))
fig, axes = plt.subplots(2, 2, figsize=(10, 6.5))
for row, (res, title) in enumerate(((r1, 'Cross-translator test (train: Zhang et al. vs MT)'), (r3, 'Leave-one-translator-out (story-disjoint)'))):
    for col, metric in enumerate(('AUROC', 'AUPRC')):
        ax = axes[row, col]; trs = ['Zhang', 'Mair', 'Minford', 'Giles']; w = 0.25
        for k, d in enumerate(('i', 'ii', 'iii')):
            m = [res[f'{t}|{d}'] for t in trs]; pt = np.array([x[metric] for x in m]); lo = np.array([x[f'{metric}_lo'] for x in m]); hi = np.array([x[f'{metric}_hi'] for x in m])
            x = np.arange(len(trs)) + (k - 1) * w; ax.bar(x, pt, w, color=OI[k], edgecolor='black', linewidth=0.4, label=DET[d])
            ax.errorbar(x, pt, yerr=[pt - lo, hi - pt], fmt='none', ecolor='black', capsize=2, linewidth=0.6)
        if metric == 'AUROC': ax.axhline(0.5, color='grey', linestyle=':', linewidth=0.8); ax.axhline(0.75, color='grey', linestyle='--', linewidth=0.8)
        else: ax.axhline(res['Zhang|i']['prevalence'], color='grey', linestyle=':', linewidth=0.8)
        lab = [TRL[t] + ('\n(low power)' if row == 1 and t == 'Zhang' else '') for t in trs]
        ax.set_xticks(range(len(trs))); ax.set_xticklabels(lab, fontsize=7.5); ax.set_ylim(0, 1.05); ax.set_ylabel(metric + (' (dotted = chance; dashed = 0.75)' if metric == 'AUROC' else ' (dotted = prevalence)'), fontsize=8)
        ax.set_title(f'{title}\n{metric}, 95% story-level bootstrap CI', fontsize=8.5)
axes[0, 0].legend(frameon=False, fontsize=7, loc='upper right'); save(fig, 'v4_cross_translator_and_loto')
# 差距剖面
prof = json.load(open(OUT / 'V4-2_profiles.json')); feats = list(prof['Zhang']); trs = ['Zhang', 'Mair', 'Minford', 'Giles']
M = np.array([[prof[t].get(f, np.nan) for f in feats] for t in trs]); v = np.nanmax(np.abs(M)); cmap = LinearSegmentedColormap.from_list('cb', ['#0072B2', '#F7F7F7', '#D55E00'])
fig, ax = plt.subplots(figsize=(9.5, 3)); im = ax.imshow(M, cmap=cmap, vmin=-v, vmax=v, aspect='auto')
for i in range(len(trs)):
    for j in range(len(feats)): ax.text(j, i, f'{M[i, j]:+.1f}', ha='center', va='center', fontsize=6.5)
ax.set_yticks(range(len(trs))); ax.set_yticklabels([TRL[t].replace('\n', ' ') for t in trs]); ax.set_xticks(range(len(feats))); ax.set_xticklabels(feats, rotation=40, ha='right', fontsize=7)
ax.set_title("Machine (S1) − human gap per translator, Cohen's d_z (both-model average; comment-free scope)"); fig.colorbar(im, ax=ax, fraction=0.02, pad=0.01); save(fig, 'v4_gap_profiles')
# 两两平均 |d| 矩阵
rows = list(csv.reader(open(OUT / 'V4-2_summary.csv', encoding='utf-8')))[1:]
names = trs + ['Machine (S1)']; D = np.full((5, 5), np.nan); N = np.full((5, 5), np.nan)
for r in rows:
    if r[0].startswith('human–human'):
        a, b = r[0].split('(')[1].rstrip(')').split('–'); i, j = trs.index(a), trs.index(b); D[i, j] = D[j, i] = float(r[1]); N[i, j] = N[j, i] = float(r[2])
    elif r[0].startswith('human–machine'):
        t = r[0].split('(')[1].split(',')[0]; i = trs.index(t); D[i, 4] = D[4, i] = float(r[1]); N[i, 4] = N[4, i] = float(r[2])
fig, ax = plt.subplots(figsize=(5.6, 4.6)); im = ax.imshow(D, cmap='Blues', vmin=0, vmax=np.nanmax(D))
for i in range(5):
    for j in range(5):
        if not np.isnan(D[i, j]): ax.text(j, i, f'{D[i, j]:.2f}\n(n={int(N[i, j])})', ha='center', va='center', fontsize=7)
ax.set_xticks(range(5)); ax.set_yticks(range(5)); ax.set_xticklabels([n.replace('\n', ' ') for n in [TRL[t] for t in trs] + ['Machine (S1)']], rotation=30, ha='right', fontsize=7); ax.set_yticklabels([n.replace('\n', ' ') for n in [TRL[t] for t in trs] + ['Machine (S1)']], fontsize=7)
ax.set_title('Mean |d| over 14 style features\n(paired on shared stories; machine = S1 vs each translator)', fontsize=8.5); fig.colorbar(im, ax=ax, fraction=0.04); save(fig, 'v4_pairwise_distance_matrix')
# V4-6 范围对照
r6 = list(csv.reader(open(OUT / 'V4-6_scope_comparison.csv', encoding='utf-8')))[1:]
fig, ax = plt.subplots(figsize=(6, 3.4)); y = np.arange(len(r6))[::-1]
for yi, r in zip(y, r6):
    a, b = float(r[2]), float(r[4]); ax.plot([a, b], [yi, yi], color='grey', linewidth=1); ax.scatter([a], [yi], color=OI[3], zorder=3, label='v3 (original scope)' if yi == y[0] else None); ax.scatter([b], [yi], color=OI[0], zorder=3, label='v4 comment-free scope' if yi == y[0] else None)
ax.axvline(0.5, color='grey', linestyle=':', linewidth=0.8); ax.set_yticks(y); ax.set_yticklabels([f'{r[0]} | {DET[r[1]]}' for r in r6], fontsize=7); ax.set_xlabel('AUROC'); ax.set_xlim(0, 1.02)
ax.set_title('Scope sensitivity: v3 designs re-run in v4 comment-free scope', fontsize=9); ax.legend(frameon=False, fontsize=7, loc='lower right'); save(fig, 'v4_scope_sensitivity')
print(sorted(p.name for p in FIG.iterdir()))
