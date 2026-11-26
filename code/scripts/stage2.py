"""第二阶段：S4（风格示例）、S5（通用反思）、SPAR（诊断—定位—改写—忠实度检查）。
用法: python scripts/stage2.py trial        # 试跑：config/stage2.yaml trial_stories × 两模型 × S4/S5/SPAR × run1（普通调用）
设计要点（均可在 config/stage2.yaml 中查到参数）：
- 以篇为单位的 5 折交叉验证（主库 35 篇）；每篇的“构建集” = 其所在折以外的 28 篇（Mair 8 篇用主库全部 35 篇）。
- S4 的示例、SPAR 的风格画像/权重/阈值都只来自构建集。
- S5、SPAR 的初稿 = outputs_v1.0 中同一模型、同一运行编号的 S1 终稿。
- 记录规则与第一阶段相同：每次调用即时写 calls.jsonl、cost_ledger.csv、raw/<阶段>/<调用ID>.json；断点续跑按请求哈希复用。
- 版权：raw/ 中保存的请求把人工译文示例替换为引用（篇名、段号、SHA-256），不保存人工译文文本。
"""
import csv, json, math, random, re, statistics, sys, time, urllib.error
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
import features as F

cfg1 = C.load_cfg()
import yaml
CFG2_PATH = C.ROOT / 'config' / 'stage2.yaml'
cfg2 = yaml.safe_load(CFG2_PATH.read_text(encoding='utf-8')); cfg2['_sha256'] = C.sha256_file(CFG2_PATH)
P2 = C.ROOT / 'prompts' / 'stage2'
MID = {'openai': cfg1['models']['openai']['id'], 'deepseek': cfg1['models']['deepseek']['id']}
TAG = {'openai': 'gpt55', 'deepseek': 'deepseek'}
CORPUS = cfg1['_corpus']


def p2(name): return (P2 / f'{name}.txt').read_text(encoding='utf-8').strip()
def p2hash(names): return C.sha256_text('\n\x00'.join((P2 / f'{n}.txt').read_text(encoding='utf-8') if (P2 / f'{n}.txt').exists() else C.prompt(n) for n in names))


# ---------- 交叉验证 ----------
MAIN = sorted(s for f in cfg2['cv']['folds'] for s in f)


def fold_of(story):
    for k, f in enumerate(cfg2['cv']['folds']):
        if story in f: return k
    return None                                            # Mair 篇


def construction(story):
    k = fold_of(story)
    return MAIN if k is None else sorted(s for j, f in enumerate(cfg2['cv']['folds']) if j != k for s in f)


# ---------- 人工译文段落对齐（S4 示例） ----------
def human_paras(story):
    t = (CORPUS / 'dzwk' / f'{story}.txt').read_text(encoding='utf-8')
    return [l.strip() for l in t.splitlines() if l.strip()]


@lru_cache(None)
def align(story):
    """原文段落 ↔ 人工译文段落，按长度动态规划（1:1…1:4、2:1）。返回 [(src_idxs, hum_idxs)]。"""
    src, _ = C.source_paras(cfg1, story); hum = human_paras(story)
    s = [max(1, C.hanzi([x])) for x in src]; h = [max(1, len(x.split())) for x in hum]
    r = sum(h) / sum(s); INF = float('inf')
    D = [[INF] * (len(h) + 1) for _ in range(len(s) + 1)]; B = [[None] * (len(h) + 1) for _ in range(len(s) + 1)]
    D[0][0] = 0
    beads = [(1, k) for k in range(1, 5)] + [(2, 1)]
    for i in range(len(s) + 1):
        for j in range(len(h) + 1):
            if D[i][j] == INF: continue
            for a, b in beads:
                if i + a > len(s) or j + b > len(h): continue
                ls, lh = sum(s[i:i + a]), sum(h[j:j + b])
                c = D[i][j] + math.log(lh / (r * ls)) ** 2 + (0 if (a, b) == (1, 1) else 0.1 * (a + b - 2))
                if c < D[i + a][j + b]: D[i + a][j + b] = c; B[i + a][j + b] = (i, j)
    if D[len(s)][len(h)] == INF: return []
    out, i, j = [], len(s), len(h)
    while (i, j) != (0, 0):
        pi, pj = B[i][j]; out.append((list(range(pi, i)), list(range(pj, j)))); i, j = pi, pj
    return out[::-1]


def examples(model_key, run, story):
    """从构建集抽 3 段“原文—人工译文”示例；种子按 折 × 模型 × 运行编号 × 篇 派生（每折固定）。"""
    k = fold_of(story)
    return examples_from(construction(story), f'{cfg2["cv"]["seed"]}-fold{k}-{model_key}-run{run}-{story}')


