"""探索性分析 v2 的发表质量图（PDF + 300 dpi PNG；Okabe–Ito 色盲友好配色；英文坐标轴与图例）。只读 results_v2/ 的结果文件。"""
import csv, json, sys
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
sys.path.insert(0, str(Path(__file__).resolve().parent))
import explore_v2 as E

OUT = E.OUT; FIG = E.FIG
OI = {'orange': '#E69F00', 'sky': '#56B4E9', 'green': '#009E73', 'yellow': '#F0E442', 'blue': '#0072B2', 'verm': '#D55E00', 'purple': '#CC79A7', 'black': '#000000', 'grey': '#999999'}
MCOL = {'gpt-5.5': OI['blue'], 'deepseek-v4-pro': OI['verm']}
SYSMARK = {'S1': 'o', 'S2': 's', 'S3': 'D', 'S4': '^', 'S5': 'v', 'SPAR': '*', 'SPAR_q50': 'P', 'SPAR_q90': 'X'}
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'axes.titlesize': 10, 'axes.labelsize': 9, 'legend.fontsize': 8, 'figure.dpi': 100})


def save(fig, name):
    fig.tight_layout(); fig.savefig(FIG / f'{name}.pdf'); fig.savefig(FIG / f'{name}.png', dpi=300); plt.close(fig)


def rcsv(name): return list(csv.DictReader(open(OUT / name, encoding='utf-8')))


def pareto():
    pts = json.load(open(OUT / 'A_points.json'))
    for ycol, ylab, fname, title in (('auroc', 'Detector AUROC (human vs system)\n(lower = more human-like)', 'A_cost_humanlikeness_pareto', 'Cost vs human-likeness'),
                                     ('kiwi', 'COMET-Kiwi (translation quality)', 'A_cost_quality', 'Cost vs translation quality')):
        fig, ax = plt.subplots(figsize=(5.2, 3.8))
        for m in ('gpt-5.5', 'deepseek-v4-pro'):
            mk = {'openai': 'gpt-5.5', 'deepseek': 'deepseek-v4-pro'}
            P = [p for p in pts if mk[p['model']] == m]
            for p in P:
                ax.scatter(p['cost_per_1k'], p[ycol], marker=SYSMARK[p['system']], s=60 if p['system'] != 'SPAR' else 110, color=MCOL[m], edgecolor='black', linewidth=0.5, zorder=3)
                ax.annotate(p['system'], (p['cost_per_1k'], p[ycol]), xytext=(4, 3), textcoords='offset points', fontsize=7)
            if ycol == 'auroc':   # 帕累托前沿：成本更低且 AUROC 更低者占优
                S = sorted(P, key=lambda p: p['cost_per_1k']); front = []; best = 9
                for p in S:
                    if p['auroc'] < best: front.append(p); best = p['auroc']
                ax.plot([p['cost_per_1k'] for p in front], [p['auroc'] for p in front], color=MCOL[m], linestyle='--', linewidth=1, label=f'{m} Pareto front')
            else:
                ax.plot([], [], color=MCOL[m], marker='o', linestyle='', label=m)
        ax.set_xscale('log'); ax.set_xlabel('Cost per 1,000 words (USD, log scale; incl. S1 draft)'); ax.set_ylabel(ylab); ax.set_title(title)
        ax.grid(alpha=0.3); ax.legend(frameon=False, loc='best'); save(fig, fname)


def roc():
    from sklearn.metrics import roc_curve
    items, P = E.main_predictions()
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.8), sharey=True)
    cols = [OI['black'], OI['sky'], OI['green'], OI['orange'], OI['purple'], OI['verm']]
    for ax, (mk, mname) in zip(axes, (('openai', 'gpt-5.5'), ('deepseek', 'deepseek-v4-pro'))):
        hum = [P['i'][i] for i, it in enumerate(items) if it['group'] == 'HUMAN']
        for c, s in zip(cols, E.SYS_A):
            mt = [P['i'][i] for i, it in enumerate(items) if it['group'] == 'MT' and it['model'] == mk and it['system'] == s]
            y = np.r_[np.ones(len(hum)), np.zeros(len(mt))]; sc = np.r_[hum, mt]
            fpr, tpr, _ = roc_curve(y, sc); auc = E.A1.auroc(np.array(hum), np.array(mt))
            ax.plot(fpr, tpr, color=c, linewidth=1.6 if s in ('S4', 'SPAR') else 1, label=f'{s} (AUROC {auc:.3f})')
        ax.plot([0, 1], [0, 1], color=OI['grey'], linestyle=':', linewidth=0.8)
        ax.set_title(f'{mname}: detector (i), human vs system'); ax.set_xlabel('False positive rate'); ax.legend(frameon=False, loc='lower right')
    axes[0].set_ylabel('True positive rate (human = positive)'); save(fig, 'A_roc_curves_by_system')


