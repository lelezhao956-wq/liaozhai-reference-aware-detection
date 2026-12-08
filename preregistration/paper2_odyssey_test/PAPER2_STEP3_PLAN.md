# 论文二第三步计划：(1)《奥德赛》独立测试 (2) 再生成类基线比较 (3) 消融实验

- 写定时间：2026-12-08（马来西亚时间）。
- 依据：`CLAUDE_CODE_PROMPT_paper2_step3.md`，SHA-256 `16c5c0f05f911194131d80af891bc20db90791d16eeeeb8bfa0c29e368c7fce4`，用户确认。
- **本计划在任何《奥德赛》A/B 打分之前写定**：
  1. 私有仓库提交并打标签 `paper2-odyssey-test-prereg`；
  2. 本计划与冻结文件复制到公开仓库 `liaozhai-reference-aware-detection/preregistration/paper2_odyssey_test/`，发布 Release `paper2-odyssey-test-prereg-v1`（Zenodo 自动生成 DOI）。
- **写定前已完成、且只限于此的工作：**
  - 任务 1A 只生成、未打分：Qwen《奥德赛》译文 552/552 已冻结，标签 `paper2-odyssey-qwen-frozen`。
  - 任务 2 的评估子集已按第 2.1 节规则抽好（`results_paper2/step3/baseline/subset.csv`），只涉及《聊斋》。
  - 没有计算任何《奥德赛》文本的算法 A 分数、B 判定或零样本分数。
  - 唯一例外是第一阶段已有的 GPT/DeepSeek/人工译文零样本分数（论文一，`results_odyssey/phase2b/scores_a.csv`），本计划只引用它们，不修改。
- **执行顺序：** 同一时间只运行一个需要加载语言模型的进程。
  1. 1A 生成（已完成）；
  2. 2A 基线调用；
  3. 1B 打分与分析；
  4. 2B；
  5. 3；
  6. 汇总。
- 输出目录：`results_paper2/step3/`。

## English summary

This plan preregisters the first independent test of paper 2's reference-aware detector on a second work, Homer's *Odyssey*. It is fixed before any Odyssey score of algorithm A or B is computed.

- **Algorithm A.** A is frozen in `frozen_A.json` as r3_d3:
  - symmetric chrF distance to the regenerated reference set of the same source unit;
  - standardised by the spread within that set.
  - Input quotes are normalised per `frozen_A_input_normalisation.json`.
  - A was selected post hoc on the Liaozhai data, so the Odyssey is its first independent test.
- **References and comparison.** The references are the 12 GPT-5.5 and DeepSeek-V4-Pro translations of each unit; 10 remain after same-run exclusion for a reference-model text. Five human translations (92 units each) are compared with 552 Qwen translations of an unseen model (primary endpoint 1) and with the reference models (endpoint 2).
- **Pass conditions** are the same as in the Liaozhai cross-model test. A passes only if all three hold:
  1. all five 95% volume-jackknife lower bounds exceed 0.5;
  2. the lowest AUROC is at least 0.75;
  3. the range of the five AUROCs is smaller than that of LogLik and of Fast-DetectGPT on the same texts.
- **Algorithm B.**
  - B1 (threshold = minimum of n calibration texts of the target translator; volume-grouped calibration; n = 3, 5, 10; 1,000 draws) holds if, at n = 10, the mean human false-positive rate over the five translators is at most 1/11 + 0.02 and the mean Qwen detection rate is at least 0.80.
  - B4 (uncertainty band of ±0.25 × IQR around B1) is judged by the B v2 criteria.
  - B0 transfer (Liaozhai 5th percentile used as is) is reported only.
- **Task 2** compares A with two regeneration baselines on a fixed 400-text Liaozhai subset, with prompts fixed here:
  - DNA-GPT-style: three DeepSeek continuations of the first half, weighted n-gram overlap;
  - RAIDAR-style: one DeepSeek rewrite, character edit-distance ratio.
  - Further comparators are LogLik, Fast-DetectGPT and F1, plus per-document cost.