def cal_folds():
    """校准单位：5 个折 + Mair 用的“全部主库”构建集（记为 fold 5）。"""
    out = [(k, sorted(s for j, f in enumerate(cfg2['cv']['folds']) if j != k for s in f)) for k in range(5)]
    return out + [(5, MAIN)]


def examples_cal(model_key, k, scored):
    cons = dict(cal_folds())[k]
    return examples_from([s for s in cons if s != scored], f'{cfg2["cv"]["seed"]}-fold{k}-{model_key}-cal-{scored}')


def examples_from(cons, seed):
    lo, hi = cfg2['s4']['example_source_hanzi']
    pool = []
    for st in cons:
        src, _ = C.source_paras(cfg1, st); hum = human_paras(st)
        for si, hi_ in align(st):
            if len(si) == 1 and lo <= C.hanzi([src[si[0]]]) <= hi:
                pool.append((st, si[0], hi_, src[si[0]], ' '.join(hum[x] for x in hi_)))
    return random.Random(seed).sample(pool, cfg2['s4']['n_examples'])


# ---------- SPAR：画像、权重、阈值、诊断、定位 ----------
@lru_cache(None)
def feature_table(model_key):
    rows = list(csv.DictReader(open(C.ROOT / 'qc' / f'features_interim_{TAG[model_key]}.csv', encoding='utf-8')))
    hum = {r['story']: {k: float(r[k]) for k in F.A} for r in rows if r['system'] == 'HUMAN'}
    s1 = {}
    for r in rows:
        if r['system'] == 'S1':
            s1.setdefault(r['story'], []).append({k: float(r[k]) for k in F.A})
    s1 = {st: {k: statistics.mean(v[k] for v in vs) for k in F.A} for st, vs in s1.items()}
    return hum, s1


@lru_cache(None)
def profile(model_key, story, q=None):
    q = cfg2['spar']['threshold_quantile'] if q is None else q
    hum, s1 = feature_table(model_key); cons = construction(story)
    mu = {k: statistics.mean(hum[s][k] for s in cons) for k in F.A}
    sd = {k: statistics.stdev(hum[s][k] for s in cons) for k in F.A}
    d = {}
    for k in F.A:
        diffs = [s1[s][k] - hum[s][k] for s in cons]
        d[k] = abs(statistics.mean(diffs) / statistics.stdev(diffs))
    w = {k: d[k] / sum(d.values()) for k in F.A}
    def dev(v): return math.sqrt(sum(w[k] * ((v[k] - mu[k]) / sd[k]) ** 2 for k in F.A))
    hd = sorted(dev(hum[s]) for s in cons)
    tau = hd[min(len(hd) - 1, int(math.ceil(q * len(hd))) - 1)]        # 构建集人工译文 D 的第 q 分位（取不小于 q 的最近秩）
    return {'mu': mu, 'sd': sd, 'w': w, 'tau': tau, 'q': q, 'construction': cons, 'd': d}


def para_A(text):
    """段落级 A 组特征（用于定位）；短段落上 MTLD 等不稳定，只作排序参考。"""
    from wordfreq import zipf_frequency
    doc = F.nlp()(text)
    words = [t for t in doc if any(c.isalpha() for c in t.text) and not t.is_punct]
    sents = [s for s in doc.sents if any(any(c.isalpha() for c in t.text) for t in s)]
    if not words or not sents: return {}
    sl = [sum(1 for t in s if any(c.isalpha() for c in t.text) and not t.is_punct) for s in sents]
    nonprop = [w for w in words if w.pos_ != 'PROPN'] or words
    dd = [abs(t.i - t.head.i) for t in doc if not t.is_punct and not t.is_space and t.dep_ != 'ROOT']
    return {'mean_word_length': statistics.mean(len(w.text) for w in words),
            'low_frequency_word_ratio': sum(zipf_frequency(w.text.lower(), 'en') < 3.0 for w in nonprop) / len(nonprop),
            'MTLD': F.mtld([w.text.lower() for w in words]) if len(words) >= 50 else float('nan'),
            'lexical_density': sum(w.pos_ in F.CONTENT for w in words) / len(words),
            'mean_sentence_length': statistics.mean(sl), 'sentence_length_sd': statistics.pstdev(sl) if len(sl) > 1 else float('nan'),
            'clauses_per_sentence': sum(1 for t in doc if t.dep_ in F.CLAUSE_DEPS or (t.dep_ == 'conj' and t.pos_ == 'VERB')) / len(sents),
            'mean_dependency_distance': statistics.mean(dd) if dd else float('nan'),
            'readability': __import__('textstat').flesch_reading_ease(text), '_words': len(words)}


