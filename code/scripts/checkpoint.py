"""阶段检查点（只在本地运行，不调用 API）。生成 qc/checkpoint_<阶段名>.md，打包备份，git 提交。
用法: python scripts/checkpoint.py <阶段名>
  deepseek_full            DeepSeek 全量（全部 6 个步骤）
  openai_round1|2|3        OpenAI 第 n 轮 Batch 取回后（检查截至该轮应完成的步骤）
  final                    全部完成后（两模型、全部步骤）
判定：缺失 >2%、截断 >1%、费用超预估 30% 以上，或影响后续阶段的问题 → 必须暂停（退出码 2）。
"""
import csv, difflib, json, re, statistics, subprocess, sys, tarfile, time
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C

t_start = time.time()
cfg = C.load_cfg(); NAME = sys.argv[1]
MID = {'openai': cfg['models']['openai']['id'], 'deepseek': cfg['models']['deepseek']['id']}
ROUND_STEPS = {1: ['S1_translate'], 2: ['S1_translate', 'S2_selfreview', 'S3_cultural', 'S3_style'],
               3: [s for v in cfg['systems'].values() for s in v]}
ALL = [(sysn, st) for sysn, v in cfg['systems'].items() for st in v]
if NAME == 'deepseek_full': models, steps = ['deepseek'], ALL
elif NAME.startswith('openai_round'): models, steps = ['openai'], [x for x in ALL if x[1] in ROUND_STEPS[int(NAME[-1])]]
elif NAME == 'final': models, steps = ['openai', 'deepseek'], ALL
else: sys.exit('未知阶段名')
stories = [s['id'] for s in cfg['stories']]; npar = {s['id']: s['paragraphs'] for s in cfg['stories']}
review = set(cfg['review_steps'])

# ---------- 读取记录 ----------
recs_all = [json.loads(l) for l in open(C.ROOT / 'logs' / 'calls.jsonl', encoding='utf-8')]
recs_all = [r for r in recs_all if r['stage'] == 'full' and r['model_key'] in models]
sup_p = C.ROOT / 'logs' / 'superseded.csv'
superseded = {tuple(l.split(',')[1:3]) for l in sup_p.read_text(encoding='utf-8').splitlines()} if sup_p.exists() else set()
recs = [r for r in recs_all if (r['call_id'], str(r.get('request_hash'))) not in superseded]   # 有效记录（排除被取代的旧调用）
by_id = defaultdict(list)
for r in recs: by_id[r['call_id']].append(r)
issues_pause, issues_cont, lines = [], [], []
P = lines.append


def final_rec(m, sysn, run, story, step):
    """该调用的有效记录：优先 rerun1（若成功），否则原始调用。"""
    base = C.call_id(m, sysn, run, story, step)
    for cid in (base + '-rerun1', base):
        ok = [r for r in by_id.get(cid, []) if r.get('ok') and r.get('accepted', True)]
        if ok: return ok[-1]
    return None


def text_of(r):
    return json.loads((C.ROOT / 'raw' / 'full' / f'{r["call_id"]}.json').read_text(encoding='utf-8'))['parsed']['text']


# ---------- A. 完整性 ----------
expected = [(m, sysn, run, st, step) for m in models for run in cfg['runs'] for st in stories for sysn, step in steps]
missing, got = [], {}
for k in expected:
    r = final_rec(*k)
    if r is None: missing.append(k)
    else: got[k] = r
miss_rate = len(missing) / len(expected)
P(f'## A. 完整性\n- 预期调用（有效结果）：{len(expected)}；实际 {len(got)}；缺失 {len(missing)}（{miss_rate:.2%}）')
for k in missing[:50]: P(f'  - 缺失：{C.call_id(*k)}')
if miss_rate > 0.02: issues_pause.append(f'缺失 {miss_rate:.2%} > 2%')
elif missing: issues_cont.append(f'缺失 {len(missing)} 条')
# 输出文件存在、非空、哈希一致
bad_files = []
for k, r in got.items():
    if k[4] == cfg['final_step'][k[1]]:
        p = C.ROOT / (r.get('output_path') or '')
        if not r.get('output_path') or not p.exists() or p.stat().st_size == 0: bad_files.append(f'{r["call_id"]} 输出文件缺失或为空')
        elif C.sha256_file(p) != r.get('output_sha256'): bad_files.append(f'{r["call_id"]} 输出文件哈希与记录不一致')
    if not (C.ROOT / 'raw' / 'full' / f'{r["call_id"]}.json').exists(): bad_files.append(f'{r["call_id"]} raw 缺失')
