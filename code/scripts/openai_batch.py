"""OpenAI 全量：Batch API 分轮执行（/v1/responses，completion_window 24h，Batch 价）。
轮次：每次 submit 收集“前置步骤都已完成、本步尚未完成”的请求：
  第 1 轮 = S1_translate（3 次运行 × 43 篇 = 129）
  第 2 轮 = S2_selfreview + S3_cultural + S3_style（均以同一运行编号的 S1 输出为初稿，387）
  第 3 轮 = S2_revise + S3_final（258）
上一轮全部返回、取回之后，才能提交下一轮。质检不合格或失败的请求在下一次 submit 时自动重发（只重发那几条，最多一次）。
用法（在 spar聊斋/ 下）:
  .venv/bin/python scripts/openai_batch.py status   # 查进度；批次已结束则下载、解析、记账、质检、落盘
  .venv/bin/python scripts/openai_batch.py submit   # 无进行中批次时，估算费用 → 检查上限 → 提交下一轮
  .venv/bin/python scripts/openai_batch.py plan     # 只看下一轮会提交什么及估算费用，不提交
"""
import json, sys, uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C

cfg = C.load_cfg()
STAGE, MK = 'full', 'openai'
MID = cfg['models']['openai']['id']
W = C.ROOT / 'logs' / 'openai_batch'; W.mkdir(parents=True, exist_ok=True)
STATE = W / 'state.json'
RAW = C.ROOT / 'raw' / STAGE
TERMINAL = ('completed', 'failed', 'expired', 'cancelled')


def load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else {'batches': [], 'qc_fail': {}, 'http_fail': {}}


def save_state(s): C.write_atomic(STATE, json.dumps(s, ensure_ascii=False, indent=1))


def done_text(cid):
    p = RAW / f'{cid}.json'
    if p.exists():
        d = json.loads(p.read_text(encoding='utf-8'))
        if d.get('ok') and d.get('accepted'): return d['parsed']['text']
    return None


def pending(state):
    """返回待提交请求列表。S2、S3 的初稿 = 同一运行编号的 S1 输出（配对设计）。"""
    out = []
    busy = {c for b in state['batches'] if b['status'] != 'collected' for c in b.get('cids', [])}
    failed = set(state['qc_fail']) | set(state['http_fail'])
    for run in cfg['runs']:
        for s in cfg['stories']:
            story = s['id']; paras, sha = C.source_paras(cfg, story); prev = {}
            for sysn, steps in cfg['systems'].items():
                for step in steps:
                    base = C.call_id(MK, sysn, run, story, step)
                    t = done_text(base) or done_text(base + '-rerun1')
                    if t is not None:
                        prev[step] = t; continue
                    if not all(d in prev for d in C.deps(cfg, step)): continue
                    if base in busy or base + '-rerun1' in busy: continue
                    attempt = 1 if base in failed else 0
                    if attempt and base + '-rerun1' in failed: continue          # 已重跑过一次
                    msgs, pnames = C.build_messages(step, paras, prev)
                    body = C.openai_body(cfg, msgs, C.max_tokens(cfg, step, paras), story)
                    ident = {'stage': STAGE, 'system': sysn, 'run': run, 'story': story, 'step': step, 'attempt': attempt}
                    out.append((C.call_id(MK, sysn, run, story, step, attempt), ident, body, pnames, sha, len(paras)))
    return out


def estimate(reqs):
    import tiktoken
    enc = tiktoken.get_encoding('o200k_base')
    inp = sum(sum(len(enc.encode(m['content'])) + 4 for m in b['input']) for _, _, b, *_ in reqs)
    out = sum(550 if i['step'] in cfg['review_steps'] else int(b['max_output_tokens'] / 1.5 * 1.9 / 2.5) for _, i, b, *_ in reqs)
    p = cfg['prices_usd_per_1M']['openai_batch']
    return inp, out, (inp * p['input'] + out * p['output']) / 1e6


