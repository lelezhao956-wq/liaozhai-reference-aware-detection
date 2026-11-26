# 3. 区分年代和译者（探索性）

各译者的人机差距（S1 − 人工，两模型平均的 d_z）、译者之间的差异，以及两者的对比见表。年代：Giles 1916；Mair 1989、文库 1997（据外部书目，待核实）。文库↔Mair 为非配对比较，受篇目内容影响；Mair↔Giles 只有 3 篇，只作描述。
comparison | mean |d| over 14 features | note
human–machine gap (zhang) | 0.807 | S1 vs human, both-model average
human–machine gap (mair) | 1.215 | S1 vs human, both-model average
human–machine gap (giles) | 1.429 | S1 vs human, both-model average
human–human (giles-zhang) | 1.641 | paired d_z
human–human (mair-zhang) | 0.858 | unpaired d
gap profile zhang vs mair | same sign 9/14; Spearman rho +0.32 | 
gap profile zhang vs giles | same sign 4/14; Spearman rho -0.35 | 
gap profile mair vs giles | same sign 3/14; Spearman rho -0.61 | 