n_final = sum(1 for k in got if k[4] == cfg['final_step'][k[1]])
P(f'- 最终译文文件：{n_final} 个与记录对应；文件或哈希问题 {len(bad_files)} 个')
for b in bad_files[:30]: P(f'  - {b}')
if bad_files: issues_pause.append(f'{len(bad_files)} 个输出文件或哈希问题')
# 重复与覆盖
dup = {cid: len(v) for cid, v in by_id.items() if max(Counter(r.get('request_hash') for r in v if r.get('ok')).values() or [0]) > 1}
P(f'- 同一调用 ID 有多条成功记录（可能覆盖）：{len(dup)}')
for cid, n in list(dup.items())[:20]: P(f'  - {cid} ×{n}')
if dup: issues_cont.append(f'{len(dup)} 个调用 ID 重复')
hashes = Counter(r.get('output_sha256') for k, r in got.items() if r.get('output_sha256'))
same = [h for h, n in hashes.items() if n > 1]
P(f'- 内容完全相同的不同输出文件：{sum(hashes[h] for h in same)} 个（{len(same)} 组）')

# ---------- B. 质量 ----------
P('\n## B. 质量')
qc_fail, trunc, ratios, texts = [], 0, defaultdict(list), {}
rev_trunc, rev_n = defaultdict(list), Counter()
for k, r in got.items():
    t = text_of(r); texts[k] = t
    probs = C.qc(t, npar[k[3]], r['finish_reason'], k[4] in review)
    if k[4] in review and re.search(r'(?m)^\s*\**P1\.\**\s', t) and len(t.split()) > 200:
        probs.append('疑似重写译文而非意见列表')
    is_trunc = r['finish_reason'] not in ('stop', 'completed')
    if k[4] in review:
        if is_trunc: rev_trunc[k[0]].append(r['call_id'])
        probs = [q for q in probs if not q.startswith('finish_reason=')]
        rev_n[k[0]] += 1
    elif is_trunc: trunc += 1
    if probs: qc_fail.append((r['call_id'], probs))
    if k[4] not in review:
        h = C.hanzi(C.source_paras(cfg, k[3])[0]); ratios[(k[0], k[1])].append((len(t.split()) / h, r['call_id']))
n_tr = sum(1 for k in got if k[4] not in review)
trunc_rate = trunc / max(1, n_tr)
P(f'- 质检不通过（不含评审截断）：{len(qc_fail)}；译文截断（finish_reason 异常）：{trunc}/{n_tr}（{trunc_rate:.2%}）')
for m in models:
    if rev_n[m]: P(f'- 评审截断（2000 上限下重跑一次后仍截断，已接受；不作为暂停条件）{MID[m]}：{len(rev_trunc[m])}/{rev_n[m]}（{len(rev_trunc[m]) / rev_n[m]:.2%}）' + ''.join(f'\n  - {c}' for c in rev_trunc[m][:20]))
for cid, pr in qc_fail[:40]: P(f'  - {cid}：{"; ".join(pr)}')
if trunc_rate > 0.01: issues_pause.append(f'终稿译文截断 {trunc_rate:.2%} > 1%')
elif qc_fail: issues_cont.append(f'{len(qc_fail)} 条质检不通过（规则内已重跑过一次的列入待处理）')
for m in models:
    for st in sorted(review):
        ws = [len(t.split()) for k, t in texts.items() if k[0] == m and k[4] == st]
        if ws: P(f'- 评审意见词数 {MID[m]} {st}：n={len(ws)}，中位 {statistics.median(ws)}，四分位 {statistics.quantiles(ws, n=4)[0] if len(ws) > 1 else ws[0]:.0f}–{statistics.quantiles(ws, n=4)[2] if len(ws) > 1 else ws[0]:.0f}，最大 {max(ws)}，超过 250 词 {sum(w > 250 for w in ws)}（{sum(w > 250 for w in ws) / len(ws):.0%}；只报告，不判为不合格）')
