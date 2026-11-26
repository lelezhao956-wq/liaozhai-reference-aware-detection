# 5. S4 模仿检验（探索性）

主要指标为文本表示距离（1 − cos）；风格距离作补充。19 篇为文库与 Giles 共有的篇目（均按 scope_filter 过滤）。
- gpt-5.5 / Zhang (filtered) / embedding distance (1 − cos)：Δ(S4−S1) = -0.0075 [-0.0201, +0.0048]
- gpt-5.5 / Zhang (filtered) / style distance (14 features)：Δ(S4−S1) = -0.2629 [-0.3823, -0.1430]
- gpt-5.5 / Giles 1916 / embedding distance (1 − cos)：Δ(S4−S1) = +0.0058 [-0.0016, +0.0140]
- gpt-5.5 / Giles 1916 / style distance (14 features)：Δ(S4−S1) = +0.6194 [+0.5125, +0.7368]
- gpt-5.5 / Zhang (all 35, unfiltered; supplementary) / embedding distance (1 − cos)：Δ(S4−S1) = -0.0085 [-0.0161, -0.0009]
- gpt-5.5 / Zhang (all 35, unfiltered; supplementary) / style distance (14 features)：Δ(S4−S1) = -0.2730 [-0.3551, -0.1902]
- deepseek-v4-pro / Zhang (filtered) / embedding distance (1 − cos)：Δ(S4−S1) = -0.0028 [-0.0116, +0.0056]
- deepseek-v4-pro / Zhang (filtered) / style distance (14 features)：Δ(S4−S1) = -0.1368 [-0.2810, -0.0205]
- deepseek-v4-pro / Giles 1916 / embedding distance (1 − cos)：Δ(S4−S1) = -0.0050 [-0.0150, +0.0031]
- deepseek-v4-pro / Giles 1916 / style distance (14 features)：Δ(S4−S1) = +0.3493 [+0.2123, +0.5013]
- deepseek-v4-pro / Zhang (all 35, unfiltered; supplementary) / embedding distance (1 − cos)：Δ(S4−S1) = -0.0058 [-0.0126, +0.0002]
- deepseek-v4-pro / Zhang (all 35, unfiltered; supplementary) / style distance (14 features)：Δ(S4−S1) = -0.1076 [-0.1977, -0.0260]
