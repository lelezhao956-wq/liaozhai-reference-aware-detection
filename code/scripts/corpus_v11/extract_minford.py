"""Minford 2006（Penguin Classics，电子书 PDF，文字层完整）27 篇提取与清洗。
按 PDF 目录（“N: TITLE”）分篇；每个文本块为一段；去掉篇首标题块；跨页段落（下一块以小写字母开头，或上一块不以句末标点、引号结尾）合并；
行末连字符同 Mair 规则；评语段（“The Historian of the Strange …”等）记录编号（不删除，和 v1.0 一样在 MANIFEST 中标注）。
输出 $LIAOZHAI_STUDY/work/v4/minford_clean/<篇名>.txt 与日志。只处理本地副本，不进 git。"""
import fitz, json, re, os
from pathlib import Path
from wordfreq import zipf_frequency
W = Path(os.environ.get('LIAOZHAI_STUDY', 'liaozhai_study')) / 'work' / 'v4'
F = Path(os.environ['MINFORD_PDF'])  # local copy of Minford 2006 (Penguin); not distributed
MAP = {2: '考城隍', 3: '尸变', 6: '画壁', 12: '偷桃', 13: '种梨', 14: '劳山道士', 15: '长清僧', 16: '蛇人', 20: '狐嫁女', 21: '娇娜', 23: '妖术', 24: '野狗', 25: '三生', 30: '叶生',
       34: '画皮', 35: '贾儿', 38: '董生', 40: '婴宁', 41: '聂小倩', 43: '地震', 44: '海公子', 45: '丁前溪', 57: '巧娘', 58: '口技', 59: '潍水狐', 63: '黄九郎', 65: '连琐'}
COMMENT = re.compile(r'^\W*(The )?(Historian|Chronicler|Recorder|Collector) of the Strange', re.I)
md = fitz.open(F); toc = md.get_toc(); ents = [(int(t.split(':')[0]), t, p) for lv, t, p in toc if re.match(r'^\d+:', t)]
fl = ' '.join(' '.join(md[j].get_text().split()) for j in range(402, 407)); barr = dict((int(a), int(b)) for a, b in re.findall(r'\b(\d{1,3}) \((\d{1,3})\)', fl))
log = {}; (W / 'minford_clean').mkdir(parents=True, exist_ok=True)
for i, (n, title, p) in enumerate(ents):
    if n not in MAP: continue
    end = ents[i + 1][2] if i + 1 < len(ents) else p + 8
    blocks = [b[4] for j in range(p - 1, end - 1) for b in md[j].get_text('blocks') if b[6] == 0]
    blocks = [' '.join(b.split()) for b in blocks if b.strip()]
    if blocks and re.match(rf'^{n}\s+[A-Z]', blocks[0]): blocks = blocks[1:]
    paras = []; L = {'merged_page_breaks': 0, 'dehyphen': 0}
    for b in blocks:
        if paras and (b[0].islower() or not re.search(r'[.!?…’”\'")\]]$', paras[-1])):
            if paras[-1].endswith('-'):
                h = re.findall(r'([A-Za-z]+)-$', paras[-1]); t = re.match(r'^([A-Za-z]+)', b)
                if h and t and zipf_frequency((h[-1] + t.group(1)).lower(), 'en') >= 2.0: paras[-1] = paras[-1][:-1] + b; L['dehyphen'] += 1; continue
            paras[-1] = paras[-1] + ' ' + b; L['merged_page_breaks'] += 1
        else: paras.append(b)
    zh = MAP[n]; (W / 'minford_clean' / f'{zh}.txt').write_text('\n'.join(paras) + '\n', encoding='utf-8')
    L.update(minford_no=n, title=title.split(':', 1)[1].strip(), pdf_pages=f'{p}–{end - 1}', barr_zhang_youhe_no=barr.get(n),
             paragraphs=len(paras), words=sum(len(x.split()) for x in paras), comment_paras=[k + 1 for k, x in enumerate(paras) if COMMENT.match(x)])
    log[zh] = L
json.dump(log, open(W / 'minford_log.json', 'w'), ensure_ascii=False, indent=1)
print(len(log), 'stories'); print({k: (v['minford_no'], v['barr_zhang_youhe_no'], v['paragraphs'], v['words'], v['comment_paras']) for k, v in log.items()})
