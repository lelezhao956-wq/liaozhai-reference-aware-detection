# 预注册（最终版）：《奥德赛》独立跨语言验证语料（independent cross-linguistic validation corpus）

> **状态：最终版 v1.2（修订 2），已锁定。** v1 带标签 `odyssey-prereg`，Release `odyssey-prereg-v1`，DOI 10.5281/zenodo.24880350；v1.1 带标签 `odyssey-prereg-v1.1`，Release `odyssey-prereg-v1.1`，DOI 10.5281/zenodo.24880716；v1.2 带标签 `odyssey-prereg-v1.2`，Release `odyssey-prereg-v1.2`。总 DOI（concept DOI）待查。v1、v1.1 与 v1.2 都在任何《奥德赛》机器译文生成和任何《奥德赛》打分之前锁定；此后的修订只以新版本号、新标签进行。**原 v1 说明：** 本文件在任何《奥德赛》机器译文生成和任何《奥德赛》检测之前定稿；锁定提交带 git 标签 `odyssey-prereg`，SHA-256 记入 `results_odyssey/prereg_freeze_manifest.csv`，并复制到公开仓库 `liaozhai-reference-aware-detection/preregistration/odyssey/`（GitHub + Zenodo，Release `odyssey-prereg-v1`）。草案历史版本在 `archive/ODYSSEY_PREREGISTRATION_DRAFT.md`。锁定后的任何改动都记入 `repro/DEVIATIONS.md`，不改本文件。
> 本研究中，《聊斋志异》英译是**发现集**（discovery set）；《奥德赛》英译是 **independent cross-linguistic validation corpus**：检测器、超参数、阈值（或阈值校准规则）与判定标准全部在看到任何《奥德赛》检测结果之前写定。

## English summary

This draft preregisters a one-shot validation, on Homer's *Odyssey*, of findings first made on English translations of the *Liaozhai zhiyi* (Liaozhai, discovery set). The corpus consists of six human English translations: Butcher & Lang 1879, Palmer 1891, Butler 1900, Murray 1919, Kline 2004 and Johnston 2006 (the merged-paragraph version is the primary text). Palmer failed the preregistered OCR check (7.47 substantive errors per 1,000 words against a limit of 3) and is therefore used only in sensitivity analyses; the primary analysis uses five translations. It also contains the Greek text, Perseus/Murray 1919. The texts are divided into 92 narrative units drawn from all 24 books, at most 4 per book, selected with seed 20261206 from 114 qualifying units. Machine translations will be produced by GPT-5.5 (Batch, reasoning none) and DeepSeek-V4-Pro (thinking disabled, off-peak), under strategies S1 and S3, with 3 runs per condition. The total generation budget is capped at USD 38.

Seven detectors from the Liaozhai study are evaluated in two strictly separated ways:
- **(a) frozen values.** Liaozhai models, directions and thresholds are applied unchanged. For the two supervised detectors (FT-RoBERTa, Hybrid) a final model was fitted on all Liaozhai data (100 human translations by four translators + 1,290 S1–S5 machine translations; seed 20261124; CPU) before any Odyssey text was scored; weights are hashed and the primary threshold is the 95th percentile of training-human p(machine).
- **(b) frozen procedure.** Within the Odyssey, the five validation schemes are rerun with the Liaozhai hyperparameters, training procedure and threshold-calibration rules. The same-reference scheme is run with each of the five primary translations as reference; the cross-model, cross-strategy and cross-translator schemes use Murray as reference (Kline as a sensitivity alternative).

Confirmatory hypotheses H1–H4 concern four questions:
- whether supervised detectors reach a high AUROC within one reference translator;
- whether the direction of zero-shot scores reverses when the human reference changes;
- how detectors perform under leave-one-translator-out;
- whether frozen thresholds lose false-alarm control.

H5 is narrowed to one question: whether, among the five primary translations, between-translator differences in human-text scores can be explained by publication period (historical vs modern, split at 1950, fixed in advance) alone. The modern group has only two translations; a leave-one-translation-out sensitivity analysis is preregistered.

The data have a nested structure: 24 books, 92 units, and 17 texts per unit in the primary analysis (5 human + 12 machine; Palmer adds an 18th in sensitivity analyses). All intervals are therefore computed at the book (cluster) level. The primary interval method was chosen, before any Odyssey score existed, by a preregistered rule applied to a coverage simulation on Liaozhai scores: a volume-level jackknife on the logit scale with t(23) intervals; this supersedes the volume-level bootstrap named in the earlier prompt (§6.5), which is reported alongside as a sensitivity analysis. Holm correction is applied within each hypothesis family.

Conclusions apply only to these six translations and 92 units. The contamination checks are risk assessments; they cannot show that a model has not seen a translation.

---

## 0. 版本记录

| 日期（MYT） | 版本 | 说明 |
|---|---|---|
| 2026-12-06 08:38 | **v1.2（修订 2，锁定）** | **在任何《奥德赛》机器译文生成与任何《奥德赛》打分之前提出并完成。不改变任何已冻结的数值**（(ii)、τ′ 以及其余阈值不变）。依据 `CLAUDE_CODE_PROMPT_v8_odyssey_prereg_amend2.md`（SHA-256 e9a751873937c4ab47c3ae60ad0b69fc84a1b58e5ff12f1226bdf3b5e509f9cc，与用户给出的值一致）。**Zenodo DOI（版本专属）：** v1（`odyssey-prereg-v1`，"Odyssey preregistration v1 (locked 2026-12-06)"）为 10.5281/zenodo.24880350；v1.1（`odyssey-prereg-v1.1`，amendment 1）为 10.5281/zenodo.24880716；总 DOI 在存档页上没有显示，记为待查。**修订理由：** 修订 1 的 τ′ 取自全部折外人工译文，其中 Giles 的预测多数来自训练时没见过 Giles 的拟合，因此 τ′ 混入了换译者带来的偏移，偏宽松。H4 (a) 的阈值来自样本内，偏严；H4 (a′) 的阈值混入了换译者偏移，偏松。两者都不能单独解释为"真实的阈值表现"。**修订内容：** (1) 把 (a) 与 (a′) 明确定义为上下两个界；(2) 新增 H4 (a″)，阈值为同译者、篇目留出的 τ″（F1 0.20938，iii 0.57335；`results_odyssey/frozen/frozen_thresholds_amend2.json`），作为第三个敏感性分析；(3) 用"界"的写法统一替换 H4 (a′) 的解释规则（见 H4）。**被替换的修订 1 原文（H4 (a′) 解释规则）：**"若 H4 (a) 支持而 H4 (a′) 不支持，结论只能写为"阈值失效至少部分来自样本内校准"，不得写成"阈值迁移普遍失效"。若两者都支持，可写为"在样本外阈值下误报失控依然存在"。若 H4 (a) 不支持，H4 (a′) 只作报告。" 其余内容不变。 |
| 2026-12-06 08:32–08:37 | **v1.1（修订 1，锁定）** | **在任何《奥德赛》机器译文生成与任何《奥德赛》打分之前提出并完成。** 依据 `CLAUDE_CODE_PROMPT_v8_odyssey_prereg_amend1.md`（SHA-256 e471a5efb790ef26f67478f5c6e677a0f3ff3b7457b848d9c63642758f6cebd4，与用户给出的值一致）。**修订理由：** F1 的 (a) 类主阈值 (ii) 是在最终模型自己的训练集上算出的样本内数值（p(机器) > 0.00795）。最终模型几乎完全分开了训练集，因此这个阈值会系统性地偏严，H4 (a) 中 F1 的人工误报率可能因此被人为抬高。如不加处理，审稿人可以把 H4 (a) 的"支持"解释为样本内校准的产物。**修订内容：** (1) 不改主判定：H4 (a) 的主阈值仍为已锁定的 (ii)，与《聊斋》论文 v6 规则一致。(2) 新增预注册的敏感性分析 H4 (a′)，阈值为样本外阈值 τ′；τ′ 已在本修订中计算并冻结（`results_odyssey/frozen/frozen_thresholds_amend1.json`；见第 4 节、H4 (a′)）。(3) (b) 类不新增拟合，在局限中写明 (b) 类阈值同样是在训练集内校准的。(4) 局限中补充：《聊斋》论文中"按训练译者校准的阈值误报失控"的结论，同样可能部分受样本内校准影响，本研究用 H4 (a′) 检验这一点。v1 的其余内容不变。 |
| 2026-12-06 | **最终版 v1（锁定）** | 依据 `CLAUDE_CODE_PROMPT_v8_odyssey_phase2a_final.md`（SHA-256 ee8b82e774507488b0559fa01e3580b929010d661b6f7b6695ecac883155e388，与用户给出的值一致；记入 `results_odyssey/phase2a/run_provenance.json`）落实用户决定 1–10（见下方"用户决定（最终版）"）；记录 Palmer 7 段复核结果（用户人工抽看 2 段 + 用户委托的独立 AI 复核 7 段，一致率 7/7，判定不变），删除草案中全部待决标记；冻结前按用户指示把 H5 软件改回 R + lme4/lmerTest（R 4.6.2、lme4 2.1.0、lmerTest 3.2.1；statsmodels 降为备选），消除模糊措辞，完成 F1/iii 最终拟合与冻结，然后锁定。 |
| 2026-12-06 02:06 | 补充指令 | 收到 `CLAUDE_CODE_PROMPT_v8_odyssey_phase2a_addendum.md`（夜间无人值守规则；SHA-256 1cf621e98c632bf42a36a2031ee751846ebb3955c25e22d5ec6b97d020a2d444，与用户给出的值一致；记入 run_provenance.json）。此后的自行决定见 `results_odyssey/phase2a/night_decisions.csv` 与 PHASE2A_REPORT.md"夜间自动决定"表。 |
| 2026-12-06 | 草案 d1 | 依据 `CLAUDE_CODE_PROMPT_v8_odyssey_phase2a.md`（SHA-256 3a7d04595f87b8bf868ad89b805613a33342bb8ed144c9b4c47a8b057bf4cdd3；大小与修改时间见 `results_odyssey/phase2a/run_provenance.json`）起草。 |