def forest():
    A = [r for r in E.csv.reader(open(OUT / 'A_vs_S4.csv', encoding='utf-8'))][1:]
    B = [r for r in E.csv.reader(open(OUT / 'B_delta.csv', encoding='utf-8'))][1:]
    rows = [(f'{r[0]}: {r[2]}', float(r[3]), float(r[4]), float(r[5]), MCOL[r[0]]) for r in A if r[1] == 'AUROC']
    rows += [(f'Detector {r[0]}', float(r[1]), float(r[2]), float(r[3]), OI['green']) for r in B]
    fig, ax = plt.subplots(figsize=(5.6, 4.6)); y = np.arange(len(rows))[::-1]
    for yi, (lab, pt, lo, hi, c) in zip(y, rows):
        ax.errorbar(pt, yi, xerr=[[pt - lo], [hi - pt]], fmt='o', color=c, ecolor=c, capsize=2, markersize=4)
    ax.axvline(0, color=OI['grey'], linestyle='--', linewidth=0.8); ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows], fontsize=7)
    ax.axhline(len(B) - 0.5, color=OI['grey'], linewidth=0.5)
    ax.set_xlabel('ΔAUROC with 95% story-level bootstrap CI\n(top: system − S4, detector i; bottom: hybrid detector comparisons)'); ax.set_title('ΔAUROC forest plot'); ax.grid(axis='x', alpha=0.3)
    save(fig, 'AB_delta_auroc_forest')


def heatmap():
    T = rcsv('B_transfer.csv'); Ed = rcsv('E_shortcuts.csv'); Bd = rcsv('B_detectors.csv')
    cols = ['main (all MT)', 'GPT→DeepSeek', 'DeepSeek→GPT'] + [f'S1→{s}' for s in ('S2', 'S3', 'S4', 'S5', 'SPAR', 'SPAR_q50', 'SPAR_q90')] + ['Giles 1916', 'Mair', 'First 300 words']
    M = np.full((3, len(cols)), np.nan)
    for i, d in enumerate(('i', 'ii', 'iii')):
        M[i, 0] = float([r for r in Bd if r['detector'] == d and r['test set'].startswith('all MT')][0]['AUROC'])
        for r in T:
            if r['detector'] != d: continue
            if r['transfer'].startswith('cross-model gpt'): M[i, 1] = float(r['AUROC'])
            elif r['transfer'].startswith('cross-model deepseek'): M[i, 2] = float(r['AUROC'])
            else: M[i, cols.index('S1→' + r['test set'].split(' ')[0])] = float(r['AUROC'])
        for r in Ed:
            if r['detector'] != d: continue
            j = cols.index('Giles 1916' if 'Giles' in r['test'] else ('Mair' if 'Mair' in r['test'] else 'First 300 words')); M[i, j] = float(r['AUROC'])
    cmap = LinearSegmentedColormap.from_list('cb', ['#D55E00', '#F7F7F7', '#0072B2'])
    fig, ax = plt.subplots(figsize=(9, 2.8)); im = ax.imshow(M, cmap=cmap, vmin=0, vmax=1, aspect='auto')
    for i in range(3):
        for j in range(len(cols)): ax.text(j, i, f'{M[i, j]:.2f}', ha='center', va='center', fontsize=7, color='black')
    ax.set_yticks(range(3)); ax.set_yticklabels(['(i) embedding', '(ii) style features', '(iii) hybrid']); ax.set_xticks(range(len(cols))); ax.set_xticklabels(cols, rotation=35, ha='right', fontsize=7)
    ax.set_title('Detector AUROC under transfer (cross-model / cross-strategy / cross-translator / length control); 0.5 = chance')
    fig.colorbar(im, ax=ax, fraction=0.02, pad=0.01, label='AUROC'); save(fig, 'BE_transfer_heatmap')


