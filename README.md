# liaozhai-reference-aware-detection

Data and code for:

> **How Human References Shape the Detection of Machine-translated Literature: Cross-translator Generalisation and Threshold Calibration**
> Jing Zhao and Chunmao Li. *Under review at Expert Systems with Applications.*

The repository holds the machine translations, the public-domain Giles (1916) reference translation, corpus manifests,
prompt templates, preregistration and analysis plans, all saved result files, and the code that produced them.
Every number in the paper comes from a saved result file listed below, and all tables and figures can be regenerated
from those files **without calling any model or API**.

## Repository layout

| Folder | Contents |
|---|---|
| `code/scripts/` | All analysis and generation code (Python, shell). `code/run_v6.sh`, `code/config/` (generation settings), `code/repro/environment*.txt` (package versions) |
| `code/reproduce_tables_figures.sh` | Rebuilds every table and figure from `results/` and checks the tables against `paper/tables/` |
| `code/check_no_copyrighted_text.py` | Leak check run before publication (see *Copyrighted texts*) |
| `plans/` | Preregistration and amendments, exploratory plans v2–v7, analysis-plan addendum, case-study plan, deviations, methods notes, lab notebook; `plans/COMMITS.csv` gives the commit hash and date of every version of each plan in the original (private) project history |
| `data/machine_translations/` | 1,806 machine translations: `outputs_v1.0/` (strategies S1–S3) and `outputs_v2.0/` (S4, S5, SPAR, SPAR_q50, SPAR_q90), from GPT-5.5 and DeepSeek-V4-Pro, three runs each. One folder per `model_strategy_run`, one `.txt` file per story. Each version folder has `MANIFEST.csv` (model, strategy, run, story, word and paragraph counts, SHA-256, revision metadata) and `VERSION.txt` |
| `data/giles_1916/` | The 22 cleaned Giles (1916, 3rd ed.) story texts used as human references (public domain) |
| `data/manifest/` | `MANIFEST_v1.0.csv`, `MANIFEST_v1.1.csv`, `VERSION_v1.0.txt`, `VERSION_v1.1.txt`: source, page range and SHA-256 of every corpus file (no text); `fixes_log_giles.csv`: the corrections applied to the Giles texts |
| `prompts/` | Prompt templates for S1–S3 (`prompts/`) and S4, S5, SPAR (`prompts/stage2/`), each with `MANIFEST.csv` (SHA-256, freeze date) |
| `logs/generation_log_redacted.jsonl` | One record per API call (3,609): model, strategy, story, run, step, timestamps, token counts, finish reason, prompt hash, output path and SHA-256. Prompts and responses are removed |
| `results/results_v2` … `results_v6` | Metrics, scores, predictions, bootstrap CIs and audit files of every analysis round (CSV/JSON, with summaries and diagnostic figures). Model caches and text copies are not included |
| `results/results_v7` | Supplementary analyses made in response to review (tag `v1.1-review`); see *Supplementary analyses (v7)* |
| `qc/` | Quality-control and checkpoint reports, leakage audit (`v5_leakage_audit*`), corpus OCR QC, and `leak_check_report.txt` |
| `paper/` | Formatted tables (`tables/*.csv`), figures (`figures/`), the original reproducibility map (`REPRODUCIBILITY.md`, paths relative to the private project), and `paper1_supplement.py` |

## Tables and figures

Paths below are repository paths. Scripts are in `code/scripts/`. The scripts were written for the original project layout
(`results_v5/…`, `papers/paper1/rewrite/…`); `code/reproduce_tables_figures.sh` recreates that layout in a scratch folder.

