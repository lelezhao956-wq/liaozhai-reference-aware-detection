"""Fig. 3 of the paper 1 rewrite: machine (S1) minus human feature gaps (paired Cohen's d_z, mean of the two models)
for each translator. Reads results_v4/V4-2_gaps.csv only."""
import csv, os, collections
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
os.chdir(os.path.join(os.path.dirname(__file__), '..'))
rows = list(csv.DictReader(open('results_v4/V4-2_gaps.csv')))
d = collections.defaultdict(list)
for r in rows: d[(r['translator'], r['feature'])].append(float(r['d_z (S1 − human)']))
feats = [('MTLD', 'MTLD'), ('lexical_density', 'Lexical density'), ('mean_word_length', 'Word length'), ('low_frequency_word_ratio', 'Low-frequency words'),
         ('mean_sentence_length', 'Sentence length'), ('sentence_length_sd', 'Sentence-length SD'), ('clauses_per_sentence', 'Clauses per sentence'),
         ('mean_dependency_distance', 'Dependency distance'), ('readability', 'Readability'),
         ('connective_density', 'Connectives'), ('pronoun_noun_ratio', 'Pronoun–noun ratio'), ('adjacent_sentence_lexical_overlap', 'Lexical overlap'),
         ('adjacent_sentence_semantic_similarity', 'Semantic similarity'), ('cross_paragraph_cohesion_chain_length', 'Cohesion chains')]
trs = [('Zhang', 'Zhang Qingnian et al. (2007)'), ('Mair', 'Mair & Mair (1989)'), ('Minford', 'Minford (2006)'), ('Giles', 'Giles (1916)')]
M = np.array([[np.mean(d[(t, f)]) for f, _ in feats] for t, _ in trs])
fig, ax = plt.subplots(figsize=(7.4, 2.9), dpi=300)
im = ax.imshow(M, cmap='RdBu_r', vmin=-3.5, vmax=3.5, aspect='auto')
for i in range(M.shape[0]):
    for j in range(M.shape[1]):
        ax.text(j, i, f'{M[i, j]:+.1f}', ha='center', va='center', fontsize=6.5, color='white' if abs(M[i, j]) > 2.2 else 'black')
ax.set_xticks(range(len(feats))); ax.set_xticklabels([n for _, n in feats], rotation=45, ha='right', fontsize=7)
ax.set_yticks(range(len(trs))); ax.set_yticklabels([n for _, n in trs], fontsize=7.5)
for x in (3.5, 8.5): ax.axvline(x, color='black', linewidth=.8)
for x, lab in ((1.5, 'Lexical'), (6, 'Syntactic'), (11, 'Cohesion')): ax.text(x, -0.75, lab, ha='center', fontsize=7.5)
cb = fig.colorbar(im, ax=ax, fraction=.025, pad=.01); cb.ax.tick_params(labelsize=7); cb.set_label('Machine − human, d_z', fontsize=7)
fig.tight_layout()
for ext in ('png', 'pdf'): fig.savefig(f'papers/paper1/rewrite/figures/fig3_feature_gaps.{ext}')
print('saved')
