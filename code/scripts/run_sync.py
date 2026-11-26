"""普通（同步）调用：试跑（两模型）与 DeepSeek 全量。
用法:
  python scripts/run_sync.py trial                 # 试跑：config.trial_stories × 两模型 × S1–S3 × run1
  python scripts/run_sync.py full deepseek         # DeepSeek 全量：43 篇 × S1–S3 × run1–3（仅非高峰时段）
断点续跑：重新运行同一命令即可；raw/ 中已成功的调用直接复用，不再请求。
"""
import json, subprocess, sys, time, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C

cfg = C.load_cfg()
MODEL_ID = {'openai': cfg['models']['openai']['id'], 'deepseek': cfg['models']['deepseek']['id']}


class BudgetStop(Exception): pass


class Progress:
    def __init__(self, stage, label, total, done0):
        self.stage, self.label, self.total, self.done = stage, label, total, done0
        self.t0 = C.utcnow(); self.recent = []; self.last_err = '无'; self.new = 0

    def tick(self, err=None):
        with C.LOCK:
            self.done += 1; self.new += 1; self.recent.append(time.time()); self.recent = self.recent[-30:]
            if err: self.last_err = f'{C.iso(C.utcnow())} {err}'
            line = self.line()
            print(line, flush=True)
            if self.new % 10 == 0 or self.done == self.total or err:
                write_status(self, line)

    def skip(self):
        with C.LOCK: self.done += 1

    def eta(self):
        rem = self.total - self.done
        if len(self.recent) >= 2 and rem > 0:
            rate = (len(self.recent) - 1) / max(1e-6, self.recent[-1] - self.recent[0])   # calls/s（最近实际速度）
            return rem / rate
        return None

    def line(self):
        el = int((C.utcnow() - self.t0).total_seconds()); e = self.eta(); tot = C.ledger_totals()
        fin = C.myt(C.utcnow()).strftime('%H:%M') if e is None and self.done >= self.total else \
              (C.myt(C.utcnow() + C.dt.timedelta(seconds=e)).strftime('%m-%d %H:%M') if e else '—')
        fmt = lambda s: f'{s // 3600}:{s % 3600 // 60:02d}'
        return (f'[{self.label}] {self.done}/{self.total} ({self.done * 100 // max(1, self.total)}%) | 已用 {fmt(el)} | '
                f'剩余约 {fmt(int(e)) if e else "0:00" if self.done >= self.total else "—"} | 预计 {fin} 完成 | '
                f'已花 OpenAI ${tot["openai"]:.2f} / DeepSeek ${tot["deepseek"]:.2f}')


def caffeinate_ok():
    out = subprocess.run(['pgrep', '-f', 'caffeinate -dimsu'], capture_output=True, text=True).stdout.split()
    if out: return f'运行中（PID {",".join(out)}）'
    subprocess.Popen('nohup caffeinate -dimsu -t 43200 >/dev/null 2>&1 &', shell=True)
    time.sleep(1)
    new = subprocess.run(['pgrep', '-f', 'caffeinate -dimsu'], capture_output=True, text=True).stdout.split()
    C.append_line(C.ROOT / 'repro' / 'DEVIATIONS.md',
                  f'- {C.iso(C.utcnow())} 防休眠进程已不在运行（到期或意外退出），已自动重启，新 PID {",".join(new)}。')
    C.log_event(f'caffeinate restarted pid={new}')
    return f'曾中断，已重启（PID {",".join(new)}）'


