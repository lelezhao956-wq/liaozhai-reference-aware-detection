"""第二阶段全量编排（研究者 11-24 授权自动继续）。
  python scripts/stage2_run.py calibrate deepseek     # S5 阈值校准（普通调用）
  python scripts/stage2_run.py calreport              # 各折、各模型的 θ 与 S5 触发情况 → qc/s5_calibration.md
  python scripts/stage2_run.py full deepseek          # DeepSeek：S4、S5、SPAR、SPAR_q50、SPAR_q90 × 43 篇 × 3 次（普通调用，不等非高峰）
  python scripts/stage2_run.py oa-submit [A|spar]     # OpenAI：规划 → 估算 → 提交 Batch（A = 校准 + S4 + S5 首次评分 + SPAR；spar = S4 重跑 + SPAR 后续轮次）
  python scripts/stage2_run.py oa-status              # OpenAI：查询并取回 Batch，写 raw/calls/ledger
  python scripts/stage2_run.py oa-s5sync              # OpenAI：S5 后续轮次（普通调用；首次评分复用 Batch 结果）
"""
import json, subprocess, sys, time, uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
import stage2 as S

STAGE = 'stage2'
W = C.ROOT / 'logs' / STAGE / 'openai_batch'; W.mkdir(parents=True, exist_ok=True)
STATE = W / 'state.json'
STORIES = [s['id'] for s in S.cfg1['stories']]


def chains(model_key, systems):
    return [(model_key, s, r, st) for s in systems for r in S.cfg2['runs'] for st in STORIES]


def systems_for(model_key):
    base = ['S4', 'S5', 'SPAR']
    return base + list(S.cfg2['sensitivity']['systems']) if model_key == S.cfg2['sensitivity']['model'] else base


# ---------- STATUS ----------
def write_status(phase, done, total, t0, recent, err='无'):
    tot = C.ledger_totals(); b = S.cfg2['budget_usd']
    rem = total - done; eta = None
    if len(recent) >= 2 and rem > 0:
        rate = (len(recent) - 1) / max(1e-6, recent[-1] - recent[0]); eta = rem / rate
    caf = subprocess.run(['pgrep', '-f', 'caffeinate -dimsu'], capture_output=True, text=True).stdout.split()
    hdr = C.ROOT / 'logs' / 'status_header.md'; hdr = hdr.read_text(encoding='utf-8') + '\n' if hdr.exists() else ''
    el = int(time.time() - t0)
    fin = C.myt(C.utcnow() + C.dt.timedelta(seconds=eta)).strftime('%m-%d %H:%M') if eta else ('已完成' if rem <= 0 else '—')
    C.write_atomic(C.ROOT / 'STATUS.md', hdr + f"""# STATUS（自动更新）
更新时间：{C.myt(C.utcnow()).strftime('%Y-%m-%d %H:%M:%S')}（马来西亚时间 UTC+8）

- 当前阶段：第二阶段 · {phase}
- 进度：已完成 {done} / {total}（{done * 100 // max(1, total)}%），剩余 {rem}
- 已用时间：{el // 3600}:{el % 3600 // 60:02d}；按最近实际速度推算剩余：{(f'{int(eta) // 3600}:{int(eta) % 3600 // 60:02d}') if eta else '—'}；预计完成：{fin}
- 已花费：OpenAI ${tot['openai']:.2f}（上限 ${b['openai']}，余额 ${b['openai'] - tot['openai']:.2f}）；DeepSeek ${tot['deepseek']:.2f}（上限 ${b['deepseek']}，余额 ${b['deepseek'] - tot['deepseek']:.2f}）
- 防休眠：{'运行中 PID ' + ','.join(caf) if caf else '未运行'}
- 最近一次出错：{err}
""")
    print(f'[{phase}] {done}/{total} ({done * 100 // max(1, total)}%) | 已用 {el // 3600}:{el % 3600 // 60:02d} | 剩余约 '
          f'{(f"{int(eta) // 3600}:{int(eta) % 3600 // 60:02d}") if eta else "—"} | 预计 {fin} 完成 | 已花 OpenAI ${tot["openai"]:.2f} / DeepSeek ${tot["deepseek"]:.2f}', flush=True)


def run_pool(phase, jobs, fn, workers):
    t0 = time.time(); recent = []; done = 0; err = '无'; res = []
    write_status(phase, 0, len(jobs), t0, recent)
    with ThreadPoolExecutor(workers) as ex:
        futs = [ex.submit(fn, *j) for j in jobs]
        for f in as_completed(futs):
            try: res.append(f.result())
            except Exception as e:
                err = f'{C.iso(C.utcnow())} {type(e).__name__}: {str(e)[:150]}'; C.log_event(f'{phase} error: {err}')
                if '费用达到上限' in str(e): ex.shutdown(cancel_futures=True); raise
            done += 1; recent.append(time.time()); recent = recent[-40:]
            if done % 10 == 0 or done == len(jobs): write_status(phase, done, len(jobs), t0, recent, err)
    return res


