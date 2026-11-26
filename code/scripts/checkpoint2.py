"""第二阶段检查点（只在本地运行，不调用 API）：qc/checkpoint_<名>.md + 备份（不含 raw/）+ git。
用法: python scripts/checkpoint2.py deepseek_full2 | openai_roundA | final2
退出码：0 通过；1 有问题但可继续；2 必须暂停。
暂停条件：缺失 > 2%、终稿（S4 全文）截断 > 1%、费用超预估 30% 以上，或影响后续步骤的问题（如校准不完整）。
"""
import csv, json, statistics, subprocess, sys, tarfile, time
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
import stage2 as S

t0 = time.time(); NAME = sys.argv[1]; STAGE = 'stage2'
models = {'deepseek_full2': ['deepseek'], 'openai_roundA': ['openai'], 'final2': ['openai', 'deepseek']}[NAME]
STORIES = [s['id'] for s in S.cfg1['stories']]; NP = {s['id']: s['paragraphs'] for s in S.cfg1['stories']}
def sysl(m): return ['S4', 'S5', 'SPAR'] + (list(S.cfg2['sensitivity']['systems']) if m == S.cfg2['sensitivity']['model'] else [])
pause, cont, L = [], [], []; P = L.append
calls = [json.loads(l) for l in open(C.ROOT / 'logs' / 'calls.jsonl', encoding='utf-8')]
calls = [r for r in calls if r['stage'] == STAGE and r['model_key'] in models]
sup = {tuple(l.split(',')[1:3]) for l in (C.ROOT / 'logs' / 'superseded.csv').read_text(encoding='utf-8').splitlines()} if (C.ROOT / 'logs' / 'superseded.csv').exists() else set()
valid = [r for r in calls if (r['call_id'], str(r.get('request_hash'))) not in sup]
chf = C.ROOT / 'logs' / STAGE / 'chains.jsonl'
chains = {}
if chf.exists():
    for l in chf.read_text(encoding='utf-8').splitlines():
        r = json.loads(l); chains[(r['model'], r['system'], r['run'], r['story'])] = r        # 同一链以最后一条为准

# ---------- A. 完整性 ----------
P('## A. 完整性')
# 校准
S.calibration_scores.cache_clear()
for m in models:
    sc = S.calibration_scores(m, STAGE); need = sum(len(c) for _, c in S.cal_folds()); have = sum(1 for v in sc.values() if v is not None)
    P(f'- S5 阈值校准 {S.MID[m]}：{have}/{need} 个有效分数')
    if have < need * 0.98: pause.append(f'{m} 校准不完整（{have}/{need}），影响 S5 触发')
if NAME == 'openai_roundA':
    st = json.loads((C.ROOT / 'logs' / STAGE / 'openai_batch' / 'state.json').read_text())
    b = [x for x in st['batches'] if x['kind'] == 'A'][-1]
    got = {r['call_id'] for r in valid if r.get('ok')}; miss = [c for c in b['cids'] if c not in got]
    P(f'- 第 A 批（{b["id"]}）：提交 {len(b["cids"])}，成功取回 {len(b["cids"]) - len(miss)}，缺失 {len(miss)}（{len(miss) / len(b["cids"]):.2%}）')
    for c in miss[:20]: P(f'  - 缺失：{c}')
    if len(miss) / len(b['cids']) > 0.02: pause.append(f'第 A 批缺失 {len(miss) / len(b["cids"]):.1%} > 2%')
    elif miss: cont.append(f'第 A 批缺失 {len(miss)} 条')
    expected = []
else:
    expected = [(m, s, r, st) for m in models for s in sysl(m) for r in S.cfg2['runs'] for st in STORIES]
    missing = [k for k in expected if k not in chains]; mr = len(missing) / len(expected)
    P(f'- 预期链条（终稿）：{len(expected)}；完成 {len(expected) - len(missing)}；缺失 {len(missing)}（{mr:.2%}）')
    for k in missing[:30]: P(f'  - 缺失：{k}')
    if mr > 0.02: pause.append(f'缺失 {mr:.1%} > 2%')
    elif missing: cont.append(f'缺失 {len(missing)} 条链')
    bad = []
    for k in expected:
        if k not in chains: continue
        p = C.ROOT / 'outputs' / 'stage2' / f'{S.MID[k[0]]}_{k[1]}_run{k[2]}' / f'{k[3].split("_", 1)[1]}.txt'
        if not p.exists() or p.stat().st_size == 0: bad.append(f'{k} 输出缺失或为空')
        elif C.sha256_file(p) != chains[k].get('output_sha256'): bad.append(f'{k} 输出哈希与链记录不一致')
    P(f'- 输出文件问题：{len(bad)}' + ''.join(f'\n  - {x}' for x in bad[:20]))
    if bad: pause.append(f'{len(bad)} 个输出文件问题')
