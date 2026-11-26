"""Fig. 2 of the paper 1 rewrite: LogLik for each human reference and for the machine translations of the same stories.
Reads results_v5/z12_scores.csv only (no model is run)."""
import csv, os, collections
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
os.chdir(os.path.join(os.path.dirname(__file__), '..'))
rows = list(csv.DictReader(open('results_v5/z12_scores.csv')))
stories = collections.defaultdict(set); human = collections.defaultdict(list)
for r in rows:
    if r['system'] == 'HUMAN':
        stories[r['translator']].add(r['text_id']); human[r['translator']].append(float(r['z1_mean_logprob']))
order = ['Zhang', 'Mair', 'Minford', 'Giles']
auroc = {'Zhang': 0.138, 'Mair': 0.830, 'Minford': 0.259, 'Giles': 0.533}   # results_v5/metrics.csv, loto_*, Z1a
data, pos, cols = [], [], []
for i, t in enumerate(order):
    mach = [float(r['z1_mean_logprob']) for r in rows if r['system'] != 'HUMAN' and r['text_id'] in stories[t]]
    data += [human[t], mach]; pos += [3 * i, 3 * i + 1]; cols += ['#0072B2', '#E69F00']
fig, ax = plt.subplots(figsize=(7.2, 3.8), dpi=300)
bp = ax.boxplot(data, positions=pos, widths=0.8, patch_artist=True, showfliers=False)
for b, c in zip(bp['boxes'], cols): b.set(facecolor=c, alpha=.85, edgecolor='black', linewidth=.8)
for m in bp['medians']: m.set(color='black', linewidth=1)
ax.set_xticks([3 * i + .5 for i in range(4)])
ax.set_xticklabels([f'{t}\n({len(stories[t])} stories)\nAUROC {auroc[t]:.3f}' for t in order], fontsize=8)
ax.set_ylabel('LogLik (mean token log-probability)', fontsize=9)
ax.tick_params(axis='y', labelsize=8)
from matplotlib.patches import Patch
ax.legend(handles=[Patch(facecolor='#0072B2', label='Human translation'), Patch(facecolor='#E69F00', label='Machine translations of the same stories')],
          fontsize=8, frameon=False, loc='lower center', bbox_to_anchor=(0.5, 1.0), ncol=2)
for s in ('top', 'right'): ax.spines[s].set_visible(False)
fig.tight_layout()
for ext in ('png', 'pdf'): fig.savefig(f'papers/paper1/rewrite/figures/fig2_loglik_by_reference.{ext}')
print('saved')