- **Task 3** ablates A on the Liaozhai data, one component at a time:
  - source conditioning;
  - standardisation;
  - reference-set size;
  - single-model reference;
  - single-strategy reference;
  - representation.

---

## 1. 任务 1：冻结的 A + B 在《奥德赛》上的独立测试

### 1.1 材料

- **算法 A：** 严格按 `results_paper2/step2/frozen_A.json`（r3_d3，SHA-256 见 `frozen_A.sha256`）。
  - 距离 = (100 − 对称 chrF)/100，sacrebleu 默认参数；chrF 函数为 `scripts/paper2_step2_crossmodel._chrf`。
  - d3 = (x 到参照的平均距离 − 参照内部两两距离的均值) / 参照内部两两距离的标准差（ddof = 1）。
  - 方向：越高越像人工。
- **输入归一（主分析）：** 按 `frozen_A_input_normalisation.json` 把弯引号替换为直引号（`paper2_step2_B_v2.QMAP`），其余不变。未归一的分数作对照，并列报告。
  - 《奥德赛》冻结语料与 GPT/DeepSeek/Qwen 冻结译文在冻结时都已经过 `odyssey_p2a.normalize`（直引号）。
  - 预计归一不改变任何文本；实际改变的篇数如实报告。
- **参照集合：** 该单元的 GPT-5.5 + DeepSeek-V4-Pro 机器译文，取自 `outputs_odyssey_v1.0` 的 main 版本：S1、S3 × 3 次运行 × 2 个模型 = 12 篇。
  - **排除规则（冻结文件原文）：** 待检文本是参照内模型的译文时，去掉同一（模型, 运行）的全部参照（两种策略），并去掉内容相同的文本，剩 10 篇。人工与 Qwen 译文用全部 12 篇。
  - **《聊斋》每篇有 42 篇参照，《奥德赛》每个单元只有 12 篇（排除后 10 篇）。** 参照内部只有 66 对（10 篇时 45 对）距离，d3 分母（参照内部距离的标准差）的估计更不稳定，可能使分数尺度在单元之间波动更大。这是 A 在《奥德赛》上的一个已知不利条件，事先写明。
- **人工译文：** 5 个主分析译本：Butcher & Lang、Butler、Murray、Kline、Johnston（合并段落版）。
  - 每个译本 92 篇，来自冻结语料 `liaozhai_study/corpus/odyssey_v1.0`，main 版本。
  - Palmer 只作敏感性分析，不进入任何判定。
- **机器译文：**
  - GPT/DeepSeek：1,104 篇（参照内模型）。
  - Qwen：552 篇（未见模型，`outputs_paper2_odyssey_qwen`，标签 `paper2-odyssey-qwen-frozen`）。
    - 生成：qwen4-max，中国站，思考关闭，temperature 0.7；提示词为冻结的 `prompts/odyssey/`。
    - 冻结处理与 `outputs_odyssey_v1.0` 相同：去段号、normalize。
    - 有 1 篇的段内硬换行并入前一段，见 autonomous_decisions 第 7 条。
- **零样本对照：**
  - LogLik（Z1a）与 Fast-DetectGPT（Z2）：Qwen2.5-1.5B，MPS float16。代码为 `odyssey_score.z12` → `explore_v5.score_text`，与论文一完全相同。
  - 人工与 GPT/DeepSeek 的分数取自论文一已有的 `scores_a.csv`；Qwen 译文新打分。
  - **打分前自检：** 5 篇 GPT/DeepSeek 文本（种子 20261208 抽取）用同一代码重打，与论文一缓存的最大差须 < 5e-3。
  - Binoculars 不做。

### 1.2 主要终点与区间

1. **终点 1：人工 vs Qwen（未见模型）的各译者 AUROC。** 人工为正类，按文本计算，并列计 1/2；每位译者的 92 篇对全部 Qwen 译文。
2. **终点 2：人工 vs GPT/DeepSeek（参照内模型）的各译者 AUROC。** GPT/DeepSeek 文本的 A 分数用排除后的参照。另报 GPT、DeepSeek 分开的结果。

