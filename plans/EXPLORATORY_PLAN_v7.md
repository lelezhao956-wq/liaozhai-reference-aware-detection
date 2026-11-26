# 探索性分析计划 v7：回应 ESWA 模拟评审的补充分析（零 API 成本；探索性）

- 撰写：2026-11-26 至 27 日（马来西亚时间），以 git 提交时间为准。**本计划提交之前，不运行 scripts/explore_v7.py 的任何正式阶段**（`--smoke` 试跑除外，写入 results_v7/smoke/，不作为结果）。
- 背景：papers/paper1/rewrite/submission/review/ESWA_Mock_Review.md 的共识意见 K1（阻断性）、K2、K3 与 R1-M1、R1-M3、R2-M4、R2-m1、R3-M1、R3-m7。
- 性质：在看到 v2–v6e 全部结果之后提出，探索性、描述性；**不设新的判定标准**（C2 的 Step 3 判定只是把论文 Algorithm 1 的既有规则按 β = 0.05、0.10、0.20 逐一套用，三种都报告）。v2–v6e 的结果、判定一律不改；不删篇目，不改阈值，不挑选结果，所有结果都报告，包括不利的。
- 只读：corpus v1.0/v1.1、outputs_v1.0/v2.0、results_v2–results_v6（含其 cache）。所有新结果写入 results_v7/；含人工译文或其派生分数的缓存写入 results_v7/cache/（`.gitignore` 已排除 `*/cache/`），不进 git。
- 统一口径（与 v5/v6 相同）：文本范围、篇目、LOTO 划分与 v4–v6 相同（`explore_v6.loto_sets`）；f 越大越像人工，分类器输出取 f = 1 − p(机器)；AUROC 人工为正类；按故事 bootstrap 10,000 次，种子 20261124（`V4.boot`）；配对比较用同一组 bootstrap 重抽样，双侧经验 p 下限 1/(B+1)；同一家族内 Holm 校正。
- 代码：scripts/explore_v7.py（阶段 a、b、c、final；c 含 C1 与 C2 的全部拟合），随本计划一起提交。

## A 部分：只用已保存的分数和预测，不重新拟合

**A1 共享故事上的译者间配对比较**（R1-M1）
- 6 对译者 (A, B)，只取两人都翻译过的故事 S_AB（Zhang–Mair 8、Zhang–Minford 22、Zhang–Giles 19、Mair–Minford 12、Mair–Giles 10、Minford–Giles 15）。
- 两个测试集共用同一批机器译文（S_AB 上全部 42 篇/故事的输出）：A 的人工译文 vs 这些机器译文；B 的人工译文 vs 同一批机器译文。
- 分数：LogLik、LogRank、Fast-DetectGPT（results_v5 缓存），以及 Binoculars（results_v6/cache/z3_binoculars_by_sha.json 已覆盖全部 1,362 个不同文本，故一并计算）。方向均为论文 3.3 节的预设方向。
- 指标：AUROC_A、AUROC_B 及各自 95% 区间；ΔAUROC = AUROC_A − AUROC_B，按 S_AB 的故事配对 bootstrap 给 95% 区间与双侧 p；每个分数内对 6 对做 Holm 校正。
- 输出：results_v7/A1_shared_story_pairs.csv。