# ---------- 校准报告 ----------
def calreport():
    out = ['# S5 阈值校准（预注册修订 3）', '', f'生成时间：{C.myt(C.utcnow()).strftime("%Y-%m-%d %H:%M")}（马来西亚时间）。θ = 该折构建集人工译文自评分（0–10）的第 75 百分位；初稿分数 > θ 才修改。', '',
           '| 模型 | 折 | 构建集篇数 | 有效分数 | 人工译文分数分布（0–10 各分值的篇数） | θ |', '|---|---|---|---|---|---|']
    S.calibration_scores.cache_clear()
    for m in ('deepseek', 'openai'):
        sc = S.calibration_scores(m, STAGE)
        for k, cons in S.cal_folds():
            v = [sc.get((k, s)) for s in cons]; vv = [x for x in v if x is not None]
            if not vv: continue
            th = S.s5_threshold(m, cons[0] if k < 5 else S.cfg2['cv']['mair_stories'][0], STAGE) if len(vv) >= len(cons) * 0.9 else None
            out.append(f'| {S.MID[m]} | {"Mair（全部主库）" if k == 5 else k} | {len(cons)} | {len(vv)} | {dict(sorted(Counter(vv).items()))} | {th} |')
    # 实际触发（若已有 S5 首次评分）
    f = C.ROOT / 'logs' / STAGE / 'chains.jsonl'
    if f.exists():
        rows = [json.loads(l) for l in f.read_text(encoding='utf-8').splitlines()]
        out += ['', '## S5 实际触发（首次评分 > θ）', '']
        for m in ('deepseek', 'openai'):
            r = [x for x in rows if x['model'] == m and x['system'] == 'S5']
            if r: out.append(f'- {S.MID[m]}：{sum(x["triggered"] for x in r)}/{len(r)}（{sum(x["triggered"] for x in r) / len(r):.0%}）；首次评分分布 {dict(sorted(Counter(x["score0"] for x in r).items()))}')
    C.write_atomic(C.ROOT / 'qc' / 's5_calibration.md', '\n'.join(out) + '\n'); print('\n'.join(out))


# ---------- OpenAI Batch ----------
def load_state(): return json.loads(STATE.read_text()) if STATE.exists() else {'batches': []}
def save_state(s): C.write_atomic(STATE, json.dumps(s, ensure_ascii=False, indent=1))


def plan(kind):
    S.MODE['plan'] = True; S.PENDING.clear()
    jobs = []
    if kind == 'A':
        jobs += [('cal',) + j for j in S.calibration_jobs('openai')]
        jobs += [('chain',) + j for j in chains('openai', ['S4', 'S5', 'SPAR'])]
    else:
        jobs += [('chain',) + j for j in chains('openai', ['S4', 'SPAR'])]
    for j in jobs:
        try:
            if j[0] == 'cal': S.run_calibration(STAGE, *j[1:])
            else: S.run_chain(STAGE, *j[1:])
        except S.NeedBatch: pass
    S.MODE['plan'] = False
    busy = {c for b in load_state()['batches'] if b['status'] != 'collected' for c in b['cids']}
    return [p for p in dict((p['cid'], p) for p in S.PENDING).values() if p['cid'] not in busy]


def estimate(reqs):
    import tiktoken
    enc = tiktoken.get_encoding('o200k_base'); p = S.cfg1['prices_usd_per_1M']['openai_batch']
    inp = sum(sum(len(enc.encode(m['content'])) + 4 for m in r['body']['input']) for r in reqs)
    out = sum(min(r['body']['max_output_tokens'], 350) if any(x in r['identity']['step'] for x in ('diagnose', 'calibrate', 'fidelity'))
              else int(r['body']['max_output_tokens'] / 1.5 * 0.76) for r in reqs)
    return inp, out, (inp * p['input'] + out * p['output']) / 1e6


