# corpus v1.1 质检报告（新增 Mair 1989 八篇、Minford 2006 二十七篇）

生成：2026-11-24（马来西亚时间）。v1.0 未改动；v1.1 = v1.0 原样复制 + mair1989/ + minford/，只读。文本有版权，不进 git；此处只有统计和哈希。

## 1. Mair & Mair 1989（扫描版，OCR）
- **OCR 工具**：macOS Vision（ocrmac，recognition_level = accurate，en-US），300 dpi 渲染，行级输出（含坐标）。
- **清洗规则**（scripts/corpus_v11/clean_mair_ocr.py）：
  - 去掉页眉、页码，以及插图页（英文词 < 20）；
  - 去掉页面底部的脚注：y < 0.16、与上一行的间距 ≥ 0.032、以数字或上标符号开头的行及其后各行；
  - 去掉篇首标题，以及下一篇标题之后的内容；
  - 首字下沉：聂小倩补回首字母 N；其余篇目篇首为小型大写的完整词，改为首字母大写；
  - 行末连字符：拼接后为常见词（zipf ≥ 2）才去掉连字符；
  - 去掉黏在词后的注释序号（本批 0 处）；
  - 段落按缩进判定，诗句合为一段。
- **重点错误的清除**（混入字母的数字、断词、页眉页脚、行末连字符）：
  - 清洗后扫描结果：词内数字 0 处，页眉残留 0 处；
  - 对全部小写的非词（wordfreq 未收录），逐一截取扫描行图像人工核对，共修正 16 种（见 scripts/corpus_v11/final_mair.py 的纠错表）。其中包括断词（accom plishments、encum-berence、boister-ously）和字形误识（siender、heyond、suspecred、candielight 等）；
  - 原书自身的拼写（dandled、driftingly、loonily、squater 等）保留不改；
  - 自动编辑距离纠错因误改（dandled→handled）而弃用。
- **OCR 错误率**（抽查估计）：
  - 抽样方法：在 8 篇的全部 OCR 行中（排除页眉页脚和脚注区域，英文词 ≥ 5），以种子 20261124 简单随机抽 40 行，共 406 个词；逐行与扫描图像对照，按词计数。
  - 结果：剔除 2 个页眉行后为 396 个词，原始 OCR 词错误 2 个，即 0.51%（Wilson 95% CI 0.14–1.82%）：rempt→tempt；reaching→teaching，后者是“真词错误”。
  - 经字典非词核对后剩 1 个（0.25%，CI 0.04–1.42%）。这一处真词错误已人工修正，但同类错误在未抽中的部分可能仍有残留，估计在 0.25% 左右。

| 篇名 | 段落数 | 词数 | 去掉的页眉/页码行 | 去掉的脚注行 | 去掉的插图页 | 连字符拼接 | 人工纠错 | 评语段 |
|---|---|---|---|---|---|---|---|---|
| 画壁 | 9 | 1135 | 2 | 5 | 26 | 9 | 1 | 9 |
| 劳山道士 | 18 | 1352 | 4 | 6 | 40 | 3 | 3 | 18 |
| 娇娜 | 33 | 3577 | 11 | 11 | 46 | 16 | 7 | 33 |
| 妖术 | 7 | 1169 | 3 | 2 | 58 | 6 | 1 | 7 |
| 画皮 | 37 | 1978 | 6 | 3 | 74 | 9 | 2 | 37 |
| 婴宁 | 88 | 4897 | 15 | 8 | 94 | 15 | 2 | 88 |
| 聂小倩 | 59 | 3614 | 11 | 5 | 110 | 12 | 1 | — |
| 侠女 | 50 | 2704 | 11 | 4 | 126 | 7 | 5 | 50 |

- **与文库的关系**：这 8 篇与文库（张庆年等）同篇译文的词序列相似度为 0.22–0.40，是不同的译文。作为对照，v1.0 中的 Mair 8 篇与 1989 原书 OCR 的相似度为 0.97–0.98，是同一译文。