**A2 排序分诊的效用**（R3-M1、K1）
- 预测：FT-RoBERTa LOTO 留出预测——v5 原始拟合（results_v5/f1_predictions.json，`loto_*`）与 v6 原始文本三个种子（results_v6/cache/f1v6_fits.json，`raw-s*`），每次拟合分别报告。
- 单译者队列：对每个留出译者 r，队列 = r 的全部人工译文（n_h 篇）+ 从 r 的测试集机器译文中抽取的 n_m = round(n_h · π / (1 − π)) 篇，π ∈ {5%, 10%, 25%, 50%}。按故事分层抽样：把 r 的故事随机排列后循环，每轮从该故事尚未抽中的机器译文中随机取一篇。重复 1,000 次，种子 20261124。
- 排序与预算：按 p(机器) 从高到低排序（同分时随机打破），复核前 ceil(k · N) 篇（N = n_h + n_m），k ∈ {10%, 20%, 30%}。
- 每次重复记录：机器译文召回率（被复核的机器译文 / n_m）；被复核文本中人工译文的比例；人工译文被复核的比例（被复核的人工译文 / n_h）。报告均值与 2.5%、97.5% 分位数。
- 跨作品混合队列：四位译者的全部人工译文（100 篇）合在一起，n_m = round(100 · π / (1 − π))；分层单位为 (译者, 故事) 共 100 个，随机排列后循环，每轮从该故事的机器译文中抽一篇，取该译者所在折的预测。四折是不同的模型，概率尺度不同，这一队列只是近似，结果中注明。
- 故事层方法（R3-m7）：对每篇文本 x（故事 s），以 s 的其余机器译文为参照（人工译文用 s 的全部机器译文；机器译文用 s 的其余 41 篇，留一），计算 x 的 p(机器) 在参照集中的百分位（参照中 p 小于 x 的比例，同分计 0.5）。分诊规则：百分位 ≥ q 判为机器，q ∈ {5%, 10%, 25%}。报告每个 r、每次拟合的机器召回率（构造上约为 1 − q）与人工误报率，附按故事 bootstrap 的 95% 区间；另报告人工译文百分位的中位数。
- 输出：results_v7/A2_triage.csv、results_v7/A2_story_level_triage.csv。

**A3 长度与简单基线**（R2-M4）
- 三个单变量检测器：词数（正则 `[A-Za-z0-9]+(?:'[A-Za-z]+)?` 计数，不受 Giles 标点前空格影响）；平均句长（词数 / 句数，句子按 `[.!?]+` 后接空白或行尾切分，切分前先去掉标点前空白）；前 300 词的类符/形符比（与 v6 `lex_stats` 相同）。
- 协议与测试集：Table 5（same_reference 五折；v6d 真跨模型两个方向）、Table 6（cross_translator Minford、Giles，即 Table 6 所含的两位译者；限 audit 共同样本：六种方法均有分数的文本，脚本内断言与 results_v5/audit_common_sample.csv 一致）、Table 7（LOTO 四折）。
- 方向：在各协议的训练集上用人工 vs 机器（S1–S5）计算预设方向（值越大越像人工）的 AUROC，< 0.5 则翻转。五折协议每折各自定方向，再合并各折测试分数计算 AUROC；若各折方向不一致，在结果中标出。
- 指标：AUROC、95% 故事 bootstrap 区间；同时列出所用方向和训练集 AUROC。
- 输出：results_v7/A3_simple_baselines.csv。

**A4 去重后的敏感性**（R2-m1、R1）
- 对 Tables 5、6、7 的全部检测器（LogLik、LogRank、Fast-DetectGPT、OpenAI-RoBERTa、FT-RoBERTa、Hybrid；Table 7 另含 Binoculars），在每个测试集内按 SHA-256 去重机器译文，每组逐字相同的文本只保留规范顺序（故事、模型 openai→deepseek、策略 S1→S5→SPAR→SPAR_q50→SPAR_q90、运行 1→3）中的第一篇。同一 SHA 的文本分数相同，因此保留哪一篇不影响结果。人工译文不去重。
- 重算 AUROC 与 95% 区间，并给出与原值之差。Table 6 用 audit 共同样本；Table 5 跨模型行用 v6d 的预测。
- 输出：results_v7/A4_dedup.csv。

**A5 FT-RoBERTa 每次拟合的完整统计与不可复现原因**（K2）
- 拟合：v5 原始、v6 原始文本三个种子、v6 `norm`、v6b `normp`，共 6 次 × 4 位留出译者。
- 每格报告：AUROC 与 95% 区间下界；Step 2 是否通过（下界 > 0.5；另列该次拟合四位译者是否全部通过）；阈值 0.5 与校准阈值（训练译者人工译文 p(机器) 的第 95 百分位，同 Table 9 Panel B）下的误报率及按故事 bootstrap 95% 区间、机器召回率。v5 原始拟合没有保存训练人工译文的预测，其校准阈值不可计算，如实标注。
- 不可复现原因：逐项对比 v5 与 v6 的代码路径（文本读取、训练集构造与顺序、块数、欠采样与打乱随机流、种子设置位置）、设备（f1_predictions.json 与 f1v6_fits.json 的 device 字段）、库版本（repro/environment.txt 与 environment_v6.txt）。另做一项小型诊断：在 MPS 与 CPU 上各用同一种子、同一小批训练数据重复两次相同的短训练（20 个优化步），比较两次的损失序列与参数，检验设备层面的确定性。仍无法确定时写“未能确定”。
- 输出：results_v7/A5_ft_fits.csv、results_v7/A5_reproducibility_note.md。