- **区间：** 卷级 jackknife（24 卷，逐卷剔除），logit 尺度，t(23)，双侧 95%。代码为 `odyssey_analysis.jk_auc`、`ci_from`，与论文一主方法一致。
  - AUROC = 1 时区间退化，这是已知性质，判定照常执行。
  - 终点内不做多重比较校正，与《聊斋》跨模型检验一致。

### 1.3 A 的通过条件（针对终点 1，与《聊斋》跨模型检验相同；用主分析的归一分数）

1. 5 位译者 AUROC 的 95% 下界全部 > 0.5；
2. 5 位译者中最低的 AUROC（点估计）≥ 0.75；
3. 5 位译者 AUROC 的极差（点估计）严格小于 LogLik（Z1a）的极差，也严格小于 Fast-DetectGPT（Z2）的极差。零样本极差在同一批文本上计算：相同的人工译文 vs 相同的 Qwen 译文。

**判定规则：**
- 三条同时满足，判"A 在独立作品上通过"；否则判"未通过"，并说明哪条未满足。
- 未归一分数的判定并列报告，不作主判定。
- 终点 2 只报告，不设通过条件。

### 1.4 算法 B

- **B1（主判定规则）：** 阈值 = 目标译者 n 篇校准译文 A 分数的最小值；分数 < 阈值则判为机器。
  - n ∈ {3, 5, 10}；每个（译者, n）抽 1,000 次。
  - 随机数生成器为 `numpy.random.default_rng(20261208)`，一个生成器按译者顺序依次使用：Butcher & Lang、Butler、Murray、Kline、Johnston、Palmer；每位译者内按 n = 3, 5, 10。
  - **按卷分组抽样：**
    1. 把 24 卷随机排列；
    2. 按此顺序逐卷加入"校准卷池"，直到池中该译者的译文 ≥ n 篇；
    3. 从池中随机抽 n 篇作为校准；
    4. 测试集 = 该译者不在池中各卷的全部人工译文，加上这些卷全部单元的 GPT、DeepSeek、Qwen 译文。
    - 校准与测试没有共同的卷。
  - **报告：** 人工误报率（测试人工译文被判为机器的比例），GPT、DeepSeek、Qwen 的检出率（被判为机器的比例）。取 1,000 次的均值，并报 2.5–97.5% 分位。另报误报率超过 1/(n+1) 的抽样比例。
  - **理论保证：** 在"同一译者的校准与测试人工译文可交换"的假设下，单篇测试人工译文被误判的边际概率 ≤ 1/(n+1)。按卷分组抽样使可交换性只是近似（卷内相关），这一点在报告中写明。
- **B4（三分类，不确定区间；定义与参数同冻结的 B v2）：**
  - 中心 = B1（n = 10）阈值；总宽度 w = 0.5 × 训练译者人工分数的 IQR。训练译者 = 其余 4 位主分析译者在同一次抽样的校准卷池内的人工译文，与 B v2"去掉测试故事"相对应。
  - 判定：分数 < 中心 − w/2 判为机器；分数 > 中心 + w/2 判为人工；区间内判为"需人工复核"。
  - 与 B1 共用 n = 10 的同一批抽样。
- **B0 跨作品迁移（附报，不判定）：** 阈值 = 《聊斋》4 位译者全部 100 篇人工译文归一后 A 分数的第 5 百分位（`B_v2_scores.csv` 的 score_norm）。直接用于《奥德赛》，报告 5 位译者（及 Palmer）的人工误报率和 GPT、DeepSeek、Qwen 的检出率。它检验 A 的分数尺度能否跨作品通用。
- **B 的判定（主分析为归一分数）：**
  - **B1 在独立作品上成立：** n = 10 时，5 位主分析译者人工误报率均值的平均 ≤ 1/11 + 0.02 = 0.1109，**并且** 5 位译者 Qwen 检出率均值的平均 ≥ 0.80。
  - **B4 有效（同 B v2，译者数改为 5）：** 同时满足：
    1. 5 位译者都满足：覆盖率（自动判定的比例）≥ 0.80，人工与机器（GPT+DeepSeek）分别计算；
    2. 在做出判定的文本中，5 位译者的人工误报率均值都 ≤ 0.05；
    3. 在做出判定的文本中，GPT、DeepSeek 的检出率均值都 ≥ 0.80（5 位译者都须满足）。
    - Qwen 只报告，不计入条件。
