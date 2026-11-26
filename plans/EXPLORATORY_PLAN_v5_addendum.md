# v5 Plan Addendum 1 — implementation clarifications

Date: 2026-11-24. This addendum is committed before implementation and before any v5 scoring.

1. **F1 warmup.** The committed v5 plan fixes AdamW, learning rate 2e-5, batch size 8, three epochs, seed 20261124, and says no warmup. The implementation request now specifies 10% linear warmup. This is a small optimizer-schedule deviation made explicit here; all other F1 hyperparameters and training/test partitions remain fixed. Smoke mode is infrastructure-only and uses two training steps at most; it is excluded from analysis and deleted.
2. **F1 score polarity.** Preserve the plan's evaluation convention (human is the positive class) by storing machine-class probability as requested and using `P(human)=1-P(machine)` for AUROC/AUPRC and paired comparisons. Thus planned prevalence and interpretation remain unchanged.
3. **Zero-shot score polarity.** Store raw scores and human-oriented scores. For machine-oriented comparisons use mean log likelihood and Fast-DetectGPT criterion as machine-likeness (higher = more machine-like), and negate mean log-rank so all comparison scores have a consistent machine-positive direction; record both forms. Z3 uses the planned Binoculars ratio, where lower values indicate more machine-like.
4. **Smoke test.** `--smoke` runs the full eight-stage code path on two human and two machine records in a temporary directory on CPU. F1 is limited to one optimizer step. These values are validation-only and never enter `results_v5/` or git.

No confirmatory or exploratory study results are produced by these implementation clarifications.