| Paper item | Result file(s) | Produced by |
|---|---|---|
| Table 1 (run times) | `results/results_v5/z12_metadata.json`, `results/results_v5/p2_metadata.json` | `explore_v5.py`, `explore_v6.py` |
| Table 3 (lengths, overlaps) | `results/results_v6/length_lexical_by_translator.csv`; `data/manifest/` | `explore_v6.py analysis` |
| Table 5 | `results/results_v5/metrics.csv` (same_reference); `results/results_v6/cross_model_true.csv` | `explore_v5.py`; `explore_v6d.py` |
| Table 6 | `results/results_v5/audit_common_sample.csv` | v5 leakage audit (`qc/v5_leakage_audit.md`) |
| Table 7 | `results/results_v5/metrics.csv`, `results/results_v5/delta_auroc.csv` (loto_*); `results/results_v6/f1_z3_metrics_loto.csv`, `results/results_v6/paired_vs_iii_loto.csv` | `explore_v5.py`; `explore_v6.py` |
| Table 8 | `results/results_v6/hybrid_ablation_loto.csv`, `results/results_v6/hybrid_coefficients_loto.csv` | `explore_v6.py analysis` |
| Table 9 A/B, Section 6.2–6.3 | `results/results_v6/f1_z3_metrics_loto.csv`, `f1_seed_spread_loto.csv`, `paired_vs_iii_loto.csv`, `operating_points_v5_scores.csv`, `operating_points_v6.csv`, `story_level_auroc_loto.csv` | `explore_v6.py f1 / f1b / final` |
| Table 10, Section 6.4 | `results/results_v6/zero_shot_calibrated_direction_loto.csv`, `z3_calibrated_direction_loto.csv`, `results/results_v6/descriptives/algorithm1_step1_direction.csv` | `explore_v6.py`; `explore_v6c.py` |
| Section 6.6 (case study) | `results/results_v6/descriptives/case_study_laoshan.csv`, `case_study_laoshan_fits.csv` | `paper1_descriptives.py` |
| Section 4.1 (Giles spacing) | `results/results_v6/descriptives/giles_spacing_counts.csv` | `paper1_descriptives.py` |
| Section 4.3 (leakage audit) | `qc/v5_leakage_audit.md`, `qc/v5_leakage_audit_splits.csv`, `qc/v5_leakage_audit_blocks.csv` | v5 audit |
| Supplementary S1–S4 | `paper/tables/tableS*.csv` (S1 also `results/results_v6/cross_strategy_hybrid_metrics.csv`, `_paired.csv`) | `paper1_tables.py`; `explore_v6e.py` |
| Fig. 1 (framework) | `paper/figures/fig1_framework.*` | `paper1_fig1.py` (no data input) |
| Fig. 2 | `paper/figures/fig2_loglik_by_reference.*` | `paper1_fig2.py` (reads `results/results_v5/z12_scores.csv`) |
| Fig. 3 | `paper/figures/fig3_feature_gaps.*` | `paper1_fig3.py` (reads `results/results_v4/V4-2_gaps.csv`) |
| Fig. 4 (screening workflow) | `paper/figures/fig4_screening_workflow.*` | `paper1_fig4.py` (no data input) |

All formatted tables: `paper/tables/` (Tables 5–10, S1–S4), written by `paper1_tables.py`.

## Supplementary analyses (v7)

Exploratory analyses added after submission in response to review, under the plan `plans/EXPLORATORY_PLAN_v7.md`
(committed before any v7 run; see `plans/COMMITS.csv`). They reuse the saved scores and corpus, call no paid API and
generate no new machine translations. Code: `code/scripts/explore_v7.py` (stages `a`, `b`, `c`, `final`; all FT-RoBERTa
fits on CPU). Summary of every result, including unfavourable ones (in Chinese): `results/results_v7/SUMMARY.md`.

| Item | Result file(s) in `results/results_v7/` |
|---|---|
| A1 translator pairs on shared stories | `A1_shared_story_pairs.csv` |
| A2 editorial triage under a review budget | `A2_triage.csv`, `A2_story_level_triage.csv` |
| A3 simple baselines (word count, sentence length, type–token ratio) | `A3_simple_baselines.csv` |
| A4 results after removing duplicate machine translations | `A4_dedup.csv` |
| A5 FT-RoBERTa fits across seeds and runs; MPS vs CPU determinism | `A5_ft_fits.csv`, `A5_reproducibility_note.md` |
| A6 Algorithm 1 Step 1 per training translator | `A6_step1_per_translator.csv` |
| B1 Hybrid on typography-normalised text | `B1_hybrid_normalised_loto.csv`, `B1_giles_sentence_counts.csv` |
| C1 FT-RoBERTa and Hybrid trained on S1–S3 only (with a CPU S1–S5 control) | `C1_train_S1_S3.csv` |
| C2 nested out-of-sample threshold calibration (6 of 12 combinations not estimable) | `C2_nested_calibration.csv` |

These analyses need the human reference texts, so like the other full analyses they run only on a rebuilt local corpus.

## Reproducing

**Environment.** Python 3.9.6 on macOS (Apple M5 Pro, PyTorch MPS; some fits on CPU, see `plans/DEVIATIONS.md`).
Exact package versions: `code/repro/environment.txt` (generation) and `code/repro/environment_v6.txt` (analyses v6–v6d).
Regenerating tables and figures needs only `matplotlib` and the Python standard library.

**Seed.** 20261124 throughout (FT-RoBERTa seed checks also 20261125 and 20261126); bootstraps use 10,000 story resamples.

**Tables and figures, no model calls:**

```bash
bash code/reproduce_tables_figures.sh            # writes ./workspace/, compares tables with paper/tables/
```

