# Preregistration: *Odyssey* independent cross-linguistic validation

This folder holds the locked preregistration for a one-shot validation, on English translations of Homer's *Odyssey*, of the findings first made on English translations of the *Liaozhai zhiyi* (the discovery set of this repository). The files were locked on 2026-12-06, before any machine translation of the *Odyssey* was generated and before any detector was run on any *Odyssey* text. In the original private project the lock commit carries the git tag `odyssey-prereg` (release `odyssey-prereg-v1`). Amendment 1 (v1.1, same day, also before any generation or scoring) adds the sensitivity analysis H4 (a') with out-of-sample thresholds and leaves the primary analysis unchanged; it is tagged `odyssey-prereg-v1.1` (release `odyssey-prereg-v1.1`). Amendment 2 (v1.2, same day, also before any generation or scoring) changes no frozen value: it defines H4 (a) and (a') as strict and lenient bounds, adds H4 (a'') with same-translator thresholds and replaces the H4 interpretation rule; it is tagged `odyssey-prereg-v1.2` (release `odyssey-prereg-v1.2`). Zenodo version DOIs: v1 10.5281/zenodo.24880350, v1.1 10.5281/zenodo.24880716. The version history is in section 0 of the preregistration.

| File | Content |
|---|---|
| `ODYSSEY_PREREGISTRATION.md` | The preregistration (mostly in Chinese, with an English summary at the top): corpus, unit selection, generation settings, detectors and frozen thresholds, hypotheses H1–H5 with decision rules, sensitivity analyses, exclusion rules, analysis order, interpretation limits |
| `prereg_freeze_manifest.csv` | SHA-256 of every frozen file, including files that are not published here (corpus manifest, fine-tuned weights, phase prompts) |
| `units_selected_92.csv` | The 114 qualifying units with the 92 selected units marked (Greek line ranges, selection order, inclusion probability, Butler word count) |
| `units_nonadjacent_subset.csv`, `units_nonadjacent_subset_rule.json` | The non-adjacent subset used in a sensitivity analysis, with the full rule, ordering and kept/excluded lists |
| `frozen_thresholds.json` | Frozen Liaozhai thresholds for the (a) frozen-value tests (zero-shot detectors, P2, and the final F1/iii models) |
| `final_fit_summary.json` | Final Liaozhai F1 (fine-tuned RoBERTa) and iii (Hybrid) fits: training composition, hyperparameters, thresholds, weight SHA-256, reproducibility re-run |
| `frozen_thresholds_amend1.json` | Amendment 1 (v1.1): frozen out-of-sample thresholds tau' for F1 and iii, from saved Liaozhai held-out predictions, used only in the preregistered sensitivity analysis H4 (a') |
| `frozen_thresholds_amend2.json` | Amendment 2 (v1.2): frozen same-translator, story-held-out thresholds tau'' for F1 and iii (Zhang held-out predictions only), used only in the preregistered sensitivity analysis H4 (a'') |
| `prompt_MANIFEST.csv` | SHA-256 of the generation prompts (`prompts/odyssey/` in the private project) |

Not published: translation texts (raw or cleaned), the segmented corpus, and the F1/iii weights. The weights are large and were trained on copyrighted Liaozhai translations, so only their SHA-256 is given. Paths inside the preregistration refer to the private project layout.