import threading
NLP_LOCK = threading.Lock()


def diagnose(model_key, story, draft, q=None):
    with NLP_LOCK:
        return _diagnose(model_key, story, draft, q)


def _diagnose(model_key, story, draft, q=None):
    pr = profile(model_key, story, q); f = F.compute(draft)
    z = {k: (f[k] - pr['mu'][k]) / pr['sd'][k] for k in F.A}
    D = math.sqrt(sum(pr['w'][k] * z[k] ** 2 for k in F.A))
    out = {'D': D, 'tau': pr['tau'], 'triggered': D > pr['tau'], 'z': z, 'weights': pr['w'], 'draft_features': {k: f[k] for k in F.A},
           'target': pr['mu'], 'construction_n': len(pr['construction']), 'q': pr['q']}
    if not out['triggered']: return out
    flag = sorted((k for k in F.A if abs(z[k]) > cfg2['spar']['feature_flag_z']), key=lambda k: -pr['w'][k] * abs(z[k]))
    flag = flag[:cfg2['spar']['max_flagged_features']]
    if not flag: out['triggered'] = False; out['note'] = 'D 超过阈值但没有单项 |z| > 1'; return out
    paras = F.paragraphs(draft); scores = []
    for i, p in enumerate(paras, 1):
        pa = para_A(p); sc = 0
        for k in flag:
            if k in pa and not math.isnan(pa[k]):
                sc += pr['w'][k] * max(0.0, math.copysign(1, z[k]) * (pa[k] - pr['mu'][k]) / pr['sd'][k])
        scores.append((sc, i))
    nmax = max(1, int(len(paras) * cfg2['spar']['max_paragraph_share']))
    tg = sorted(i for sc, i in sorted(scores, reverse=True)[:nmax] if sc > 0) or [max(scores)[1]]
    out.update(flagged=flag, paragraph_scores={f'P{i}': round(s, 3) for s, i in scores}, targets=tg)
    return out


def diagnosis_text(dg, prev_values=None):
    """每项：建议 + 当前值 + 目标值 + 本轮半程目标（+ 上一轮修改前的数值）。"""
    ph = yaml.safe_load((P2 / 'SPAR_feature_phrases.yaml').read_text(encoding='utf-8'))
    lines = []
    for k in dg['flagged']:
        sgn = '+' if dg['z'][k] > 0 else '-'
        sc = 100 if k == 'low_frequency_word_ratio' else 1
        dv, tv = dg['draft_features'][k] * sc, dg['target'][k] * sc; hv = dv + 0.5 * (tv - dv)
        fmt = (lambda x: f'{x:.1f}') if k in ('MTLD', 'readability', 'mean_sentence_length', 'low_frequency_word_ratio', 'sentence_length_sd') else (lambda x: f'{x:.2f}')
        line = f'- {ph[k][sgn]} Current value {fmt(dv)}; target about {fmt(tv)}; in this revision aim for about {fmt(hv)}.'
        if prev_values and k in prev_values:
            line += f' (Before the previous revision it was {fmt(prev_values[k] * sc)}.)'
        lines.append(line)
    return '\n'.join(lines)


# ---------- 消息构造 ----------
def sysmsg(name): return {'role': 'system', 'content': C.prompt('SYSTEM') if name == 'SYSTEM' else p2(name)}