**在任何机器译文生成和任何检测之前作出的决定（用户已确认，commit 67b051e，`repro/DEVIATIONS.md`"v8 第二阶段决定"）：**
1. 正式样本：24 卷、每卷上限 4 个、共 92 个单元（第一阶段报告推荐的是 20 × 4）。
2. 预算上限：OpenAI 由 $25 调为 **$30**，DeepSeek **$8**，生成阶段总上限 **$38**（含全部重试）。理由：覆盖全部 24 卷以避免选卷偏差。调整发生在任何生成和检测之前。
3. 同卷相邻单元保留（另设互不相邻子集的敏感性分析，见 6A.3）。
4. Johnston 合并段落版为主分析；分行版为敏感性分析。
5. Palmer 保留在主分析中，前提是通过第 2.6 节的 OCR 人工核查。→ **核查结果（2026-12-06，规则先于核查提交，commit bc368dd）：每千词实质性错误 7.47 处（23 / 3,081 词；段落级 bootstrap 95% 区间 3.90–11.97）> 3，Palmer 按规则自动降为敏感性分析；主分析为 5 个译本。**（`results_odyssey/phase2a/palmer_ocr_check.md`。7 段复核已在锁定前完成：用户人工抽看 2 段，用户委托的独立 AI 复核 7 段，一致率 7/7，判定不变；见最终版用户决定第 7 条。）
6. 进入第二阶段。

**用户决定（最终版；2026-12-06，在任何《奥德赛》机器译文生成和任何《奥德赛》检测之前作出；依据 `CLAUDE_CODE_PROMPT_v8_odyssey_phase2a_final.md` 第 1 节）：**
1. **F1 与 iii 的 (a) 类冻结。** 按草案第 10 节第 1 条的规格，在《聊斋》全部数据上拟合最终模型，然后冻结：
   - 训练数据：4 位译者的全部人工译文（100 篇），加 S1–S5 机器译文（1,290 篇）。
   - 设置：v5/v6 超参数，种子 20261124，CPU。
   - 阈值两种都报告：(i) 默认 0.5；(ii) 训练集人工译文 p(机器) 的第 95 百分位数。**主判定用 (ii)。**
   - 训练只用《聊斋》数据。
   - 拟合已在 2B 之前完成（见 4、6A.6）。因此 F1 与 iii 的 (a) 类结果为**确认性结果**；草案中"在冻结之前只作探索性报告"的规定随之失效。
2. **区间主方法：** 采用卷级 jackknife（logit 尺度，t 分布，自由度 23）。它由覆盖率模拟按预设规则选出。卷级 bootstrap 并列报告，作为敏感性分析。
   - 主提示词第 6.5 节写的是"卷级 bootstrap"，这一写法已由第 6A.1 节预设的选择规则取代。选择发生在任何《奥德赛》分数产生之前。
   - 覆盖率模拟本身的蒙特卡罗误差与模拟次数见 6A.1。
   - 模拟基于《聊斋》的数据结构，不能保证《奥德赛》的分布与之相同。
3. **(b) 类的参照译者：**
   - 同参照五折方案对全部 5 个主分析译本逐一进行，与《聊斋》论文 RQ1 报告全部参照的做法一致。H1 (b) 对每个参照分别检验（F1、iii 各 5 个，共 10 个），家族内 Holm 校正，报告满足判定的参照数。
   - 跨模型、跨策略、跨译者三种方案的参照译者用 **Murray**，不用 Butler。理由：Butler 用拉丁式人名，在同参照方案中会使检测过于容易，在跨译者方案中又会使迁移过于困难，两者都偏向支持假设，不够保守。Murray 用希腊名，贴近原文，授权为 CC BY-SA。
   - 备选参照为 Kline，只用于敏感性分析。
4. **零样本与 P2 的 (a) 类阈值：** 取《聊斋》100 篇人工译文 f 的第 5 百分位数，即在《聊斋》上的名义人工误报率为 5%。数值以 `frozen_thresholds.json` 为准。**这是 Claude Code 补充、经用户确认的规则。**
5. **提示词：** 保持 v1.0 原文，除源语言和作品名之外逐字不改（包括 "story" 等《聊斋》措辞），以保证两部作品的生成条件可比。见第 9 节局限。
6. **H5 的统计软件：** R + lme4 + lmerTest。用户在冻结前用 CRAN 官方安装包装好了 R 4.6.2（arm64），版本为 R 4.6.2、lme4 2.1.0、lmerTest 3.2.1，过程见 `repro/environment.txt`。statsmodels 降为备选。（此前因本机没有 Homebrew 曾改用 statsmodels；冻结前用户装好 R，已改回 R。）
7. **Palmer：** 维持自动判定，只用于敏感性分析，主分析用 5 个译本。段落恢复规则不改，因为 Palmer 不进入主分析（见第 9 节局限）。复核原定在 2B 期间完成，实际已在锁定前完成，结果只确认或修正分类说明，不改变 Palmer 的地位。
   - **复核结果（2026-12-06，锁定前）**：如实记录为"用户人工抽看 2 段 + 用户委托的独立 AI 复核 7 段"。
     - 用户本人对照扫描页抽看了 od06_03（Phaeacians、Alcinoüs 两类专名错误）和 od04_02（oift → our），确认属实；
     - 7 段由用户委托的另一个 Claude 实例对照扫描页逐段核对：计入判定的 20 处错误全部确认；2 处争议条目同意初查分类（`sear*` 计入，开引号读成 "u t" 不计入）；逐段一致率 7/7。
     - 判定不变：每千词 7.47 处 > 3。详见 `results_odyssey/phase2a/palmer_ocr_check.md` 第 4 节。
8. **PHASE2A_REPORT.md 第 9 节的 12 个 Claude 补充细节：**
   - 第 1、2、3、5、6、7、8、9、10、12 条照准。
   - 第 4 条（参照译者）按上面第 3 点修改；卷组划分 1–5 / 6–10 / 11–15 / 16–20 / 21–24 不变。
   - 第 11 条照准，另补充：F1 与 LogLik 以外检测器的 H5 型分析只作探索性报告。
9. **H5 补充：**
   - 加入"逐一剔除译本"的敏感性分析，5 个译本各剔除一次。
   - 1950 年分界是预先指定的操作性分界，不是从数据中选出的切点。
   - 现代组只有 2 个译本，结果容易受单个译本左右。
10. **不相邻子集：** 以下内容已存档，见 `results_odyssey/phase2a/units_nonadjacent_subset_rule.json`：原始排序、完整规则、并列处理方式、保留与排除名单（55 个保留，37 个排除）、脚本版本（commit bc368dd）。按冻结规则重算后，结果与冻结文件逐行一致。

**锁定时由 Claude Code 补充的细节（落实上述决定时必须写定；2026-12-06 锁定前已经用户全部确认）：**
1. H5 中 F1 的人工译文分数取自 (a) 类冻结的《聊斋》最终模型。
2. H1 (a) 与 H3 (a) 采用与 (b) 相同的判定规则，单独成族、单独报告。
3. 打分与拟合的设备规则（6A.6"设备"）。F1 (b) 类拟合沿用用户决定第 1 条的 8 小时规则：按单元词数估算，CPU 总时长为 90–130 小时，超过 8 小时，因此**确定用 MPS**。按决定第 1 条的要求，选定一次拟合在 MPS 上复跑，检验可复现性。用户已确认。
4. H4 的家族由"检测器 × 6 译者"更正为"检测器 × 5 个主分析译者"。原写法是 Palmer 降级前的遗留。

**第二阶段 A 中发现并修正的第一阶段清洗问题（修正发生在任何检测之前，记录于 `repro/DEVIATIONS.md`）：** Kline 每卷前的目录页（23 页）残留在正文中；Palmer 1 个 OCR 误读的页眉未去除；Johnston 末尾的平面图说明与 1 个缺左括号的希腊文行号未去除；Perseus Murray 英译 2 处里程碑行号笔误（第 6 卷 320 重复 → 325；第 16 卷 580 → 280）。修正后重新对齐；单元边界与希腊文行号区间不变，原 112 个合格单元全部仍合格，另有 2 个单元（od08_06、od24_05）变为合格。按补充指令第二节第 3 条，用同一种子与同一算法在 114 个合格单元上重跑抽样（`selection_diff.csv`）：仍为 92 个单元、24 卷；唯一变化是第 24 卷 od24_05 入选、od24_02 落选，其余 23 卷不变。