This runs `paper1_tables.py` and `paper1_fig1.py`–`paper1_fig4.py` on the saved results. All 11 tables are reproduced
byte-identically from this repository. `paper1_descriptives.py` (Sections 4.1, 4.2 and 6.6) and the full analyses
(`run_v6.sh`, `explore_v5.py`, `explore_v6*.py`) need the human reference texts and model caches, so they run only after the
local corpus has been rebuilt (below). Corpus-dependent scripts read it from `liaozhai_study/` or from the
`LIAOZHAI_STUDY` environment variable.

**Generation** (not needed to reproduce the paper; calls paid APIs) is documented by `code/config/stage1.yaml`,
`code/config/stage2.yaml`, `prompts/` and `logs/generation_log_redacted.jsonl`. API keys were never stored in the project.
The two path lines of `stage1.yaml` were changed from a home-directory path to `liaozhai_study/…` for publication, so its
SHA-256 differs from `config_sha256` in the log; nothing else in the configuration changed.

## Copyrighted texts: what is missing and how to rebuild it

Three human translations used as references are under copyright and are **not** included, nor is any file derived from them
that contains their text (caches, text chunks, prompts with filled-in examples, logs). The Chinese source text is also not included.

| Reference | Edition | Stories | Corpus |
|---|---|---|---|
| Zhang Qingnian, Zhang Ciyun & Yang Yi | *Liaozhai zhiyi xuan* (Library of Chinese Classics), Foreign Languages Press, 2007 | 35 | v1.0 `dzwk` |
| Denis C. Mair & Victor H. Mair | same Library of Chinese Classics volume, 2007 | 8 | v1.0 `dzwk` |
| Denis C. Mair & Victor H. Mair | *Strange Tales from Make-Do Studio*, Foreign Languages Press, Beijing, 1989 | 8 | v1.1 `mair1989` |
| John Minford | *Strange Tales from a Chinese Studio*, Penguin Classics, London, 2006 (ISBN 9780141928524) | 27 | v1.1 `minford` |
| Chinese source (Pu Songling) | text matching Zhang Youhe's collated edition | 43 | `source` |

To rebuild them, obtain the printed books and use `data/manifest/MANIFEST_v1.0.csv` and `MANIFEST_v1.1.csv`. Each row gives the
file name, subset (`dzwk`, `mair1989`, `minford`, `source`, `giles`), story title, translator, word or character count,
paragraph count, the bibliographic source and the page range (`来源`, `来源页码`) and the SHA-256 of the cleaned UTF-8 text.
Transcribe each story from the given pages into the file name listed, apply the cleaning described in `data/manifest/VERSION_v1.0.txt`, `VERSION_v1.1.txt`
and `qc/v11_corpus_qc.md` (OCR scripts in `code/scripts/corpus_v11/`), and check the SHA-256 against the manifest; a match
confirms an identical text. Place the result in `liaozhai_study/corpus/v1.0/` and `v1.1/`.

Strategies S4, S5 and SPAR show the model three source–human-translation example passages from the Zhang et al.
translation (`n_examples: 3` in `code/config/stage2.yaml`), inserted at run time from the local corpus. The templates in
`prompts/stage2/` contain only placeholders for these passages; the filled-in prompts are not in this repository
(see paper Section 4.2). The local PDF file names in the manifests' `来源` column were removed for publication.

**Leak check.** Before publication, `code/check_no_copyrighted_text.py` compared every text file in this repository with
the local copyrighted translations (lower-cased 8-word shingles) and the Chinese source (12-character shingles), and
scanned for API keys and tokens. Every file other than the translation texts has zero hits, and no file contains Chinese
source text or a secret. Translations of the same Chinese stories naturally share names and set phrases. The machine
translations and the Giles (1916) texts therefore share 0.5–0.8% (Giles: 0.14%) of their 8-word windows with the
copyrighted translations. The longest shared stretch in any file is 19 words, and the zero-shot strategy S1, whose model
never saw a human translation, shows the same rate as the others. These texts are published unchanged and held to a
run-length rule instead: no stretch of 20 or more consecutive words may match. The threshold was set after the first
scan had found the maximum of 19. The full statistics and the result (zero hits) are in `qc/leak_check_report.txt`.
The corpus and the shingle sets were held in memory only and are not part of the repository.

## Licences

- Code (`code/`, scripts anywhere in the repository): MIT, see `LICENSE`.
- Machine translations, results and other derived data: CC BY 4.0, see `LICENSE-DATA`.
- The Giles (1916) texts in `data/giles_1916/` are in the **public domain** (Herbert A. Giles, *Strange Stories from a
  Chinese Studio*, 3rd ed., 1916).

## Citation

Zhao, J., & Li, C. How Human References Shape the Detection of Machine-translated Literature: Cross-translator
Generalisation and Threshold Calibration. Under review at *Expert Systems with Applications*. Code and data:
https://github.com/lelezhao956-wq/liaozhai-reference-aware-detection (tag `v1.0-submission`; supplementary analyses: tag `v1.1-review`).
