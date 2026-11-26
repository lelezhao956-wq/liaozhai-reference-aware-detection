# 探索性分析计划 v6b：Giles 版式空格检查（v6 追加；零成本；探索性）

- 撰写：2026-11-26（马来西亚时间），以 git 提交时间为准。**本计划提交之前，不运行 `explore_v6.py f1b` 的正式阶段**（--smoke 除外，写入 results_v6/smoke/，不作为结果）。
- 背景：v6 第 7 项的“统一格式”变体（NFKD 去变音符、统一引号与破折号、合并空白）没有去掉 Giles 1916 年版的版式空格。在 Giles 22 篇中，标点前空格 640 处、开引号后空格 395 处、闭引号前空格 256 处；机译和 Zhang 译文中几乎没有（抽查 300 篇机译为 0；Zhang 35 篇中开引号后空格 1 处）。这些是版本和时代的排版特征，可能成为 FT-RoBERTa 的表面线索（审稿意见 R1-M2、R3-M1）。
- 性质：在看到 v6 全部结果之后提出，探索性、描述性；**不设判定标准**，结果不论方向如何都报告。v2–v6 的结果和判定一律不改。

## 分析内容
1. 新变体 `normp`：在 v6 `normalise()` 之后，再去掉 (a) 分号、冒号、问号、感叹号、逗号、句号之前的空白；(b) 开引号之后的空白；(c) 闭引号之前的空白。代码为 `scripts/explore_v6.py` 中的 `normalise_punct()`；处理后 Giles 22 篇中三类空格计数均为 0（已在提交前核对）。
2. 训练和测试的所有文本（人工与机译）都做同样处理。LOTO 划分、超参数（3 轮、学习率 2e-5、batch 8、10% warmup、机译块 3:1 抽样）、种子 20261124 与 v6 `norm` 变体完全相同，4 位留出译者各拟合 1 次，同时对前 300 词截断版本打分。
3. 输出由 v6 `final` 阶段统一生成（f1_z3_metrics_loto.csv、paired_vs_iii_loto.csv、operating_points_v6.csv 中新增 `normp_seed20261124` 行）；与 (iii) 的配对差为未校正 p 值。

## 不做的事
- 不改动罗马化拼写（威妥玛式与拼音的转换需要人工判断，超出零成本范围），论文中作为局限说明。

## 运行
- 试跑：`.venv/bin/python scripts/explore_v6.py f1b --smoke`
- 正式：`.venv/bin/python scripts/explore_v6.py f1b && .venv/bin/python scripts/explore_v6.py final`，日志 logs/v6b.log。
- 预计 4 次拟合各约 8 分钟，加 final 约 1 分钟，合计约 35 分钟。

## 运行记录与偏离（2026-11-26 08:10 马来西亚时间，补记于续跑之前）
- 正式运行中，Zhang、Mair 两次拟合正常完成（445 s、476 s，结果已写入缓存）；Minford 拟合在 MPS 上超过 25 分钟无进展。2026-11-25 v6 `norm` 变体的 Minford 拟合在 MPS 上也出现同样的停滞。
- 处理：停止该进程，为 `f1b` 增加 `--device` 参数，**仅** Minford（以及若仍未完成的 Giles）改在 CPU 上拟合。数据、划分、超参数、种子均不变；CPU 与 MPS 的浮点差异会使结果与 MPS 上的拟合有微小差别，论文中如实注明拟合设备。
