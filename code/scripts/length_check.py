"""长度检查（ANALYSIS_PLAN_ADDENDUM 补充 3）。在 .venv_comet 中运行：COMET 截断比例（按打分模型 × 生成模型 × 系统）。
文本表示的超长块统计在主环境中运行：python scripts/length_check.py emb"""
import csv, json, sys
from collections import defaultdict
from pathlib import Path
R = Path(__file__).resolve().parent.parent; CACHE = R / 'results' / 'cache'


def comet():
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained('xlm-roberta-large')
    L = lambda t: len(tok.encode(t, add_special_tokens=False))
    out = ['## COMET 截断统计（XLM-R large，最大 512 token）', '', '| 打分模型 | 生成模型 | 系统 | 片段数 | 截断（模型实际输入） | 比例 | 原文+译文(+参考)合计 > 512 的比例 |', '|---|---|---|---|---|---|---|']
    flag = {}
    for which, segf, keyf in (('kiwi', 'kiwi_segments.jsonl', 'kiwi_keys.csv'), ('ref', 'comet_segments.jsonl', 'comet_keys.csv')):
        seg = {}
        for l in open(CACHE / segf, encoding='utf-8'):
            s = json.loads(l); ls, lm = L(s['src']), L(s['mt']); lr = L(s['ref']) if 'ref' in s else 0
            trunc = (lm + ls + 4 > 512) if which == 'kiwi' else (max(ls, lm, lr) + 2 > 512)
            seg[s['id']] = (trunc, ls + lm + lr + (4 if which == 'kiwi' else 6) > 512)
        cnt = defaultdict(lambda: [0, 0, 0])
        for r in csv.DictReader(open(CACHE / keyf, encoding='utf-8')):
            c = cnt[(r['model'], r['system'])]; t, comb = seg[r['id']]; c[0] += 1; c[1] += t; c[2] += comb
        for (m, s), (n, t, comb) in sorted(cnt.items()):
            out.append(f'| {"COMET-Kiwi" if which == "kiwi" else "参考型 COMET"} | {m} | {s} | {n} | {t} | {100 * t / n:.2f}% | {100 * comb / n:.2f}% |')
            flag[(which, m, s)] = t / n
        tot_n = sum(v[0] for v in cnt.values()); tot_t = sum(v[1] for v in cnt.values())
        out.append(f'| {"COMET-Kiwi" if which == "kiwi" else "参考型 COMET"} | 合计 | — | {tot_n} | {tot_t} | {100 * tot_t / tot_n:.2f}% | — |')
    over = {k: v for k, v in flag.items() if v > 0.02}
    out += ['', f'**判定**：' + ('所有单元的截断比例都 ≤ 2%，按段落打分，如实报告。' if not over else f'有 {len(over)} 个单元超过 2%（{", ".join(f"{a}/{b}/{c} {100 * v:.1f}%" for (a, b, c), v in over.items())}），对相应打分模型的全部超长片段按补充 3 的规则切分。')]
    (R / 'results').mkdir(exist_ok=True)
    open(R / 'results' / 'length_check_comet.md', 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    json.dump({f'{a}|{b}|{c}': v for (a, b, c), v in flag.items()}, open(CACHE / 'truncation_rates.json', 'w'))
    print('\n'.join(out[-1:])); print('max rate', max(flag.values()))


def emb():
    sys.path.insert(0, str(R / 'scripts'))
    import analysis as A, features as F
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer(A.MPNET[0], revision=A.MPNET[1]); tok = m.tokenizer
    cnt = defaultdict(lambda: [0, 0, 0])                                  # 文本数, 块数, 超长块数
    for it in A.inventory(A.MAIN):
        key = 'HUMAN' if it['group'] == 'HUMAN' else f'{it["model"]}/{it["system"]}'; c = cnt[key]; c[0] += 1
        for para in F.paragraphs(it['path'].read_text(encoding='utf-8')):
            if len(tok.encode(para)) <= 384: c[1] += 1; continue
            cur = ''
            for sen in [x.text for x in F.nlp()(para).sents]:
                if cur and len(tok.encode(cur + ' ' + sen)) > 384: c[1] += 1; c[2] += len(tok.encode(cur)) > 384; cur = sen
                else: cur = (cur + ' ' + sen).strip()
            if cur: c[1] += 1; c[2] += len(tok.encode(cur)) > 384
    out = ['## 文本表示分块统计（all-mpnet-base-v2，最大 384 token）', '', '| 文本组 | 文本数 | 块数 | 超过 384 token 的块（单句超长，被模型截断） |', '|---|---|---|---|']
    out += [f'| {k} | {v[0]} | {v[1]} | {v[2]} |' for k, v in sorted(cnt.items())]
    open(R / 'results' / 'length_check_embedding.md', 'w', encoding='utf-8').write('\n'.join(out) + '\n'); print('\n'.join(out[2:]))


if __name__ == '__main__':
    emb() if sys.argv[1:] == ['emb'] else comet()