def write_status(p, line):
    tot = C.ledger_totals(); b = cfg['budget_usd']; e = p.eta()
    fin = C.myt(C.utcnow() + C.dt.timedelta(seconds=e)).strftime('%Y-%m-%d %H:%M') if e else ('已完成' if p.done >= p.total else '—')
    C.write_atomic(C.ROOT / 'STATUS.md', f"""# STATUS（自动更新）
更新时间：{C.myt(C.utcnow()).strftime('%Y-%m-%d %H:%M:%S')}（马来西亚时间 UTC+8）

- 当前阶段：{p.stage}；在跑：{p.label}
- 调用：已完成 {p.done} / {p.total}（{p.done * 100 // max(1, p.total)}%），剩余 {p.total - p.done}
- 已用时间：{line.split('已用 ')[1].split(' |')[0]}；按最近实际速度推算剩余：{line.split('剩余约 ')[1].split(' |')[0]}；预计完成：{fin}
- 已花费：OpenAI ${tot['openai']:.4f}（上限 ${b['openai']}，余额 ${b['openai'] - tot['openai']:.2f}）；DeepSeek ${tot['deepseek']:.4f}（上限 ${b['deepseek']}，余额 ${b['deepseek'] - tot['deepseek']:.2f}）
- 防休眠：{caffeinate_ok()}
- 最近一次出错：{p.last_err}
- 进度行：`{line}`
""")


def http_call(model_key, body):
    key = C._key(cfg, 'OPENAI_API_KEY' if model_key == 'openai' else 'DEEPSEEK_API_KEY')
    url = 'https://api.openai.com/v1/responses' if model_key == 'openai' else 'https://api.deepseek.com/chat/completions'
    return C.http_json(url, key, body)


def supersede(stage, cid, old, reason):
    """把被取代的 raw 移到 archive/superseded_raw/，并登记（检查点据此排除旧记录；费用仍在账本中）。"""
    src = C.ROOT / 'raw' / stage / f'{cid}.json'
    dst = C.ROOT / 'archive' / 'superseded_raw' / f'{cid}__{C.utcnow().strftime("%Y%m%dT%H%M%SZ")}.json'
    dst.parent.mkdir(parents=True, exist_ok=True); src.replace(dst)
    op = old.get('output_path')
    if op and (C.ROOT / op).exists():
        (C.ROOT / op).replace(dst.with_suffix('.output.txt'))
    C.append_line(C.ROOT / 'logs' / 'superseded.csv', f'{C.iso(C.utcnow())},{cid},{old.get("request_hash")},{reason}')