def build(step, model_key, run, story, paras, prev):
    """返回 (messages, prompt_files, redactions)。redactions: 存 raw 时把人工译文替换为引用。"""
    src = C.source_block(paras); red = []
    if step == 'S4_translate':
        ex = examples(model_key, run, story); items = []
        for i, (st, si, hi, s_txt, h_txt) in enumerate(ex, 1):
            items.append(p2('S4_example_item').replace('{i}', str(i)).replace('{source}', s_txt).replace('{translation}', h_txt))
            red.append((h_txt, f'[DZWK {st} 人工译文段 {",".join(str(x + 1) for x in hi)}；原文段 P{si + 1}；SHA-256 {C.sha256_text(h_txt)[:16]}]'))
        block = p2('S4_examples').replace('{examples}', '\n\n'.join(items))
        return [sysmsg('SYSTEM'), {'role': 'user', 'content': f"{block}\n\n{src}\n\n{p2('S4_translate')}"}], \
               ['SYSTEM', 'S4_examples', 'S4_example_item', 'SOURCE_BLOCK', 'S4_translate'], red
    if step.startswith('S5_diagnose') or step == 'S5_calibrate':
        ex = examples_cal(model_key, prev['cal_fold'], story) if step == 'S5_calibrate' else examples(model_key, run, story); items = []
        for i, (st, si, hi, s_txt, h_txt) in enumerate(ex, 1):
            items.append(p2('S4_example_item').replace('{i}', str(i)).replace('{source}', s_txt).replace('{translation}', h_txt))
            red.append((h_txt, f'[DZWK {st} 人工译文段 {",".join(str(x + 1) for x in hi)}；原文段 P{si + 1}；SHA-256 {C.sha256_text(h_txt)[:16]}]'))
        block = p2('S4_examples').replace('{examples}', '\n\n'.join(items))
        task = p2('S5_diagnose').replace('{nmax}', str(nmax(paras))).replace('{draft}', prev['current'])
        if step == 'S5_calibrate':                       # 被打分的是人工译文：存 raw 时替换为引用
            red.append((prev['current'], f'[DZWK {story} 人工译文全文；SHA-256 {C.sha256_text(prev["current"])[:16]}]'))
        return [sysmsg('SYSTEM_SPAR'), {'role': 'user', 'content': f'{block}\n\n{src}\n\n{task}'}], \
               ['SYSTEM_SPAR', 'S4_examples', 'S4_example_item', 'SOURCE_BLOCK', 'S5_diagnose'], red
    if step.startswith('S5_revise'):
        sd = prev['s5diag']
        body = p2('S5_revise').replace('{problems}', sd['problems']).replace('{targets}', ', '.join(f'P{i}' for i in sd['targets'])).replace('{draft}', prev['current'])
        return [sysmsg('SYSTEM_SPAR'), {'role': 'user', 'content': f'{src}\n\n{body}'}], ['SYSTEM_SPAR', 'SOURCE_BLOCK', 'S5_revise'], red
    if step.startswith('SPAR_revise'):
        dg = prev['diagnosis']
        body = p2('SPAR_revise').replace('{diagnosis}', diagnosis_text(dg, prev.get('prev_values'))).replace('{targets}', ', '.join(f'P{i}' for i in dg['targets'])).replace('{draft}', prev['current'])
        return [sysmsg('SYSTEM_SPAR'), {'role': 'user', 'content': f'{src}\n\n{body}'}], ['SYSTEM_SPAR', 'SOURCE_BLOCK', 'SPAR_revise', 'SPAR_feature_phrases'], red
    if step.startswith('SPAR_fidelity') or step.startswith('S5_fidelity'):
        dp = F.paragraphs(prev['current']); pairs = []
        for i in sorted(prev['revised']):
            pairs.append(f'P{i} original: {dp[i - 1]}\nP{i} revised: {prev["revised"][i]}')
        name = 'SPAR_fidelity' if step.startswith('SPAR') else 'S5_fidelity'
        return [sysmsg('SYSTEM_SPAR'), {'role': 'user', 'content': f"{src}\n\n{p2(name).replace('{pairs}', chr(10).join(pairs))}"}], \
               ['SYSTEM_SPAR', 'SOURCE_BLOCK', name], red
    raise ValueError(step)


def nmax(paras): return max(1, int(len(paras) * cfg2['spar']['max_paragraph_share']))


def max_tok(step, paras, prev):
    if step.startswith('S5_diagnose') or step == 'S5_calibrate': return cfg2['s5']['diagnose_max_tokens']
    if step.startswith('SPAR_fidelity') or step.startswith('S5_fidelity'):
        return cfg2['generation']['fidelity_max_tokens_base'] + cfg2['generation']['fidelity_max_tokens_per_paragraph'] * len(prev['revised'])
    full = C.max_tokens(cfg1, 'S1_translate', paras)
    if step.startswith('SPAR_revise') or step.startswith('S5_revise'):   # 只输出被修改的段落：按这些段落的原文比例给上限
        tg = prev['diagnosis']['targets'] if step.startswith('SPAR') else prev['s5diag']['targets']
        h = C.hanzi([paras[i - 1] for i in tg]); g = cfg1['generation']['max_tokens']
        return min(full, int(h * g['translation_per_hanzi'] * g['translation_safety']) + g['translation_add'])
    return full


# ---------- 调用（与第一阶段相同的记录规则） ----------
MODE = {'plan': False}
PENDING = []


class NeedBatch(Exception): pass


