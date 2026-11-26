# 分析计划补充：评审意见的内容分析（探索性）

- 撰写与提交：2026-11-24（马来西亚时间），以 git 提交时间为准；在执行任何归类之前提交。
- 性质：**探索性分析**，不属于预注册的确证性检验。
- 目的：检验“通用的、不针对风格的评审，很少针对风格”。
- **如实说明设计限制**：第一阶段的评审都带有维度提示，并不是“不加引导”的评审。
  - S2 自评被要求从准确性、流畅性、文学风格三方面评审；
  - S3 文化审校被要求关注文化专有项；
  - S3 文体编辑被要求关注风格。
  - 因此本分析检验的是：**即使提示中列出了风格维度，评审意见中针对风格或语域的比例有多高**。S3 文体编辑意见中的风格比例可视为上限参照。

## 1. 数据
第一阶段全量的全部评审意见：两个模型 × S2_selfreview、S3_cultural、S3_style × 3 次运行 × 43 篇。取被采用的版本（重跑后以 rerun1 为准；被取代或归档的调用不计）。逐条切分：按编号行（“1.”“2.”……或以 “-” “*” 开头的行）；没有编号时按段落。

## 2. 类别与规则（本地规则，不调用 API）
五类：准确性或语义、术语或文化专有项、风格或语域、语法或流畅、其他。按小写文本匹配关键词（词首匹配）。
- **术语或文化专有项**：term, title, rank, official, office, examination, exam, degree, licentiate, scholar-official, magistrate, cultur, custom, ritual, religio, buddhis, taois, daois, monk, priest, deity, god, immortal, fox, ghost, kinship, honorific, address, allusion, idiom of the source, romaniz, pinyin, transliterat, proper name, place name, gloss, footnote, concept, unit, measure
- **准确性或语义**：mistransl, misread, misinterpret, inaccura, incorrect, wrong, error, omit, omission, missing, omitted, add, addition, added, meaning, means, sense, literal, source, original, should be, actually, not mean, distort, ambigu
- **风格或语域**：style, stylistic, register, tone, voice, archaic, formal, informal, colloquial, literary, classical, elevated, plain, simpl, rhythm, cadence, diction, vivid, narrative, modern, contemporary, anachronis, ornate, flowery, verbose, concise, terse, elegant, lyrical, idiom (单独出现时)
- **语法或流畅**：awkward, clunky, stiff, unidiomatic, unnatural, grammar, grammatical, syntax, tense, article, agreement, fluency, fluent, flow, smooth, wordy, redundan, repetit, phrasing, sentence structure, run-on, choppy, punctuation
- **其他**：以上都不匹配。

**单标签**按优先级判定：术语或文化专有项 > 准确性或语义 > 风格或语域 > 语法或流畅 > 其他。同时报告**多标签**（命中即计）的比例，作为敏感性参照。

## 3. 规则准确率
固定随机种子 20261124，随机抽 50 条意见，由执行者（Claude）逐条人工判定，并与规则的单标签比较，报告准确率和主要误判方向。人工判定只用于评估规则，不替换规则结果。

## 4. 报告
按模型 × 系统（S2 自评、S3 文化审校、S3 文体编辑）报告各类意见的条数和比例（单标签和多标签）。结果写入 qc/review_content_analysis.md，只做描述统计，不做正式检验。

---

# 分析计划补充 2：分词敏感性分析（审查待办 1；2026-11-24，执行前提交）
- **来源**：独立审查（qc/audit_stage1_and_design.md）发现，spaCy 会把缩写（n't、's、'm、're、've、'll、'd 及其弯引号形式）和连字符词拆成多个 token。这类成分在人工译文中每千词 15.3 个，机译 3.9–4.6 个，人机之间不对称，会高估平均词长等特征的人机差距。
- **修正口径**（敏感性分析，不替换主分析）：
  - 在 spaCy 解析之后合并 token：缩写成分并回前一个词；无空格相连的“词-连字符-词”序列合并为一个词。
  - 分句、依存关系沿用原解析，词长只计字母。
  - 用修正口径重算全部 A、B 组特征。
- **重新报告的内容**（均标为敏感性分析）：
  1. S1 与人工译文的 A 组配对 d；
  2. 主实验 SPAR 的加权偏离度 D（用修正口径的人工画像、权重和阈值）及触发比例；
  3. B 组风格距离的主要比较（SPAR 对比 S3、S4、S5）。
- 主要终点（分类器 AUROC）基于语言模型的文本表示，不受此分词问题影响，不重算。
- 结论以原口径的预注册分析为准；修正口径的结果只用来判断结论是否稳健，并在方法部分说明这一不对称。

---

# 分析计划补充 3：长度处理规则（2026-11-24，在看到任何真实结果之前提交）

## 1. 文本表示（主要终点的分类器）的分块
- **模型**：sentence-transformers/all-mpnet-base-v2（revision e8c3b32e…），最大输入长度 384 个 token（含特殊符号，按该模型自带的分词器计）。
- **分块**：
  - 以段落为基本单位，机译去掉段号 “P1.” 等标签；人工译文按其自身段落。
  - 段落 ≤ 384 token 时，整段为一块。
  - 段落更长时，按 spaCy en_core_web_sm 的句子边界贪心累积：当前块再加一句会超过 384 token，就在此处切开。
  - **块与块之间不重叠**。
  - 单个句子本身超过 384 token 时，该句单独成块，由模型截断到 384 token。受影响的块数如实报告。
- **汇总**：各块的句向量（已 L2 归一化）取**算术平均**（不加权），再做 L2 归一化，得到整篇表示。
- **对称性**：人工译文和所有机译系统使用**同一个函数、同一组参数**（scripts/analysis.py 中的 emb_cache）。

## 2. COMET-Kiwi 与参考型 COMET 的截断
- **最大长度**：两者的编码器都是 XLM-R large，最大输入长度为 512 个 token（含特殊符号，按 xlm-roberta-large 分词器计）。
- **截断的判定**（按模型实际的输入方式）：
  - COMET-Kiwi（UnifiedMetric）把“译文 + 原文”拼成一个输入，总长 > 512 即截断；
  - 参考型 COMET（wmt22-comet-da）分别编码原文、译文、参考译文，任一部分 > 512 即截断。
  - 另外报告“原文 + 译文（+ 参考）”合计长度超过 512 的比例，作为参考。
- **统计**：在全部打分片段中，按模型（gpt-5.5 / DeepSeek）× 系统分别报告截断比例。
- **处理规则**：
  - **截断比例 ≤ 2%**（按每个“打分模型 × 生成模型 × 系统”单元判断）：按段落打分，如实报告截断比例。
  - **任一单元 > 2%**：对该打分模型的**全部**超长片段做以下切分（所有系统一视同仁）：
    1. 中文原文按句末标点（。！？及其后的引号）切句，英文译文和参考译文按 spaCy 切句；
    2. 取能让每个子片段都不超长的最小份数 n，在句子边界上按累计长度比例对应切分原文、译文和参考译文，即各自取最接近 k/n 位置的句子边界；
    3. 段落得分 = 各子片段得分按子片段译文 token 数加权的平均；
    4. 在附录中写明本规则和受影响的片段数。
- **人工译文**：只作为参考型 COMET 的参考译文，不单独打分；切分时按同一规则对应切分。
- 本规则在统计截断比例之前写定。