**A6 Algorithm 1 Step 1 的逐译者 AUROC**（R1）
- 由 results_v6/descriptives/algorithm1_step1_direction.csv（v6c）的同一计算改为长表：每个留出折 × 零样本分数（LogLik、LogRank、Fast-DetectGPT、Binoculars）× 训练译者一行，列出该译者的 AUROC、所在折的 Step 1 判定。脚本内断言与 v6c 一致。
- 输出：results_v7/A6_step1_per_translator.csv。

## B 部分：Hybrid 在归一化文本上的 LOTO 重拟合（R1-M3）

- 归一化：v6 `normalise()`（norm）与 v6b `normalise_punct()`（normp），对训练与测试的全部文本（人工与机器）同样处理。**按段落分别应用、保留段落分隔**（研究者决定，计划提交前）：v6 的函数会把换行也合并为空格，而 14 个特征与 mpnet 向量按段落计算，整篇合并会引入新的版式伪影。字符层面的改动与 v6/v6b 相同。
- 在归一化文本上重新计算 14 个特征（与 v2/v4 相同的 `features.compute`）与 all-mpnet-base-v2 向量；缓存写入 results_v7/cache/（不写 results_v4）。
- LOTO 四折，训练与测试集合同 v6 第 3 项；Hybrid (iii) 及两个消融 (i) 只用向量、(ii) 只用特征，逻辑回归设置同 v2（C = 1，class_weight = balanced）。
- 报告 AUROC、AUPRC 与 95% 区间；与原始文本上同一检测器的预测做配对 ΔAUROC（原始文本 (iii) 用 results_v5/iii_predictions.json 的 `loto_*`；(i)(ii) 用缓存特征在原始文本上按 v6 第 3 项重算的预测），双侧 p，每个变体 × 检测器内对四折做 Holm 校正。另报告 Giles 文本归一化前后句数的变化（总数与中位数）。
- 输出：results_v7/B1_hybrid_normalised_loto.csv。

## C 部分：FT-RoBERTa 重拟合

- 共同设置：超参数与 v6 完全相同（RoBERTa-base e2da8e2f，3 轮，学习率 2e-5，AdamW weight_decay 0.01，batch 8，10% warmup，512-token 分块，机器块 3:1 欠采样，种子 20261124），代码路径沿用 `explore_v6.stage_f1`。**设备：CPU**（估时见下）。每次拟合记录训练人工文本数、故事数、块数、设备、用时。

**C1 只用 S1–S3 训练的敏感性**（K3）
- LOTO 四折，训练机器文本只取 S1–S3（v6 为 S1–S5），其余同 v6 原始文本种子 20261124 拟合；测试集不变（含全部策略）。
- CPU 对照拟合（研究者决定，计划提交前）：同样在 CPU 上、训练机器文本取 S1–S5 的 LOTO 四折拟合（即 v6 raw-s20261124 的 CPU 版本），用于把训练数据的影响与设备的影响分开。
- 报告：AUROC 与区间；主要配对差 ΔAUROC = S1–S3（CPU）− S1–S5（CPU 对照）；另报告与 v6 raw-s20261124（MPS）拟合的配对差，以及 CPU 对照与 v6 MPS 拟合的差（设备影响）；阈值 0.5 与 Step 3 校准阈值（训练译者人工译文 p(机器) 第 95 百分位）下的误报率及区间；按策略分列的机器召回率。
- Hybrid 同样做一遍（原始文本、LOTO、训练机器文本只取 S1–S3），与 results_v5 `loto_*` 配对比较。
- 输出：results_v7/C1_train_S1_S3.csv（含 CPU 对照拟合的行）。