def call(stage, model_key, sysn, run, story, step, msgs, pnames, mt, red, src_sha, attempt=0):
    body = C.openai_body(cfg1, msgs, mt, story) if model_key == 'openai' else C.deepseek_body(cfg1, msgs, mt)
    ident = {'stage': stage, 'system': sysn, 'run': run, 'story': story, 'step': step, 'attempt': attempt}
    rh = C.request_hash(model_key, body, ident); cid = C.call_id(model_key, sysn, run, story, step, attempt)
    rawp = C.ROOT / 'raw' / stage / f'{cid}.json'
    if rawp.exists():
        old = json.loads(rawp.read_text(encoding='utf-8'))
        if old.get('ok') and old.get('request_hash') == rh: return old['parsed']
        dst = C.ROOT / 'archive' / 'superseded_raw' / f'{cid}__{C.utcnow().strftime("%Y%m%dT%H%M%SZ")}.json'
        dst.parent.mkdir(parents=True, exist_ok=True); rawp.replace(dst)
        C.append_line(C.ROOT / 'logs' / 'superseded.csv', f'{C.iso(C.utcnow())},{cid},{old.get("request_hash")},第二阶段试跑提示词修改')
    if MODE['plan']:                                       # 规划模式：未缓存的请求加入待提交的 Batch，链条在此暂停
        saved = json.loads(json.dumps(body, ensure_ascii=False))
        for m in saved.get('input', saved.get('messages', [])):
            for h_txt, ref in red: m['content'] = m['content'].replace(h_txt, ref)
        with C.LOCK:
            PENDING.append({'cid': cid, 'body': body, 'saved_body': saved, 'identity': ident, 'request_hash': rh, 'model_key': model_key,
                            'prompt_files': pnames, 'input_file_sha256': src_sha, 'fold': fold_of(story), 'redactions': len(red)})
        raise NeedBatch(cid)
    tot = C.ledger_totals()
    if tot[model_key] >= cfg2['budget_usd'][model_key]: raise RuntimeError(f'{model_key} 费用达到上限')
    key = C._key(cfg1, 'OPENAI_API_KEY' if model_key == 'openai' else 'DEEPSEEK_API_KEY')
    url = 'https://api.openai.com/v1/responses' if model_key == 'openai' else 'https://api.deepseek.com/chat/completions'
    resp, err = None, None
    for a in range(cfg1['retries']['transport'] + 1):
        t_req = C.utcnow(); t0 = time.time()
        try: resp = C.http_json(url, key, body); break
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            err = C.http_error_text(e); C.log_event(f'{cid} http error try {a + 1}: {err}')
            if isinstance(e, urllib.error.HTTPError) and e.code in (400, 401, 403, 404): break
            time.sleep(min(60, 5 * 2 ** a))
    t_resp = C.utcnow()
    saved_body = json.loads(json.dumps(body, ensure_ascii=False))
    for m in saved_body.get('input', saved_body.get('messages', [])):
        for h_txt, ref in red: m['content'] = m['content'].replace(h_txt, ref)
    rec = {'call_id': cid, 'stage': stage, 'model_key': model_key, 'model_requested': MID[model_key], 'system': sysn, 'step': step,
           'story': story, 'run': run, 'attempt': attempt, 'prompt_version': cfg2['prompt_version'], 'prompt_files': pnames,
           'prompt_hash': p2hash([n for n in pnames if n != 'SPAR_feature_phrases']), 'input_file_sha256': src_sha,
           'config_sha256': cfg1['_sha256'], 'config2_sha256': cfg2['_sha256'], 'request_hash': rh,
           'params': {k: v for k, v in body.items() if k not in ('input', 'messages')}, 'request_time_utc': C.iso(t_req),
           'response_time_utc': C.iso(t_resp), 'seconds': round(time.time() - t0, 2), 'retries': a, 'batch_id': None, 'mode': 'sync',
           'fold': fold_of(story), 'raw_redacted_human_examples': len(red)}
    if resp is None:
        rec.update(ok=False, error=err); C.append_line(C.ROOT / 'logs' / 'calls.jsonl', json.dumps(rec, ensure_ascii=False))
        C.write_atomic(rawp, json.dumps({**rec, 'request': saved_body}, ensure_ascii=False, indent=1)); return None
    x = C.parse_openai(resp) if model_key == 'openai' else C.parse_deepseek(resp)
    tier, price = C.price_tier(cfg1, model_key, 'sync', t_req); c = C.cost(price, x)
    rec.update(ok=True, **{k: v for k, v in x.items() if k != 'text'}, price_tier=tier, cost_usd=round(c, 6), text_sha256=C.sha256_text(x['text']))
    C.write_atomic(rawp, json.dumps({**rec, 'parsed': x, 'request': saved_body, 'response': resp}, ensure_ascii=False, indent=1))
    C.append_line(C.ROOT / 'logs' / 'calls.jsonl', json.dumps(rec, ensure_ascii=False))
    C.ledger_add({'time_utc': C.iso(t_resp), 'call_id': cid, 'model_key': model_key, 'mode': 'sync', 'price_tier': tier,
                  'input_tokens': x['input_tokens'], 'cache_hit': x['cache_hit'], 'cache_miss': x['cache_miss'],
                  'output_tokens': x['output_tokens'], 'reasoning_tokens': x['reasoning_tokens'], 'cost_usd': round(c, 6), 'note': stage})
    return x