def multipart(path):
    b = uuid.uuid4().hex
    data = (f'--{b}\r\nContent-Disposition: form-data; name="purpose"\r\n\r\nbatch\r\n'
            f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
            'Content-Type: application/jsonl\r\n\r\n').encode() + path.read_bytes() + f'\r\n--{b}--\r\n'.encode()
    return data, f'multipart/form-data; boundary={b}'


def submit(dry=False, reruns_only=False):
    st = load_state()
    if any(b['status'] != 'collected' for b in st['batches']):
        print('有批次尚未取回，先运行 status'); return
    reqs = pending(st)
    if reruns_only:
        reqs = [r for r in reqs if r[1]['attempt'] == 1]
    if not reqs:
        print('没有待提交的请求'); return
    inp, out, est = estimate(reqs)
    tot = C.ledger_totals()['openai']; cap = cfg['budget_usd']['openai']
    rnd = len(st['batches']) + 1
    from collections import Counter
    print(f'第 {rnd} 批：{len(reqs)} 个请求 {dict(Counter(i["step"] for _, i, *_ in reqs))}')
    print(f'估算（tiktoken，不计缓存）：输入 {inp:,}，输出 {out:,} token，${est:.2f}；已花 ${tot:.2f}；上限 ${cap}')
    C.append_line(C.ROOT / 'logs' / 'estimates.csv', f'{C.iso(C.utcnow())},openai_batch_round{rnd},openai_batch,{len(reqs)},{inp},{out},{est:.4f},,,{cfg["_sha256"]}')
    if tot + est > cap:
        print('已花费 + 本批预估 超过上限：不提交，请用户确认'); C.log_event(f'batch round {rnd} NOT submitted: over budget'); return
    if dry: return
    f = W / f'round{rnd:02d}_input.jsonl'
    with open(f, 'w', encoding='utf-8') as o:
        for cid, ident, body, *_ in reqs:
            o.write(json.dumps({'custom_id': cid, 'method': 'POST', 'url': '/v1/responses', 'body': body}, ensure_ascii=False) + '\n')
    key = C._key(cfg, 'OPENAI_API_KEY')
    data, ct = multipart(f)
    fid = C.http_json('https://api.openai.com/v1/files', key, data, ctype=ct)['id']
    bt = C.http_json('https://api.openai.com/v1/batches', key,
                     {'input_file_id': fid, 'endpoint': '/v1/responses', 'completion_window': '24h'})
    meta = {cid: {'identity': i, 'prompt_files': pn, 'input_file_sha256': sha, 'n_paras': n,
                  'request_hash': C.request_hash(MK, b, i)} for cid, i, b, pn, sha, n in reqs}
    C.write_atomic(W / f'round{rnd:02d}_meta.json', json.dumps(meta, ensure_ascii=False))
    st['batches'].append({'round': rnd, 'id': bt['id'], 'input_file': f.name, 'input_file_sha256': C.sha256_file(f),
                          'n': len(reqs), 'cids': list(meta), 'status': bt['status'], 'submitted_utc': C.iso(C.utcnow()),
                          'est_usd': round(est, 4)})
    save_state(st)
    C.log_event(f'batch round {rnd} submitted {bt["id"]} n={len(reqs)} est=${est:.2f}')
    print('已提交', bt['id'], bt['status'])