def do_call(stage, model_key, sysn, run, story, step, prev, paras, src_sha, attempt, prog, reuse_only=False):
    msgs, pnames = C.build_messages(step, paras, prev)
    mt = C.max_tokens(cfg, step, paras)
    body = C.openai_body(cfg, msgs, mt, story) if model_key == 'openai' else C.deepseek_body(cfg, msgs, mt)
    identity = {'stage': stage, 'system': sysn, 'run': run, 'story': story, 'step': step, 'attempt': attempt}
    rh = C.request_hash(model_key, body, identity)
    cid = C.call_id(model_key, sysn, run, story, step, attempt)
    rawp = C.ROOT / 'raw' / stage / f'{cid}.json'
    superseded = False
    if rawp.exists():
        old = json.loads(rawp.read_text(encoding='utf-8'))
        if old.get('ok'):
            same = old.get('request_hash') == rh
            if not same and step in cfg['review_steps'] and old['parsed']['finish_reason'] in ('stop', 'completed'):
                # 评审上限变化（700/1200→2000）不影响已正常完成、未截断的评审：按旧上限重算哈希核对其余内容一致
                mk = 'max_output_tokens' if model_key == 'openai' else 'max_tokens'
                b2 = dict(body); b2[mk] = old['params'].get(mk)
                same = C.request_hash(model_key, b2, identity) == old.get('request_hash')
            if same:
                prog.skip()
                return old['parsed']                             # 断点续跑：已完成，不再请求
        if reuse_only:
            return None
        supersede(stage, cid, old, '请求内容变化（评审上限提高或上游评审重做）')
        if attempt == 0:                                         # 原始调用重做时，旧的 rerun1 一并作废
            r1 = C.ROOT / 'raw' / stage / f'{cid}-rerun1.json'
            if r1.exists(): supersede(stage, cid + '-rerun1', json.loads(r1.read_text(encoding='utf-8')), '对应原始调用已重做')
        superseded = True
    elif reuse_only:
        return None
    tot = C.ledger_totals()
    if tot[model_key] >= cfg['budget_usd'][model_key]:
        raise BudgetStop(f'{model_key} 已花费 ${tot[model_key]:.2f} ≥ 上限 ${cfg["budget_usd"][model_key]}')
    if model_key == 'deepseek' and stage == 'full':
        while C.deepseek_peak(C.utcnow()):                       # 仅非高峰时段运行
            C.log_event('deepseek peak hours: waiting'); time.sleep(300)
    req_meta = {k: v for k, v in body.items() if k not in ('input', 'messages')}
    err = None
    for attempt_http in range(cfg['retries']['transport'] + 1):
        t_req = C.utcnow(); t0 = time.time()
        try:
            resp = http_call(model_key, body); break
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ConnectionError, OSError, ValueError) as e:
            err = C.http_error_text(e); resp = None
            C.log_event(f'{cid} http error try {attempt_http + 1}: {err}')
            if isinstance(e, urllib.error.HTTPError) and e.code in (400, 401, 403, 404): break
            time.sleep(min(60, 5 * 2 ** attempt_http))
    t_resp = C.utcnow(); secs = round(time.time() - t0, 2)
    rec = {'call_id': cid, 'stage': stage, 'model_key': model_key, 'model_requested': MODEL_ID[model_key],
           'system': sysn, 'step': step, 'story': story, 'run': run, 'attempt': attempt,
           'prompt_version': cfg['prompt_version'], 'prompt_files': pnames, 'prompt_hash': C.prompt_hash(pnames),
           'input_file_sha256': src_sha, 'config_sha256': cfg['_sha256'], 'request_hash': rh, 'params': req_meta,
           'request_time_utc': C.iso(t_req), 'response_time_utc': C.iso(t_resp), 'seconds': secs,
           'retries': attempt_http, 'batch_id': None, 'mode': 'sync'}
    if resp is None:
        rec.update(ok=False, error=err)
        C.append_line(C.ROOT / 'logs' / 'calls.jsonl', json.dumps(rec, ensure_ascii=False))
        C.write_atomic(rawp, json.dumps({**rec, 'request': body}, ensure_ascii=False, indent=1))
        prog.tick(f'{cid} 失败: {err[:120]}')
        return None
    x = C.parse_openai(resp) if model_key == 'openai' else C.parse_deepseek(resp)
    x['superseded'] = superseded
    tier, price = C.price_tier(cfg, model_key, 'sync', t_req)
    c = C.cost(price, x)
    review = step in cfg['review_steps']
    x['qc'] = C.qc(x['text'], len(paras), x['finish_reason'], review)
    out_path = None
    if step == cfg['final_step'][sysn]:
        sub = 'trial' if stage == 'trial' else ''
        out_path = C.ROOT / 'outputs' / sub / f'{MODEL_ID[model_key]}_{sysn}_run{run}' / f'{story.split("_", 1)[1]}.txt'
        C.write_atomic(out_path, C.clean_output(x['text']))
    rec.update(ok=True, **{k: v for k, v in x.items() if k != 'text'}, price_tier=tier, cost_usd=round(c, 6),
               output_path=str(out_path.relative_to(C.ROOT)) if out_path else None,
               output_sha256=C.sha256_file(out_path) if out_path else None, text_sha256=C.sha256_text(x['text']))
    C.write_atomic(rawp, json.dumps({**rec, 'parsed': x, 'request': body, 'response': resp}, ensure_ascii=False, indent=1))
    C.append_line(C.ROOT / 'logs' / 'calls.jsonl', json.dumps(rec, ensure_ascii=False))
    cum = C.ledger_add({'time_utc': C.iso(t_resp), 'call_id': cid, 'model_key': model_key, 'mode': 'sync',
                        'price_tier': tier, 'input_tokens': x['input_tokens'], 'cache_hit': x['cache_hit'],
                        'cache_miss': x['cache_miss'], 'output_tokens': x['output_tokens'],
                        'reasoning_tokens': x['reasoning_tokens'], 'cost_usd': round(c, 6), 'note': stage})
    prog.tick(f'{cid} QC: {";".join(x["qc"])}' if x['qc'] else None)
    if cum >= cfg['budget_usd'][model_key]:
        raise BudgetStop(f'{model_key} 累计 ${cum:.2f} 达到上限')
    return x