def oa_submit(kind):
    st = load_state()
    if any(b['status'] != 'collected' for b in st['batches']): print('有批次尚未取回'); return 'busy'
    reqs = plan(kind)
    if not reqs: print('没有待提交的请求'); return 'none'
    inp, out, est = estimate(reqs); tot = C.ledger_totals()['openai']; cap = S.cfg2['budget_usd']['openai']
    n = len(st['batches']) + 1
    print(f'第 {n} 批（{kind}）：{len(reqs)} 个请求 {dict(Counter(r["identity"]["step"] for r in reqs))}')
    print(f'估算（tiktoken，不计缓存）：输入 {inp:,}，输出 {out:,} token，${est:.2f}；已花 ${tot:.2f}；上限 ${cap}')
    C.append_line(C.ROOT / 'logs' / 'estimates.csv', f'{C.iso(C.utcnow())},stage2_openai_batch{n}_{kind},openai_batch,{len(reqs)},{inp},{out},{est:.4f},,,{S.cfg2["_sha256"]}')
    if tot + est > cap: print('已花费 + 本批预估 超过上限：不提交'); C.log_event(f'stage2 batch {n} NOT submitted: over budget'); return 'budget'
    f = W / f'batch{n:02d}_{kind}_input.jsonl'
    with open(f, 'w', encoding='utf-8') as o:
        for r in reqs: o.write(json.dumps({'custom_id': r['cid'], 'method': 'POST', 'url': '/v1/responses', 'body': r['body']}, ensure_ascii=False) + '\n')
    meta = {r['cid']: {k: v for k, v in r.items() if k != 'body'} for r in reqs}
    C.write_atomic(W / f'batch{n:02d}_meta.json', json.dumps(meta, ensure_ascii=False))
    key = C._key(S.cfg1, 'OPENAI_API_KEY'); b = uuid.uuid4().hex
    data = (f'--{b}\r\nContent-Disposition: form-data; name="purpose"\r\n\r\nbatch\r\n--{b}\r\nContent-Disposition: form-data; name="file"; filename="{f.name}"\r\n'
            'Content-Type: application/jsonl\r\n\r\n').encode() + f.read_bytes() + f'\r\n--{b}--\r\n'.encode()
    fid = C.http_json('https://api.openai.com/v1/files', key, data, ctype=f'multipart/form-data; boundary={b}')['id']
    bt = C.http_json('https://api.openai.com/v1/batches', key, {'input_file_id': fid, 'endpoint': '/v1/responses', 'completion_window': '24h'})
    # 提交的输入文件含人工译文示例：只保留哈希，删除本地 JSONL（raw/ 中的请求已替换为引用）
    st['batches'].append({'n': n, 'kind': kind, 'id': bt['id'], 'cids': list(meta), 'status': bt['status'], 'submitted_utc': C.iso(C.utcnow()),
                          'input_sha256': C.sha256_file(f), 'est_usd': round(est, 4)})
    f.unlink(); save_state(st)
    C.log_event(f'stage2 batch {n} ({kind}) submitted {bt["id"]} n={len(reqs)} est=${est:.2f}'); print('已提交', bt['id']); return 'submitted'


def oa_status():
    st = load_state(); key = C._key(S.cfg1, 'OPENAI_API_KEY'); out = 'idle'
    for b in st['batches']:
        if b['status'] == 'collected': continue
        info = C.http_json(f'https://api.openai.com/v1/batches/{b["id"]}', key, method='GET')
        if info['status'] != b['status']: C.log_event(f'stage2 batch {b["id"]} status {b["status"]} -> {info["status"]} counts={info.get("request_counts")}')
        b['status'] = info['status']; b['request_counts'] = info.get('request_counts'); save_state(st); out = 'busy'
        print(f'第 {b["n"]} 批 {b["id"]}: {info["status"]} {info.get("request_counts")}')
        if info['status'] in ('completed', 'failed', 'expired', 'cancelled'):
            collect(b, info, key); b['status'] = 'collected'; save_state(st); out = 'collected'
    return out