failed = [r['call_id'] for r in valid if not r.get('ok') and not any(x.get('ok') and x['call_id'] == r['call_id'] for x in valid)]
P(f'- 最终未成功的调用：{len(set(failed))}' + ''.join(f'\n  - {c}' for c in sorted(set(failed))[:20]))
if failed: cont.append(f'{len(set(failed))} 个调用失败')

# ---------- B. 质量 ----------
P('\n## B. 质量')
okc = [r for r in valid if r.get('ok')]
tr = Counter(r['step'] for r in okc if r.get('finish_reason') not in ('stop', 'completed')); n_step = Counter(r['step'] for r in okc)
P('- 截断（finish_reason 异常）按步骤：' + ('；'.join(f'{k} {v}/{n_step[k]}' for k, v in sorted(tr.items())) or '无'))
s4n = sum(n_step[k] for k in n_step if k == 'S4_translate'); s4t = tr.get('S4_translate', 0)
if s4n and s4t / s4n > 0.01: pause.append(f'S4 全文截断 {s4t / s4n:.1%} > 1%')
qcf = []
for k in expected:
    if k in chains and chains[k].get('qc'): qcf.append((k, chains[k]['qc']))
P(f'- 终稿质检不通过：{len(qcf)}' + ''.join(f'\n  - {k}：{q}' for k, q in qcf[:20]))
if qcf: cont.append(f'{len(qcf)} 份终稿质检不通过')
for m in models:
    for s in sysl(m):
        rows = [chains[k] for k in chains if k[0] == m and k[1] == s]
        if not rows or s == 'S4': continue
        trig = [r for r in rows if r.get('triggered')]
        if s.startswith('SPAR'):
            red = [r['D0'] - r['final_D'] for r in trig]; rev = sum(r.get('reverted') for r in trig)
            r2 = sum(1 for r in trig if len(r.get('rounds', [])) >= 2)
            P(f'- {S.MID[m]} {s}：触发 {len(trig)}/{len(rows)}（{len(trig) / len(rows):.0%}）；两轮 {r2}；回退为初稿 {rev}；D 平均下降 {statistics.mean(red) if red else 0:.3f}（触发者）；终选轮次 {dict(Counter(r["final_round"] for r in trig))}')
        else:
            dsc = [r['score0'] - r['final_score'] for r in trig if r.get('final_score') is not None and r.get('score0') is not None]
            P(f'- {S.MID[m]} S5：触发 {len(trig)}/{len(rows)}（{len(trig) / len(rows):.0%}）；首次评分分布 {dict(sorted(Counter(r.get("score0") for r in rows).items(), key=lambda x: (x[0] is None, x[0])))}；'
              f'θ 分布 {dict(Counter(r.get("theta") for r in rows))}；回退 {sum(r.get("reverted", False) for r in trig)}；分数平均下降 {statistics.mean(dsc) if dsc else 0:.2f}；解析失败 {sum(1 for r in rows if not r.get("parse_ok0", True))}')
if NAME != 'openai_roundA':
    P('- 同一系统、同一篇 3 次运行输出完全相同（S4 应为 0，检查 temperature）：')
    for m in models:
        same = [st for st in STORIES if len({chains.get((m, 'S4', r, st), {}).get('output_sha256') for r in S.cfg2['runs']}) == 1 and (m, 'S4', 1, st) in chains]
        P(f'  - {S.MID[m]} S4：{len(same)} 篇');
        if len(same) > len(STORIES) * 0.5: pause.append(f'{m} S4 过半篇目 3 次相同')
    P('- S4 长度比（英文词数 / 汉字数）异常（偏离 3 个标准差）：')
    for m in models:
        v = []
        for r in S.cfg2['runs']:
            for st in STORIES:
                p = C.ROOT / 'outputs' / 'stage2' / f'{S.MID[m]}_S4_run{r}' / f'{st.split("_", 1)[1]}.txt'
                if p.exists(): v.append((len(p.read_text(encoding='utf-8').split()) / C.hanzi(C.source_paras(S.cfg1, st)[0]), f'r{r} {st}'))
        if len(v) > 3:
            mu, sd = statistics.mean(x for x, _ in v), statistics.pstdev(x for x, _ in v)
            o = [(x, c) for x, c in v if sd and abs(x - mu) > 3 * sd]
            P(f'  - {S.MID[m]}：均值 {mu:.3f}，标准差 {sd:.3f}，异常 {len(o)}' + ''.join(f'\n    - {c}：{x:.3f}' for x, c in o))