---

## 1. 研究问题与范围

在《聊斋》上观察到：检测器的结论与阈值依赖于作为"人工"参照的人类译者。第二阶段检验这些结论能否在一部独立作品、独立源语言（古希腊语）和独立的 6 个人类英译本上重现。**结论只适用于主分析的 5 个译本（Palmer 只用于敏感性分析，见 2.6）和 92 个单元**（见第 9 节）。

## 2. 语料

### 2.1 人类译本与原文

原始文件（只读）：`~/Desktop/奥德赛语料/`（`SOURCES.csv` 记录来源 URL、访问时间、SHA-256）。授权逐字摘录与判断：`results_odyssey/phase1/license_audit.csv`。

| 译本 | 年份（英文初版） | 形式 | 原始文件 SHA-256 | 授权 |
|---|---|---|---|---|
| S. H. Butcher & A. Lang | 1879 | 散文 | 70be81a793e8c991a2711ac1c98b2bcd1ed5abcfa1d2e0ca60a2ed7ba4e16360 | 公版（Project Gutenberg #1728） |
| G. H. Palmer | 1891 | 散文（OCR） | 4abead2f70af605c5695d9f1b837ced1dc6afb20c5e5c8e7b3d80139f347d850 | 公版（Internet Archive afe7870.0001.001.umich.edu） |
| Samuel Butler | 1900 | 散文 | cf63c3782cf1310afb873a23b99cd1bf9ff9484968e7f09c9a49031ed22efa4e | 公版（Project Gutenberg #1727） |
| A. T. Murray | 1919 | 散文 | eb22422f3039ad0c3adb59091c1867063160b8a692eecaea25f3e292532b8e89 | CC BY-SA（Perseus canonical-greekLit eng3，commit cc8a039） |
| A. S. Kline | 2004 | 散文 | 01361dcd2b795d22840feac4eb7d64c6cefcde4242aeaadd20a0bda44d4ddac9 | 非商业复制与研究使用允许；公开发布派生文本不明确（许可邮件草稿未发送） |
| Ian Johnston | 2006（网络修订版，初次网络发布 2002） | 分行诗体 | 066f97ca39e9b84a65219a7537edaa5b2d76faef114152f797974d877e272d81 | CC BY 4.0 |
| 希腊原文（Murray 1919 Loeb） | 1919 | 诗 | 7b13c553363bed18c86c5db3e350b9482b0ec5cab1ecf9f4d6de8438d6d96f6a | CC BY-SA（Perseus grc2，URN urn:cts:greekLit:tlg0012.tlg002.perseus-grc2，commit cc8a039fd0cecbf2d03738b8bf013f0335595303） |

### 2.2 清洗规则

见 `results_odyssey/phase1/cleaning_log.csv`（每项操作、规则、次数）与 `scripts/odyssey_p1.py`（clean）。要点：去除页眉页脚、页码、注释与注释标记、卷首提要、编者按、目录页、索引、插图说明；Kline 首字下沉字母按字形图片恢复；Palmer 断词连字符合并、OCR 标点空格规范化、段落按空行规则恢复（规则见 cleaning_log）。Palmer 的 OCR 错字**不改正**（由 2.6 的核查判定其能否进入主分析）。

### 2.3 92 个单元的选择

- 候选单元（第一阶段规则，`repro/ODYSSEY_PHASE1_PLAN.md` 第 6 节）：以 Murray Perseus card 为基本块，按 Butler 词数累加成 600–2,500 词的单元，不跨卷；合格单元 = 6 个译本的对齐覆盖率均 ≥ 0.85。
- 输入：第二阶段 A 清洗修正后的 114 个合格单元（`results_odyssey/phase1/units_candidates.csv`；修正前第一阶段提交的 112 个合格单元见 `units_candidates_phase1_committed.csv`，SHA-256 3a84b4b5…，按该输入的旧选择见 `units_selected_from_phase1_112.csv`，新旧对比见 `selection_diff.csv`）。
- 算法（`scripts/odyssey_p2a.py select`，规则先写入脚本再运行）：合格单元 ≤ 4 个的卷全部纳入；> 4 个的卷，用一个生成器 `numpy.random.default_rng(20261206)`，按卷号升序，在卷内按 unit_id 顺序对单元做无放回抽取 4 个（`rng.choice(n, 4, replace=False)`）。不得人工挑选。
- 结果：92 个单元、24 卷（`units_selected_92.csv`）；每卷纳入概率见 6A.2。纳入与未纳入的单元在 Butler 词数、希腊文行数、6 个译本对齐覆盖率上无系统差异（卷内置换检验 p = 0.33–0.84，见 6A.2）。

### 2.4 统一文本规范

所有人类译本单元文本，以及第二阶段的机器译文（去掉段号 P1. P2. … 后），都用同一函数 `normalize()`（`scripts/odyssey_p2a.py`）规范：Unicode NFC；直引号与直撇号；对白用双引号、嵌套引语用单引号（Kline 的英式引号按固定规则转换，见 `normalisation_log.json`）；作破折号用的短横统一为 U+2014；段内无硬换行；段落之间空一行；单空格。核查结果见 `results_odyssey/phase2a/format_consistency.csv`。Johnston 另冻结分行版（保留原换行）。

### 2.5 人名统一映射（敏感性分析用）

主语料保留各译者原名。另生成希腊名版本：Ulysses→Odysseus、Ulyssean→Odyssean、Minerva→Athene、Jove/Jupiter→Zeus、Juno→Hera、Neptune→Poseidon、Mercury→Hermes、Venus→Aphrodite、Vulcan→Hephaestus、Mars→Ares、Diana→Artemis、Ceres→Demeter、Proserpine→Persephone、Bacchus→Dionysus、Saturn→Cronos、Hercules→Heracles、Latona→Leto（整词替换，`odyssey_p1.NAMES`）。

### 2.6 Palmer OCR 核查与判定规则（本节在执行核查之前写定）

- **性质：** 这是本研究的**操作性标准**，不是公认标准。
- **抽样：** 用 `numpy.random.default_rng(20261206)` 从 92 个单元中无放回抽 10 个单元（按 unit_id 排序后抽取）；每个单元内，再用同一生成器均匀抽一个起始句，从该句起取连续句子，直到累计 ≥ 300 词（不跨单元末尾；不够则向前补）；10 段合计实际为 3,081 词。
- **对照：** 从 Internet Archive 下载对应扫描页图像（`results_odyssey/phase2a/palmer_ocr/`），逐段比对清洗后的 OCR 文本与扫描页。
- **错误类别与是否计入判定：**

| 类别 | 定义 | 例子 | 计入判定 |
|---|---|---|---|
| 漏字或漏行 | 扫描页上有、OCR 文本中缺失的词或整行 | 扫描页 "the swift black ship"，OCR 为 "the black ship" | **是** |
| 改变词义的错字 | OCR 把一个词识别成另一个真实词或无意义串，使该词词义改变或无法识别 | "hearkened" → "heai'kened"；"I am" → "1 am"；"you" → "3011" | **是** |
| 专名错误 | 人名、地名、神名识别错误 | "Gyrae" → "G3^rae"；"Aegisthus" → "Aegistlius" | **是** |
| 断词 | 行末连字符合并错误或词被错误拆开、粘连，但字母正确 | "pine- wood"；"rip pling" | 否（单独报告） |
| 标点 | 标点缺失、多余或识别错误 | "deeds 1" 中 "1" 代替 "!"（若只影响标点） | 否（单独报告） |
| 大小写 | 只差大小写 | "liaising" 中 "l" 代替 "R" 不属此类（改变词，计为错字） | 否 |
| 多余字符 | OCR 噪声符号（• ■ ♦ ^ 等），不替代任何词 | "pine♦" | 否（单独报告） |
| 段落边界 | 恢复的段落分界与扫描页不一致 | — | 否（单独报告） |

- **判定：** 每千词实质性错误（前三类之和）≤ 3 处 → Palmer 保留在主分析；> 3 处 → Palmer 只在敏感性分析中使用，主分析用其余 5 个译本。
- **结果（核查后补记）：** 3,081 词中实质性错误 23 处（错字 14、专名 9、漏字 0），每千词 7.47 → **Palmer 降为敏感性分析**。详见 `palmer_ocr_check.md`、`palmer_ocr_errors.csv`。
- **复核程序：** Claude 初查全部 10 段；用户复核 Claude 列出的 5 段最可疑段落以及另外随机抽的 2 段（用 `default_rng(20261207)` 从其余 5 段中抽 2 段）；两人结果不一致时以用户复核为准，报告逐段一致率。**最终版规定（用户决定第 7 条）：** 复核只确认或修正错误分类说明与计数，不改变 Palmer 的地位（即使按最有利的分类，每千词仍有 5.52 处 > 3）。**复核结果（锁定前完成）：** 用户人工抽看 2 段（od06_03、od04_02），用户委托的独立 AI 复核 7 段；20 处计入错误全部确认，2 处争议条目维持初查分类，逐段一致率 7/7，判定不变。

### 2.7 冻结

