import re, sys, pathlib, random
root = pathlib.Path(sys.argv[1])
ms = root/'papers/paper1/Manuscript.md'
refs_md = root/'papers/paper1_refs/REFERENCES_VERIFIED.md'
t = ms.read_text(encoding='utf-8')

def rep(old, new, count=1):
    global t
    n = t.count(old)
    assert n >= 1, f'NOT FOUND: {old[:80]}'
    if count == 1: assert n == 1, f'MULTIPLE ({n}): {old[:80]}'
    t = t.replace(old, new)

rep(' [CITE: empirical studies of machine-generated text detection and its limits]',
    ' Empirical work has also shown that detector reliability is limited and varies with the generator, the text domain and later editing (Dugan et al., 2024; Sadasivan et al., 2025; Wu et al., 2025).')
rep('would be made. [CITE: primary evaluations of zero-shot and supervised machine-generated-text detection]',
    'would be made (Dugan et al., 2024; Li et al., 2024; Wu et al., 2025).')
rep('supervised classifiers and combinations of linguistic features.',
    'supervised classifiers and combinations of linguistic features (Amjad et al., 2026; Gehrmann et al., 2019; Mitchell et al., 2023; Przystalski et al., 2026; Solaiman et al., 2019; for reviews, see Wu et al., 2025; Yang et al., 2025).')
rep('decoding settings. [CITE: primary comparative evaluation of zero-shot machine-text detectors]',
    'decoding settings (Bao et al., 2024; Dugan et al., 2024; Hans et al., 2024).')
rep('as well as the identity of the producer.',
    'as well as the identity of the producer, much as translated and non-translated texts differ in measurable distributional features (Baroni & Bernardini, 2006; Volansky et al., 2015).')
rep('for literary translation. [CITE: empirical study of machine-text detection under domain shift]',
    'for literary translation; detectors developed in one domain often lose accuracy in another (Li et al., 2024; Wang, Zhu, & Li, 2026).')
rep('It does not assess which workflow yields the best literary translation.',
    'It does not assess which workflow yields the best literary translation. Evaluations of literary translation by large language models report gains from document-level context alongside persistent errors and differences from human translation (Karpinska & Iyyer, 2023; Zhang, Zhao, & Eger, 2025). Applied evaluations in engineering settings have also paired multi-model benchmarking with interpretable analysis of model behaviour (Kastrati et al., 2025).')
rep('even when their exact text spans differ.',
    'even when their exact text spans differ. High held-out accuracy can conceal reliance on cues that fail under distribution shift (Geirhos et al., 2020; McCoy et al., 2019).')
rep("Pu Songling’s *Liaozhai Zhiyi* [CITE: source text edition for Liaozhai Zhiyi], commonly published in English as *Strange Stories from a Chinese Studio*.",
    "Pu Songling’s *Liaozhai Zhiyi*, commonly published in English as *Strange Stories from a Chinese Studio*. The Chinese source texts follow Zhang Youhe’s collated edition as printed in the bilingual Library of Chinese Classics volume (Pu, 2007).")
rep("The modern references are Zhang Qinian et al. (35 stories), Denis and Victor Mair (16), and John Minford (27); the early reference is Herbert A. Giles (22) [CITE: bibliographic sources for the English editions and translator selections].",
    "The modern references are Zhang Qingnian, Zhang Ciyun and Yang Yi (35 stories; Pu, 2007), Denis C. and Victor H. Mair (16; Pu, 1989, 2007), and John Minford (27; Pu, 2006); the early reference is Herbert A. Giles (22; Pu, 1916).")
t = t.replace('Zhang Qinian', 'Zhang Qingnian')
rep('Z1b is the mean token log-rank.', 'Z1b is the mean token log-rank (Gehrmann et al., 2019).')
rep('[CITE: original Fast-DetectGPT method]', '(Bao et al., 2024)')
rep('[CITE: Qwen model card and model report]', '(Yang et al., 2024)')
rep('[CITE: released detector model card and original detector evaluation]', '(Solaiman et al., 2019)')
rep('[CITE: RoBERTa model citation]', '(Liu et al., 2019)')
rep('[CITE: sentence-transformer model citation]', '(Reimers & Gurevych, 2019; Song et al., 2020)')
rep('10,000 bootstrap resamples of story titles', '10,000 bootstrap resamples of story titles (Efron & Tibshirani, 1993)')
rep('adjusted with the Holm procedure', 'adjusted with the Holm procedure (Holm, 1979)')
rep('Cross-translator evaluation trains on other modern human references and evaluates the designated translator;',
    'Cross-translator evaluation trains on the Zhang Qingnian et al. reference and evaluates the designated translator;')