def parse_labeled(text):
    out = {}
    for m in re.finditer(r'^\s*\**P(\d+)\.\**\s*(.*?)(?=^\s*\**P\d+\.|\Z)', text, re.S | re.M):
        out[int(m.group(1))] = m.group(2).strip()
    return out


def draft_of(model_key, run, story):
    p = C.ROOT / 'outputs_v1.0' / f'{MID[model_key]}_S1_run{run}' / f'{story.split("_", 1)[1]}.txt'
    return p.read_text(encoding='utf-8'), C.sha256_file(p)


def write_out(stage, model_key, sysn, run, story, text):
    sub = 'stage2_trial' if stage.endswith('trial') else 'stage2'
    p = C.ROOT / 'outputs' / sub / f'{MID[model_key]}_{sysn}_run{run}' / f'{story.split("_", 1)[1]}.txt'
    C.write_atomic(p, C.clean_output(text)); return p


def parse_s5(text, n_par):
    """解析模型自评：SCORE、TARGETS（最多一半段落）、PROBLEMS。"""
    m = re.search(r'SCORE\s*:\s*(\d+)', text); score = int(m.group(1)) if m else None
    m = re.search(r'TARGETS\s*:\s*(.*)', text)
    tg = [int(x) for x in re.findall(r'P(\d+)', m.group(1))] if m else []
    lim = max(1, int(n_par * cfg2['spar']['max_paragraph_share']))
    tg = [i for i in dict.fromkeys(tg) if 1 <= i <= n_par][:lim]
    pm = re.search(r'PROBLEMS\s*:\s*(.*)', text, re.S)
    return {'score': score, 'targets': tg, 'problems': pm.group(1).strip() if pm else '', 'parse_ok': score is not None and bool(tg)}


def revise_round(stage, model_key, sysn, run, story, paras, src_sha, prev, rnd, kind):
    """一轮：改写（只输出目标段落）→ 忠实度检查 → 合并（未通过或原样返回的段落保留修改前版本）。"""
    def do(step):
        msgs, pn, red = build(step, model_key, run, story, paras, prev)
        return call(stage, model_key, sysn, run, story, step, msgs, pn, max_tok(step, paras, prev), red, src_sha)
    tg = prev['diagnosis']['targets'] if kind == 'SPAR' else prev['s5diag']['targets']
    x = do(f'{kind}_revise{rnd}'); cur = F.paragraphs(prev['current'])
    rev = {i: t for i, t in parse_labeled(x['text']).items() if i in tg} if x else {}
    unchanged = sorted(i for i, t in rev.items() if t.strip() == cur[i - 1].strip())
    rev = {i: t for i, t in rev.items() if i not in unchanged}
    prev['revised'] = rev; fid = {}
    if rev:
        fx = do(f'{kind}_fidelity{rnd}')
        for m in re.finditer(r'P(\d+)\s*:\s*(OK|FAIL)\b[\s\-–—:]*((?:(?!P\d+\s*:).)*)', fx['text'] if fx else '', re.S):
            fid[int(m.group(1))] = (m.group(2), m.group(3).strip())   # 同一行出现多段判定时逐段解析
    new = list(cur); kept = []
    for i, t in rev.items():
        if fid.get(i, ('FAIL',))[0] == 'OK': new[i - 1] = t; kept.append(i)
    text = '\n\n'.join(f'P{i}. {t}' for i, t in enumerate(new, 1))
    return text, {'round': rnd, 'targets': tg, 'returned': sorted(set(rev) | set(unchanged)), 'unchanged_returned': unchanged,
                  'fidelity': {f'P{k}': v for k, v in fid.items()}, 'accepted': sorted(kept)}


def calibration_jobs(model_key):
    return [(model_key, k, st) for k, cons in cal_folds() for st in cons]