92 个单元 × 版本（6 个译本原名版、6 个希腊名版、Johnston 分行版、希腊原文段落版与行号 TSV）写入 `liaozhai_study/corpus/odyssey_v1.0/`（只读），清单 `MANIFEST.csv`（1,382 个文件），SHA-256 9b37a325e75fb51829fb6236a96f03209d4eed0a31fc3355c8bd8c08a07ba1a5。完整性核查（`unit_integrity_check.csv`）：528 项，FAIL 0；3 项为荷马重复诗行造成的可解释例外（见 PHASE2A_REPORT.md）。另冻结 `units_selected_92.csv` 与 `units_nonadjacent_subset.csv`。

---

## 3. 机器译文生成

- **模型与参数（`config/odyssey.yaml`，最终版 SHA-256 75b0b4b511475f0b35a049d1270edba3ecaf6841eb3cd06ad8a92b6260108043；与草案版 8abe8926… 相比只改了首行注释与 prompt_version 标签）：** GPT-5.5（`gpt-5.5`，reasoning_effort none，OpenAI Batch `/v1/responses`，completion_window 24h）；DeepSeek-V4-Pro（`deepseek-v4-pro`，thinking disabled，只在非高峰时段：UTC 平日 01–04、06–10 以外）；temperature 0.7；与 `config/stage1.yaml` 相同。
- **策略：** S1（单步翻译）、S3（初稿 = 同一运行编号的 S1 输出；文化审校与风格审校两份意见并行；终审修订）。每条件 3 次运行（run 1–3）。每单元 2 模型 × 2 策略 × 3 次 = 12 篇机器译文，共 1,104 篇。
- **源文：** 每单元的希腊原文按 Murray card 分段（段内诗行以空格相连），以 P1、P2… 标号送入 SOURCE_BLOCK。
- **提示词：** `prompts/odyssey/`（MANIFEST.csv 含 SHA-256）：v1.0 的 SYSTEM、SOURCE_BLOCK、S1、S3 逐字复制，只把源语言和作品名措辞改为 Ancient Greek / Homer's Odyssey（逐行对比见 `results_odyssey/phase2a/prompt_diff.md`）。其余措辞保持 v1.0 原文、逐字不改，包括 "story"、"romanization glosses"、S3_cultural 的文化项列表（含 examinations）、S3_style 的 "a register suited to a classical tale"，以保证两部作品的生成条件可比（用户决定第 5 条；局限见第 9 节）。
  - SYSTEM 47ee0a5cfca8be45…；SOURCE_BLOCK ad0b8b8f23759674…（未改）；S1_translate 541fbeaaf2147aee…；S3_cultural 78e01851d7bcbea4…；S3_style 9f7c97d44bbc91b8…（未改）；S3_final 267f63e8c411ca51…（未改）。完整哈希见 MANIFEST。
- **max_tokens 规则：** 译文步骤 max_tokens = min(16384, ⌈希腊文词数 × k × 1.5⌉ + 300)；k = 6 个人类译本在 92 个单元上"英文 token（o200k_base）/ 希腊文词数"的第 95 百分位数的最大值，向上取到 0.01：**k = 2.10**（Butcher & Lang 2.098 最大；`max_tokens_rule.json`）。92 个单元的 max_tokens 为 1,850–4,232。审校步骤 max_tokens = 2000（与 stage1 相同）。
- **重试规则：** 传输错误最多重试 3 次；质检不合格（见第 7 节）重跑一次；审校意见重跑后仍截断则接受并标记"评审截断"。
- **预算上限（含全部重试，超出即停止）：** OpenAI $30、DeepSeek $8、总计 $38。生成前用最终提示词估算（`results_odyssey/phase2a/cost_estimate_final.csv`；输出按 Butler 词数 × 1.4 估计）：92 单元 × 3 次运行，OpenAI Batch **$26.66**（上限 $30 内），DeepSeek 非高峰 **$5.14**（上限 $8 内），合计 $31.80。**提示：**若每次译文都用满 max_tokens（最坏情形），OpenAI $50.95、DeepSeek $8.34，均超上限——因此必须执行"超出即停止"规则：每批提交前按已发生费用 + 本批最坏情形费用检查，超出上限则不提交。先试跑 2 个单元（od19_04、od21_02，1 次运行，两模型，S1 与 S3；估计 $0.24），质检通过后再跑全量。
- **记录内容（先落盘再继续）：** 每次调用的完整提示（messages）、模型 ID、全部请求参数、请求哈希、原始响应（`raw/<call_id>.json`）、finish_reason、token 用量（输入、缓存、输出）、费用、失败与重试（`logs/calls.jsonl`、`logs/cost_ledger.csv`）。复用 `scripts/run_sync.py`、`scripts/openai_batch.py`、`scripts/common.py`，增加 `--config config/odyssey.yaml` 参数，不复制新脚本。

---

## 4. 检测器与阈值：两类"冻结"

七个检测器（`results_odyssey/frozen/detectors.csv`；模型文件逐个 SHA-256 见 `results_odyssey/frozen/*_model_files.json`；清单 `results_odyssey/frozen/MANIFEST.csv`）：

| ID | 名称 | 类型 | 分数方向（f 越大越像人工） |
|---|---|---|---|
| Z1a | LogLik（Qwen2.5-1.5B） | 零样本 | f = −平均对数概率 |
| Z1b | LogRank（Qwen2.5-1.5B） | 零样本 | f = +平均对数秩 |
| Z2 | Fast-DetectGPT（解析式，Qwen2.5-1.5B） | 零样本 | f = −判别量 |
| Z3 | Binoculars（Qwen2.5-1.5B / -Instruct） | 零样本 | f = +Binoculars 分数 |
| P2 | OpenAI RoBERTa 检测器（现成，不再训练） | 监督（现成） | f = 1 − p(机器) |
| F1 | FT-RoBERTa（在《聊斋》上微调） | 监督 | f = 1 − p(机器) |
| iii | Hybrid（MPNet 风格嵌入 + 文体特征，逻辑回归） | 监督 | f = P(人工) |

**(a) 冻结数值（跨作品迁移检验）：** 直接使用《聊斋》上的模型与阈值数值，不在《奥德赛》上重新估计任何东西。
- 零样本与 P2：方向为预设方向；阈值 τ = 《聊斋》全部 100 篇人工译文（Zhang 35、Mair 16、Minford 27、Giles 22）f 的第 5 百分位数（`frozen_thresholds.json`：Z1a 2.3468、Z1b 1.1168、Z2 −0.0461、Z3 0.9947、P2 0.9173）；f < τ 判为机器。
- F1、iii：《聊斋》原有各次拟合只保存了预测，没有保存权重，因此按用户决定第 1 条，**在任何《奥德赛》检测之前**另行拟合并冻结最终模型（`scripts/odyssey_p2a_final_fit.py`；结果 `results_odyssey/frozen/final_fit/final_fit_summary.json`）：
  - 训练数据：《聊斋》4 位译者的全部人工译文 100 篇（Zhang 35、Mair 16、Minford 27、Giles 22，与 v4/v5 相同的无评语范围），加 S1–S5 机器译文 1,290 篇（2 模型 × 5 策略 × 3 次运行 × 43 篇），训练集文本哈希清单的 SHA-256 为 20cf4ef0…。不读取任何《奥德赛》文本。
  - F1：v5/v6 超参数与训练流程逐字不变（AdamW 2e-5、权重衰减 0.01、批量 8、3 轮、线性预热 10%、机器块上限为人工块的 3 倍、种子 20261124），设备 CPU。
  - iii：v2 的 `fit_predict` 不变（MPNet 嵌入 + 特征 A+B，训练集标准化，L2 逻辑回归 C = 1，class_weight balanced）。
  - 阈值（p(机器) 尺度；f = 1 − p(机器)，f < τ_f 判为机器）：(i) 默认 p(机器) > 0.5；(ii) **主判定**：训练集 100 篇人工译文 p(机器) 的第 95 百分位数（numpy 线性插值；与 v6 规则相同，用拟合后的模型对其自身训练人工译文打分）。F1：(ii) = 0.0079500（τ_f = 0.99205）；iii：(ii) = 0.37649（τ_f = 0.62351）。
  - 权重 SHA-256：F1 `model.safetensors` 407e759a765874f6e272b244f04b36f53ac8104a181310576406c05dfd8f6bfb；iii `iii_A.pkl` 1d7623ff3f77df960a298ae3a210ee561fd3bb16a1c8ca1dcdca66f4c9a79f08（系数 `iii_A_params.npz` 0ce916d8bfd372226b3bc410c5b82b74e46df8a81a2200565dc09e255bcab56f）。
  - 可复现性：同一设置在 CPU 上复跑一次（B），F1 权重张量逐位相同（`model.safetensors` SHA-256 相同），训练集打分最大绝对差 0；iii 系数逐位相同。
  - 权重不进 git，也不公开（依赖有版权的《聊斋》译文），只公开 SHA-256。
  - **样本外阈值 τ′（修订 1，只用于 H4 (a′)）**：τ′ 由 `scripts/odyssey_amend1_tau_prime.py` 计算，没有重新训练任何模型，已冻结于 `results_odyssey/frozen/frozen_thresholds_amend1.json`。
    - **数据来源**：《聊斋》已保存的折外（held-out）预测，只取人工译文。若同一文本有多个折外预测，先按文本取平均，再对 100 篇人工译文取 p(机器) 的第 95 百分位数（numpy 线性插值）。
    - **所用拟合**：
      - F1：`results_v5/f1_predictions.json` 的全部 25 个拟合，包括同参照 5 折、跨模型 2 × 5 折、跨策略 5 折、Mair 外部 1 个和 LOTO 4 个，种子 20261124；另加 `results_v6/cache/f1v6_fits.json` 中 raw 文本、种子 20261124 的 4 个 LOTO 复跑。v6 的其他种子（20261125、20261126）和 norm/normp 变体不用，因为它们的种子或预处理与冻结模型不同。
      - iii：`results_v5/iii_predictions.json` 的全部 12 个条件，random_state 20261124。
      - 这些拟合都在 MPS 上运行。
    - **数值**：F1 的 τ′ = 0.94516（τ′_f = 0.05484）；iii 的 τ′ = 0.99989（τ′_f = 0.00011）。p(机器) > τ′ 判为机器。
    - **τ′ 的构成**：在折外预测中，Giles 有 22.7% 的人工译文高于 τ′，其余 3 位译者都是 0%。τ′ 主要由 Giles 在跨译者条件（训练集中没有 Giles）下的分数决定，所以它反映的不只是"样本外"，也包括"译者外"的偏移。
    - **描述性对照（不用于判定）**：只用"译者在训练中、只有篇目留出"的预测（只有 Zhang）时，τ′ 为 F1 0.209、iii 0.573；只用 LOTO 时为 F1 0.858、iii 0.99979。（修订 2 将前者正式定为 τ″，见下。）
  - **同译者、篇目留出的阈值 τ″（修订 2，只用于 H4 (a″)）**：τ″ 由 `scripts/odyssey_amend2_tau_dprime.py` 计算，没有重新训练任何模型，已冻结于 `results_odyssey/frozen/frozen_thresholds_amend2.json`。
    - **所用预测**：《聊斋》折外预测中，只取"该译者在训练集内、只有篇目被留出"的人工译文预测；只有 Zhang 满足（35 篇）。处理规则与 τ′ 相同：先按文本取平均，再取 p(机器) 的第 95 百分位数（numpy 线性插值）。
    - **所用拟合**：
      - F1：`results_v5/f1_predictions.json` 中的 same_reference、cross_model_openai、cross_model_deepseek、cross_strategy，每篇 4 个预测，种子 20261124。v6 的拟合都是 LOTO（译者被留出），因此不用。
      - iii：`results_v5/iii_predictions.json` 中的 same_reference、cross_model_openai、cross_model_deepseek、strategy、cross_translator_Zhang，每篇 5 个预测。
    - **数值**：F1 的 τ″ = 0.20938（τ″_f = 0.79062）；iii 的 τ″ = 0.57335（τ″_f = 0.42665）。p(机器) > τ″ 判为机器。

