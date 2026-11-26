# v4 第 1–2 步：桌面英译本盘点与篇目对照（只读原文件；只记元数据，不含正文）

盘点时间：2026-11-24（马来西亚时间）。范围：桌面及其子文件夹（不含项目文件夹 spar聊斋、liaozhai_study）。

| 文件 | 书名 | 译者 | 出版社 / 年份 | 格式 / 可提取性 | 是否已在 corpus/v1.0 |
|---|---|---|---|---|---|
| 聊斋志异-黄友义版本.pdf | 大中华文库《聊斋志异选》第一卷 | 张庆年、张慈云、杨毅（40 篇）；Denis C. & Victor H. Mair（8 篇） | 外文出版社 2007 | 扫描 PDF，自带 OCR 文字层 | **是**：即 v1.0 文库译文（dzwk）的出处 |
| 聊斋志异1989dennis&maris.pdf | *Strange Tales from Make-Do Studio*（51 篇） | Denis C. & Victor H. Mair | Foreign Languages Press，1989（封面、书名页） | 扫描 PDF，466 页，**无文字层，需 OCR**（本机 macOS Vision 测试可用，约 0.5 秒/页）；PDF 元数据 producer = AnnasArchive | **部分**：其中 8 篇即 v1.0 中的 Mair 8 篇。OCR 与文库对比的词序列相似度为 0.97–0.98，**同一译文** |
| (NEW)minford-Strange Tales from a Chinese Studio … 2006 … .pdf | *Strange Tales from a Chinese Studio*（104 篇） | John Minford | Penguin Classics，London 2006（ISBN 9780141928524） | 电子书转 PDF（calibre），480 页，**文字层完整，可直接提取** | **否**（新译者，现代） |
| Giles_Strange_Stories_1916_3rd_ed.pdf | *Strange Stories from a Chinese Studio*, 3rd ed. revised | H. A. Giles | Kelly & Walsh，1916 | 扫描 PDF（Internet Archive） | **是**：即 v1.0 Giles 译文的出处（同一 IA 条目） |
| 桌面 giles/ 文件夹（164 个 txt） | Giles 全书分篇文本 | H. A. Giles | 同上 | 文本 | 11-23 12:25 生成，按编号与 Giles 1916 的 164 篇对应，**疑为此前处理 Giles 时生成的中间文件**，同一来源，不是新译本 |
| 聊斋志异文化概念词语料分析/（48 篇 docx） | 原始语料 | 文库译者 | — | docx | 是（v1.0 的起点） |

其余 PDF 和 docx 是论文、投稿材料等，不是《聊斋》英译本。

## 篇目对照（以已有机译的 43 篇为准：文库张庆年等 35 篇 + Mair 8 篇）
- 更正：43 篇 = 文库 35 + Mair 8（Giles 的 3 篇即考城隍、种梨、陆判，包含在 Mair 8 篇之中）。
- 匹配方法：
  - Mair 1989：按 OCR 出的目录，并用 OCR 正文与文库译文核对；
  - Minford：按目录分篇，用 all-mpnet-base-v2 与 43 篇文库译文做相似度匹配，再用人物名和关键词逐一核对。“Up His Sleeve”经核对是巩仙，不是白于玉，已排除。

| 译本 | 年代 | 与 43 篇重合 | 重合篇目 |
|---|---|---|---|
| 文库（张庆年等） | 1997/2007（现代） | 35 | （v1.0 主库） |
| Mair & Mair | 1989（现代） | **16**（v1.0 已有 8 + **新增 8**） | 已有：考城隍、偷桃、种梨、青凤、陆判、地震、阿宝、口技；新增：画壁、劳山道士、娇娜、妖术、画皮、婴宁、聂小倩、侠女 |
| Minford | 2006（现代） | **27**（文库篇 22 + Mair 篇 5） | 考城隍、尸变、画壁、偷桃、种梨、劳山道士、长清僧、蛇人、狐嫁女、娇娜、妖术、野狗、三生、叶生、画皮、贾儿、董生、婴宁、聂小倩、地震、海公子、丁前溪、巧娘、口技、潍水狐、黄九郎、连琐（另有义鼠、快刀、斫蟒、犬奸、蛇癖 5 篇不在 43 篇内，不处理） |
| Giles | 1916（早期） | 22（v1.0 已有） | 方案 B 19 篇 + 考城隍、种梨、陆判（阿宝、偷桃 Giles 也有译文，但已按 v1.0 规则排除） |

## 两两重合篇数（43 篇内）
- 文库∩Mair(16) = 8
- 文库∩Minford = 22
- 文库∩Giles = 19
- Mair(16)∩Minford = 12
- Mair(16)∩Giles = 10
- Minford∩Giles = 15
- 文库∩Mair∩Minford = 7
- 四位译者都有 = 7：劳山道士、妖术、娇娜、婴宁、画壁、画皮、聂小倩
