"""Mair OCR 人工核对后的纠错表（逐条对照扫描图像确认；见 qc/v11_mair_ocr_qc.md）。输入 mair_clean/，输出 mair_final/。"""
import json, re, os
from pathlib import Path
W = Path(os.environ.get('LIAOZHAI_STUDY', 'liaozhai_study')) / 'work' / 'v4'
FIX = [('boister-ously', 'boisterously'), ('incired', 'incited'), ('picy', 'pity'), ('ancestra ', 'ancestral '), ('siender-willow', 'slender-willow'),
       ('suspecred', 'suspected'), ('heyond', 'beyond'), ('attempr', 'attempt'), ('coppled', 'toppled'), ('warch', 'watch'), ('candielight', 'candlelight'),
       ('accom plishments', 'accomplishments'), ('accom-plishments', 'accomplishments'), ('rempt', 'tempt'), ('encum-berence', 'encumbrance'), ('was reased', 'was teased'), ('finling', 'Jinling'), ('benefit of your reaching', 'benefit of your teaching')]
log = {}
for f in sorted((W / 'mair_clean').glob('*.txt')):
    t = f.read_text(encoding='utf-8'); n = []
    m = re.match(r'^([A-Z]{2,})\b', t)
    if m: t = m.group(1).capitalize() + t[len(m.group(1)):]; n.append(('smallcaps', m.group(1)))
    for a, b in FIX:
        k = len(re.findall(r'(?<![A-Za-z])' + re.escape(a), t))
        if k: t = re.sub(r'(?<![A-Za-z])' + re.escape(a), b, t); n.append((a, b, k))
    (W / 'mair_final').mkdir(exist_ok=True); (W / 'mair_final' / f.name).write_text(t, encoding='utf-8'); log[f.stem] = n
json.dump(log, open(W / 'mair_final_log.json', 'w'), ensure_ascii=False, indent=1)
print({k: len(v) for k, v in log.items()})