## 2. Minford 2006（电子书文字层）
- **分篇与清洗**：按 PDF 目录分篇；每个文本块为一段；去掉篇首标题块；合并跨页段落；行末连字符规则同上。
- **篇目匹配**：先用 all-mpnet-base-v2 与文库译文做相似度匹配，再用人物名和关键词核对，并与书后 Finding List 的张友鹤本序号（Barr 编号）对照，结果一致。
- **质检**：全部 27 篇共 48,612 个英文词，小写非词 22 个，几乎都是罕见词或音译（jinshi、piba、inkstick 等）；电子书源文件中的错字 2 处已修正（disturbyou→disturb you，walkiing→walking）。无页眉、页码、注释序号残留。
- **评语**：Minford 本未收“异史氏曰”评语段。

| 篇名 | Minford 篇号 | 张友鹤本序号 | 段落数 | 词数 |
|---|---|---|---|---|
| 考城隍 | 2 | 1 | 13 | 902 |
| 尸变 | 3 | 3 | 9 | 1308 |
| 画壁 | 6 | 6 | 17 | 1114 |
| 偷桃 | 12 | 13 | 21 | 1087 |
| 种梨 | 13 | 14 | 7 | 594 |
| 劳山道士 | 14 | 15 | 30 | 1262 |
| 长清僧 | 15 | 16 | 15 | 845 |
| 蛇人 | 16 | 17 | 18 | 1184 |
| 狐嫁女 | 20 | 21 | 28 | 1696 |
| 娇娜 | 21 | 22 | 56 | 3513 |
| 妖术 | 23 | 24 | 17 | 1167 |
| 野狗 | 24 | 25 | 4 | 405 |
| 三生 | 25 | 26 | 7 | 1077 |
| 叶生 | 30 | 31 | 19 | 1484 |
| 画皮 | 34 | 40 | 43 | 2170 |
| 贾儿 | 35 | 41 | 31 | 2379 |
| 董生 | 38 | 44 | 40 | 1883 |
| 婴宁 | 40 | 48 | 88 | 5523 |
| 聂小倩 | 41 | 49 | 67 | 4134 |
| 地震 | 43 | 51 | 5 | 537 |
| 海公子 | 44 | 52 | 8 | 722 |
| 丁前溪 | 45 | 53 | 15 | 899 |
| 巧娘 | 57 | 75 | 82 | 4095 |
| 口技 | 58 | 77 | 15 | 786 |
| 潍水狐 | 59 | 79 | 11 | 702 |
| 黄九郎 | 63 | 93 | 60 | 3303 |
| 连琐 | 65 | 97 | 53 | 3226 |

## 3. 新增文件的 SHA-256

