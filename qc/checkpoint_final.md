# 检查点：final
生成时间：2026-11-24 02:04（马来西亚时间）；只在本地运行，未调用 API；config SHA-256 7f5862bb03cb9de2…

**结论：有问题但可继续**
- 有问题但可继续：1 条质检不通过（规则内已重跑过一次的列入待处理）

## A. 完整性
- 预期调用（有效结果）：1548；实际 1548；缺失 0（0.00%）
- 最终译文文件：774 个与记录对应；文件或哈希问题 0 个
- 同一调用 ID 有多条成功记录（可能覆盖）：0
- 内容完全相同的不同输出文件：0 个（0 组）

## B. 质量
- 质检不通过（不含评审截断）：1；译文截断（finish_reason 异常）：0/774（0.00%）
- 评审截断（2000 上限下重跑一次后仍截断，已接受；不作为暂停条件）gpt-5.5：0/387（0.00%）
- 评审截断（2000 上限下重跑一次后仍截断，已接受；不作为暂停条件）deepseek-v4-pro：10/387（2.58%）
  - deepseek-S3-r2-17-S3_style
  - deepseek-S3-r2-19-S3_style
  - deepseek-S2-r2-22-S2_selfreview
  - deepseek-S2-r2-26-S2_selfreview
  - deepseek-S3-r2-36-S3_style
  - deepseek-S2-r2-38-S2_selfreview
  - deepseek-S3-r2-41-S3_style
  - deepseek-S2-r3-13-S2_selfreview
  - deepseek-S2-r3-26-S2_selfreview
  - deepseek-S3-r3-36-S3_style
  - openai-S1-r3-25-S1_translate-rerun1：含汉字
- 评审意见词数 gpt-5.5 S2_selfreview：n=129，中位 287，四分位 270–304，最大 407，超过 250 词 120（93%；只报告，不判为不合格）
- 评审意见词数 gpt-5.5 S3_cultural：n=129，中位 289，四分位 270–306，最大 364，超过 250 词 118（91%；只报告，不判为不合格）
- 评审意见词数 gpt-5.5 S3_style：n=129，中位 304，四分位 290–318，最大 368，超过 250 词 129（100%；只报告，不判为不合格）
- 评审意见词数 deepseek-v4-pro S2_selfreview：n=129，中位 488，四分位 394–602，最大 1382，超过 250 词 129（100%；只报告，不判为不合格）
- 评审意见词数 deepseek-v4-pro S3_cultural：n=129，中位 418，四分位 340–511，最大 792，超过 250 词 124（96%；只报告，不判为不合格）
- 评审意见词数 deepseek-v4-pro S3_style：n=129，中位 531，四分位 435–664，最大 1386，超过 250 词 129（100%；只报告，不判为不合格）
- 长度比（英文词数 / 汉字数）异常值，偏离 3 个标准差以上：
  - deepseek-v4-pro S1：均值 1.497，标准差 0.072，异常 3
    - deepseek-S1-r1-39-S1_translate：1.274
    - deepseek-S1-r2-16-S1_translate：1.736
    - deepseek-S1-r2-39-S1_translate：1.265
  - deepseek-v4-pro S2：均值 1.495，标准差 0.073，异常 2
    - deepseek-S2-r2-16-S2_revise：1.753
    - deepseek-S2-r3-39-S2_revise：1.246
  - deepseek-v4-pro S3：均值 1.495，标准差 0.075，异常 3
    - deepseek-S3-r1-39-S3_final：1.257
    - deepseek-S3-r2-16-S3_final：1.755
    - deepseek-S3-r2-39-S3_final：1.253
  - gpt-5.5 S1：均值 1.536，标准差 0.061，异常 3
    - openai-S1-r1-39-S1_translate：1.298
    - openai-S1-r2-39-S1_translate：1.285
    - openai-S1-r3-39-S1_translate：1.323
  - gpt-5.5 S2：均值 1.536，标准差 0.060，异常 3
    - openai-S2-r1-39-S2_revise：1.289
    - openai-S2-r2-39-S2_revise：1.304
    - openai-S2-r3-39-S2_revise：1.323
  - gpt-5.5 S3：均值 1.536，标准差 0.064，异常 3
    - openai-S3-r1-39-S3_final：1.302
    - openai-S3-r2-39-S3_final：1.298
    - openai-S3-r3-39-S3_final：1.291
- 修改是否发生（最终译文与 S1 初稿的词序列相似度）：
  - gpt-5.5 S2：129 对；完全相同 0（0.0%）；相似度 >0.98：26（20.2%）；中位相似度 0.964
  - gpt-5.5 S3：129 对；完全相同 0（0.0%）；相似度 >0.98：0（0.0%）；中位相似度 0.932
  - deepseek-v4-pro S2：129 对；完全相同 0（0.0%）；相似度 >0.98：27（20.9%）；中位相似度 0.964
  - deepseek-v4-pro S3：129 对；完全相同 0（0.0%）；相似度 >0.98：5（3.9%）；中位相似度 0.938
- 同一系统、同一篇的 3 次运行输出完全相同（检查 temperature 是否生效）：
  - gpt-5.5 S1：0 篇
  - gpt-5.5 S2：0 篇
  - gpt-5.5 S3：0 篇
  - deepseek-v4-pro S1：0 篇
  - deepseek-v4-pro S2：0 篇
  - deepseek-v4-pro S3：0 篇

## C. 费用
- gpt-5.5：本阶段账本合计 $19.7154；calls.jsonl usage 合计 $19.7154；一致
  - 输入 2,798,944（缓存命中 825,600，命中率 29.5%）；输出 971,710；推理 0
  - 模型累计（含试跑）$20.8198；上限 $35；余额 $14.18
  - 预估（tiktoken，不计缓存，按已完成调用比例折算）$22.08；实际 $19.72；偏差 -11%
- deepseek-v4-pro：本阶段账本合计 $3.3700；calls.jsonl usage 合计 $3.3700；一致
  - 输入 3,461,130（缓存命中 2,292,352，命中率 66.2%）；输出 1,286,977；推理 0
  - 模型累计（含试跑）$3.6375；上限 $15；余额 $11.36
  - 预估（tiktoken，不计缓存，按已完成调用比例折算）$3.74；实际 $3.37；偏差 -10%

## D. 记录与备份
- repro/METHODS_NOTES.md：最后修改 11-24 01:24（0.7 小时前）
- repro/LAB_NOTEBOOK.md：最后修改 11-24 01:24（0.7 小时前）
- repro/DEVIATIONS.md：最后修改 11-24 01:14（0.8 小时前）
- STATUS.md：最后修改 11-24 02:04（0.0 小时前）

检查耗时 3 秒（不含备份与 git）。