**C2 嵌套的样本外阈值校准**（K1，阻断性）
- 对每个外层留出译者 r 和每位校准译者 c ≠ r（12 个组合）：训练译者为其余两位 u、v；训练故事 T = (S_u ∪ S_v) \ (S_r ∪ S_c)；训练人工文本 = u、v 在 T 上的译文；训练机器文本 = T 上的 S1–S5 输出；校准集 = c 在 S_c \ S_r 上的人工译文；阈值 τ = 校准集 p(机器) 的第 95 百分位（numpy 线性插值，对应 α = 0.05）。
- 在 r 的完整测试集（同 Table 7）上报告：AUROC 与区间、阈值 τ 下的误报率（按故事 bootstrap 区间）、机器召回率。
- 每个组合先记录训练人工文本数与故事数；**训练人工文本少于 10 篇的组合标为“不可估计”，不拟合，原样报告，不更换规则。** 按现有集合预先算得：
  | r | c | 训练故事数 | 训练人工文本 | 校准文本 | 状态 |
  |---|---|---|---|---|---|
  | Zhang | Mair | 0 | 0 | 8 | 不可估计 |
  | Zhang | Minford | 3 | 4 | 5 | 不可估计 |
  | Zhang | Giles | 5 | 8 | 3 | 不可估计 |
  | Mair | Zhang | 0 | 0 | 27 | 不可估计 |
  | Mair | Minford | 12 | 18 | 15 | 拟合 |
  | Mair | Giles | 15 | 24 | 12 | 拟合 |
  | Minford | Zhang | 3 | 4 | 13 | 不可估计 |
  | Minford | Mair | 12 | 18 | 4 | 拟合 |
  | Minford | Giles | 9 | 10 | 7 | 拟合 |
  | Giles | Zhang | 5 | 8 | 16 | 不可估计 |
  | Giles | Mair | 15 | 24 | 6 | 拟合 |
  | Giles | Minford | 9 | 10 | 12 | 拟合 |
  共 6 次拟合；Zhang 留出时三个组合都不可估计。
- 汇总：每个 r 在可估计的 c 上误报率的最大值（并注明可估计的 c 的个数）；按 β = 0.05、0.10、0.20 分别判断 Step 3 是否通过（max FA ≤ β）；Zhang 无可估计组合，Step 3 对整个检测器的判定因此无法完成，如实报告。与 v6 样本内校准（Table 9 Panel B）对照。
- 输出：results_v7/C2_nested_calibration.csv。

## 估时（2026-11-27 00:00 撰写；以 v6/v6b/v6d 日志实测为据）
- CPU 拟合用时按 v6b normp（Minford 1,276 s、Giles 1,354 s）与 v6d CPU 五折（730–814 s）推算：训练约 0.61 s/样本·轮，打分约 0.057 s/块。
- C1：S1–S3 四次拟合约 1.5 h，CPU 对照四次约 1.5 h；C2：6 次拟合约 1.1 h；C 合计约 4.1 h（< 10 h，不需切换 MPS）。A 约 0.5–1 h，B 约 0.5–1 h（特征重算为主）。

## 不做的事
- 不调用付费 API，不生成新的机器译文，不改动 results_v2–v6 与语料。
- 不加入新的检测器（García-Romero 等的翻译导向方法、对比学习检测器、字符 n-gram 分类器）；A3 只做三个单变量基线。
- 不对 C2 做 Hybrid 或零样本分数的嵌套校准；不改变 C2 的“少于 10 篇不可估计”规则。
- 不做多种子的 C1、C2 拟合；不在截断文本上重算 C1、C2。
- 不改动论文稿件（docx）。

## 运行
- 试跑：`.venv/bin/python scripts/explore_v7.py <阶段> --smoke`（写 results_v7/smoke/）。
- 正式：`caffeinate -dimsu nohup .venv/bin/python scripts/explore_v7.py c --device cpu > logs/v7_c.log 2>&1 &`（14 个任务：C1 8 次拟合、C2 6 次拟合与 6 个不可估计记录，按此顺序）；a、b 在 C 运行期间进行，final 在 C 完成后运行；日志 logs/v7_<阶段>.log。
- 偏离计划时写入 repro/DEVIATIONS.md 并单独提交。