- **预设亚组：** Murray 单独报告。原因是第二阶段污染检查显示 Murray 与机器译文有特异的逐字亲近，90% 的单元被标记。报告内容：
  - Murray 的终点 1、2；
  - B1 误报率与检出率；
  - A 的通过条件在去掉 Murray（4 位译者）后的结果，只作敏感性分析，不改变主判定。
- **结果分两栏（与 B v2 相同）：**
  - "有理论保证"：B1 的边际误报界，含假设；
  - "只有实证"：A 的全部 AUROC、B4、B0 迁移、全部 Qwen 结果。

### 1.5 文件

- `results_paper2/step3/odyssey/`：
  - `A_scores.csv`：每篇的 A 分数，归一与未归一；
  - `endpoints_auroc.csv`；
  - `B_odyssey.csv`；
  - `odyssey_verdict.json`。
- 图：`fig_s3_odyssey_auroc`、`fig_s3_odyssey_B1`。
- 脚本：`scripts/paper2_step3_odyssey.py`。
  - 命令：`z12`、`scores`、`analyze`。
  - 每个命令开头检查：私有标签 `paper2-odyssey-test-prereg` 与公开 Release `paper2-odyssey-test-prereg-v1` 都已存在；冻结清单的哈希不变。

## 2. 任务 2：再生成类基线比较（只在《聊斋》上做）

### 2.1 评估子集（已按此规则抽好，`results_paper2/step3/baseline/subset.csv`，400 篇）

- **人工：** 《聊斋》全部 100 篇人工译文（Zhang 35、Mair 16、Minford 27、Giles 22）。
- **机器：** GPT、DeepSeek、Qwen 各 100 篇，按故事和策略分层。种子 20261208，`default_rng` 依次用于故事排序和各模型的运行选择。
  1. 43 个故事按种子随机排序，故事序号记为 i；
  2. 每个模型内，故事 i 第 k 次抽取（k = 0, 1, 2, …）的策略 = S[(i + k) mod |S|]，S 为该模型策略按字母序排列；若该格已无未用文本，顺延到下一个策略；
  3. 运行编号在该格未用的文本中随机取；
  4. 按轮次（先每个故事 k = 0，再 k = 1……）取满 100 篇。
- **结果：** 每个故事 2–3 篇。
  - GPT：每种策略 16–17 篇；
  - DeepSeek：每种策略 12–14 篇；
  - Qwen：S1 51 篇、S3 49 篇。

### 2.2 基线（提示词已冻结，见 `prompts/paper2_baselines/`）

调用设置：DeepSeek-V4-Pro，思考关闭，temperature 0.7，只在非高峰时段（UTC 工作日 01–04、06–10 时为高峰，期间暂停等待）。

- **DNA-GPT 式**
  - `DNA_continue.txt`，SHA-256 `89bc1265a591fe1a902caf4341b63ed5af896c63c669c44a53877335ae2421f9`。
  - **截断：** 待检译文按空白分词，取前 ⌊W/2⌋ 个词作前半（保留原文空白），其余为真实后半。
  - **调用：** 原文（《聊斋》冻结原文各段，空行分隔，不加段号）与前半一起给模型，要求续写到结尾；同一提示调用 k = 3 次。
  - **max_tokens** = min(16384, 2 × 前半的 o200k token 数 + 300)。
  - **分数：** DNA-GPT（Yang et al., 2023）的 BScore，按我们对原文公式的实现。
    - BScore = (1/K) Σ_k Σ_{n=4}^{25} f(n) · |G_n(Ω_k) ∩ G_n(S)| / (|Ω_k| · |G_n(Ω_k)|)，其中 f(n) = n log n。
    - S 为真实后半，Ω_k 为第 k 次续写；分词为小写的单词与标点，G_n 为 n-gram 集合。
    - 重合越高越像机器；人工为正类的分数 = −BScore。
