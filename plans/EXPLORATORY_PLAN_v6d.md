# 探索性分析计划 v6d：更正跨模型测试（零 API 成本；探索性）

- 撰写：2026-11-26（马来西亚时间），以 git 提交时间为准。**本计划与脚本提交之前，不运行 scripts/explore_v6d.py 的正式阶段**（--smoke 除外，写入 results_v6/smoke/）。
- 发现的问题：v2 计划把“跨模型迁移”定义为“只用一个模型的 S1–S5 和人工译文训练，测试**另一个**模型的全部系统和留出篇的人工译文”。v5 的实现（scripts/explore_v5.py `_conditions` 与 F1 的 cross-model 拟合）在评估时用的是**同一个**模型的机译：`cross_model_openai` = 用 GPT-5.5 训练、在 GPT-5.5 上测试；`cross_model_deepseek` 同理。FT-RoBERTa 的这两组预测只含同一模型的机译；Hybrid 的预测含两个模型的机译，但评估时只取同一模型。results_v5/metrics.csv 中这两个条件因此是“单模型训练与测试”，不是跨模型迁移。
- 处理：原 v5 数值保留不改，论文中改称“within-model”并放入补充材料；本计划补做真正的跨模型迁移。
- 性质：在看到 v2–v6c 全部结果之后进行，探索性、描述性；不设判定标准，结果不论方向如何都报告。

## 分析内容
1. 方向：GPT-5.5 → DeepSeek-V4-Pro，以及 DeepSeek-V4-Pro → GPT-5.5。篇目为 Zhang 主库 35 篇，沿用 v4/v5 的固定 5 折（config/stage2.yaml）。
2. 训练：Zhang 人工译文（非测试折） + 来源模型 S1–S5 机译（非测试折）。测试：测试折的 Zhang 人工译文 + **目标模型**的全部系统机译（S1–S5、SPAR；DeepSeek 另含 SPAR_q50、SPAR_q90）。
3. FT-RoBERTa：每个方向 5 折，共 10 次拟合；超参数与 v5/v6 相同（RoBERTa-base e2da8e2f，3 轮，学习率 2e-5，batch 8，AdamW，10% warmup，机译块 3:1 抽样，种子 20261124）；默认设备 MPS，若某次拟合超过 20 分钟无进展，停止后以 `--device cpu` 续跑并在论文中注明。
4. Hybrid：不重新拟合。results_v5/iii_predictions.json 中 `cross_model_<来源模型>` 已含目标模型机译的折外预测（训练只用来源模型），直接按上述测试集评估。
5. 零样本（LogLik、LogRank、Fast-DetectGPT）与 OpenAI-RoBERTa：不训练，按目标模型测试集计算。
6. 指标：AUROC、AUPRC（人工为正类）与 95% 篇级 bootstrap CI（10,000 次，种子 20261124）；各方法对 Hybrid 的配对 ΔAUROC 与双侧 p，在每个方向内对 5 个比较做 Holm 校正。

## 输出与时间
- results_v6/cross_model_true.csv、results_v6/cross_model_true_paired.csv；缓存 results_v6/cache/f1v6d_fits.json（含人工译文分数，不进 git）。
- 预计：10 次拟合每次约 3–5 分钟（MPS），评估约 2 分钟，合计约 35–55 分钟。
