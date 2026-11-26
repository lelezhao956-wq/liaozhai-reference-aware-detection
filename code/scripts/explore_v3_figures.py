"""v3 图（PDF + 300 dpi PNG；Okabe–Ito；英文坐标轴）。只读 results_v3/ 的结果文件。"""
import csv, json, sys
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
R = Path(__file__).resolve().parent.parent; OUT = R / 'results_v3'; FIG = OUT / 'figures'
OI = ['#0072B2', '#D55E00', '#009E73', '#E69F00', '#CC79A7', '#56B4E9']; plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9})
def save(fig, n): fig.tight_layout(); fig.savefig(FIG / f'{n}.pdf'); fig.savefig(FIG / f'{n}.png', dpi=300); plt.close(fig)
rd = lambda n: list(csv.reader(open(OUT / n, encoding='utf-8')))[1:]

# 1+2+4：跨译者 AUROC（检测器 × 测试设置）
r1 = rd('1_giles_robustness.csv'); r2 = rd('2_mair.csv'); r4 = rd('4_leave_one_translator_out.csv')
sets = [('Giles 1916\n(train: Zhang)', {r[0]: r for r in r1}), ('Mair\n(train: Zhang)', {r[0]: r for r in r2}),
        ('Giles 1916\n(LOTO: Zhang+Mair)', {r[1]: r[1:] for r in r4 if r[0] == 'test Giles'}), ('Mair\n(LOTO: Zhang+Giles)', {r[1]: r[1:] for r in r4 if r[0] == 'test Mair'}),
        ('Zhang\n(LOTO: Giles+Mair;\nlow power)', {r[1]: r[1:] for r in r4 if r[0].startswith('test Zhang')})]
fig, ax = plt.subplots(figsize=(8, 3.8)); w = 0.25
for k, det in enumerate(('i', 'ii', 'iii')):
    pts = [float(s[det][1]) for _, s in sets]; lo = [float(s[det][2]) for _, s in sets]; hi = [float(s[det][3]) for _, s in sets]
    x = np.arange(len(sets)) + (k - 1) * w
    ax.bar(x, pts, w, color=OI[k], edgecolor='black', linewidth=0.4, label={'i': '(i) embedding', 'ii': '(ii) style features', 'iii': '(iii) hybrid'}[det])
    ax.errorbar(x, pts, yerr=[np.array(pts) - lo, np.array(hi) - pts], fmt='none', ecolor='black', capsize=2, linewidth=0.7)
ax.axhline(0.5, color='grey', linestyle=':', linewidth=0.8); ax.axhline(0.75, color='grey', linestyle='--', linewidth=0.8)
ax.set_xticks(range(len(sets))); ax.set_xticklabels([s for s, _ in sets], fontsize=7.5); ax.set_ylim(0, 1.05)
ax.set_ylabel('AUROC (human = positive)\n0.5 = chance; dashed = 0.75 criterion'); ax.set_title('Cross-translator detection (95% story-level bootstrap CI)'); ax.legend(frameon=False, ncol=3, loc='upper left', fontsize=7.5)
save(fig, 'v3_cross_translator_auroc')

# 3：人机差距剖面（S1 − 各译者，两模型平均 d_z）
prof = json.load(open(OUT / '3_gap_profiles.json')); feats = list(prof['zhang'])
M = np.array([[prof[t].get(f, np.nan) for f in feats] for t in ('zhang', 'mair', 'giles')])
cmap = LinearSegmentedColormap.from_list('cb', ['#0072B2', '#F7F7F7', '#D55E00']); v = np.nanmax(np.abs(M))
fig, ax = plt.subplots(figsize=(9, 2.6)); im = ax.imshow(M, cmap=cmap, vmin=-v, vmax=v, aspect='auto')
for i in range(3):
    for j in range(len(feats)): ax.text(j, i, f'{M[i, j]:+.1f}', ha='center', va='center', fontsize=6.5)
ax.set_yticks(range(3)); ax.set_yticklabels(['Zhang et al. (1997*)', 'Mair & Mair (1989*)', 'Giles (1916)']); ax.set_xticks(range(len(feats))); ax.set_xticklabels(feats, rotation=40, ha='right', fontsize=7)
ax.set_title("Machine (S1) − human gap per translator, Cohen's d_z (both-model average); *publication year to be verified")
fig.colorbar(im, ax=ax, fraction=0.02, pad=0.01); save(fig, 'v3_translator_gap_profiles')

# 5：S4 模仿森林图
r5 = rd('5_s4_imitation.csv'); rows = [r for r in r5]
fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
for ax, metric in zip(axes, ('embedding distance (1 − cos)', 'style distance (14 features)')):
    sub = [r for r in rows if r[3] == metric]; y = np.arange(len(sub))[::-1]
    for yi, r in zip(y, sub):
        pt, lo, hi = float(r[6]), float(r[7]), float(r[8]); c = OI[0] if r[0] == 'gpt-5.5' else OI[1]
        ax.errorbar(pt, yi, xerr=[[pt - lo], [hi - pt]], fmt='o' if 'Giles' not in r[1] else 's', color=c, capsize=2, markersize=4)
    ax.axvline(0, color='grey', linestyle='--', linewidth=0.8); ax.set_yticks(y); ax.set_yticklabels([f'{r[0]} | {r[1]}' for r in sub], fontsize=6.5)
    ax.set_xlabel('Δ distance (S4 − S1); < 0 = S4 closer'); ax.set_title(metric + (' [primary]' if 'embedding' in metric else ' [supplementary]'))
save(fig, 'v3_s4_imitation_forest')
print(sorted(p.name for p in FIG.iterdir()))
