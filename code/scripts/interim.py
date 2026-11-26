"""中期查看（只用于决定是否继续；不做正式检验，预注册与特征清单不因此修改）。
用法: python scripts/interim.py deepseek|openai
指定模型的 S1/S2/S3（run1–3）与人工译文（方案 B 主库 35 篇），按整篇计算 A、B 两组特征。
输出：qc/features_interim_deepseek.csv（逐篇特征值，不含任何译文文本）、qc/interim_deepseek.md
"""
import csv, math, statistics, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C, features as F

t0 = time.time()
cfg = C.load_cfg(); corpus = cfg['_corpus']
man = list(csv.DictReader(open(corpus / 'MANIFEST.csv', encoding='utf-8-sig')))
main = sorted(r['文件名'].split('/')[1][:-4] for r in man if r['文件名'].startswith('dzwk/') and r['分组'] == '方案B主库')
assert len(main) == 35
MK = sys.argv[1]; MID = cfg['models'][MK]['id']; TAG = {'deepseek': 'deepseek', 'openai': 'gpt55'}[MK]
rows = []
for st in main:
    name = st.split('_', 1)[1]
    p = corpus / 'dzwk' / f'{st}.txt'
    rows.append({'story': st, 'system': 'HUMAN', 'run': 0, 'sha256': C.sha256_file(p), **F.compute(p.read_text(encoding='utf-8'))})
    for sysn in ('S1', 'S2', 'S3'):
        for run in cfg['runs']:
            q = C.ROOT / 'outputs' / f'{MID}_{sysn}_run{run}' / f'{name}.txt'
            rows.append({'story': st, 'system': sysn, 'run': run, 'sha256': C.sha256_file(q), **F.compute(q.read_text(encoding='utf-8'))})