def collect(b, info, st):
    key = C._key(cfg, 'OPENAI_API_KEY')
    meta = json.loads((W / f'round{b["round"]:02d}_meta.json').read_text(encoding='utf-8'))
    bodies = {json.loads(l)['custom_id']: json.loads(l)['body'] for l in (W / b['input_file']).read_text(encoding='utf-8').splitlines()}
    seen = set(); n_ok = n_bad = 0
    for fk in ('output_file_id', 'error_file_id'):
        if not info.get(fk): continue
        content = C.http_json(f'https://api.openai.com/v1/files/{info[fk]}/content', key, method='GET', raw=True)
        C.write_atomic(W / f'round{b["round"]:02d}_{fk.split("_")[0]}.jsonl', content.decode())
        for line in content.decode().splitlines():
            r = json.loads(line); cid = r['custom_id']; seen.add(cid); m = meta[cid]; ident = m['identity']
            resp = r.get('response') or {}; d = resp.get('body') or {}
            rec = {'call_id': cid, 'stage': STAGE, 'model_key': MK, 'model_requested': MID, 'system': ident['system'],
                   'step': ident['step'], 'story': ident['story'], 'run': ident['run'], 'attempt': ident['attempt'],
                   'prompt_version': cfg['prompt_version'], 'prompt_files': m['prompt_files'],
                   'prompt_hash': C.prompt_hash(m['prompt_files']), 'input_file_sha256': m['input_file_sha256'],
                   'config_sha256': cfg['_sha256'], 'request_hash': m['request_hash'],
                   'params': {k: v for k, v in bodies[cid].items() if k != 'input'},
                   'request_time_utc': b['submitted_utc'], 'response_time_utc': C.iso(C.utcnow()),
                   'batch_completed_utc': C.iso(C.dt.datetime.fromtimestamp(info['completed_at'], C.dt.timezone.utc)) if info.get('completed_at') else None,
                   'seconds': None, 'retries': 0, 'batch_id': b['id'], 'mode': 'batch', 'batch_request_id': r.get('id')}
            base = C.call_id(MK, ident['system'], ident['run'], ident['story'], ident['step'])
            if resp.get('status_code') == 200:
                x = C.parse_openai(d); review = ident['step'] in cfg['review_steps']
                x['qc'] = C.qc(x['text'], m['n_paras'], x['finish_reason'], review)
                tier, price = C.price_tier(cfg, MK, 'batch', C.utcnow()); c = C.cost(price, x)
                accepted = not x['qc'] or ident['attempt'] >= cfg['retries']['qc_rerun']
                out_path = None
                if accepted and ident['step'] == cfg['final_step'][ident['system']]:
                    out_path = C.ROOT / 'outputs' / f'{MID}_{ident["system"]}_run{ident["run"]}' / f'{ident["story"].split("_", 1)[1]}.txt'
                    C.write_atomic(out_path, C.clean_output(x['text']))
                rec.update(ok=True, accepted=accepted, **{k: v for k, v in x.items() if k != 'text'}, price_tier=tier,
                           cost_usd=round(c, 6), output_path=str(out_path.relative_to(C.ROOT)) if out_path else None,
                           output_sha256=C.sha256_file(out_path) if out_path else None, text_sha256=C.sha256_text(x['text']))
                C.write_atomic(RAW / f'{cid}.json', json.dumps({**rec, 'parsed': x, 'request': bodies[cid], 'response': d}, ensure_ascii=False, indent=1))
                C.append_line(C.ROOT / 'logs' / 'calls.jsonl', json.dumps(rec, ensure_ascii=False))
                C.ledger_add({'time_utc': C.iso(C.utcnow()), 'call_id': cid, 'model_key': MK, 'mode': 'batch', 'price_tier': tier,
                              'input_tokens': x['input_tokens'], 'cache_hit': x['cache_hit'], 'cache_miss': x['cache_miss'],
                              'output_tokens': x['output_tokens'], 'reasoning_tokens': x['reasoning_tokens'],
                              'cost_usd': round(c, 6), 'note': f'batch {b["id"]}'})
                if accepted and review and x['qc'] and all(q.startswith('finish_reason=') for q in x['qc']):
                    C.append_line(C.ROOT / 'logs' / 'review_truncated.csv', f'{C.iso(C.utcnow())},{base},{x["output_tokens"]}')
                    C.append_line(C.ROOT / 'repro' / 'DEVIATIONS.md', f'- {C.iso(C.utcnow())} {base} 评审截断：2000 上限下重跑一次后仍截断，按规则接受，标记“评审截断”。')
                if x['qc']:
                    st['qc_fail'][cid] = x['qc']; n_bad += 1
                    C.append_line(C.ROOT / 'repro' / 'DEVIATIONS.md', f'- {C.iso(C.utcnow())} {cid} 质检不合格（{"; ".join(x["qc"])}），'
                                  + ('下一轮重跑一次。' if not accepted else '已重跑过一次，仍不合格，列入待用户处理清单。'))
                else:
                    n_ok += 1
            else:
                err = (r.get('error') or d.get('error') or {}); st['http_fail'][cid] = str(err)[:300]; n_bad += 1
                rec.update(ok=False, error=err)
                C.append_line(C.ROOT / 'logs' / 'calls.jsonl', json.dumps(rec, ensure_ascii=False))
                C.write_atomic(RAW / f'{cid}.json', json.dumps({**rec, 'request': bodies[cid], 'response': r}, ensure_ascii=False, indent=1))
    for cid in set(meta) - seen:                       # 过期等未返回的
        st['http_fail'][cid] = f'no result (batch {info["status"]})'; n_bad += 1
    C.log_event(f'batch round {b["round"]} collected {b["id"]}: ok={n_ok} need_rerun_or_failed={n_bad}')
    print(f'第 {b["round"]} 批取回：通过 {n_ok}，不合格或失败 {n_bad}；OpenAI 累计 ${C.ledger_totals()["openai"]:.2f}')


