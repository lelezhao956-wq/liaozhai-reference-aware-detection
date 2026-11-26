"""评审意见内容分析（探索性；规则见 repro/ANALYSIS_PLAN_ADDENDUM.md，执行前已提交）。只用本地规则，不调用 API。"""
import json, random, re, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
R = C.ROOT
KW = {'术语或文化专有项': ['term', 'title', 'rank', 'official', 'office', 'examination', 'exam', 'degree', 'licentiate', 'scholar-official', 'magistrate', 'cultur', 'custom', 'ritual', 'religio', 'buddhis', 'taois', 'daois', 'monk', 'priest', 'deity', 'god', 'immortal', 'fox', 'ghost', 'kinship', 'honorific', 'address', 'allusion', 'idiom of the source', 'romaniz', 'pinyin', 'transliterat', 'proper name', 'place name', 'gloss', 'footnote', 'concept', 'unit', 'measure'],
      '准确性或语义': ['mistransl', 'misread', 'misinterpret', 'inaccura', 'incorrect', 'wrong', 'error', 'omit', 'omission', 'missing', 'omitted', 'add', 'addition', 'added', 'meaning', 'means', 'sense', 'literal', 'source', 'original', 'should be', 'actually', 'not mean', 'distort', 'ambigu'],
      '风格或语域': ['style', 'stylistic', 'register', 'tone', 'voice', 'archaic', 'formal', 'informal', 'colloquial', 'literary', 'classical', 'elevated', 'plain', 'simpl', 'rhythm', 'cadence', 'diction', 'vivid', 'narrative', 'modern', 'contemporary', 'anachronis', 'ornate', 'flowery', 'verbose', 'concise', 'terse', 'elegant', 'lyrical', 'idiom'],
      '语法或流畅': ['awkward', 'clunky', 'stiff', 'unidiomatic', 'unnatural', 'grammar', 'grammatical', 'syntax', 'tense', 'article', 'agreement', 'fluency', 'fluent', 'flow', 'smooth', 'wordy', 'redundan', 'repetit', 'phrasing', 'sentence structure', 'run-on', 'choppy', 'punctuation']}
ORDER = list(KW) + ['其他']
RX = {c: re.compile(r'(?<![a-z])(' + '|'.join(re.escape(k) if k != 'idiom' else r'idiom(?!atic)s?\b' for k in ks) + ')', re.I) for c, ks in KW.items()}


def classify(t):
    hit = [c for c in KW if RX[c].search(t)]
    return (hit[0] if hit else '其他'), hit or ['其他']


def items(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    its, cur = [], ''
    for l in lines:
        if re.match(r'^(\**\d+[.)]|[-*•])\s*', l):
            if cur: its.append(cur)
            cur = l
        else: cur = (cur + ' ' + l) if cur else l
    if cur: its.append(cur)
    return its


def collect():
    sup = {tuple(l.split(',')[1:3]) for l in (R / 'logs' / 'superseded.csv').read_text(encoding='utf-8').splitlines()}
    recs = {}
    for l in open(R / 'logs' / 'calls.jsonl', encoding='utf-8'):
        r = json.loads(l)
        if r['stage'] != 'full' or r['step'] not in ('S2_selfreview', 'S3_cultural', 'S3_style') or not r.get('ok'): continue
        if (r['call_id'], str(r.get('request_hash'))) in sup: continue
        base = r['call_id'].replace('-rerun1', '')
        if base not in recs or r['call_id'].endswith('-rerun1'): recs[base] = r
    out = []
    for base, r in recs.items():
        t = json.loads((R / 'raw' / 'full' / f'{r["call_id"]}.json').read_text(encoding='utf-8'))['parsed']['text']
        for it in items(t): out.append({'model': r['model_key'], 'step': r['step'], 'run': r['run'], 'story': r['story'], 'text': it, 'cid': r['call_id']})
    return out


def main():
    its = collect()
    for x in its: x['single'], x['multi'] = classify(x['text'])
    rng = random.Random(20261124); sample = rng.sample(its, 50)
    C.write_atomic(R / 'qc' / 'review_sample50.json', json.dumps([{**{k: x[k] for k in ('cid', 'single')}, 'text': x['text'][:300]} for x in sample], ensure_ascii=False, indent=1))
    tab = defaultdict(Counter); mul = defaultdict(Counter); n = Counter()
    for x in its:
        key = (x['model'], x['step']); tab[key][x['single']] += 1; n[key] += 1
        for c in x['multi']: mul[key][c] += 1
    C.write_atomic(R / 'qc' / 'review_items.json', json.dumps([{k: x[k] for k in ('cid', 'model', 'step', 'single', 'multi')} for x in its], ensure_ascii=False))
    lab = {'openai': 'gpt-5.5', 'deepseek': 'deepseek-v4-pro'}; st = {'S2_selfreview': 'S2 自评', 'S3_cultural': 'S3 文化审校', 'S3_style': 'S3 文体编辑'}
    lines = ['| 模型 | 评审 | 意见条数 | ' + ' | '.join(ORDER) + ' |', '|---|---|---|' + '---|' * len(ORDER)]
    for key in sorted(tab):
        lines.append(f'| {lab[key[0]]} | {st[key[1]]} | {n[key]} | ' + ' | '.join(f'{100 * tab[key][c] / n[key]:.1f}%（{100 * mul[key][c] / n[key]:.0f}%）' for c in ORDER) + ' |')
    C.write_atomic(R / 'qc' / '_review_table.md', '\n'.join(lines) + '\n')
    print('\n'.join(lines)); print('total items', len(its))


if __name__ == '__main__':
    main()