**(b) 冻结程序（《奥德赛》内部重做五种验证方案）：** 超参数、训练流程、阈值校准规则与《聊斋》相同，但在《奥德赛》训练数据上重新训练、按规则重新校准；规则冻结，数值由规则产生。
- 五种验证方案（单元按卷分为 5 个卷组：卷 1–5、6–10、11–15、16–20、21–24，所有训练/测试划分都按卷组，不让同一卷同时出现在训练与测试中）：
  1. 同参照五折：对 5 个主分析译本**逐一**作为参照译者 R（Butcher & Lang、Butler、Murray、Kline、Johnston），用 R 的人工译文 + 机器译文，按卷组 5 折；共 5 组结果。
  2. 跨模型：参照译者 **Murray**；用 Murray + 一个模型的机器译文训练，测另一个模型，按卷组 5 折交叉拟合。
  3. 跨策略：参照译者 **Murray**；用 Murray + S1 训练，测 S3，按卷组 5 折。
  4. 跨译者：参照译者 **Murray**；用 Murray 训练（卷组 5 折），测其他 4 个主分析译者在测试卷组上的人工译文与机器译文。
  - 方案 2–4 的参照译者选择 Murray 而非 Butler：Butler 用拉丁式人名，同参照时会使检测过于容易，跨译者时会使迁移过于困难，均偏向支持假设。方案 2–4 以 Kline 为参照的版本只作敏感性分析。
  5. LOTO：留出译者 r；在训练卷组上用其余 4 个主分析译者的人工译文与机器译文训练，在测试卷组上测 r 的人工译文与机器译文（卷组 5 折交叉拟合）。
- 阈值校准规则（与《聊斋》相同，均在训练集内计算）：默认 p(机器) > 0.5；训练人工文本 p(机器) 的第 95 百分位数（v6）；零样本方向按 Algorithm 1 Step 1（每个训练译者的 AUROC 均 > 0.5 保留，均 < 0.5 反转，混合则拒绝）。

两类结果**分开报告**；不得根据《奥德赛》结果更改任何规则。

---

## 5. 确认性假设 H1–H5

**通用口径：**
- 数据层级：卷（24）> 单元（92）> 文本（每单元主分析 5 篇人工 + 12 篇机器；Palmer 第 6 篇只进敏感性分析）。主分析文本数：人工 460 篇（每译者 92 篇）、机器 1,104 篇。
- 下文"译者"在主分析中指 5 位：Butcher & Lang、Butler、Murray、Kline、Johnston（合并段落版）。
- AUROC 在文本级计算：正类 = 人工，负类 = 机器，分数 f；跨单元合并计算（与《聊斋》相同）。
- 区间：主方法为**卷级 jackknife（逐卷剔除）在 logit 尺度上 + t 分布（自由度 23）**的 95% 区间（按 6A.1 的覆盖率模拟与预设选择规则选定）。同时报告卷级百分位 bootstrap（10,000 次，种子 20261206）区间，作为敏感性分析。主判定以主方法为准。主提示词第 6.5 节"卷级 bootstrap"的写法已由第 6A.1 节预设的选择规则取代（用户决定第 2 条）；选择发生在任何《奥德赛》分数产生之前。
- 多重比较：每个假设内部、(a) 与 (b) 分别做 Holm 校正（下文"家族"）。
- 判定标准中的"下界""上界"均指主方法 95% 区间（Holm 校正后的同时区间：家族内 m 个检验时第 k 个使用 1 − 0.05/(m − k + 1) 的单侧水准，按 Holm 逐步规则）。

### H1 同一参照内的高 AUROC
- (b) estimand：同参照五折下，对每个参照译者 R（5 个主分析译本逐一作为参照），F1 与 iii 在 R 上的 AUROC（R 的人工译文 vs 全部机器译文，均为折外预测）。
  - 检验：每个 R、每个检测器一个检验"下界 > 0.90"；家族为 F1 5 个 + iii 5 个 = 10 个检验，家族内 Holm 校正。
  - 判定：对参照 R，F1 与 iii 的 Holm 校正下界均 > 0.90 → H1 在参照 R 上得到支持。报告满足判定的参照数（0–5）及逐参照结果；不另设跨参照的合并判定。
- (a) estimand：《聊斋》最终模型（第 4 节，已冻结）在每个主分析译者 r 上的 AUROC_r（r 的人工译文 vs 全部机器译文）。检验与判定规则同 (b)（F1 5 个 + iii 5 个 = 10 个检验，Holm），单独成族、单独报告；报告满足判定的译者数（0–5）。确认性结果。

### H2 换参照后方向反转（零样本分数，(a) 类）
- estimand：对 LogLik、LogRank、Fast-DetectGPT 各自，按预设方向计算 5 个人类译者各自 vs 全部机器译文的 AUROC_r。
- 判定：至少一个分数存在两个译者 r1、r2，AUROC_r1 的区间整体 > 0.5 且 AUROC_r2 的区间整体 < 0.5 → 支持。家族：3 个分数 × 5 个译者 = 15 个"区间是否包含 0.5"的检验。
- **LogLik 类分数的特别说明：** 研究问题是 AUROC 是否跨过 0.5，以区间是否包含 0.5 判定；同时报告区间宽度。**区间包含 0.5 表示证据不足以区分两侧，不等于效应不存在。** 第一阶段模拟得到的 LogLik 区间半宽为 0.10–0.12（卷内相关情形），仅作背景，不参与判定。
- (b) 附报：Algorithm 1 Step 1 在《奥德赛》训练译者上的判定（保留 / 反转 / 拒绝），不计入 H2 判定。

### H3 LOTO 下的表现差异（(b) 类）
- estimand：LOTO 下每个留出译者 r 的 AUROC_r，F1 与 iii。
- 判定：iii 至少在一个留出译者上的区间包含或低于 0.5，**且** F1 在全部 5 个留出译者上的下界 > 0.5 → 支持。家族：F1 5 个检验、iii 5 个检验，分别 Holm。LOTO 训练集为其余 4 位译者。
- (a)：《聊斋》最终模型（第 4 节，已冻结；训练只含《聊斋》4 位译者）在 5 个主分析译者上的 AUROC_r（"跨作品 LOTO"）。判定规则与 (b) 相同（iii 至少一个译者区间包含或低于 0.5，且 F1 全部 5 个下界 > 0.5），家族同样为 F1 5 个、iii 5 个，分别 Holm；单独成族、单独报告。确认性结果。

