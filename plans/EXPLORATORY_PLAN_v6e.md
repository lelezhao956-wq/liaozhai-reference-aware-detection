# 探索性分析计划 v6e：补算 Hybrid 的跨策略结果（零 API 成本；不重新拟合；探索性）

- 撰写：2026-11-26（马来西亚时间），以 git 提交时间为准。**本计划与脚本提交之前，不运行 scripts/explore_v6e.py。**
- 发现的问题：scripts/explore_v5.py 的 iii_predictions() 已为跨策略协议生成 Hybrid 的折外预测（只用 Zhang 人工译文与 S1 机译训练，5 折），保存在 results_v5/iii_predictions.json 的键 `strategy` 下；但 compare() 的 `_prediction_for` 把 `cross_strategy_*` 条件映射到键 `cross_strategy`，与 `strategy` 不一致，因此 results_v5/metrics.csv 与 delta_auroc.csv 中缺少 Hybrid 的跨策略结果，也缺少各方法对 Hybrid 的配对比较。FT-RoBERTa 与零样本方法的跨策略结果不受影响。
- 处理：原 v5 文件不改；按 v5 原定口径补算，结果写入 results_v6。
- 性质：在看到 v2–v6d 全部结果之后进行，描述性；不设判定标准，结果不论方向如何都报告。

## 分析内容
1. 条件：results_v5 中的 7 个 cross_strategy 条件（S2、S3、S4、S5、SPAR、SPAR_q50、SPAR_q90），测试集与 v5 完全相同（Zhang 35 篇人工译文 + 该策略机译）。
2. Hybrid：直接读取 results_v5/iii_predictions.json 的 `strategy` 预测（P(人工)），不重新拟合。
3. 指标：AUROC、AUPRC 与 95% 篇级 bootstrap CI（10,000 次，种子 20261124），调用 v4/v5 的 metrics_ci，与其他表口径一致。
4. 配对比较：LogLik、LogRank、Fast-DetectGPT、OpenAI-RoBERTa、FT-RoBERTa 各自对 Hybrid 的 ΔAUROC、95% CI 与双侧 p；每个条件内对这 5 个比较做 Holm 校正（与 v5 compare() 相同的代码路径）。
5. 一致性检查：其余 5 种方法在这 7 个条件上的 AUROC 必须与 results_v5/metrics.csv 一致（差 < 1e-9），否则停止并记录。

## 输出与时间
- results_v6/cross_strategy_hybrid_metrics.csv、results_v6/cross_strategy_hybrid_paired.csv。
- 不运行任何模型；预计 3–8 分钟（主要是 bootstrap）。