P('- 长度比（英文词数 / 汉字数）异常值，偏离 3 个标准差以上：')
n_out = 0
for (m, sysn), v in sorted(ratios.items()):
    xs = [x for x, _ in v]
    if len(xs) < 3: continue
    mu, sd = statistics.mean(xs), statistics.pstdev(xs)
    outl = [(x, c) for x, c in v if sd and abs(x - mu) > 3 * sd]; n_out += len(outl)
    P(f'  - {MID[m]} {sysn}：均值 {mu:.3f}，标准差 {sd:.3f}，异常 {len(outl)}' + ''.join(f'\n    - {c}：{x:.3f}' for x, c in outl))
# 修改是否真的发生（S2、S3 最终译文 vs 同一运行编号的 S1 初稿）
P('- 修改是否发生（最终译文与 S1 初稿的词序列相似度）：')
for m in models:
    for sysn in ('S2', 'S3'):
        fs = cfg['final_step'][sysn]; sims = []
        for run in cfg['runs']:
            for st in stories:
                a, b = texts.get((m, 'S1', run, st, 'S1_translate')), texts.get((m, sysn, run, st, fs))
                if a and b: sims.append(difflib.SequenceMatcher(None, a.split(), b.split(), autojunk=False).ratio())
        if sims:
            ident = sum(s == 1.0 for s in sims); near = sum(s > 0.98 for s in sims)
            P(f'  - {MID[m]} {sysn}：{len(sims)} 对；完全相同 {ident}（{ident / len(sims):.1%}）；相似度 >0.98：{near}（{near / len(sims):.1%}）；中位相似度 {statistics.median(sims):.3f}')
# 3 次运行完全相同
P('- 同一系统、同一篇的 3 次运行输出完全相同（检查 temperature 是否生效）：')
for m in models:
    for sysn, step in steps:
        if step != cfg['final_step'][sysn]: continue
        same3 = [st for st in stories if len({C.sha256_text(texts[(m, sysn, r, st, step)]) for r in cfg['runs'] if (m, sysn, r, st, step) in texts}) == 1
                 and all((m, sysn, r, st, step) in texts for r in cfg['runs'])]
        P(f'  - {MID[m]} {sysn}：{len(same3)} 篇' + (f'（{"、".join(same3[:10])}）' if same3 else ''))
        if len(same3) > len(stories) * 0.5: issues_pause.append(f'{MID[m]} {sysn} 过半篇目 3 次运行完全相同，temperature 可能未生效')

# ---------- C. 费用 ----------
P('\n## C. 费用')
led = list(csv.DictReader(open(C.ROOT / 'logs' / 'cost_ledger.csv', encoding='utf-8')))
for m in models:
    ids_all = {r['call_id'] for r in recs_all}
    led_m = sum(float(x['cost_usd']) for x in led if x['model_key'] == m and x['call_id'] in ids_all and (x['note'] == 'full' or x['note'].startswith('batch ')))  # 试跑与全量调用 ID 相同，按阶段区分
    rec_m = sum(r.get('cost_usd', 0) for r in recs_all if r['model_key'] == m and r.get('ok'))
    inp = sum(r.get('input_tokens', 0) for r in recs_all if r['model_key'] == m and r.get('ok'))
    hit = sum(r.get('cache_hit', 0) for r in recs_all if r['model_key'] == m and r.get('ok'))
    outp = sum(r.get('output_tokens', 0) for r in recs_all if r['model_key'] == m and r.get('ok'))
    rsn = sum(r.get('reasoning_tokens', 0) for r in recs_all if r['model_key'] == m and r.get('ok'))
    tot = C.ledger_totals()[m]; cap = cfg['budget_usd'][m]
    P(f'- {MID[m]}：本阶段账本合计 ${led_m:.4f}；calls.jsonl usage 合计 ${rec_m:.4f}；{"一致" if abs(led_m - rec_m) < 1e-3 else "**不一致**"}')
    P(f'  - 输入 {inp:,}（缓存命中 {hit:,}，命中率 {hit / max(1, inp):.1%}）；输出 {outp:,}；推理 {rsn:,}')
    P(f'  - 模型累计（含试跑）${tot:.4f}；上限 ${cap}；余额 ${cap - tot:.2f}')
    if abs(led_m - rec_m) >= 1e-3: issues_pause.append(f'{m} 账本与 usage 不一致')
    est_col = {'openai': 'openai_batch', 'deepseek': 'deepseek_offpeak'}[m]
    ests = [x for x in csv.reader(open(C.ROOT / 'logs' / 'estimates.csv', encoding='utf-8')) if len(x) > 6 and x[1] == 'full' and x[2] == est_col]
    if ests:
        full_est = float(ests[-1][6]); done_calls = len(got and [k for k in got if k[0] == m]); frac = done_calls / (len(cfg['runs']) * len(stories) * sum(len(v) for v in cfg['systems'].values()))
        stage_est = full_est * frac
        P(f'  - 预估（tiktoken，不计缓存，按已完成调用比例折算）${stage_est:.2f}；实际 ${rec_m:.2f}；偏差 {(rec_m / stage_est - 1) if stage_est else 0:+.0%}')
        if stage_est and rec_m > stage_est * 1.3: issues_pause.append(f'{m} 实际花费超预估 30% 以上')
        if frac > 0 and frac < 1:
            P(f'  - 按实际数据重新推算剩余费用：约 ${rec_m / frac * (1 - frac):.2f}（全量合计约 ${rec_m / frac:.2f}）')