cols = ['story', 'system', 'run', 'sha256'] + F.A + F.B + ['_words', '_sentences', '_paragraphs']
with open(C.ROOT / 'qc' / f'features_interim_{TAG}.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)

# ---------- 描述统计 ----------
FEATS = F.A + F.B
hum = {r['story']: r for r in rows if r['system'] == 'HUMAN'}
def runavg(sysn, st, k):
    v = [r[k] for r in rows if r['system'] == sysn and r['story'] == st and not math.isnan(r[k])]
    return statistics.mean(v) if v else float('nan')
sysavg = {s: {st: {k: runavg(s, st, k) for k in FEATS} for st in main} for s in ('S1', 'S2', 'S3')}
def ok(x): return x is not None and not math.isnan(x)
def paired_d(s, k):
    diffs = [sysavg[s][st][k] - hum[st][k] for st in main if ok(sysavg[s][st][k]) and ok(hum[st][k])]
    if len(diffs) < 3: return float('nan'), float('nan'), len(diffs)
    sd = statistics.stdev(diffs)
    return statistics.mean(diffs), (statistics.mean(diffs) / sd if sd else float('nan')), len(diffs)

out = [f'# 中期查看：{MID} S1–S3 与人工译文的特征差异（描述统计）', '',
       f'生成时间：{C.myt(C.utcnow()).strftime("%Y-%m-%d %H:%M")}（马来西亚时间）。**这是中期查看，只用于决定是否继续实施 SPAR；只做描述统计和效应量，不做正式检验；预注册和特征清单（config/features_v1.0.yaml）都没有因此修改。**',
       '', f'- 人工译文：方案 B 主库 35 篇（corpus/v1.0/dzwk/，只引用 SHA-256）；机译：{MID} S1/S2/S3 × run1–3（outputs/）；特征按整篇计算，实现见 scripts/features.py（impl-1）。',
       '- 效应量：以篇为单位配对，3 次运行先取篇内均值（**仅限本次描述性查看**；正式分析按预注册把运行编号作为嵌套随机效应，不先取平均）。d = 平均差 / 差值标准差（d_z）。', '']
out += ['## 1. 各特征均值与配对 Cohen\'s d（系统 − 人工）', '', '| 组 | 特征 | 人工均值 | S1 均值 | S2 均值 | S3 均值 | d(S1) | d(S2) | d(S3) | n |', '|---|---|---|---|---|---|---|---|---|---|']
dtab = {}
for k in FEATS:
    hm = statistics.mean([hum[st][k] for st in main if ok(hum[st][k])])
    ms = {s: statistics.mean([sysavg[s][st][k] for st in main if ok(sysavg[s][st][k])]) for s in ('S1', 'S2', 'S3')}
    ds = {s: paired_d(s, k) for s in ('S1', 'S2', 'S3')}; dtab[k] = ds
    out.append(f"| {'A' if k in F.A else 'B'} | {k} | {hm:.3f} | {ms['S1']:.3f} | {ms['S2']:.3f} | {ms['S3']:.3f} | {ds['S1'][1]:+.2f} | {ds['S2'][1]:+.2f} | {ds['S3'][1]:+.2f} | {ds['S1'][2]} |")

# ---------- A-B 相关（剔除规则预览） ----------
allr = [r for r in rows]
def corr(a, b):
    xs = [(r[a], r[b]) for r in allr if ok(r[a]) and ok(r[b])]
    mx, my = statistics.mean(x for x, _ in xs), statistics.mean(y for _, y in xs)
    sx = math.sqrt(sum((x - mx) ** 2 for x, _ in xs)); sy = math.sqrt(sum((y - my) ** 2 for _, y in xs))
    return sum((x - mx) * (y - my) for x, y in xs) / (sx * sy)
out += ['', '## 2. A–B 相关（预注册剔除规则的预览：|r| ≥ 0.7）', '', '| B 组特征 | 与 A 组最大 |r| | 对应 A 特征 | 规则下是否剔除 |', '|---|---|---|---|']
Bkeep = []
for b in F.B:
    rs = [(abs(corr(a, b)), a) for a in F.A]; m, a = max(rs)
    out.append(f'| {b} | {m:.2f} | {a} | {"是" if m >= 0.7 else "否"} |')
    if m < 0.7: Bkeep.append(b)
out.append(f'\n（基于人工 + {MID} 共 {len(allr)} 个文本；正式剔除在正式分析前、纳入全部系统后执行并记入 DEVIATIONS.md。本表只是预览。）')

# ---------- B 组综合风格距离 ----------
def dist(s, st, feats):
    z = []
    for k in feats:
        hv = [hum[x][k] for x in main if ok(hum[x][k])]; mu, sd = statistics.mean(hv), statistics.pstdev(hv)
        if sd and ok(sysavg[s][st][k]) and ok(hum[st][k]): z.append(((sysavg[s][st][k] - hum[st][k]) / sd) ** 2)
    return math.sqrt(statistics.mean(z)) if z else float('nan')
out += ['', '## 3. B 组综合风格距离（按人工译文分布标准化后，逐篇到同篇人工译文的均方根距离）', '']
for label, feats in [('B 组全部 5 项', F.B), (f'按相关规则保留的 B 组（{len(Bkeep)} 项）', Bkeep)]:
    D = {s: [dist(s, st, feats) for st in main] for s in ('S1', 'S2', 'S3')}
    out.append(f'**{label}**\n\n| 系统 | 平均距离 | 中位数 |\n|---|---|---|')
    for s in ('S1', 'S2', 'S3'):
        v = [x for x in D[s] if ok(x)]; out.append(f'| {s} | {statistics.mean(v):.3f} | {statistics.median(v):.3f} |')
    for s in ('S2', 'S3'):
        diff = [a - b for a, b in zip(D[s], D['S1']) if ok(a) and ok(b)]
        sd = statistics.stdev(diff)
        out.append(f'- {s} 相对 S1：平均距离变化 {statistics.mean(diff):+.3f}（d_z = {statistics.mean(diff) / sd:+.2f}）；距离缩小的篇数 {sum(x < 0 for x in diff)}/{len(diff)}')
    out.append('')

# ---------- 合理性检查 ----------
nan_counts = {k: sum(1 for r in rows if not ok(r[k])) for k in FEATS}
single = sorted({r['story'] for r in rows if r['_paragraphs'] < 2})
extreme = []
for k in FEATS:
    v = [r[k] for r in rows if ok(r[k])]; mu, sd = statistics.mean(v), statistics.pstdev(v)
    extreme += [(k, r['story'], r['system'], r['run'], r[k]) for r in rows if ok(r[k]) and sd and abs(r[k] - mu) > 4 * sd]
out += ['## 4. 结果合理性检查', f'- 文本数：{len(rows)}（预期 35 × (1 + 3 × 3) = 350）；特征计算耗时 {time.time() - t0:.0f} 秒',
        f'- 空值（NaN）：' + '；'.join(f'{k} {n}' for k, n in nan_counts.items() if n) + ('（只出现在单段文本，按定义无法计算，属预期）' if single else ''),
        f'- 单段文本涉及的篇目：{"、".join(s.split("_", 1)[1] for s in single) or "无"}',
        f'- 极端值（偏离全体均值 4 个标准差以上）：{len(extreme)} 个' + ''.join(f'\n  - {k} {s} {sy} run{rn}：{v:.3f}' for k, s, sy, rn, v in extreme[:15]),
        '- 注意：人工译文的分段与原文不一致（例如考城隍原文 2 段、人工译文 9 段），机译则按原文分段；“段落间衔接链长度”在人机之间受分段方式影响，解读时须谨慎。']
C.write_atomic(C.ROOT / 'qc' / f'interim_{TAG}.md', '\n'.join(out) + '\n')
# 供判断用的摘要
big = [k for k in FEATS if abs(dtab[k]['S1'][1]) >= 0.5]
print('features with |d(S1)|>=0.5:', len(big), '/', len(FEATS), big)
print('B kept:', Bkeep)
print('NaN:', {k: n for k, n in nan_counts.items() if n}, 'extreme:', len(extreme), 'texts', len(rows), f'{time.time() - t0:.0f}s')
