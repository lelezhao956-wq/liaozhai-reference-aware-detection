import csv
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

import os
T = os.path.join(os.path.dirname(__file__), '..', 'papers', 'paper1', 'rewrite', 'tables') + '/'
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
for side in ('left_margin', 'right_margin', 'top_margin', 'bottom_margin'):
    setattr(sec, side, Cm(2.5))
for name in ('Normal', 'Heading 1', 'Heading 2', 'Title'):
    st = doc.styles[name]
    st.font.name = 'Times New Roman'
    st.element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
    st.font.color.rgb = None
    rf = st.element.rPr.rFonts
    for a in ('w:asciiTheme','w:hAnsiTheme','w:eastAsiaTheme','w:cstheme'):
        if rf.get(qn(a)) is not None: del rf.attrib[qn(a)]
doc.styles['Normal'].font.size = Pt(12)
doc.styles['Normal'].paragraph_format.line_spacing = 1.5
doc.styles['Normal'].paragraph_format.space_after = Pt(6)
for name, size in (('Title', 14), ('Heading 1', 12), ('Heading 2', 12)):
    st = doc.styles[name]; st.font.size = Pt(size); st.font.bold = True
    from docx.shared import RGBColor; st.font.color.rgb = RGBColor(0, 0, 0)
    st.paragraph_format.space_before = Pt(12); st.paragraph_format.space_after = Pt(6)


def para(text, bold_lead=None, size=None, italic=False):
    p = doc.add_paragraph()
    if bold_lead:
        r = p.add_run(bold_lead); r.bold = True
        if size: r.font.size = Pt(size)
    r = p.add_run(text); r.italic = italic
    if size: r.font.size = Pt(size)
    return p


def table(header, rows, widths=None, size=9):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = 'Table Grid'
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ''
        r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(size)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ''
            r = cells[i].paragraphs[0].add_run(str(v)); r.font.size = Pt(size)
    for row in t.rows:
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.line_spacing = 1.0; p.paragraph_format.space_after = Pt(0)
    if widths:
        t.autofit = False
        tblW = t._tbl.tblPr.find(qn('w:tblLayout'))
        from docx.oxml import OxmlElement
        lay = OxmlElement('w:tblLayout'); lay.set(qn('w:type'), 'fixed'); t._tbl.tblPr.append(lay)
        for i, w in enumerate(widths): t.columns[i].width = Cm(w)
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return t


def read(fn):
    rows = [r for r in csv.reader(open(T + fn)) if r and not r[0].startswith('#')]
    return rows[0], rows[1:]


t = doc.add_paragraph(style='Title')
t.add_run('Supplementary material for “How Human References Shape the Detection of Machine-translated Literature: '
          'Cross-translator Generalisation and Threshold Calibration”')

# ---------- Note S1
doc.add_heading('Supplementary Note S1. Analysis plans and the order in which they were committed', level=1)
para('The study began under an analysis plan committed to the project’s git repository on 24 November 2026 (commit c8849b9) '
     'and amended three times on the same day before the full generation run (2c5f6b7, bbacecd and b337385). Its primary endpoint, '
     'the AUROC of a classifier separating SPAR from S4 outputs, was not met and is reported separately. The question of the present '
     'paper was then pursued in the rounds listed in Table N1. Each round opened with a plan, committed before any of its analyses '
     'was run, that fixed the data, models, splits and decision rules; the plan files are repro/EXPLORATORY_PLAN_v*.md in the '
     'repository. All rounds are exploratory, and none was designed as a confirmatory replication of another. Round v6 was followed '
     'by four short rounds (v6b to v6e) that checked or corrected specific points; two of them, v6d and v6e, corrected errors found '
     'when the code was compared with the plans (Section 4.4 of the main text). Decision rules recorded as not met are reported in '
     'the main text.')
p = para('Table N1. Analysis rounds, commit identifiers and content.', size=11); p.runs[0].bold = True
table(['Round', 'Commit(s)', 'Date', 'Content of the plan'], [
    ['v2', 'e18840a', '24 Nov 2026', 'Embedding-only, feature-only and combined (Hybrid) detectors within the Zhang Qingnian et al. reference; length, model identity and prompting strategy examined as possible shortcuts.'],
    ['v3', '92b57fc', '24 Nov 2026', 'Transfer of Hybrid to the Giles and Mair translations; first leave-one-translator-out design.'],
    ['v4', '5b2d747; addendum 9d40420', '24 Nov 2026', 'Human references expanded to Zhang 35, Mair 16, Minford 27 and Giles 22 stories; scope without closing comments; feature-gap profiles; addendum: sensitivity to text scope.'],
    ['v5', '7fe709a; 5c5f732; 1ad9f07', '24 Nov 2026', 'Zero-shot scores, the released OpenAI-RoBERTa detector and fine-tuned RoBERTa added; three decision rules on the cross-translator protocol; implementation clarifications and staged scope.'],
    ['v6', 'e52853b', '25 Nov 2026', 'Robustness checks: LOTO training composition, length statistics, Hybrid ablation and coefficients, zero-shot direction calibration, operating points, story-level AUROC, FT-RoBERTa seeds and surface normalisation, Binoculars.'],
    ['v6b', '7076335; 8ec4607', '25–26 Nov 2026', 'Removal of the spacing around punctuation and quotation marks in all texts; fits that stalled on the MPS backend rerun on the CPU.'],
    ['v6c', '36309b3', '26 Nov 2026', 'Retrospective application of the direction condition of Algorithm 1 (Step 1) to each training translator.'],
    ['v6d', '6cdd85c', '26 Nov 2026', 'Corrected cross-model test (the v5 version had been within-model).'],
    ['v6e', '372d662', '26 Nov 2026', 'Scoring of the Hybrid cross-strategy predictions generated but left unscored in v5; no refitting.'],
], widths=[1.4, 3.2, 2.4, 9.0])

