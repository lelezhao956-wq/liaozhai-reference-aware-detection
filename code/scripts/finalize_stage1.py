"""第 6 步：总检查通过后，把通过质检的终稿复制到 outputs_v1.0/，生成 MANIFEST.csv 并设为只读。"""
import csv, json, shutil, stat, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
cfg = C.load_cfg(); R = C.ROOT; OUT = R / 'outputs_v1.0'
if OUT.exists(): sys.exit('outputs_v1.0 已存在，不覆盖')
recs = [json.loads(l) for l in open(R / 'logs' / 'calls.jsonl', encoding='utf-8')]
sup = {tuple(l.split(',')[1:3]) for l in (R / 'logs' / 'superseded.csv').read_text().splitlines()} if (R / 'logs' / 'superseded.csv').exists() else set()
rows = []; n_par = {s['id']: s['paragraphs'] for s in cfg['stories']}
MID = {'openai': cfg['models']['openai']['id'], 'deepseek': cfg['models']['deepseek']['id']}
for m in MID:
    for sysn in cfg['systems']:
        fs = cfg['final_step'][sysn]
        for run in cfg['runs']:
            for s in cfg['stories']:
                st = s['id']; base = C.call_id(m, sysn, run, st, fs); rec = None
                for cid in (base + '-rerun1', base):
                    ok = [r for r in recs if r['call_id'] == cid and r['stage'] == 'full' and r.get('ok') and r.get('accepted', True)
                          and (cid, str(r.get('request_hash'))) not in sup]
                    if ok: rec = ok[-1]; break
                if not rec or rec.get('qc'): continue
                src = R / rec['output_path']; t = src.read_text(encoding='utf-8')
                if C.sha256_file(src) != rec['output_sha256']: sys.exit(f'哈希不一致 {src}')
                dst = OUT / f'{MID[m]}_{sysn}_run{run}' / src.name; dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                rows.append([str(dst.relative_to(OUT)), MID[m], sysn, f'run{run}', st.split('_', 1)[1], len(t.split()),
                             len(C.LABEL.findall(t)), C.sha256_file(dst), rec['call_id']])
with open(OUT / 'MANIFEST.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['文件名', '模型', '系统', '运行编号', '篇名', '词数', '段落数', 'SHA256', '调用ID']); w.writerows(rows)
(OUT / 'VERSION.txt').write_text(f'第一阶段 AI 译文 v1.0\n冻结：{C.myt(C.utcnow()).strftime("%Y-%m-%d %H:%M")}（马来西亚时间）\n'
                                 f'文件数：{len(rows)}（预期 {2 * 3 * 3 * len(cfg["stories"])}）\n提示词 v1.0；config SHA-256 {cfg["_sha256"]}\n只读。\n', encoding='utf-8')
for p in OUT.rglob('*'):
    p.chmod(p.stat().st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
OUT.chmod(OUT.stat().st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
print(f'outputs_v1.0：{len(rows)} 个文件（预期 {2 * 3 * 3 * len(cfg["stories"])}）')
