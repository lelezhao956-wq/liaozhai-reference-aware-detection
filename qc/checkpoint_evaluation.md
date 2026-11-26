# 检查点：evaluation（评估阶段）

生成时间：2026-11-24 10:30（马来西亚时间）；只在本地运行。

**结论：通过**

## 检查项
- 分析代码提交历史：46b4990 2026-11-24 10:29:25 +0800 Formal analysis code (AUROC primary, Kiwi non-inferiority, style distance, mixed models, Holm, bootstrap) + shuffled-label dry run；真实数据运行时 scripts/ 无未提交修改：是
- 假数据试跑：dryrun_shuffled_labels，bootstrap 10000 次，各比较均无显著差异（符合预期）
- 结果文件齐全：是；results/ 共 21 个文件
- COMET-Kiwi 覆盖：每个“模型 × 系统”单元均为 105 个篇 × 运行（主库 35 × 3）；参考型 COMET 与 Kiwi 的子片段分数无缺失（缺失即中止，运行正常完成）
- 文本表示：无超长块；COMET 超长片段按补充 3 切分，切分后无超长（results/length_check_*.md）
- B 组剔除规则：5 项 B 组特征与 A 组的最大 |r| 均 < 0.7，无剔除
- 费用：本阶段未调用付费 API；累计 OpenAI $38.83，DeepSeek $6.77