rep('are visualised in Figure 3;', 'are visualised in Figure 2;')
assert '[CITE' not in t, re.findall(r'\[CITE[^\]]*\]', t)

s = t.index('## Declaration of generative AI use'); e = t.index('## CRediT')
t = t[:s] + ('## Declaration of generative AI use\n\n'
 'During this work the author used Claude (Anthropic), Claude Code and Codex (OpenAI) for research-design discussion, code writing and analysis execution, '
 'and used Codex, Claude and Antigravity (Google Gemini) for manuscript drafting, retrieval and verification of references, and language revision. '
 'After using these tools, the author reviewed and edited the content as needed and takes full responsibility for the content of the published article.\n\n') + t[e:]

t = re.sub(r'p = 0\.0(?![\d])', 'p < 0.001', t)
t = re.sub(r'\| 0 \| (\d+ \| \d+ \| \d+ \| )', r'| <0.001 | \1', t)
def r3(m):
    sign, num = m.group(1) or '', m.group(2)
    return sign + f'{float(num):.3f}'
t = re.sub(r'(?<![\w.])([-−]?)(\d+\.\d{4,})(?!\d)', r3, t)
t = re.sub(r'(?<![\w.])1\.0(?![\d.])', '1.000', t)
t = t.replace('−0.000', '0.000').replace('-0.000', '0.000')

rows = {}
for line in refs_md.read_text(encoding='utf-8').splitlines():
    if re.match(r'^\| R\d\d \|', line):
        c = [x.strip() for x in line.split('|')]
        url = c[3].split(' ')[0]
        rows[c[1]] = (c[2], url)
used = ['R01','R02','R03','R04','R05','R06','R07','R08','R15','R16','R17','R18','R20','R21','R22','R23','R24',
        'R26','R27','R28','R29','R31','R32','R36','R37','R41','R42','R43','R44','R45','R46']
entries = [f'{rows[k][0]} {rows[k][1]}' for k in used]
entries += [
 'Pu, S. (1916). *Strange stories from a Chinese studio* (H. A. Giles, Trans.; 3rd ed., rev.). Kelly & Walsh. https://archive.org/details/strangestoriesf01gilegoog',
 'Pu, S. (1989). *Strange tales from Make-Do Studio* (D. C. Mair & V. H. Mair, Trans.). Foreign Languages Press.',
 'Pu, S. (2006). *Strange tales from a Chinese studio* (J. Minford, Trans.). Penguin Classics.',
 'Pu, S. (2007). *Selections from Strange Tales from the Liaozhai Studio* (Vol. 1; Zhang Youhe, Ed.; Huang Youyi, Zhang Qingnian, Zhang Ciyun, Yang Yi, D. C. Mair & V. H. Mair, Trans.). Library of Chinese Classics. Foreign Languages Press. ISBN 978-7-119-05077-5.',
]
key = lambda x: re.sub(r'[^a-z0-9 ]', '', x.lower().replace('*',''))
entries.sort(key=key)
s = t.index('## References')
t = t[:s] + '## References\n\n' + '\n\n'.join(entries) + '\n'
ms.write_text(t, encoding='utf-8')

ids = sorted(rows); random.seed(20261125); pick = sorted(random.sample(ids, 10))
sc = ['# Reference spot check (seed 20261125; 10 of %d verified references)\n' % len(ids),
      'Open each link and confirm that title, authors, year and venue match.\n']
for k in pick: sc.append(f'- {k}: {rows[k][0]}  \n  {rows[k][1]}')
(root/'papers/paper1_refs/SPOT_CHECK.md').write_text('\n'.join(sc)+'\n', encoding='utf-8')
print('OK; refs', len(entries))