# ---------- C. 费用 ----------
P('\n## C. 费用')
led = list(csv.DictReader(open(C.ROOT / 'logs' / 'cost_ledger.csv', encoding='utf-8')))
ids = {r['call_id'] for r in calls}
for m in models:
    lm = sum(float(x['cost_usd']) for x in led if x['model_key'] == m and x['call_id'] in ids and (x['note'] == STAGE or x['note'].startswith('batch ')))
    rm = sum(r.get('cost_usd', 0) for r in calls if r['model_key'] == m and r.get('ok'))
    inp = sum(r.get('input_tokens', 0) for r in calls if r['model_key'] == m and r.get('ok')); hit = sum(r.get('cache_hit', 0) for r in calls if r['model_key'] == m and r.get('ok'))
    tot = C.ledger_totals()[m]; cap = S.cfg2['budget_usd'][m]
    P(f'- {S.MID[m]}：第二阶段账本 ${lm:.4f}；usage 合计 ${rm:.4f}；{"一致" if abs(lm - rm) < 1e-3 else "**不一致**"}；输入 {inp:,}（缓存命中率 {hit / max(1, inp):.1%}）；累计 ${tot:.2f}，上限 ${cap}，余额 ${cap - tot:.2f}')
    if abs(lm - rm) >= 1e-3: pause.append(f'{m} 账本与 usage 不一致')
    est = [x for x in csv.reader(open(C.ROOT / 'logs' / 'estimates.csv', encoding='utf-8')) if len(x) > 6 and x[1] == f'stage2_full_{m}']
    if est and NAME != 'openai_roundA':
        e = float(est[-1][6]); P(f'  - 全量预估 ${e:.2f}；实际 ${rm:.2f}；偏差 {(rm / e - 1) if e else 0:+.0%}')
        if e and rm > e * 1.3: pause.append(f'{m} 实际花费超预估 30% 以上')
    if tot > cap: pause.append(f'{m} 累计超过上限')

# ---------- D. 记录与备份 ----------
P('\n## D. 记录与备份')
for f in ['repro/METHODS_NOTES.md', 'repro/LAB_NOTEBOOK.md', 'repro/DEVIATIONS.md', 'STATUS.md']:
    p = C.ROOT / f; P(f'- {f}：最后修改 {C.myt(C.dt.datetime.fromtimestamp(p.stat().st_mtime, C.dt.timezone.utc)).strftime("%m-%d %H:%M")}')

verdict = '必须暂停' if pause else ('有问题但可继续' if cont else '通过')
head = [f'# 检查点：{NAME}（第二阶段）', f'生成时间：{C.myt(C.utcnow()).strftime("%Y-%m-%d %H:%M")}（马来西亚时间）；只在本地运行，未调用 API；config2 SHA-256 {S.cfg2["_sha256"][:16]}…', f'\n**结论：{verdict}**']
if pause: head.append('- 必须暂停的原因：' + '；'.join(pause))
if cont: head.append('- 有问题但可继续：' + '；'.join(cont))
out = C.ROOT / 'qc' / f'checkpoint_{NAME}.md'
C.write_atomic(out, '\n'.join(head + [''] + L) + f'\n\n检查耗时 {time.time() - t0:.0f} 秒（不含备份与 git）。\n')
bd = C.ROOT / 'backups'; bd.mkdir(exist_ok=True)
tgz = bd / f'spar聊斋_{C.myt(C.utcnow()).strftime("%Y%m%d_%H%M")}_{NAME}.tar.gz'
with tarfile.open(tgz, 'w:gz') as tf:
    for p in C.ROOT.iterdir():
        if p.name not in ('raw', '.venv', 'backups', '.git'): tf.add(p, arcname=f'spar聊斋/{p.name}')
subprocess.run(['git', '-C', str(C.ROOT), 'add', '-A'], check=True)
subprocess.run(['git', '-C', str(C.ROOT), '-c', 'user.name=Lelezhao', '-c', 'user.email=355891474+lelezhao956-wq@users.noreply.github.com', 'commit', '-q', '-m',
                f'Checkpoint {NAME}: {verdict}\n\nLocal stage-2 checkpoint report qc/checkpoint_{NAME}.md; backup {tgz.name}.\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'])
C.log_event(f'checkpoint {NAME}: {verdict}')
print(f'结论：{verdict}'); print('\n'.join(head[3:]))
sys.exit(2 if pause else (1 if cont else 0))