def register():
    rows = rcsv('C_register.csv'); feats = ['mean_word_length', 'low_frequency_word_ratio', 'readability', 'MTLD']
    labs = {'mean_word_length': 'Mean word length', 'low_frequency_word_ratio': 'Low-frequency word ratio', 'readability': 'Flesch reading ease', 'MTLD': 'MTLD'}
    fig, axes = plt.subplots(1, 4, figsize=(10, 3.6), sharey=True)
    systems = ['S1', 'S2', 'S3', 'S4', 'S5', 'SPAR']
    for ax, f in zip(axes, feats):
        for k, (m, off) in enumerate((('gpt-5.5', -0.18), ('deepseek-v4-pro', 0.18))):
            for tok, mk in (('original', 'o'), ('corrected', 'D')):
                for yi, s in enumerate(systems):
                    r = [x for x in rows if x['model'] == m and x['system'] == s and x['feature'] == f and x['tokenization'] == tok][0]
                    pt, lo, hi = float(r["Cohen's d_z"]), float(r['CI_lo']), float(r['CI_hi']); yy = len(systems) - 1 - yi + off + (0.08 if tok == 'corrected' else -0.08)
                    ax.errorbar(pt, yy, xerr=[[pt - lo], [hi - pt]], fmt=mk, color=MCOL[m], markerfacecolor=MCOL[m] if tok == 'original' else 'white', markersize=3.5, capsize=1.5, linewidth=0.8)
        ax.axvline(0, color=OI['grey'], linestyle='--', linewidth=0.8); ax.set_title(labs[f]); ax.set_xlabel("Cohen's d_z (system − human)")
    axes[0].set_yticks(range(len(systems))); axes[0].set_yticklabels(systems[::-1])
    from matplotlib.lines import Line2D
    h = [Line2D([], [], color=MCOL[m], marker='o', linestyle='', label=m) for m in MCOL] + [Line2D([], [], color='black', marker='o', linestyle='', label='original tokenization'), Line2D([], [], color='black', marker='D', markerfacecolor='white', linestyle='', label='corrected tokenization')]
    fig.legend(handles=h, loc='lower center', ncol=4, frameon=False); fig.suptitle('Register elevation relative to human translation (95% story-level bootstrap CI)', y=0.99)
    fig.tight_layout(rect=(0, 0.08, 1, 0.97)); fig.savefig(FIG / 'C_register_forest.pdf'); fig.savefig(FIG / 'C_register_forest.png', dpi=300); plt.close(fig)


def blindspot():
    pts = json.load(open(OUT / 'D_points.json')); rho = rcsv('D_blindspot.csv')
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.6), sharex=True)
    for ax, (j, name) in zip(axes, ((3, 'COMET-Kiwi'), (4, 'COMET-ref'))):
        for mk, m in (('openai', 'gpt-5.5'), ('deepseek', 'deepseek-v4-pro')):
            xs = [p[2] for p in pts if p[0] == mk and p[j] is not None]; ys = [p[j] for p in pts if p[0] == mk and p[j] is not None]
            r = [x for x in rho if x['model'] == m and x['metric'] == name][0]
            ax.scatter(xs, ys, s=6, alpha=0.45, color=MCOL[m], label=f'{m} (ρ = {float(list(r.values())[2]):+.2f})')
        ax.set_xlabel('Detector (iii) P(machine)'); ax.set_ylabel(f'{name} (translation quality)'); ax.set_title(f'{name} vs machine-likeness'); ax.legend(frameon=False, markerscale=2)
    save(fig, 'D_metric_blindspot_scatter')


def importance():
    rows = rcsv('B_permutation_importance.csv')
    fig, axes = plt.subplots(1, 2, figsize=(9, 4))
    for ax, d, title in zip(axes, ('ii', 'iii'), ('Detector (ii): style features', 'Detector (iii): hybrid')):
        R = sorted([r for r in rows if r['detector'] == d], key=lambda r: float(r['mean AUROC drop']))
        y = np.arange(len(R)); A_ = set(E.F.A)
        cols = [OI['green'] if 'embedding' in r['feature'] else (OI['blue'] if r['feature'] in A_ else OI['orange']) for r in R]
        ax.barh(y, [float(r['mean AUROC drop']) for r in R], xerr=[float(r['sd']) for r in R], color=cols, edgecolor='black', linewidth=0.4, error_kw={'linewidth': 0.6})
        ax.set_yticks(y); ax.set_yticklabels([r['feature'] for r in R], fontsize=7); ax.set_xlabel('Mean AUROC drop when permuted (±SD)'); ax.set_title(title); ax.grid(axis='x', alpha=0.3)
    from matplotlib.patches import Patch
    fig.legend(handles=[Patch(color=OI['blue'], label='Group A feature'), Patch(color=OI['orange'], label='Group B feature'), Patch(color=OI['green'], label='Embedding block')], loc='lower center', ncol=3, frameon=False)
    fig.tight_layout(rect=(0, 0.06, 1, 1)); fig.savefig(FIG / 'B_permutation_importance.pdf'); fig.savefig(FIG / 'B_permutation_importance.png', dpi=300); plt.close(fig)


if __name__ == '__main__':
    pareto(); roc(); forest(); heatmap(); register(); blindspot(); importance()
    print(sorted(p.name for p in FIG.iterdir()))