def collect(b, info, key):
    meta = json.loads((W / f'batch{b["n"]:02d}_meta.json').read_text(encoding='utf-8')); ok = bad = 0; seen = set()
    for fk in ('output_file_id', 'error_file_id'):
        if not info.get(fk): continue
        for line in C.http_json(f'https://api.openai.com/v1/files/{info[fk]}/content', key, method='GET', raw=True).decode().splitlines():
            r = json.loads(line); cid = r['custom_id']; m = meta[cid]; seen.add(cid); ident = m['identity']
            resp = r.get('response') or {}; d = resp.get('body') or {}
            rec = {'call_id': cid, 'stage': STAGE, 'model_key': 'openai', 'model_requested': S.MID['openai'], 'system': ident['system'],
                   'step': ident['step'], 'story': ident['story'], 'run': ident['run'], 'attempt': ident['attempt'],
                   'prompt_version': S.cfg2['prompt_version'], 'prompt_files': m['prompt_files'],
                   'prompt_hash': S.p2hash([n for n in m['prompt_files'] if n != 'SPAR_feature_phrases']), 'input_file_sha256': m['input_file_sha256'],
                   'config_sha256': S.cfg1['_sha256'], 'config2_sha256': S.cfg2['_sha256'], 'request_hash': m['request_hash'],
                   'params': {k: v for k, v in m['saved_body'].items() if k != 'input'}, 'request_time_utc': b['submitted_utc'],
                   'response_time_utc': C.iso(C.utcnow()), 'seconds': None, 'retries': 0, 'batch_id': b['id'], 'mode': 'batch',
                   'fold': m['fold'], 'raw_redacted_human_examples': m['redactions']}
            rawp = C.ROOT / 'raw' / STAGE / f'{cid}.json'
            if resp.get('status_code') == 200:
                x = C.parse_openai(d); price = S.cfg1['prices_usd_per_1M']['openai_batch']; c = C.cost(price, x)
                rec.update(ok=True, **{k: v for k, v in x.items() if k != 'text'}, price_tier='openai_batch', cost_usd=round(c, 6), text_sha256=C.sha256_text(x['text']))
                C.write_atomic(rawp, json.dumps({**rec, 'parsed': x, 'request': m['saved_body'], 'response': d}, ensure_ascii=False, indent=1))
                C.append_line(C.ROOT / 'logs' / 'calls.jsonl', json.dumps(rec, ensure_ascii=False))
                C.ledger_add({'time_utc': C.iso(C.utcnow()), 'call_id': cid, 'model_key': 'openai', 'mode': 'batch', 'price_tier': 'openai_batch',
                              'input_tokens': x['input_tokens'], 'cache_hit': x['cache_hit'], 'cache_miss': x['cache_miss'], 'output_tokens': x['output_tokens'],
                              'reasoning_tokens': x['reasoning_tokens'], 'cost_usd': round(c, 6), 'note': f'batch {b["id"]}'}); ok += 1
            else:
                rec.update(ok=False, error=r.get('error') or d.get('error')); C.append_line(C.ROOT / 'logs' / 'calls.jsonl', json.dumps(rec, ensure_ascii=False)); bad += 1
    C.log_event(f'stage2 batch {b["n"]} collected: ok={ok} failed={bad} missing={len(set(meta) - seen)}')
    print(f'取回：成功 {ok}，失败 {bad}，未返回 {len(set(meta) - seen)}')


def s5_estimate():
    """按 Batch 取回的首次评分和校准阈值，估算 OpenAI S5 后续轮次（普通调用，标准价）的费用；超过上限返回非零。"""
    S.calibration_scores.cache_clear(); p = S.cfg1['prices_usd_per_1M']['openai_standard']; n_tr = 0; est = 0.0
    for m, s, r, st in chains('openai', ['S5']):
        f = C.ROOT / 'raw' / STAGE / f'{C.call_id("openai", "S5", r, st, "S5_diagnose0")}.json'
        if not f.exists(): continue
        d = json.loads(f.read_text(encoding='utf-8')); sd = S.parse_s5(d['parsed']['text'], len(C.source_paras(S.cfg1, st)[0]))
        if sd['parse_ok'] and sd['score'] > S.s5_threshold('openai', st, STAGE):
            n_tr += 1; i0 = d['parsed']['input_tokens']; h = C.hanzi([C.source_paras(S.cfg1, st)[0][i - 1] for i in sd['targets']])
            one = (0.75 * i0 * p['input'] + h * 2.0 * p['output']) + (0.5 * i0 * p['input'] + 80 * p['output']) + (i0 * p['input'] + 300 * p['output'])
            est += 1.5 * one / 1e6                                   # 平均约 1.5 轮
    tot = C.ledger_totals()['openai']; cap = S.cfg2['budget_usd']['openai']
    C.append_line(C.ROOT / 'logs' / 'estimates.csv', f'{C.iso(C.utcnow())},stage2_openai_S5sync,openai_standard,{n_tr},,,{est:.4f},,,{S.cfg2["_sha256"]}')
    print(f'S5 触发 {n_tr}/129；后续轮次（普通调用）估算 ${est:.2f}；已花 ${tot:.2f}；上限 ${cap}')
    return 0 if tot + est <= cap else 4


def main():
    cmd = sys.argv[1]
    if cmd == 'calibrate':
        m = sys.argv[2]
        run_pool(f'S5 阈值校准 {S.MID[m]}', S.calibration_jobs(m), lambda *j: S.run_calibration(STAGE, *j), 12)
    elif cmd == 'calreport': calreport()
    elif cmd == 'full':
        m = sys.argv[2]; S.calibration_scores.cache_clear()
        run_pool(f'{S.MID[m]} 全量', chains(m, systems_for(m)), lambda *j: S.run_chain(STAGE, *j), 12)
    elif cmd == 'oa-submit': print('RESULT', oa_submit(sys.argv[2]))
    elif cmd == 'oa-status': print('RESULT', oa_status())
    elif cmd == 'oa-s5est': sys.exit(s5_estimate())
    elif cmd == 'oa-s5sync':
        S.calibration_scores.cache_clear()
        run_pool('gpt-5.5 S5 后续轮次（普通调用）', chains('openai', ['S5']), lambda *j: S.run_chain(STAGE, *j), 8)


if __name__ == '__main__':
    main()
