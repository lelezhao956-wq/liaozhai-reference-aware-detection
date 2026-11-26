# 探索性分析计划 v6c：Algorithm 1 第 1 步（逐译者方向条件）的回顾性应用（零成本；探索性）

- 撰写：2026-11-26（马来西亚时间），以 git 提交时间为准。**本计划与脚本提交之前，不运行 scripts/explore_v6c.py。**
- 背景：论文 1 改写稿 3.2 节的 Algorithm 1 第 1 步规定：对每位留出译者 r，在 LOTO 训练集中**逐位**训练译者分别计算零样本分数在预设方向下的 AUROC；若有的低于 0.5、有的高于 0.5，则拒绝该分数；若全部低于 0.5，则对该 r 翻转方向。v6 第 4 项实际实现的是“把训练译者合并后计算一个 AUROC”，与 Algorithm 1 不同。本计划按 Algorithm 1 的写法重算。
- 性质：在看到 v2–v6b 全部结果之后提出，探索性、描述性；不设判定标准，结果不论方向如何都报告；v2–v6b 的结果一律不改。只读取已保存的分数（results_v5/z12_scores.csv、results_v5/cache/z12_scores_by_sha.json、results_v6/cache/z3_binoculars_by_sha.json），不运行任何模型。

## 分析内容
1. 分数：LogLik（Z1a）、LogRank（Z1b）、Fast-DetectGPT（Z2）、Binoculars（Z3）。预设方向与论文 3.3 节一致：LogLik、Fast-DetectGPT 越高越像机译；LogRank 越低越像机译；Binoculars 越高越像人工。
2. 集合与 v6 `loto_sets` 相同：训练集 = 非目标译者在目标译者未译篇目上的人工译文 + 这些篇目的 S1–S5 机译；测试集 = 目标译者的人工译文 + 其篇目的全部机译。
3. 对每位留出译者 r、每个分数：对训练集中每位译者 t 单独计算 AUROC（t 的人工译文对同篇目的 S1–S5 机译，人工为正类）；按第 1 步规则得出“拒绝 / 保持预设方向 / 翻转”。
4. 未被拒绝的情形：用所定方向在测试集上计算 AUROC，以篇为单位 bootstrap 10,000 次（种子 20261124）给出 95% CI；被拒绝的情形同样报告测试 AUROC（按预设方向），注明“按规则已拒绝”，以便与 v6 的合并做法比较。
5. 核对：按预设方向重算的 LOTO 测试 AUROC 须与 results_v5/metrics.csv（Z1a–Z2）和 results_v6/f1_z3_metrics_loto.csv（Z3）一致（差 < 1e-9），否则停止并报告。

## 输出
- results_v6/descriptives/algorithm1_step1_direction.csv（逐 r × 分数 × 训练译者的 AUROC、规则结果、测试 AUROC 与 CI）。
- 预计运行时间：< 5 分钟（纯 numpy；沙箱 CPU）。
