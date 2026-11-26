"""Mair OCR 纠错（在 clean_mair_ocr.py 之后运行）。对小写开头、wordfreq 未收录（zipf = 0）的词：
1) 若可拆成两个常见词（各 zipf ≥ 3），视为合成词，保留；
2) 若与相邻词拼接后为常见词（zipf ≥ 3），合并（断词）；
3) 否则在编辑距离 1 的候选中，取 zipf ≥ 3.5 且唯一最高者替换；没有唯一候选则保留并记录。
首词全大写（排印小型大写）改为首字母大写。每处修改记入日志。"""
import json, re, os
from pathlib import Path
from wordfreq import zipf_frequency, top_n_list
W = Path(os.environ.get('LIAOZHAI_STUDY', 'liaozhai_study')) / 'work' / 'v4'
VOC = [w for w in top_n_list('en', 60000) if w.isalpha()]
VS = set(VOC)
def z(w): return zipf_frequency(w.lower(), 'en')
def edits1(w):
    L = 'abcdefghijklmnopqrstuvwxyz'; s = [(w[:i], w[i:]) for i in range(len(w) + 1)]
    return set([a + b[1:] for a, b in s if b] + [a + b[1] + b[0] + b[2:] for a, b in s if len(b) > 1] + [a + c + b[1:] for a, b in s if b for c in L] + [a + c + b for a, b in s for c in L])
def compound(w): return any(z(w[:i]) >= 3 and z(w[i:]) >= 3 for i in range(2, len(w) - 1))
log = {}
for f in sorted((W / 'mair_clean').glob('*.txt')):
    paras = f.read_text(encoding='utf-8').splitlines(); ch = []
    if paras:
        m = re.match(r'^([A-Z]{2,})\b', paras[0])
        if m: paras[0] = m.group(1).capitalize() + paras[0][len(m.group(1)):]; ch.append(('smallcaps', m.group(1), m.group(1).capitalize()))
    out = []
    for p in paras:
        toks = p.split(' '); i = 0; res = []
        while i < len(toks):
            tok = toks[i]; core = re.sub(r'^[^A-Za-z]+|[^A-Za-z\'’]+$', '', tok)
            if core and core[0].islower() and z(core) == 0 and not compound(core):
                nxt = toks[i + 1] if i + 1 < len(toks) else ''; nc = re.sub(r'[^A-Za-z]+$', '', nxt)
                if nc and z(core + nc) >= 3:
                    res.append(tok.replace(core, core + nc) + nxt[len(nc):]); ch.append(('join', core + ' ' + nc, core + nc)); i += 2; continue
                if res:
                    pc = re.sub(r'^[^A-Za-z]+', '', res[-1])
                    if pc and z(pc + core) >= 3: res[-1] = res[-1].replace(pc, pc + core); ch.append(('join', pc + ' ' + core, pc + core)); i += 1; continue
                cands = sorted(((z(c), c) for c in edits1(core.lower()) if c in VS and z(c) >= 3.5), reverse=True)
                if cands and (len(cands) == 1 or cands[0][0] - cands[1][0] >= 0.5):
                    res.append(tok.replace(core, cands[0][1])); ch.append(('edit', core, cands[0][1])); i += 1; continue
                ch.append(('kept', core, ''))
            res.append(tok); i += 1
        out.append(' '.join(res))
    (W / 'mair_corrected').mkdir(exist_ok=True); (W / 'mair_corrected' / f.name).write_text('\n'.join(out) + '\n', encoding='utf-8')
    log[f.stem] = ch
json.dump(log, open(W / 'mair_correction_log.json', 'w'), ensure_ascii=False, indent=1)
for k, v in log.items(): print(k, [(a, b, c) for a, b, c in v if a != 'kept'], '| kept:', [b for a, b, c in v if a == 'kept'])