- **RAIDAR 式**
  - `RAIDAR_polish.txt`，SHA-256 `dbc9641a2bd2ecf81c1f60f67d6b7c770192f2e4ce1bb3fe59ccc914c00407d6`。
  - **调用：** 让模型对待检译文全文"润色改写、不改变意思"一次。
  - **max_tokens** = min(16384, ⌈1.5 × 原文 o200k token 数⌉ + 300)。
  - **分数：** 改写前后的字符级 Levenshtein 距离 / max(两者长度)（rapidfuzz 3.9.7 `normalized_distance`）。改动越少越像机器；人工为正类的分数 = 该比例本身。
- **失败处理：**
  - 传输错误：重试 3 次（429/503 重试 6 次）；
  - 空输出：重试一次；
  - 截断（finish_reason = length）不重跑，照常计分并报告篇数；
  - 仍失败的文档在该基线下记为缺失，如实报告。
- **预算：** 上限 $10，含试跑与全部重试。先试跑 4 篇（每组第一篇）并外推，估算超限就停下问用户。调用前按最坏情况预留费用（全部输入不命中缓存 × 1.25、满额输出、按高峰价）。

### 2.3 比较（2B）

- **检测器：**
  - 算法 A：冻结 r3_d3，归一分数，取自 `B_v2_scores.csv`；
  - DNA-GPT 式；
  - RAIDAR 式；
  - LogLik、Fast-DetectGPT：论文一缓存，Qwen 取第二步缓存；
  - F1：论文一冻结最终模型。《聊斋》人工与 GPT/DeepSeek 为训练样本内，Qwen 为样本外，报告中注明。
- **指标：**
  - 人工 vs GPT/DeepSeek、人工 vs Qwen 的各译者 AUROC：只用该译者所译故事中的子集文本（故事匹配），并报全部合并的结果；
  - 区间：按故事 bootstrap，10,000 次，种子 20261208（`paper2_A_premise.Cmp/summ`）；
  - 4 位译者 AUROC 的极差与最低值。
- **配对差异（事先写定的描述性判定）：**
  - 对每个基线 b 和每位译者，计算 A − b 的 AUROC 差，配对 bootstrap，同一故事抽样。
  - 8 个差值（2 个机器组 × 4 位译者）的 95% 区间全部 > 0：判"A 优于 b"；
  - 任一区间整体 < 0：判"A 至少在一处劣于 b"；
  - 否则："无明确差异"。
- **每篇文档的检测成本：** API 调用次数、输入/输出 token、美元、顺序耗时。
  - A 的成本 = 一个故事 42 篇参照译文的全部生成调用（第一阶段账本与调用日志，含多步链的全部步骤），由同一故事的所有待检文档共享。
  - 零样本与 F1 为本地计算，无 API 费用。
- **定位说明（写入报告）：** A 利用原文；A 以参照集合自身的离散程度标准化；A 对多篇参照取分布，而不是比较单篇续写或改写。

## 3. 任务 3：消融实验（《聊斋》；零 API 成本）

- **共同设置：** 全部用冻结 A 的定义，只改变被消融的一项；输入为归一文本。
  - 测试对象：人工 vs GPT/DeepSeek（参照内，带排除规则）、人工 vs Qwen（未见模型）。
  - 文本：《聊斋》全部 100 篇人工、1,806 篇 GPT/DeepSeek、247 篇 Qwen。