# ---------- Table S1
doc.add_heading('Supplementary Table S1. Within-model and cross-strategy results within the Zhang Qingnian et al. reference', level=1)
h, rows = read('tableS1_cross_strategy_within_model.csv')
para('Within-model rows: training and test machine translations come from the same model (the v5 “cross-model” condition, '
     'relabelled; Section 4.4). Cross-strategy rows: detectors trained on direct translations (S1) and tested on each other strategy. '
     'ΔAUROC is the paired difference from Hybrid with a 95% story-bootstrap interval, Holm-adjusted within each condition. '
     'Values in brackets are 95% story-bootstrap intervals; chance-level AUPRC equals the human share of the test set.', size=10)
table(['Condition', 'Detector', 'AUROC [95% CI]', 'AUPRC [95% CI]', 'ΔAUROC vs Hybrid [95% CI]', 'Holm p'],
      [[c.replace('->', '→'), d, a, b, (x or '').replace('-', '−') if x not in ('', '-') else '—', (p if p not in ('', '-') else '—')]
       for c, d, a, b, x, p in rows], widths=[3.4, 2.6, 2.8, 2.8, 3.4, 1.2], size=8)

# ---------- Table S2
doc.add_heading('Supplementary Table S2. Transfer from the Zhang Qingnian et al. reference to the Mair translations', level=1)
h, rows = read('tableS2_cross_translator_mair.csv')
para('Cross-translator protocol (Section 5.2): detectors trained on the Zhang Qingnian et al. reference and tested on the 16 Mair '
     'translations and the 672 machine translations of the same stories. ΔAUROC is the paired difference from Hybrid, Holm-adjusted. '
     'Chance-level AUPRC is 0.023.', size=10)
table(['Detector', 'AUROC [95% CI]', 'AUPRC [95% CI]', 'ΔAUROC vs Hybrid [95% CI]', 'Holm p', 'Human', 'Machine'],
      [[r[0], r[1], r[2], r[3].replace('-', '−') if r[3] != '-' else '—', r[4] if r[4] != '-' else '—', r[5], r[6]] for r in rows],
      widths=[2.8, 2.8, 2.8, 3.2, 1.4, 1.3, 1.5], size=8)

# ---------- Table S3
doc.add_heading('Supplementary Table S3. Composition of the leave-one-translator-out training and test sets', level=1)
h, rows = read('tableS3_loto_training_composition.csv')
para('FT-RoBERTa and Hybrid use the same training and test texts in each fold; FT-RoBERTa undersamples machine chunks to three '
     'times the number of human chunks, whereas Hybrid uses balanced class weights. Training machine texts are S1–S5 outputs '
     'of the training stories; SPAR outputs appear only in test sets.', size=10)
table(['Held-out translator', 'Training story titles', 'Training human texts', 'Training human texts by translator',
       'Training machine texts', 'Test human texts', 'Test machine texts', 'FT-RoBERTa human chunks', 'FT-RoBERTa machine chunks after 3:1 undersampling'],
      [[r[0], r[1], r[2], r[3].replace(';', '; ').replace(':', ': '), r[4], r[5], r[6], r[8], r[9]] for r in rows], size=8)

# ---------- Table S4
doc.add_heading('Supplementary Table S4. Story-level scores for the Giles translations with Giles held out', level=1)
h, rows = read('tableS4_giles_per_story.csv')
para('Leave-one-translator-out fold with Giles held out (single fits, seed 20261124). P(machine) is the predicted machine '
     'probability. “Below all” marks stories in which FT-RoBERTa gave the Giles translation a lower machine probability than every '
     'machine translation of the same story. LogLik is the mean token log-probability under Qwen2.5-1.5B (higher is more '
     'predictable). Machine statistics are computed over the distinct machine translations of each story (last column).', size=10)
table(['Story', 'Giles words', 'FT-RoBERTa P(machine), Giles', 'FT-RoBERTa min P(machine), machine', 'Below all',
       'Hybrid P(machine), Giles', 'Hybrid median P(machine), machine', 'LogLik, Giles', 'LogLik median, machine', 'Distinct machine texts'],
      [[r[0], r[1], f'{float(r[2]):.3f}', f'{float(r[3]):.3f}', 'Yes' if r[4] == 'True' else 'No', f'{float(r[5]):.3f}',
        f'{float(r[6]):.3f}', f'{float(r[7]):.3f}', f'{float(r[8]):.3f}', r[9]] for r in rows], size=8)

doc.save('papers/paper1/rewrite/submission/ESWA_Supplementary_Material.docx')
print('ok')
