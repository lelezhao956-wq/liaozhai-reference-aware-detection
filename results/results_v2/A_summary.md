# A. 多步骤流程是否划算（探索性）

判定（计划第六部分）：**A 弱**
- gpt-5.5：多步骤（S2、S3、S5、SPAR）每千词成本都高于 S4：是；人译相似度（AUROC）相对 S4 无显著提升：是；质量（COMET-Kiwi）相对 S4 无显著提升：否
- deepseek-v4-pro：多步骤（S2、S3、S5、SPAR）每千词成本都高于 S4：是；人译相似度（AUROC）相对 S4 无显著提升：是；质量（COMET-Kiwi）相对 S4 无显著提升：否

术语：AUROC 衡量 human-likeness（越低越像人译），不代表 translation quality；质量见 COMET-Kiwi 与参考型 COMET。
表：A_systems.csv、A_vs_S4.csv。