### H4 阈值误报失控
- estimand：每个译者 r 的人工误报率 FA_r = P(f < τ | 人工, 译者 r)。
  - (a)：零样本与 P2 的 τ 为 `frozen_thresholds.json` 中的《聊斋》数值；F1 与 iii 的 τ 为 `final_fit_summary.json` 中的冻结数值，主判定用规则 (ii)（训练人工 p(机器) 第 95 百分位数），规则 (i)（0.5）并列报告。
  - (b)：LOTO 下按训练人工文本第 95 百分位数规则重新校准的 τ（F1、iii）。
  - **(a′)（修订 1，预注册的敏感性分析）**：F1 与 iii 的冻结最终模型（与 (a) 相同），阈值改用冻结的样本外阈值 τ′（`frozen_thresholds_amend1.json`：F1 0.94516，iii 0.99989），FA′_r = P(p(机器) > τ′ | 人工, 译者 r)。
    - 检验与判定规则与 H4 (a) 相同：主方法单侧检验，H0: FA′_r ≤ 0.05，Holm 校正后 p < 0.05 → 支持。
    - 单独成族：F1 5 个、iii 5 个，各自 Holm 校正。不计入 H4 (a) 的家族，也不改变 H4 (a) 的主判定。
    - **"界"的定义（修订 2）**：(a) 的阈值来自样本内，偏严，是**严格界**；(a′) 的阈值混入了换译者偏移，偏松，是**宽松界**；(a″) 介于两者之间，是同译者、篇目留出的校准。
    - **说明**：τ′ 主要由 Giles 的跨译者折外分数决定（见第 4 节），比 (ii) 宽松得多，所以 H4 (a′) 是偏保守（不易支持）的检验。
  - **(a″)（修订 2，预注册的敏感性分析）**：F1 与 iii 的冻结最终模型（与 (a) 相同），阈值改用冻结的同译者、篇目留出阈值 τ″（`frozen_thresholds_amend2.json`：F1 0.20938，iii 0.57335），FA″_r = P(p(机器) > τ″ | 人工, 译者 r)。
    - 检验与判定规则同 H4 (a)：主方法单侧检验，H0: FA″_r ≤ 0.05，Holm 校正后 p < 0.05 → 支持。
    - 单独成族：F1 5 个、iii 5 个，各自 Holm 校正。不计入 H4 (a) 或 (a′) 的家族。
  - **H4 (a)、(a′)、(a″) 的解释规则（修订 2，取代修订 1 的写法）**：
    - (a) 支持、(a″) 支持（不论 (a′) 如何）：可以写"在同译者样本外校准下，阈值迁移到新译者时误报仍然失控"。这是最强的表述。
    - (a) 支持、(a″) 不支持：只能写"阈值失效依赖校准方式；样本内校准会夸大误报"，不得写成"阈值迁移普遍失效"。
    - (a′) 的结果一律作为"宽松界"报告。(a′) 也支持，说明即使在偏宽松的阈值下误报仍然失控；(a′) 不支持，不单独作为任何结论的依据。
    - (a) 不支持时，(a′) 与 (a″) 只作报告。
    - "支持"均指该族中至少一个译者的检验在 Holm 校正后显著（与 H4 (a) 相同）。
- 判定：至少一个译者的 FA_r 显著高于名义 5%：主方法单侧检验（logit 尺度 jackknife t(23) 统计量，H0: FA_r ≤ 0.05），Holm 校正后 p < 0.05 → 支持。FA_r = 0 或 1 时用 0.5 连续性修正后的 logit。另报告单侧精确二项检验（忽略聚类）作为敏感性分析。家族：每个检测器 × 5 个主分析译者（每个检测器一个家族，5 个检验），(a)、(b) 分开；F1/iii 的规则 (i) 为附报，不计入家族。

### H5 译者间差异不能仅用出版年代解释（范围收窄）
- **检验内容（仅此一条）：** 在这些译本中（主分析为去掉 Palmer 后的 5 个译本；提示原文写"6 个译本"，因 Palmer 未通过 OCR 核查而改为 5 个，6 个译本版本为探索性），人工译文检测分数的译者间差异不能仅用出版年代（历史/现代）解释。
- **数据：** 只用人工译文分数（主分析：F1 与 LogLik 两个检测器分别拟合；其余检测器的 H5 型分析只作探索性报告）。F1 的分数来自 (a) 类冻结的《聊斋》最终模型（对全部 460 篇人工译文使用同一模型，不在《奥德赛》上训练）；LogLik 为预设方向的 f。
- **模型（见 6A.5）：** M0：f ~ 1 + (1 | 卷/单元) + (1 | 译者)；M1：M0 + 年代（主分析：历史 = 1879、1900、1919，现代 = 2004、2006；含 Palmer 的探索性版本另加 1891；以 1950 年为界）。只有 5 个译者时译者方差的估计极不稳定；是否转入备选方案只按 6A.5 的预设条件判断。年代分界 1950 年是预先指定的操作性分界，不是从数据中选出的切点。
- **判定：** 见 6A.5 的措辞边界。若无法估计（不收敛或译者方差为 0），按 6A.5 的备选方案，H5 降为探索性。
- **逐一剔除译本：** 敏感性分析中 5 个译本各剔除一次，重拟合 M0、M1（剔除现代组译本时现代组只剩 1 个译本，年代效应与该译本完全混杂，结果只作描述）。
- **局限：** 现代组只有 2 位译者，结果容易受单个译本左右；文本形式（分行与散文）只出现在 Johnston 一人身上，与译者完全混杂，形式效应只用 Johnston 分行版与合并版的同译者对比估计，不进入主模型。H5 无法可靠地把年代效应和译者效应分开。不得推广为"现代译者普遍如此"或"已排除年代效应"。

---

## 6. 预先规定的敏感性分析

对全部主要结果（H1–H4 的 AUROC、FA；H5 的方差分量）重估：
1. 逐卷剔除（leave-one-volume-out）：24 次，报告范围与是否改变判定。
2. 按单元 bootstrap（10,000 次，种子 20261206；忽略卷聚类）。
3. 加入 Palmer（Palmer 已按 2.6 降为敏感性分析；6 个译本版本）。
4. Butler 及其他译本的希腊名版。
5. Johnston 分行版代替合并版。
6. 剔除污染检查标记的单元（阈值见 `results_odyssey/phase1/contamination_plan.md` 第 3 节）。
7. 只用 S1；只用 S3。
8. 每单元每条件只取第 1 次运行（6A.1）。
9. 每卷只保留互不相邻单元（6A.3，`units_nonadjacent_subset.csv`）。
10. 逆纳入概率加权（6A.2）。
11. 其他区间方法：卷级百分位 bootstrap、卷级 BCa bootstrap、卷级 jackknife + t(23)（6A.1）。
12. 不做其他替代样本：抽样在 114 个合格单元上一次完成（见 2.3），不再重抽。
13. (b) 类跨模型、跨策略、跨译者方案以 Kline 代替 Murray 作参照译者（用户决定第 3 条）。
14. H5 逐一剔除译本：5 个译本各剔除一次（见 H5、6A.5）。
15. F1 与 iii 的 (a) 类阈值规则 (i)（默认 0.5），与主判定规则 (ii) 并列报告。
16. **H4 (a′)（修订 1；修订 2 定为宽松界）**：F1 与 iii 用冻结的样本外阈值 τ′ 重做 H4 (a)。单独成族，判定与解释规则见 H4。
17. **H4 (a″)（修订 2）**：F1 与 iii 用冻结的同译者、篇目留出阈值 τ″ 重做 H4 (a)。单独成族，判定与解释规则见 H4。

---

## 7. 排除规则（全部在查看任何检测结果之前完成）

- **质检（沿用 `scripts/common.py` 的 `qc()`，把"汉字"检查换为"希腊文字符"检查）：** finish_reason 非正常结束；空输出；疑似拒答；段号不等于 P1…Pn；首段前有额外文字；疑似注释或附加说明。
- **残留希腊文：** 希腊字母（U+0370–03FF、U+1F00–1FFF）占全部字母字符的比例 > 2% → 标记为不合格。
- **处理：** 不合格的机器译文重跑一次；仍不合格则排除并报告（单元、模型、策略、运行、原因）。S3 的终稿依赖同一运行的 S1：S1 被排除时，同一运行的 S3 也排除。
- **截断：** finish_reason = length 的译文按同一 max_tokens 规则重跑一次；仍截断则排除并报告。审校意见截断按第 3 节规则。
- 排除后各分析实际进入的文本数逐项报告。

## 8. 分析顺序

1. 质检与排除完成并冻结机器译文清单（MANIFEST）。
2. 污染检查（`contamination_plan.md`），只输出数值，标记单元。
3. 确认性分析：H1–H5，(a) 与 (b) 分开，一次运行。
4. 敏感性分析（第 6 节）。
5. 其余一切分析标为 exploratory 或 post hoc。

## 9. 解释边界

