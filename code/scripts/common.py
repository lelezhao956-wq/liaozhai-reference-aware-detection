"""第一阶段 AI 译文生成：公共模块。
- 参数只从 config/stage1.yaml 读取；key 只从 config 指定的 .env 读取，绝不打印、记录或写入本文件夹。
- 记录先落盘再继续：每次调用结束后立即 fsync 写入 logs/calls.jsonl、logs/cost_ledger.csv、raw/<call_id>.json。
- 断点续跑：raw/<call_id>.json 存在且 request_hash 相同且 ok → 直接复用，不再请求。
"""
import csv, datetime as dt, hashlib, json, os, re, threading, time, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG_PATH = ROOT / 'config' / 'stage1.yaml'
LOCK = threading.RLock()


def sha256_bytes(b): return hashlib.sha256(b).hexdigest()
def sha256_file(p): return sha256_bytes(Path(p).read_bytes())
def sha256_text(t): return sha256_bytes(t.encode('utf-8'))
def utcnow(): return dt.datetime.now(dt.timezone.utc)
def iso(t): return t.isoformat(timespec='seconds').replace('+00:00', 'Z')
def myt(t): return t.astimezone(dt.timezone(dt.timedelta(hours=8)))


def load_cfg():
    import yaml
    c = yaml.safe_load(CFG_PATH.read_text(encoding='utf-8'))
    c['_sha256'] = sha256_file(CFG_PATH)
    c['_corpus'] = Path(os.path.expanduser(c['paths']['corpus_root']))
    return c


def _key(cfg, name):
    for line in Path(os.path.expanduser(cfg['paths']['env_file'])).read_text().splitlines():
        if line.strip().startswith(name + '='):
            return line.split('=', 1)[1].strip().strip('"').strip("'")
    raise KeyError(name)


# ---------- durable writes ----------
def append_line(path, line):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    with LOCK, open(path, 'a', encoding='utf-8') as f:
        f.write(line.rstrip('\n') + '\n'); f.flush(); os.fsync(f.fileno())


def write_atomic(path, text):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)


def log_event(msg, cfg=None):
    append_line(ROOT / 'logs' / 'run_log.txt', f'{iso(utcnow())} {msg}')


# ---------- source & prompts ----------
def source_paras(cfg, story):
    p = cfg['_corpus'] / cfg['paths']['source_dir'] / f'{story}.txt'
    paras = [l.strip() for l in p.read_text(encoding='utf-8').splitlines() if l.strip()]
    return paras, sha256_file(p)


def hanzi(paras): return sum(len(re.findall(r'[一-鿿]', x)) for x in paras)


def prompt(name): return (ROOT / 'prompts' / f'{name}.txt').read_text(encoding='utf-8').strip()


def prompt_hash(names): return sha256_text('\n\x00'.join(prompt(n) for n in names))


def source_block(paras):
    src = '\n\n'.join(f'P{i}. {t}' for i, t in enumerate(paras, 1))
    return prompt('SOURCE_BLOCK').replace('{n}', str(len(paras))).replace('{source}', src)


def build_messages(step, paras, prev):
    """固定顺序：系统提示（固定）→ 中文原文 → 本步骤可变内容。prev = 前面各步输出；
    S2、S3 的初稿 = 同一运行编号的 S1 输出 prev['S1_translate']（配对设计，不再单独生成初译）。"""
    sysm = {'role': 'system', 'content': prompt('SYSTEM')}
    src = source_block(paras)
    s1_user = {'role': 'user', 'content': f"{src}\n\n{prompt('S1_translate')}"}
    if step == 'S1_translate':
        return [sysm, s1_user], ['SYSTEM', 'SOURCE_BLOCK', 'S1_translate']
    if step == 'S2_selfreview':      # 单智能体：沿用 S1 的对话，自审“自己的”初译
        return [sysm, s1_user, {'role': 'assistant', 'content': prev['S1_translate']},
                {'role': 'user', 'content': prompt('S2_selfreview')}], ['SYSTEM', 'SOURCE_BLOCK', 'S1_translate', step]
    if step == 'S2_revise':
        m, names = build_messages('S2_selfreview', paras, prev)
        return m + [{'role': 'assistant', 'content': prev['S2_selfreview']},
                    {'role': 'user', 'content': prompt('S2_revise')}], names + [step]
    if step in ('S3_cultural', 'S3_style'):
        return [sysm, {'role': 'user', 'content': f"{src}\n\n{prompt(step).replace('{draft}', prev['S1_translate'])}"}], \
               ['SYSTEM', 'SOURCE_BLOCK', step]
    if step == 'S3_final':
        body = prompt(step).replace('{draft}', prev['S1_translate']).replace('{cultural}', prev['S3_cultural']) \
                           .replace('{style}', prev['S3_style'])
        return [sysm, {'role': 'user', 'content': f'{src}\n\n{body}'}], ['SYSTEM', 'SOURCE_BLOCK', step]
    raise ValueError(step)


