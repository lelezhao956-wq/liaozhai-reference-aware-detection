"""Mair & Mair 1989（扫描版）8 篇新增篇目的 OCR 清洗（macOS Vision 行级 OCR → 文本）。
规则：去页眉（含 STRANGE TALES FROM MAKE-DO STUDIO 或“篇名 + 页码”）、页码行、插图页（英文词 < 20）；
页面底部脚注（y < 0.16、前一行间距 ≥ 0.032、以数字或上标符号开头，及其后各行）；篇首标题行；下一篇标题之后的内容；
首字下沉：篇首正文第一行若以 2 个以上大写字母开头，补上缺失的首字母（由 OCR 单字母行或原文对照确定，记录在日志）；
行末连字符：拼接后为常见词（wordfreq zipf ≥ 2.0）则去掉连字符，否则保留；黏在词后的注释序号（如 Qi20）去掉；
段落：行首相对页面左边界缩进 0.025–0.06 为新段落；缩进 ≥ 0.06 的连续行（诗句）合为一段。
输出：$LIAOZHAI_STUDY/work/v4/mair_clean/<篇名>.txt 与清洗日志 JSON。只处理本地副本，不进 git。
"""
import json, re, statistics, sys, os
from pathlib import Path
from wordfreq import zipf_frequency
W = Path(os.environ.get('LIAOZHAI_STUDY', 'liaozhai_study')) / 'work' / 'v4'
o = json.load(open(W / 'mair_ocr_lines.json', encoding='utf-8'))
HEAD = re.compile(r'(STRANGE TALES|MAKE-?DO|STR[DU]DIO)|^\s*[\dIlO]{1,3}\s*$|^[A-Z][A-Z \-\'’,.]+\s+[\dIlOr]{1,3}[\"”]?\s*$|^\s*\d{1,3}\s+[A-Z][A-Z \-]+$', re.I)
STORY_HEAD = re.compile(r'^\s*\d{1,2}\s*[.,]\s*[A-Z][A-Z \-\'’,.]+$')
FIRSTLETTER = {'画壁': None, '劳山道士': None, '娇娜': None, '妖术': None, '画皮': None, '婴宁': None, '聂小倩': 'N', '侠女': None}
log = {}
for zh, pages in o.items():
    out_lines = []; L = {'dropped_headers': 0, 'dropped_footnote_lines': 0, 'dropped_pages': [], 'dehyphen_join': 0, 'hyphen_kept': 0, 'note_digits_removed': 0, 'dropcap': None}
    started = False; stop = False
    for pi, pg in enumerate(pages):
        lines = pg['lines']
        words = sum(len(re.findall(r'[A-Za-z]{2,}', l['t'])) for l in lines)
        if words < 20: L['dropped_pages'].append(pg['pdf_page']); continue
        base = statistics.median(l['x'] for l in lines)
        # 脚注
        cut = len(lines)
        for i in range(1, len(lines)):
            gap = lines[i - 1]['y'] - lines[i]['y']
            if lines[i]['y'] < 0.16 and gap >= 0.032 and re.match(r'^\s*([\d\'‘’*•]|[lI]\s)', lines[i]['t']):
                cut = i; break
        L['dropped_footnote_lines'] += len(lines) - cut; lines = lines[:cut]
        for i, l in enumerate(lines):
            t = l['t'].strip()
            if not t: continue
            if STORY_HEAD.match(t):
                if started: stop = True; break           # 下一篇标题：本篇结束
                started = True; continue
            if (i <= 1 or i == len(lines) - 1) and HEAD.search(t) and len(t.split()) <= 8: L['dropped_headers'] += 1; continue
            if not started: continue
            if i <= 2 and t.isupper() and len(t.split()) <= 5 and not out_lines: continue   # 两行标题的第二行
            ind = l['x'] - base
            kind = 'verse' if ind >= 0.06 else ('para' if ind >= 0.025 else 'cont')
            out_lines.append((kind, t))
        if stop: break
    # 首字下沉
    if out_lines:
        k, t = out_lines[0]; m = re.match(r'^([A-Z]{2,})(\b.*)$', t)
        if m and FIRSTLETTER.get(zh):
            out_lines[0] = ('para', FIRSTLETTER[zh] + m.group(1).capitalize()[0].lower() + m.group(1)[1:].lower() + m.group(2)); L['dropcap'] = 'restored ' + FIRSTLETTER[zh]
        elif m: L['dropcap'] = f'check: first word {m.group(1)!r}'
    # 拼段落
    paras = []; cur = ''; cur_kind = None
    for kind, t in out_lines:
        if kind == 'para' or (kind == 'verse' and cur_kind != 'verse') or (kind == 'cont' and cur_kind == 'verse'):
            if cur: paras.append(cur)
            cur = t; cur_kind = kind
        else:
            if cur.endswith('-') and not cur.endswith(' -'):
                head = re.findall(r'([A-Za-z]+)-$', cur); tail = re.match(r'^([A-Za-z]+)', t)
                if head and tail and zipf_frequency((head[-1] + tail.group(1)).lower(), 'en') >= 2.0:
                    cur = cur[:-1] + t; L['dehyphen_join'] += 1
                else: cur = cur + t; L['hyphen_kept'] += 1
            else: cur = (cur + ' ' + t).strip()
    if cur: paras.append(cur)
    clean = []
    for p in paras:
        p2, n = re.subn(r'(?<=[A-Za-z.,;:!?"”’)])(\d{1,2})(?=[\s,.;:!?"”’)]|$)', '', p)
        L['note_digits_removed'] += n; clean.append(re.sub(r'\s+', ' ', p2).strip())
    (W / 'mair_clean').mkdir(exist_ok=True)
    (W / 'mair_clean' / f'{zh}.txt').write_text('\n'.join(clean) + '\n', encoding='utf-8')
    L['paragraphs'] = len(clean); L['words'] = sum(len(p.split()) for p in clean); log[zh] = L
json.dump(log, open(W / 'mair_clean_log.json', 'w'), ensure_ascii=False, indent=1)
for zh, L in log.items(): print(zh, {k: v for k, v in L.items()})