- 结论只适用于主分析的 5 个译本（含 Palmer 的结果为敏感性分析）和 92 个单元；最高层级只有 24 个聚类，推断精度受此限制。
- 污染检查是风险评估，**不能证明**模型训练时没有见过某个译本，论文中须如此表述。
- (b) 类结果是"同一程序在另一作品上的表现"，不是对《聊斋》数值的迁移检验；(a) 类结果才是跨作品迁移检验。
- **（修订 2）τ″ 只来自 1 位译者**（Zhang，35 篇），代表性有限；其他《聊斋》译者没有"译者在训练中、只有篇目留出"的折外预测。
- **（修订 1）(b) 类阈值同样在训练集内校准**：规则 (ii) 用训练人工文本，与《聊斋》论文做法一致。本研究不为 (b) 类新增样本外校准拟合，因为成本过高。
- **（修订 1）** 《聊斋》论文中"按训练译者校准的阈值误报失控"的结论，同样可能部分受样本内校准影响；本研究用 H4 (a′) 检验这一点。
- F1 与 iii 的 (a) 类模型是为本研究在《聊斋》全部数据上新拟合的最终模型，与《聊斋》论文中报告的折内模型不是同一个模型；其阈值 (ii) 是在训练集上计算的样本内数值。F1 最终模型几乎完全分开其训练集（规则 (i) 下训练人工误判 0%、机器检出 100%），因此 F1 的 (ii) 阈值很严（p(机器) > 0.00795 即判机器）；这一数值在任何《奥德赛》打分之前按规则得出，不作调整。
- 区间主方法由基于《聊斋》数据结构的覆盖率模拟选出，不能保证《奥德赛》分数的分布与之相同（6A.1）。
- 提示词除源语言与作品名外保留 v1.0 原文（含 "story"、"romanization glosses"、"a register suited to a classical tale" 等《聊斋》措辞），以保证两部作品的生成条件可比；这可能使模型对希腊文源文产生轻微的不适配。
- Palmer 的段落恢复不完整（OCR 抽样中段首召回率 14/26，冒号后开始的说话段大多未恢复）；因 Palmer 只用于敏感性分析，规则不改。
- H5 只有 5 个译者，译者方差分量的估计精度有限，即使用 lme4 也是如此（6A.5）。

---

## 6A. 方法学问题逐条回应

### 6A.1 多层重复测量结构
- **层级：** 卷（24）> 叙事单元（92，每卷 3–4 个）> 文本：主分析 5 个人类译本（另有 Palmer 只用于敏感性分析），以及 2 模型 × 2 策略 × 3 次运行 = 12 篇机器译文。主分析中每个检测器在同一批 1,564 篇文本上重复测量（含 Palmer 为 1,656 篇）。
- **非独立性：** 同一单元的不同译本、不同机器译文**不是独立样本**。所有区间都按卷聚类：重抽或剔除某一卷时，该卷全部单元的全部文本一起进入或移出。
- **AUROC 的计算单位：** 文本级（每篇人工与每篇机器译文成对比较），跨单元合并。
- **3 次运行：** 主分析全部纳入，依靠卷级聚类处理运行间相关；敏感性分析中每单元每条件只取 run 1。
- **混合模型（H5 与 ICC）：** 单元嵌套于卷；单元与译者交叉；对机器译文的探索性模型中，单元与生成条件（模型 × 策略）交叉。
- **样本量的报告方式：** 不写"有效样本量 24"。分别报告：卷级聚类数 24；叙事单元数 92；各项分析实际进入的文本数（例如每译者 AUROC：92 篇人工 vs 1,104 篇机器）及其重复测量结构；卷内相关程度（6A.3）。
- **小聚类数下的推断方法（比较结果：`results_odyssey/phase2a/ci_method_sim.csv`、`ci_method_choice.csv`）：**
  - 模拟只用《聊斋》已有逐故事分数（只读，LOTO 下 FT-RoBERTa 与 LogLik；100 个"留出译者 × 故事"单元，每单元 1 篇人工 + 12 篇 S1/S3 机器译文），构造 24 个伪聚类、92 个单元（与冻结样本每卷单元数相同），两种情形（卷内独立；卷内相关：每卷单元从 2 个故事中有放回抽取），各 1,000 次重复，每次 2,000 次 bootstrap，种子 20261206。真值 = 100 个单元合并的 AUROC。
  - 比较方法：卷级百分位 bootstrap；卷级 BCa bootstrap（加速度由卷级 jackknife 估计）；卷级 jackknife 方差 + t(23)；卷级 jackknife（logit 尺度）+ t(23)。
  - 选择规则（运行前写定）：在 4 个格子（2 检测器 × 2 情形）中覆盖率均 ≥ 0.93 的方法中，取平均 |覆盖率 − 0.95| 最小者。
  - 结果：覆盖率（独立 / 相关）——FT-RoBERTa：百分位 0.914 / 0.897，BCa 0.941 / 0.925，jackknife-t 0.928 / 0.886，jackknife-logit-t 0.962 / 0.955；LogLik：百分位 0.928 / 0.929，BCa 0.930 / 0.940，jackknife-t 0.941 / 0.942，jackknife-logit-t 0.948 / 0.951。只有 jackknife-logit-t 满足规则 → **主方法**。其余方法作为敏感性分析报告。
  - 模拟次数与蒙特卡罗误差：每个格子 1,000 次重复（每次 2,000 次 bootstrap 抽样）；覆盖率的蒙特卡罗标准误为 0.0060–0.0101（`ci_method_sim.csv` 的 mc_se 列；√(p(1−p)/1000)）。选出的 jackknife-logit-t 最低覆盖率 0.948，与门槛 0.93 的差距大于 1.96 个蒙特卡罗标准误。
  - 局限：模拟单元每单元只有 1 篇人工译文（《奥德赛》主分析为 5 篇），单元内人工译文间相关未被模拟；伪聚类结构是近似。**模拟基于《聊斋》的数据结构，不能保证《奥德赛》的分布与之相同。**

### 6A.2 抽样设计
- 纳入概率：合格单元 ≤ 4 的卷为 1；否则为 4 / n（n = 该卷合格单元数）。逐单元见 `results_odyssey/phase2a/inclusion_probabilities.csv`。
- 主分析不加权，目标总体明确为"这 92 个单元"；敏感性分析用逆纳入概率加权（每篇文本权重 = 1 / 其单元纳入概率）重算主要 AUROC（加权 Mann–Whitney）。
- 纳入与未纳入单元在长度与对齐覆盖率上的比较：`results_odyssey/phase2a/selection_comparison.csv`（卷内置换检验，10,000 次）。结果：8 个变量的卷内置换检验 p 值为 0.33–0.84，未见系统差异（纳入单元平均 Butler 词数 1,008，未纳入 947；p = 0.55）。

### 6A.3 卷内相关
- 逐卷剔除不能替代对卷内相关的评估。第二阶段须报告：人工译文检测分数的卷层 ICC（混合模型 f ~ 1 + (1 | 卷/单元) + (1 | 译者) 中卷方差 / 总方差，附主方法区间），以及相邻单元对与非相邻单元对（同卷）的单元平均分数的相关。
- 敏感性分析：每卷只保留互不相邻的单元。
  - **相邻的定义：** 只按冻结的单元边界和希腊文行号判断。同卷两个单元，若一个的结束行号与另一个的起始行号相差 ≤ 1，即为相邻。不按故事内容判断，不做人工判断。
  - **保留规则：** 每卷入选单元按起始行号排序，用确定性贪心算法：从第一个开始保留，跳过与已保留单元相邻者；若结果不唯一，取起始行号最小的方案。
  - 名单在本阶段生成并冻结：`units_nonadjacent_subset.csv`（保留 55 个单元：17 卷各 2 个、7 卷各 3 个）。
- 本阶段不计算任何分数。

### 6A.4 Palmer OCR 标准
见 2.6（操作性标准、错误类别定义与例子、不计入判定的类别、抽样方式、复核程序与一致率）。

### 6A.5 H5 判定
- **年代变量：** 各译本英文初版出版年份：Butcher & Lang 1879、Palmer 1891、Butler 1900、Murray 1919、Kline 2004、Johnston 2006（Johnston 另注：初次网络发布 2002，2006 年 Richer Resources 印本，本研究所用为其后有小修订的网络版）。主分析用分组变量（历史 / 现代，以 1950 年为界）；敏感性分析用连续年份（中心化）。不用实际翻译年份，因为多数译本的实际翻译时间无法核实。
- **公式（只用人工译文分数）：**
  - M0：f ~ 1 + (1 | 卷/单元) + (1 | 译者)
  - M1：M0 + 年代
  - 方差分量用 REML 估计；年代固定效应用 ML 拟合下的似然比检验（df = 1），同时报告 AIC。
- **效应量：** 译者方差在 M0、M1 中的估计值 σ²_译者(M0)、σ²_译者(M1)，及其比值 1 − σ²_译者(M1)/σ²_译者(M0)（年代解释的译者方差比例）；M1 中剩余译者方差占总方差的比例 σ²_译者(M1) / (σ²_卷 + σ²_单元 + σ²_译者 + σ²_残差)。区间用主方法（卷级 jackknife，比例用 logit 尺度）。
- **判定措辞的边界：**
  - 只有当 M1 中剩余译者方差占比的区间下界 > 0 时，才可写"在这 5 个译本中，年代变量不能完全解释译者间差异"。
  - "加入年代后模型没有显著改善"**不得**写成"年代不能解释译者差异"，只能写成"未检测到年代的额外解释力"。
  - 这些译本不是独立的年代样本，年代与译者身份高度重合（现代组只有 2 人）。**H5 无法可靠地把年代效应和译者效应分开。**