def deps(cfg, step):
    """该步依赖的前置步骤（S2、S3 依赖同一运行编号的 S1 初译）。"""
    return {'S2_selfreview': ['S1_translate'], 'S2_revise': ['S1_translate', 'S2_selfreview'],
            'S3_cultural': ['S1_translate'], 'S3_style': ['S1_translate'],
            'S3_final': ['S1_translate', 'S3_cultural', 'S3_style']}.get(step, [])


def max_tokens(cfg, step, paras):
    g = cfg['generation']['max_tokens']
    if step in cfg['review_steps']:
        return g['review']
    return min(g['translation_cap'], int(hanzi(paras) * g['translation_per_hanzi'] * g['translation_safety']) + g['translation_add'])


def call_id(model_key, sysn, run, story, step, attempt=0):
    num = story.split('_')[0]
    return f'{model_key}-{sysn}-r{run}-{num}-{step}' + (f'-rerun{attempt}' if attempt else '')


# ---------- request bodies ----------
def openai_body(cfg, msgs, mt, story):
    m = cfg['models']['openai']
    b = {'model': m['id'], 'input': msgs, 'reasoning': {'effort': m['reasoning_effort']},
         'temperature': cfg['generation']['temperature'], 'max_output_tokens': mt, 'store': False}
    if m.get('prompt_cache_key') == 'per_story':
        b['prompt_cache_key'] = 'liaozhai-' + story.split('_')[0]
    return b


def deepseek_body(cfg, msgs, mt):
    m = cfg['models']['deepseek']
    return {'model': m['id'], 'messages': msgs, 'temperature': cfg['generation']['temperature'],
            'max_tokens': mt, 'thinking': {'type': m['thinking']}, 'stream': False}


def request_hash(model_key, body, identity):
    return sha256_text(json.dumps({'model_key': model_key, 'body': body, 'identity': identity},
                                  ensure_ascii=False, sort_keys=True))


# ---------- parsing ----------
def parse_openai(d):
    text = ''.join(c.get('text', '') for o in d.get('output', []) if o.get('type') == 'message'
                   for c in o.get('content', []) if c.get('type') == 'output_text')
    u = d.get('usage') or {}
    inp = u.get('input_tokens') or 0; hit = (u.get('input_tokens_details') or {}).get('cached_tokens', 0) or 0
    return dict(text=text, finish_reason=d.get('status'),
                incomplete_reason=(d.get('incomplete_details') or {}).get('reason'),
                model_returned=d.get('model'), system_fingerprint=d.get('system_fingerprint'),
                response_id=d.get('id'), input_tokens=inp, cache_hit=hit, cache_miss=inp - hit,
                output_tokens=u.get('output_tokens') or 0,
                reasoning_tokens=(u.get('output_tokens_details') or {}).get('reasoning_tokens', 0) or 0)


def parse_deepseek(d):
    ch = d['choices'][0]; u = d.get('usage') or {}
    return dict(text=ch['message'].get('content') or '', finish_reason=ch.get('finish_reason'),
                reasoning_text_present=bool(ch['message'].get('reasoning_content')),
                model_returned=d.get('model'), system_fingerprint=d.get('system_fingerprint'),
                response_id=d.get('id'), input_tokens=u.get('prompt_tokens') or 0,
                cache_hit=u.get('prompt_cache_hit_tokens') or 0, cache_miss=u.get('prompt_cache_miss_tokens') or 0,
                output_tokens=u.get('completion_tokens') or 0,
                reasoning_tokens=(u.get('completion_tokens_details') or {}).get('reasoning_tokens', 0) or 0)