def status():
    st = load_state(); key = C._key(cfg, 'OPENAI_API_KEY')
    for b in st['batches']:
        if b['status'] == 'collected': continue
        info = C.http_json(f'https://api.openai.com/v1/batches/{b["id"]}', key, method='GET')
        if info['status'] != b['status']:
            C.log_event(f'batch {b["id"]} status {b["status"]} -> {info["status"]} counts={info.get("request_counts")}')
        b['status'] = info['status']; b['request_counts'] = info.get('request_counts'); save_state(st)
        print(f'第 {b["round"]} 批 {b["id"]}: {info["status"]} {info.get("request_counts")}')
        if info['status'] in TERMINAL:
            collect(b, info, st); b['status'] = 'collected'; save_state(st)
    total = len(cfg['runs']) * len(cfg['stories']) * len(cfg['systems'])
    finals = sum(1 for p in (C.ROOT / 'outputs').glob(f'{MID}_S*_run*/*.txt'))
    print(f'OpenAI 最终译文 {finals}/{total}；下一轮待提交 {len(pending(st))} 个请求；累计 ${C.ledger_totals()["openai"]:.2f}')
    write_status(st, finals, total)


def write_status(st, finals, total):
    tot = C.ledger_totals(); bcap = cfg['budget_usd']
    import subprocess
    caf = subprocess.run(['pgrep', '-f', 'caffeinate -dimsu'], capture_output=True, text=True).stdout.split()
    rows = '\n'.join(f'  - 第 {b["round"]} 批 `{b["id"]}`：{b["status"]}，{b["n"]} 个请求，提交于 {b["submitted_utc"]}，计数 {b.get("request_counts")}' for b in st['batches'])
    hdr = (C.ROOT / 'logs' / 'status_header.md'); hdr = hdr.read_text(encoding='utf-8') + '\n' if hdr.exists() else ''
    C.write_atomic(C.ROOT / 'STATUS.md', hdr + f"""# STATUS（自动更新）
更新时间：{C.myt(C.utcnow()).strftime('%Y-%m-%d %H:%M:%S')}（马来西亚时间 UTC+8）

- 当前阶段：OpenAI Batch 全量
- 最终译文：{finals}/{total}（{finals * 100 // total}%）
- 批次：
{rows or '  - 尚未提交'}
- 已花费：OpenAI ${tot['openai']:.4f}（上限 ${bcap['openai']}，余额 ${bcap['openai'] - tot['openai']:.2f}）；DeepSeek ${tot['deepseek']:.4f}（上限 ${bcap['deepseek']}，余额 ${bcap['deepseek'] - tot['deepseek']:.2f}）
- 防休眠：{'运行中 PID ' + ','.join(caf) if caf else '未运行'}
- 质检不合格或失败待处理：{len(st['qc_fail']) + len(st['http_fail'])}
""")


if __name__ == '__main__':
    {'status': status, 'submit': submit, 'reruns': lambda: submit(reruns_only=True), 'plan': lambda: submit(dry=True)}[sys.argv[1]]()
