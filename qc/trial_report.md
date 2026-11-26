# 试跑质检与用量（v0.9 提示词，2026-11-23 23:42–23:46 MYT）

| 调用ID | 输入 | 缓存命中 | 输出 | 推理 | finish | 费用$ | 质检 |
|---|---|---|---|---|---|---|---|
| deepseek-S2-r1-15-S2_translate | 448 | 0 | 414 | 0 | stop | 0.0011 | 通过 |
| deepseek-S3-r1-15-S3_translate | 448 | 0 | 423 | 0 | stop | 0.0011 | 通过 |
| deepseek-S1-r1-15-S1_translate | 448 | 0 | 421 | 0 | stop | 0.0011 | 通过 |
| openai-S1-r1-15-S1_translate | 486 | 0 | 436 | 0 | completed | 0.0155 | 通过 |
| openai-S2-r1-15-S2_translate | 486 | 0 | 441 | 0 | completed | 0.0157 | 通过 |
| openai-S3-r1-15-S3_translate | 486 | 0 | 440 | 0 | completed | 0.0156 | 通过 |
| deepseek-S2-r1-15-S2_selfreview | 927 | 768 | 400 | 0 | length | 0.0009 | finish_reason=length |
| deepseek-S3-r1-15-S3_cultural | 934 | 384 | 400 | 0 | length | 0.0012 | finish_reason=length |
| deepseek-S2-r1-15-S2_selfreview-rerun1 | 927 | 896 | 400 | 0 | length | 0.0008 | finish_reason=length |
| deepseek-S3-r1-15-S3_cultural-rerun1 | 934 | 896 | 400 | 0 | length | 0.0008 | finish_reason=length |
| openai-S2-r1-15-S2_selfreview | 994 | 0 | 400 | 0 | incomplete | 0.0170 | finish_reason=incomplete |
| openai-S3-r1-15-S3_cultural | 984 | 0 | 400 | 0 | incomplete | 0.0169 | finish_reason=incomplete |
| deepseek-S2-r1-15-S2_revise | 1347 | 1280 | 415 | 0 | stop | 0.0009 | 通过 |
| deepseek-S3-r1-15-S3_style | 916 | 384 | 400 | 0 | length | 0.0012 | finish_reason=length |
| openai-S2-r1-15-S2_selfreview-rerun1 | 994 | 0 | 400 | 0 | incomplete | 0.0170 | finish_reason=incomplete |
| openai-S3-r1-15-S3_cultural-rerun1 | 984 | 0 | 395 | 0 | completed | 0.0168 | 通过 |
| deepseek-S3-r1-15-S3_style-rerun1 | 916 | 896 | 400 | 0 | length | 0.0008 | finish_reason=length |
| openai-S2-r1-15-S2_revise | 1417 | 0 | 432 | 0 | completed | 0.0200 | 通过 |
| deepseek-S3-r1-15-S3_final | 1734 | 384 | 413 | 0 | stop | 0.0017 | 通过 |
| openai-S3-r1-15-S3_style | 968 | 0 | 400 | 0 | incomplete | 0.0168 | finish_reason=incomplete |
| openai-S3-r1-15-S3_style-rerun1 | 968 | 0 | 400 | 0 | incomplete | 0.0168 | finish_reason=incomplete |
| openai-S3-r1-15-S3_final | 1772 | 0 | 422 | 0 | completed | 0.0215 | 通过 |
| deepseek-S1-r1-27-S1_translate | 2930 | 0 | 4266 | 0 | stop | 0.0104 | 通过 |
| deepseek-S3-r1-27-S3_translate | 2930 | 0 | 4319 | 0 | stop | 0.0105 | 通过 |
| deepseek-S2-r1-27-S2_translate | 2930 | 0 | 4318 | 0 | stop | 0.0105 | 通过 |
| deepseek-S2-r1-27-S2_selfreview | 7313 | 7168 | 400 | 0 | length | 0.0010 | finish_reason=length |
| deepseek-S3-r1-27-S3_cultural | 7312 | 2816 | 400 | 0 | length | 0.0038 | finish_reason=length |
| deepseek-S2-r1-27-S2_selfreview-rerun1 | 7313 | 7296 | 400 | 0 | length | 0.0010 | finish_reason=length |
| deepseek-S3-r1-27-S3_cultural-rerun1 | 7312 | 7296 | 400 | 0 | length | 0.0010 | finish_reason=length |
| deepseek-S3-r1-27-S3_style | 7294 | 2816 | 400 | 0 | length | 0.0038 | finish_reason=length |
| deepseek-S3-r1-27-S3_style-rerun1 | 7294 | 7168 | 400 | 0 | length | 0.0010 | finish_reason=length |
| deepseek-S2-r1-27-S2_revise | 7733 | 7680 | 4320 | 0 | stop | 0.0088 | 通过 |
| deepseek-S3-r1-27-S3_final | 8112 | 2816 | 4322 | 0 | stop | 0.0121 | 通过 |
| openai-S3-r1-27-S3_translate | 3292 | 0 | 4343 | 0 | completed | 0.1467 | 通过 |
| openai-S2-r1-27-S2_translate | 3292 | 0 | 4378 | 0 | completed | 0.1478 | 通过 |
| openai-S1-r1-27-S1_translate | 3292 | 0 | 4363 | 0 | completed | 0.1474 | 通过 |
| openai-S3-r1-27-S3_cultural | 7693 | 2816 | 400 | 0 | incomplete | 0.0378 | finish_reason=incomplete |
| openai-S2-r1-27-S2_selfreview | 7737 | 2816 | 400 | 0 | incomplete | 0.0380 | finish_reason=incomplete |
| openai-S3-r1-27-S3_cultural-rerun1 | 7693 | 6912 | 400 | 0 | incomplete | 0.0194 | finish_reason=incomplete |
| openai-S2-r1-27-S2_selfreview-rerun1 | 7737 | 6912 | 400 | 0 | incomplete | 0.0196 | finish_reason=incomplete |
| openai-S3-r1-27-S3_style | 7677 | 2816 | 400 | 0 | incomplete | 0.0377 | finish_reason=incomplete |
| openai-S3-r1-27-S3_style-rerun1 | 7677 | 6912 | 400 | 0 | incomplete | 0.0193 | finish_reason=incomplete |
| openai-S2-r1-27-S2_revise | 8160 | 6912 | 4373 | 0 | completed | 0.1409 | 通过 |
| openai-S3-r1-27-S3_final | 8487 | 2816 | 4341 | 0 | completed | 0.1600 | 通过 |

最终译文 12 份全部通过质检（段数一致、无注释/拼音注/汉字、无拒答、未截断）。评审步骤 18 次全部截断于 400 token（含重跑），仅 1 次重跑完成（openai-S3-r1-15-S3_cultural-rerun1）。
