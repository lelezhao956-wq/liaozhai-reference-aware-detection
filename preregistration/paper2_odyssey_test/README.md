# Preregistration: paper 2 (reference-aware detection), independent test on the *Odyssey*

This folder preregisters the first independent test of **paper 2** of this project, a reference-aware detector of machine translation. It is **not** the paper-1 *Odyssey* preregistration in `preregistration/odyssey/`, which tested the paper-1 detectors (H1–H5) and is complete. The two share only the frozen *Odyssey* corpus and the frozen GPT-5.5 / DeepSeek-V4-Pro *Odyssey* translations.

The files were locked on 2026-12-08 (Malaysia time). That was before any *Odyssey* score of algorithm A or algorithm B was computed and before any zero-shot score of the new Qwen *Odyssey* translations. The Qwen translations had already been generated and frozen, but not scored.

In the private project, the lock commit carries the git tag `paper2-odyssey-test-prereg`. This folder is published as release `paper2-odyssey-test-prereg-v1`, a new version of the same Zenodo record. The analysis script refuses to compute any *Odyssey* A/B score unless both the private tag and this public release exist.

**What is tested**
- **Algorithm A** is frozen in `frozen_A.json`. It was selected post hoc on the *Liaozhai* data, so the *Odyssey* is its first independent test. It scores a translation by its symmetric chrF distance to translations regenerated from the same source text by reference models (GPT-5.5 and DeepSeek-V4-Pro), standardised by the spread within that reference set.
- **Comparisons.** Five human translations (92 units each) are compared with:
  - translations by an unseen model (Qwen, `qwen4-max`): primary endpoint 1, with pass conditions;
  - translations by the reference models: endpoint 2.
- **Algorithm B** is a family of decision rules on the A score. B1 uses a calibration minimum from n texts of the target translator; B4 adds an uncertainty band. Both are judged by the preregistered criteria. B0 (cross-work transfer of the *Liaozhai* threshold) is reported only.

| File | Content |
|---|---|
| `PAPER2_STEP3_PLAN.md` | The plan (Chinese, with an English summary at the top). Section 1 is the *Odyssey* test: materials, reference sets, exclusion rules, endpoints, volume-jackknife intervals, pass conditions for A, B1/B4/B0 definitions and decision rules, the Murray subgroup, and reporting. Sections 2–3 (*Liaozhai* baselines and ablations) are included for completeness. |
| `frozen_A.json`, `frozen_A.sha256` | Frozen algorithm A (candidate r3_d3) and its SHA-256 |
| `frozen_A_input_normalisation.json` | Frozen input normalisation of A (quote characters only) |
| `B_definitions_odyssey.json` | B1, B4 and B0-transfer definitions, parameters (n, draws, seed, volume grouping, band width) and decision rules |
| `prereg_sha256.json` | SHA-256 of the analysis, scoring and generation scripts, configs, prompts, frozen manifests and the plan at the time of locking |

**Not published:** any translation text (human or machine), any excerpt of the Kline translation, API keys, and model weights. Paths inside the plan refer to the private project layout.