def run_calibration(stage, model_key, k, scored):
    """用与 S5 相同的打分提示和示例（来自第 k 折构建集、不含被打分篇）给人工译文打分。"""
    paras, src_sha = C.source_paras(cfg1, scored)
    ht = '\n\n'.join(f'P{i}. {t}' for i, t in enumerate(human_paras(scored), 1))
    prev = {'current': ht, 'cal_fold': k}
    msgs, pn, red = build('S5_calibrate', model_key, k, scored, paras, prev)
    x = call(stage, model_key, 'S5cal', k, scored, 'S5_calibrate', msgs, pn, max_tok('S5_calibrate', paras, prev), red, src_sha)
    return {'model': model_key, 'fold': k, 'story': scored, 'score': parse_s5(x['text'], len(paras))['score'] if x else None}


@lru_cache(None)
def calibration_scores(model_key, stage='stage2'):
    out = {}
    for k, cons in cal_folds():
        for st in cons:
            p = C.ROOT / 'raw' / stage / f'{C.call_id(model_key, "S5cal", k, st, "S5_calibrate")}.json'
            if p.exists():
                d = json.loads(p.read_text(encoding='utf-8'))
                if d.get('ok'): out[(k, st)] = parse_s5(d['parsed']['text'], 99)['score']
    return out


def s5_threshold(model_key, story, stage='stage2'):
    """θ = 该折构建集人工译文自评分的第 75 百分位（与 τ 同一百分位、同一取秩规则）；缺少校准则报错。"""
    k = fold_of(story); k = 5 if k is None else k
    sc = calibration_scores(model_key, stage); cons = dict(cal_folds())[k]
    v = sorted(sc[(k, s)] for s in cons if sc.get((k, s)) is not None)
    if len(v) < len(cons) * 0.9: raise RuntimeError(f'S5 校准不完整：{model_key} fold{k} {len(v)}/{len(cons)}')
    q = cfg2['spar']['threshold_quantile']
    return v[min(len(v) - 1, int(math.ceil(q * len(v))) - 1)]


def run_chain(stage, model_key, sysn, run, story):
    paras, src_sha = C.source_paras(cfg1, story); n = len(paras); log = {'story': story, 'model': model_key, 'system': sysn, 'run': run}
    draft, dsha = draft_of(model_key, run, story); prev = {'draft': draft, 'current': draft}; log['draft_sha256'] = dsha
    def do(step, attempt=0):
        msgs, pn, red = build(step, model_key, run, story, paras, prev)
        return call(stage, model_key, sysn, run, story, step, msgs, pn, max_tok(step, paras, prev), red, src_sha, attempt)
    diag_path = C.ROOT / 'logs' / stage / 'diagnosis' / f'{C.call_id(model_key, sysn, run, story, "diagnosis")}.json'
    if sysn == 'S4':
        x = do('S4_translate')
        if x and C.qc(x['text'], n, x['finish_reason']): x = do('S4_translate', 1) or x
        log['qc'] = C.qc(x['text'], n, x['finish_reason']); write_out(stage, model_key, sysn, run, story, x['text']); return chain_done(stage, log)
    if sysn == 'S5':                                     # 模型自评诊断 → 按条件修改（与 SPAR 流程一致，只是诊断方式不同）
        rounds = []
        d0 = do('S5_diagnose0'); thr = s5_threshold(model_key, story); sd = parse_s5(d0['text'], n); versions = [(sd['score'] if sd['score'] is not None else 99, 0, draft)]
        log.update(score0=sd['score'], theta=thr, triggered=bool(sd['parse_ok'] and sd['score'] > thr), targets0=sd['targets'], parse_ok0=sd['parse_ok'])
        if log['triggered']:
            for rnd in (1, 2):
                prev['s5diag'] = sd
                text, info = revise_round(stage, model_key, sysn, run, story, paras, src_sha, prev, rnd, 'S5')
                if not info['accepted']: info['note'] = '本轮没有通过忠实度检查的实际修改'; rounds.append(info); break
                prev['current'] = text; dn = do(f'S5_diagnose{rnd}'); sdn = parse_s5(dn['text'], n)
                info['score_after'] = sdn['score']; rounds.append(info)
                versions.append((sdn['score'] if sdn['score'] is not None else 99, rnd, text))
                if rnd == 1 and sdn['parse_ok'] and sdn['score'] > thr: sd = sdn; continue
                break
        best = min(versions, key=lambda v: (v[0], -v[1]))
        final = best[2] if best[0] < versions[0][0] else draft
        log.update(rounds=rounds, final_round=best[1] if final is not draft else 0, final_score=best[0] if final is not draft else versions[0][0],
                   reverted=log['triggered'] and final is draft, qc=C.qc(final, n, 'stop'))
        C.write_atomic(diag_path, json.dumps({'s5_initial': sd if not rounds else parse_s5(d0['text'], n), **log}, ensure_ascii=False, indent=1, default=float))
        write_out(stage, model_key, sysn, run, story, final); return chain_done(stage, log)
    # SPAR 及其敏感性变体（SPAR_q50、SPAR_q90）
    q = cfg2['sensitivity']['systems'].get(sysn) if sysn != 'SPAR' else None
    dg = diagnose(model_key, story, draft, q); prev['diagnosis'] = dg; rounds = []
    versions = [(dg['D'], 0, draft, dg)]
    log.update(D0=dg['D'], tau=dg['tau'], q=dg['q'], triggered=dg['triggered'], flagged0=dg.get('flagged'), targets0=dg.get('targets'))
    if dg['triggered']:
        for rnd in (1, 2):
            text, info = revise_round(stage, model_key, sysn, run, story, paras, src_sha, prev, rnd, 'SPAR')
            info['D_before'] = prev['diagnosis']['D']; info['diagnosis_text'] = diagnosis_text(prev['diagnosis'], prev.get('prev_values'))
            if not info['accepted']: info['note'] = '本轮没有通过忠实度检查的实际修改'; rounds.append(info); break
            dn = diagnose(model_key, story, text, q)
            info['D_after'] = dn['D']; info['features_before'] = prev['diagnosis']['draft_features']; info['features_after'] = dn['draft_features']
            rounds.append(info); versions.append((dn['D'], rnd, text, dn))
            if rnd == 1 and dn['triggered']:
                prev['prev_values'] = prev['diagnosis']['draft_features']; prev['diagnosis'] = dn; prev['current'] = text; continue
            break
    best = min(versions, key=lambda v: v[0])
    final = best[2]
    log.update(rounds=[{k: v for k, v in r.items() if k not in ('features_before', 'features_after', 'diagnosis_text')} for r in rounds],
               final_round=best[1], final_D=best[0], reverted=dg['triggered'] and best[1] == 0, qc=C.qc(final, n, 'stop'))
    C.write_atomic(diag_path, json.dumps({'initial': dg, 'rounds': rounds, 'final_round': best[1], 'final_D': best[0]}, ensure_ascii=False, indent=1, default=float))
    write_out(stage, model_key, sysn, run, story, final); return chain_done(stage, log)