| 文件 | SHA-256 |
|---|---|
| mair1989/03_画壁.txt | 009dd515ed2abf0bca83c226a1d07d097a2eb19e6a5f49c0cf1799ef42ae8484 |
| mair1989/07_劳山道士.txt | 47c07a49e4c93d1d6a50a83cf061d5f8cc50cb3ad4b559a06761e42faf3bb0c0 |
| mair1989/13_娇娜.txt | c4a44ed3a63ea08c1d0ac93cb80dc3f561fa11fdf7c523ced2b05b87db6659ed |
| mair1989/14_妖术.txt | 1b74e1dc13929320dc17e396237d85271bb670476b53ba311808e25c2c164986 |
| mair1989/21_画皮.txt | ec50eaa5b69f5416eca9bbea004cc460d07dbe4fac29e39880f85d67ba2bb35a |
| mair1989/26_婴宁.txt | 762d501fc07f017d3ba047c3aa3b0dcba502cd3b1d28309c9adabb8e401abf79 |
| mair1989/27_聂小倩.txt | 5c8cf45acaf968069f07cce5449eb1e73aa50019de71e5a3f016e3a1945a8120 |
| mair1989/34_侠女.txt | 27d1f4883d7568153e733da25b6473e47e81ee0f84d3b4d27b68796f6d351c04 |
| minford/01_考城隍.txt | 0fc595827ae5355641d3ea1ac8d736ba27440ffab0926c2cdefc2df84f45ec49 |
| minford/02_尸变.txt | 1c8bbfee137286d5d9d8d1d55a5de52601b3c0034e3fe81efb2a1fd20271a72c |
| minford/03_画壁.txt | 4b98eaee0a959310f36481f394a37f88dff2ee5e1134c90a62205a13f6eedddc |
| minford/05_偷桃.txt | 2729adf41e53bf000b6d32afc6e66c3d4b0fbbf1075f5a9ecf071f4a875be33c |
| minford/06_种梨.txt | 49b4ce2d7feb73b83de525e25a5f484f134882b3c9eff02221e076074ee8e6f2 |
| minford/07_劳山道士.txt | ac07ec91c400862834ec7b1f1ad189a3c1d271d6c9ee0d0ff50d31606f0aeb3f |
| minford/08_长清僧.txt | ab14aeebd6c870a3ad58e9a108a53335ec26f056a5512a54687226e7a00e6877 |
| minford/09_蛇人.txt | d4722d7539efdbb1c4e5a23e90e75a6820ba4cdd7817f6332acb2b9f899137c6 |
| minford/12_狐嫁女.txt | 4261753665b24d83d5f88fa203506d0a04cb5a702698aef70eab86f6c8b02224 |
| minford/13_娇娜.txt | 2385f69771ffbc30ea9f6f6799ca648a13b78ef2619d2460a8e25074864d31e2 |
| minford/14_妖术.txt | d3ee8ad397fa67d0bc5de99e4a9cecd44749349c662ce6a63f113f4567c7231d |
| minford/15_野狗.txt | d52ff0cfc598d5ca4d582db5b0070e7082cc6eb256362d253328c1b3b7ffde77 |
| minford/16_三生.txt | 4582f36aa694cc8e3ff581263f138559c2dde7c8c4ddbbdc316c7ad5ac52e030 |
| minford/17_叶生.txt | 77fdd59ca85a5aa1338ed6e5ebb6c6e12d2233eff7f5cf8d451307d5d5b5b2b7 |
| minford/21_画皮.txt | 504bdc96ec4f9799f222dd5f3a819e9a7546348409eec0a5d1dc45f0e9b44533 |
| minford/22_贾儿.txt | d6cafa5acae5d35a17ff8ce1ede87f2cedb555a25eb373adb5d789c8ed03794b |
| minford/24_董生.txt | d989ccc9957ae891bc8803692c469b91633a2fcc05232a391ec3aa6df9238de6 |
| minford/26_婴宁.txt | 96367aedf8c13983f2f485a902e785b5674a98a4c2b426d88fbae381f57fe490 |
| minford/27_聂小倩.txt | 8605164b37514ad0ac24374af27bb3c3d76c6159f2a88eb84db5b86a3cc52ad9 |
| minford/29_地震.txt | cb617c2ba7962f865863147e58013770fe0fd965b221ed00c4c66555c7e11691 |
| minford/30_海公子.txt | 33bc6011988d44704ddb4c09240790bdc86f13bdb304b1e0b8feeb3fff0eee02 |
| minford/31_丁前溪.txt | 10f594892fe38e67281155c572e9bcd82698f1bbe607930d0d0136c01b3e7fce |
| minford/38_巧娘.txt | cdbbb59ed118afb13b3feababee8839709c6a6b6f0d8bcfcb0412c22b04b8a05 |
| minford/39_口技.txt | 04f8d8451d8432015c233ffb9733f3802b418ee4e3db8b80f6b16a813ab04757 |
| minford/40_潍水狐.txt | 93e3494cad81a57b1ffadc0dc8945955de5e0f0ab687fd2b3bbcaf50185facb3 |
| minford/46_黄九郎.txt | a9e4e933a68b2616e84463ea8f6ef4e128f5fac905b97e4d433fa4d264bbf107 |
| minford/47_连琐.txt | b794f4eba21dfd7bdc58e1625f61cf7315203193b22f52575f48b230b7431d73 |

## 4. 结论
新增 35 篇通过质检，可用于 v4 分析。Mair 8 篇为 OCR 文本，估计残留词错误率约 0.25%，v4 计划中设置排除这 8 篇的敏感性分析。