# ---------- pricing ----------
def deepseek_peak(t):
    t = t.astimezone(dt.timezone.utc)
    return t.weekday() < 5 and (1 <= t.hour < 4 or 6 <= t.hour < 10)


def price_tier(cfg, model_key, mode, t):
    P = cfg['prices_usd_per_1M']
    if model_key == 'openai':
        return ('openai_batch' if mode == 'batch' else 'openai_standard'), P['openai_batch' if mode == 'batch' else 'openai_standard']
    k = 'deepseek_peak' if deepseek_peak(t) else 'deepseek_offpeak'
    return k, P[k]


def cost(p, r):
    return (r['cache_miss'] * p['input'] + r['cache_hit'] * p['cached'] + r['output_tokens'] * p['output']) / 1e6


LEDGER_FIELDS = ['time_utc', 'call_id', 'model_key', 'mode', 'price_tier', 'input_tokens', 'cache_hit', 'cache_miss',
                 'output_tokens', 'reasoning_tokens', 'cost_usd', 'cum_model_usd', 'note']


def ledger_totals():
    p = ROOT / 'logs' / 'cost_ledger.csv'; tot = {'openai': 0.0, 'deepseek': 0.0}
    if p.exists():
        for r in csv.DictReader(open(p, encoding='utf-8')):
            tot[r['model_key']] = tot.get(r['model_key'], 0) + float(r['cost_usd'])
    return tot


def ledger_add(row):
    p = ROOT / 'logs' / 'cost_ledger.csv'
    with LOCK:
        new = not p.exists()
        tot = ledger_totals()
        row['cum_model_usd'] = round(tot.get(row['model_key'], 0) + row['cost_usd'], 6)
        with open(p, 'a', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, LEDGER_FIELDS)
            if new: w.writeheader()
            w.writerow({k: row.get(k, '') for k in LEDGER_FIELDS}); f.flush(); os.fsync(f.fileno())
        return row['cum_model_usd']


# ---------- QC ----------
LABEL = re.compile(r'^\s*\**P(\d+)\.\**\s', re.M)


def qc(text, n_src, finish, review=False):
    probs = []
    if finish not in ('stop', 'completed'):
        probs.append(f'finish_reason={finish}')
    if not text.strip():
        return probs + ['空输出']
    if re.search(r"(?i)(I can(?:'|’|no)t (?:help|assist|translate|provide)|I'm sorry, but|as an AI)", text[:300]):
        probs.append('疑似拒答')
    if review:
        # 超过 250 词不再判为不合格（只在检查点中统计报告，视为模型行为差异）；截断仍判为不合格
        return probs
    labels = [int(x) for x in LABEL.findall(text)]
    if labels != list(range(1, n_src + 1)):
        probs.append(f'段号{labels[:12]}≠P1..P{n_src}')
    if not LABEL.match(text.strip().split('\n', 1)[0]):
        probs.append('首段前有额外文字')
    if re.search(r'(?im)^\s*(notes?|translator|footnote|\[\d+\])\b', text) or re.search(r'\n\s*(---|\*\*\*)\s*\n', text):
        probs.append('疑似注释或附加说明')
    if re.search(r'[āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ]', text) and re.search(r'\([^)]*[āáǎàēéěèīíǐìōóǒòūúǔù][^)]*\)', text):
        probs.append('疑似拼音注')
    if re.search(r'[一-鿿]', text):
        probs.append('含汉字')
    return probs


def clean_output(text):
    return re.sub(r'^\s*\*\*P(\d+)\.\*\*', r'P\1.', text.strip(), flags=re.M) + '\n'


# ---------- HTTP ----------
def http_json(url, key, body=None, method='POST', timeout=600, raw=False, ctype='application/json'):
    data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
    r = urllib.request.Request(url, data=data, method=method,
                               headers={'Authorization': 'Bearer ' + key, 'Content-Type': ctype})
    resp = urllib.request.urlopen(r, timeout=timeout)
    return resp.read() if raw else json.load(resp)


def http_error_text(e):
    msg = ''
    if isinstance(e, urllib.error.HTTPError):
        try: msg = json.load(e).get('error', {}).get('message', '')
        except Exception: pass
    return f'{type(e).__name__} {getattr(e, "code", "")} {msg or str(e)}'[:300]