def mark_review_trunc(model_key, sysn, run, story, step, x):
    """评审在 2000 上限下重跑一次后仍截断：接受，标记“评审截断”（不作为暂停条件）。"""
    cid = C.call_id(model_key, sysn, run, story, step)
    C.append_line(C.ROOT / 'logs' / 'review_truncated.csv', f'{C.iso(C.utcnow())},{cid},{x["output_tokens"]}')
    C.append_line(C.ROOT / 'repro' / 'DEVIATIONS.md', f'- {C.iso(C.utcnow())} {cid} 评审截断：按 2000 上限重跑一次后仍截断，按规则接受，标记“评审截断”。')


def run_chain(stage, model_key, run, story, prog):
    """同一模型 × 运行编号 × 篇：先 S1 初译；S2、S3 以该 S1 输出为初稿（配对设计）。"""
    paras, src_sha = C.source_paras(cfg, story)
    prev = {}
    for sysn in cfg['systems']:
        for step in cfg['systems'][sysn]:
            review = step in cfg['review_steps']
            x = None
            if review:                                         # 已正常完成的 rerun1 评审直接沿用
                x = do_call(stage, model_key, sysn, run, story, step, prev, paras, src_sha, 1, prog, reuse_only=True)
                if x is not None and x['qc']: x = None
            if x is None:
                x = do_call(stage, model_key, sysn, run, story, step, prev, paras, src_sha, 0, prog)
            if x is None:
                return f'{model_key} {sysn} r{run} {story} {step}: 调用失败（已重试 {cfg["retries"]["transport"]} 次）'
            only_trunc = review and x['qc'] and all(q.startswith('finish_reason=') for q in x['qc'])
            if only_trunc and x.get('superseded'):             # 此前被截断、已按 2000 上限重跑一次：接受
                mark_review_trunc(model_key, sysn, run, story, step, x)
            elif x['qc']:                                      # 质检不合格：只重跑这一条，最多一次
                C.append_line(C.ROOT / 'repro' / 'DEVIATIONS.md',
                              f'- {C.iso(C.utcnow())} {C.call_id(model_key, sysn, run, story, step)} 质检不合格（{"; ".join(x["qc"])}），按规则重跑一次。')
                with C.LOCK: prog.total += 1
                y = do_call(stage, model_key, sysn, run, story, step, prev, paras, src_sha, 1, prog)
                if y is not None:
                    x = y
                if review and x['qc'] and all(q.startswith('finish_reason=') for q in x['qc']):
                    mark_review_trunc(model_key, sysn, run, story, step, x)
            prev[step] = x['text']
    return None


def plan(stage, models):
    stories = cfg['trial_stories'] if stage == 'trial' else [s['id'] for s in cfg['stories']]
    runs = [1] if stage == 'trial' else cfg['runs']
    return [(m, r, st) for m in models for r in runs for st in stories]


def main():
    stage = sys.argv[1]
    models = ['openai', 'deepseek'] if stage == 'trial' else [sys.argv[2]]
    if stage == 'full' and models != ['deepseek']:
        sys.exit('OpenAI 全量请用 openai_batch.py')
    chains = plan(stage, models)
    total = len(chains) * sum(len(v) for v in cfg['systems'].values())
    label = '试跑 两模型' if stage == 'trial' else 'DeepSeek 全量'
    prog = Progress(stage, label, total, 0)
    C.log_event(f'start {stage} {models} chains={len(chains)} calls={total} config_sha256={cfg["_sha256"]} prompt_version={cfg["prompt_version"]}')
    write_status(prog, prog.line())
    workers = len(chains) if stage == 'trial' else cfg['models']['deepseek']['workers']
    fails = []
    with ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(run_chain, stage, *c, prog): c for c in chains}
        for f in as_completed(futs):
            try:
                r = f.result()
                if r: fails.append(r)
            except BudgetStop as e:
                C.log_event(f'BUDGET STOP: {e}'); print('费用上限，停止：', e); ex.shutdown(cancel_futures=True); break
    write_status(prog, prog.line())
    C.log_event(f'end {stage}: fails={len(fails)}')
    for x in fails: print('FAIL', x)


if __name__ == '__main__':
    main()