- **备选方案（预先写定）：** 若 M0 或 M1 不收敛，或译者方差估计为 0（奇异拟合），改用两种描述性分析：(1) 译者作为固定效应的模型与只含年代的模型比较（似然比与 AIC）；(2) 各译本的分数分布、两两差异及主方法区间。此时 H5 只能称为探索性证据。
- **1950 年分界：** 预先指定的操作性分界，不是从数据中选出的切点；5 个主分析译本的初版年份在 1919 与 2004 之间没有其他译本，任何位于 1920–2003 的分界得到相同分组。
- **逐一剔除译本（敏感性分析）：** 5 个译本各剔除一次，重拟合 M0、M1，报告效应量与判定是否改变。现代组只有 2 个译本，结果容易受单个译本左右；剔除 Kline 或 Johnston 时现代组只剩 1 个译本，该次结果只作描述。
- **在任何情况下都只是探索性证据：** 连续年份模型；加入 Palmer 后的 H5（6 个译本）；Johnston 分行版的 H5；除 F1 与 LogLik 以外检测器的 H5；形式效应（Johnston 分行 vs 合并的同译者对比）。
- **实现（用户决定第 6 条）：**
  - **主实现：R 4.6.2 + lme4 2.1.0 + lmerTest 3.2.1**（Matrix 1.7.6、nloptr 2.2.1、minqa 1.2.8；完整版本与安装过程见 `repro/environment.txt`）。
  - **模型**：
    - M0 为 `lmer(f ~ 1 + (1 | 卷/单元) + (1 | 译者), REML = TRUE)`，M1 在 M0 上加年代；
    - 优化器用 lme4 2.1.0 对 `lmer` 的默认设置，不调参；
    - 年代的似然比检验用 `anova(refitML(M0), refitML(M1))`（df = 1），同时报告 AIC；
    - lmerTest 的 Satterthwaite 自由度与 p 值只作附报。
    - 2B 的 R 脚本须输出 `sessionInfo()`。
  - **"不收敛"的操作定义**：`lmer` 发出收敛警告（`checkConv` 的 "Model failed to converge" 或 "degenerate Hessian"），或拟合报错。
  - **"译者方差为 0"的操作定义**：`isSingular()` 为 TRUE，或 REML 估计的译者方差分量小于 1e-8。
  - 满足任一条件时，按上面的备选方案处理。
  - **备选软件（statsmodels 0.14.6）**：只在 R 或 lme4 无法运行时使用，例如环境损坏或包无法加载；模型不收敛不属于这种情况。
    - 做法：`MixedLM` 用单一组加 `vc_formula`，表示卷、单元（嵌套于卷）和译者三个方差分量，REML；年代检验用 ML 拟合的似然比检验。
    - 用 statsmodels 时，"不收敛"指 `converged` 为 False 或发出 `ConvergenceWarning`。
    - 局限：statsmodels 用方差分量表示交叉随机效应，计算量大、收敛较脆弱，边界处的估计不如 lme4 可靠。
    - 是否启用备选，以及启用的原因，都记入 2B 日志和 `repro/DEVIATIONS.md`。
  - H5 的推断以卷级 jackknife 区间为主，不依赖模型标准误。

### 6A.6 阈值迁移清单（(a) 类检验中一律不得改动）

| 检测器 | 模型与权重 | 分词器 | 预处理 | 分数方向 | 聚合 | 阈值数值与来源 |
|---|---|---|---|---|---|---|
| Z1a/Z1b/Z2 | Qwen/Qwen2.5-1.5B @8faed761…（文件哈希见 Z1a_model_files.json） | 同模型 tokenizer.json | 原文 UTF-8（经 2.4 规范化）；spaCy 句子切分；≤ 1024 token 的句界分块；不改大小写 | Z1a −logp、Z1b +logrank、Z2 −判别量 | 块分数按词数加权平均 | `frozen_thresholds.json`（来源 results_v5/z12_scores.csv） |
| Z3 | Qwen2.5-1.5B 与 -Instruct @989aa798… | 同上 | 同上 | +Binoculars | 同上 | 同上（来源 results_v6/cache/z3_binoculars_by_sha.json） |
| P2 | roberta-base-openai-detector @6cba99c0… | 同模型 | 句界分块 510 + 2 特殊 token（最大 512），无步长重叠 | f = 1 − p(机器) | 词数加权平均 | 同上（来源 results_v5/p2_scores.csv） |
| F1 | roberta-base @e2da8e2f… + 《聊斋》最终拟合权重（`final_fit/weights/f1_A/model.safetensors`，SHA-256 407e759a765874f6e272b244f04b36f53ac8104a181310576406c05dfd8f6bfb） | 同模型 | 同 P2 | f = 1 − p(机器) | 词数加权平均 | 主判定 (ii)：p(机器) > 0.0079500（τ_f = 0.99205） 判机器（训练人工第 95 百分位数）；附报 (i)：p(机器) > 0.5（`final_fit_summary.json`）；H4 (a′)：τ′ = 0.94516（`frozen_thresholds_amend1.json`）；H4 (a″)：τ″ = 0.20938（`frozen_thresholds_amend2.json`） |
| iii | all-mpnet-base-v2 @e8c3b32e… + 《聊斋》最终逻辑回归（`final_fit/weights/iii_A.pkl`，SHA-256 1d7623ff…9f08；训练集均值/标准差随模型保存） | 同模型 | 特征 A+B（features.py）+ MPNet 嵌入；训练集均值/标准差标准化 | f = P(人工) = 1 − p(机器) | 整篇 | 主判定 (ii)：p(机器) > 0.37649（即 f < 0.62351）判机器（训练人工第 95 百分位数）；附报 (i)：p(机器) > 0.5（`final_fit_summary.json`）；H4 (a′)：τ′ = 0.99989（`frozen_thresholds_amend1.json`）；H4 (a″)：τ″ = 0.57335（`frozen_thresholds_amend2.json`） |

- 截断：分块时不截断文本（过长句按 1024 / 510 token 硬切）；不使用步长重叠。
- 规定：(a) 类检验中上述各项在《奥德赛》上一律不得改动；任何改动都使该结果不再称为跨作品验证，只能标为探索性。
- 设备（固定规则）：
  - F1 与 iii 的 (a) 类打分：CPU（与最终拟合相同）。iii 的 (b) 类拟合：CPU。
  - **F1 的 (b) 类拟合与打分：MPS**（用户已确认）。
    - 依据：用户决定第 1 条的设备规则。全部 F1 (b) 拟合共 90 次（同参照 25、跨模型 10、跨策略 5、跨译者 5、LOTO 25、Kline 敏感性 20），估计 63,000 个优化步，按单元词数估算 CPU 总时长 90–130 小时，超过 8 小时，所以改用 MPS，预计 26–44 小时。
    - MPS 上使用 float32，种子与 CPU 相同。
    - **可复现性检验**（决定第 1 条）：预先选定"同参照方案、参照 Murray、第 1 卷组折（卷 1–5 为测试）"这一次拟合，在 MPS 上用相同种子和设置复跑一次，报告：两次权重是否逐位相同、权重最大绝对差、测试集预测的最大绝对差、两次 AUROC 之差。
    - v7 A5 发现 MPS 上同种子拟合不可复现。若复跑不一致，如实报告差异，不重跑，也不更换设备或结果。
    - 实际设备与用时写入 2B 日志。
  - 零样本检测器与 P2：与其《聊斋》阈值来源相同的设备与精度（Z1a/Z1b/Z2：MPS float16；P2：MPS，模型默认精度 float32；Z3：MPS float16，见 `results_v5/z12_metadata.json`、`results_v5/p2_metadata.json`、v6 Z3 缓存元数据），以保证 (a) 类阈值的可比性；并用 `default_rng(20261206)` 从全部《奥德赛》文本中抽 10 篇在 CPU float32 上复跑，报告最大绝对差异。复跑差异只报告，不改变所用分数。

---

## 10. 已决事项（草案 d1 第 10 节的事项）

草案 d1 第 10 节列出的 8 个事项，已全部由用户在锁定前决定（见第 0 节"用户决定（最终版）"）：
1. F1 与 iii 的 (a) 类冻结：已拟合并冻结（第 4 节、6A.6；用户决定第 1 条）；(a) 类结果为确认性结果。
2. (b) 类参照译者：同参照五折对 5 个主分析译本逐一进行；跨模型、跨策略、跨译者用 Murray，Kline 只作敏感性分析（用户决定第 3 条）。
3. 区间主方法：卷级 jackknife-logit-t(23)；卷级 bootstrap 为敏感性分析（用户决定第 2 条）。
4. 抽样输入：在 114 个合格单元上重抽得到的 92 个单元（`units_selected_92.csv`）为最终样本，不再改动。
5. H5 的软件：R 4.6.2 + lme4 2.1.0 + lmerTest 3.2.1，statsmodels 为备选（6A.5；用户决定第 6 条）。
6. 提示词中的《聊斋》措辞：保持 v1.0 原文（用户决定第 5 条）。
7. Palmer 段落边界：规则不改（用户决定第 7 条）。
8. Palmer OCR 复核：已在锁定前完成（用户人工抽看 2 段 + 用户委托的独立 AI 复核 7 段；一致率 7/7；判定不变）。