_DONE = {}


def chain_done(stage, log):
    """每条链完成时记一行（同一链、同一终稿只记一次；规划模式反复遍历时不重复）。"""
    p = C.ROOT / 'outputs' / 'stage2' / f'{MID[log["model"]]}_{log["system"]}_run{log["run"]}' / f'{log["story"].split("_", 1)[1]}.txt'
    log['output_sha256'] = C.sha256_file(p) if p.exists() else None; log['done_utc'] = C.iso(C.utcnow())
    if stage.endswith('trial'): return log
    f = C.ROOT / 'logs' / stage / 'chains.jsonl'
    with C.LOCK:
        if stage not in _DONE:
            _DONE[stage] = set()
            if f.exists():
                for l in f.read_text(encoding='utf-8').splitlines():
                    r = json.loads(l); _DONE[stage].add((r['model'], r['system'], r['run'], r['story'], r.get('output_sha256')))
        key = (log['model'], log['system'], log['run'], log['story'], log['output_sha256'])
        if key not in _DONE[stage]:
            _DONE[stage].add(key); C.append_line(f, json.dumps(log, ensure_ascii=False, default=float))
    return log


def main():
    stage = 'stage2-trial' if sys.argv[1] == 'trial' else sys.argv[1]
    stories = cfg2['trial_stories'] + cfg2.get('trial_extra', [])
    jobs = [(m, s, 1, st) for m in ('openai', 'deepseek') for s in ('S4', 'S5', 'SPAR') for st in stories]
    C.log_event(f'start {stage} jobs={len(jobs)} config2_sha256={cfg2["_sha256"]} prompt_version={cfg2["prompt_version"]}')
    with ThreadPoolExecutor(len(jobs)) as ex:
        res = list(ex.map(lambda j: run_chain(stage, *j), jobs))
    C.write_atomic(C.ROOT / 'logs' / stage / 'chains.json', json.dumps(res, ensure_ascii=False, indent=1, default=float))
    C.log_event(f'end {stage}')
    for r in res: print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items() if k not in ('draft_sha256',)}, ensure_ascii=False, default=float))


if __name__ == '__main__':
    main()