# ---------- D. 记录与备份 ----------
P('\n## D. 记录与备份')
for f in ['repro/METHODS_NOTES.md', 'repro/LAB_NOTEBOOK.md', 'repro/DEVIATIONS.md', 'STATUS.md']:
    p = C.ROOT / f; age = (time.time() - p.stat().st_mtime) / 3600
    P(f'- {f}：最后修改 {C.myt(C.dt.datetime.fromtimestamp(p.stat().st_mtime, C.dt.timezone.utc)).strftime("%m-%d %H:%M")}（{age:.1f} 小时前）')

# ---------- E. 判定 ----------
verdict = '必须暂停' if issues_pause else ('有问题但可继续' if issues_cont else '通过')
head = [f'# 检查点：{NAME}', f'生成时间：{C.myt(C.utcnow()).strftime("%Y-%m-%d %H:%M")}（马来西亚时间）；只在本地运行，未调用 API；config SHA-256 {cfg["_sha256"][:16]}…',
        f'\n**结论：{verdict}**']
if issues_pause: head.append('- 必须暂停的原因：' + '；'.join(issues_pause))
if issues_cont: head.append('- 有问题但可继续：' + '；'.join(issues_cont))
out = C.ROOT / 'qc' / f'checkpoint_{NAME}.md'
C.write_atomic(out, '\n'.join(head + [''] + lines) + f'\n\n检查耗时 {time.time() - t_start:.0f} 秒（不含备份与 git）。\n')
# 备份（不含 raw/、.venv/、backups/）
bd = C.ROOT / 'backups'; bd.mkdir(exist_ok=True)
tgz = bd / f'spar聊斋_{C.myt(C.utcnow()).strftime("%Y%m%d_%H%M")}_{NAME}.tar.gz'
with tarfile.open(tgz, 'w:gz') as tf:
    for p in C.ROOT.iterdir():
        if p.name not in ('raw', '.venv', 'backups', '.git'): tf.add(p, arcname=f'spar聊斋/{p.name}')
subprocess.run(['git', '-C', str(C.ROOT), 'add', '-A'], check=True)
subprocess.run(['git', '-C', str(C.ROOT), '-c', 'user.name=Lelezhao', '-c', 'user.email=355891474+lelezhao956-wq@users.noreply.github.com', 'commit', '-q', '-m',
                f'Checkpoint {NAME}: {verdict}\n\nAutomated local checkpoint report qc/checkpoint_{NAME}.md; backup {tgz.name}.\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'])
C.log_event(f'checkpoint {NAME}: {verdict}')
print(f'结论：{verdict}'); print('\n'.join(head[3:])); print('报告', out.relative_to(C.ROOT), '| 备份', tgz.name, f'| 耗时 {time.time() - t_start:.0f}s')
sys.exit(2 if issues_pause else (1 if issues_cont else 0))