- **每项报告：**
  - 各译者 AUROC（故事匹配，故事 bootstrap 10,000 次）与极差；
  - B1（n = 10）的误报率与检出率。B1 抽样同 B v2：每位留出译者按故事无放回抽 10 篇校准，1,000 次，种子 20261208。

| 编号 | 消融 | 做法 |
|---|---|---|
| X0 | 无消融（对照） | 冻结 A，即 B v2 主分析分数 |
| X1 | 去掉原文条件 | 每个故事的参照改为**其他故事**的 GPT/DeepSeek 机器译文 42 篇：每个故事用 `default_rng(20261208)` 按故事顺序抽一次，同一故事的所有待检文本共用。只保留"内容相同的文本排除"；同（模型, 运行）排除不适用，因为参照不来自同一故事 |
| X2 | 去掉标准化 | d3 改为 d1（到参照的平均距离），参照与排除不变 |
| X3 | 参照数量 | k ∈ {2, 4, 6, 10, 20, 42}，每个 k 随机抽 200 次（种子 20261208）。每次每个故事把 42 篇参照随机排序，每篇待检文本取排序中前 k 篇**符合排除规则**的参照。GPT/DeepSeek 待检文本可用参照少于 k 时用全部可用的，k = 42 即全部可用参照。**k = 2 时参照内部只有 1 对距离，标准差无定义，d3 无法计算**，因此 k = 2 报 d1 并标明，另加 k = 3 作为 d3 曲线的起点。每次抽样计算 AUROC，B1 用 50 次校准抽样（共 200 × 50），报均值与 2.5–97.5% 分位 |
| X4 | 单一模型参照 | 只用 GPT（18 篇）或只用 DeepSeek（24 篇）。排除规则不变。此时另一模型变为"参照外"，单独报告 |
| X5 | 单一策略参照 | 只用 S1 的机器译文（GPT S1 × 3 + DeepSeek S1 × 3 = 6 篇），排除规则不变 |
| X6 | 表示方式 | r1、r2、r3 × d1、d2、d3，引用前提验证与第二步已有结果（未归一输入），汇总进表；B1 用这些已有分数按同样抽样计算 |

- **X3 曲线：** 参照数量 vs AUROC 与 B1 误报率/检出率。结合任务 2 的每篇参照生成成本（第一阶段日志中每篇参照的平均费用与调用数），给出"性能–成本"权衡：k 篇参照的成本 ≈ k × 单篇参照平均成本。
- **可选，只作描述，标明"不用于任何选择"：** 在《奥德赛》上重复 X1–X3，在任务 1 的判定完成之后进行。
  - X1：其他单元的 12 篇；
  - X3：k ∈ {3, 4, 6, 10, 12}，只用于参照内模型以外的文本。
- 脚本：`scripts/paper2_step3_ablation.py`，在本计划提交之后编写。只用《聊斋》，不影响《奥德赛》预注册。

## 4. 交付

- `results_paper2/step3/STEP3_REPORT.md`（中文）。
  - **第一页：** 任务 1 判定，以及与《聊斋》的对照；任务 2 中 A 相对基线的结论；任务 3 的关键消融结论。
  - 各任务表格；图（PNG 与 PDF）。
  - 实际费用与用时 vs 估计；`autonomous_decisions.csv`；局限；给论文的英文建议表述。
- 完成后覆盖更新 `~/Desktop/eswa论文2`：新增 07、08、09 子文件夹，更新 `00_说明.md`。文件夹改名为用户在第三步运行中的指示，见 autonomous_decisions 第 5 条。
- 私有仓库提交，在 `交接liaozhai.md` 追加摘要。

## 5. 不变承诺

- 不修改 `frozen_A.json` 或《奥德赛》任何冻结内容。
- 不根据《奥德赛》结果调整算法 A、B 或判定条件。
- 若发现脚本错误：只修正实现错误，不改定义；在 `autonomous_decisions.csv` 与报告中记录修正前后的哈希与影响。
- 不输出 Kline 原文片段；公开预注册不含任何译本文本、密钥或模型权重。
