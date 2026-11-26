"""第二阶段收尾：把通过质检的终稿复制到 outputs_v2.0/，生成 MANIFEST.csv（含触发、轮次、D/分数等），设为只读。"""
import csv, json, shutil, stat, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C, stage2 as S
R = C.ROOT; OUT = R / 'outputs_v2.0'
if OUT.exists(): sys.exit('outputs_v2.0 已存在，不覆盖')
ch = {}
for l in (R / 'logs' / 'stage2' / 'chains.jsonl').read_text(encoding='utf-8').splitlines():
    r = json.loads(l); ch[(r['model'], r['system'], r['run'], r['story'])] = r
rows = []; skipped = []
for (m, s, run, st), r in sorted(ch.items()):
    src = R / 'outputs' / 'stage2' / f'{S.MID[m]}_{s}_run{run}' / f'{st.split("_", 1)[1]}.txt'
    if r.get('qc'): skipped.append((m, s, run, st, r['qc'])); continue
    if C.sha256_file(src) != r['output_sha256']: sys.exit(f'哈希不一致 {src}')
    dst = OUT / src.parent.name / src.name; dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, dst)
    t = dst.read_text(encoding='utf-8')
    rows.append([str(dst.relative_to(OUT)), S.MID[m], s, f'run{run}', st.split('_', 1)[1], len(t.split()), len(C.LABEL.findall(t)), C.sha256_file(dst),
                 r.get('triggered', ''), len(r.get('rounds', [])) if 'rounds' in r else '', r.get('final_round', ''),
                 round(r['D0'], 4) if 'D0' in r else r.get('score0', ''), round(r['final_D'], 4) if 'final_D' in r else r.get('final_score', ''),
                 r.get('tau', r.get('theta', '')), r.get('reverted', ''), ''])
with open(OUT / 'MANIFEST.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['文件名', '模型', '系统', '运行编号', '篇名', '词数', '段落数', 'SHA256', '是否触发', '修改轮数', '终选轮次', '初始D或分数', '终选D或分数', '阈值τ或θ', '是否回退', '备注']); w.writerows(rows)
(OUT / 'VERSION.txt').write_text(f'第二阶段 AI 译文 v2.0（S4、S5、SPAR，及 DeepSeek 的 SPAR_q50、SPAR_q90 敏感性分析）\n冻结：{C.myt(C.utcnow()).strftime("%Y-%m-%d %H:%M")}（马来西亚时间）\n'
                                 f'文件数：{len(rows)}；质检未通过而未纳入：{len(skipped)}\n提示词 stage2 v1.0；config2 SHA-256 {S.cfg2["_sha256"]}\n只读。\n', encoding='utf-8')
for p in sorted(OUT.rglob('*'), reverse=True): p.chmod(p.stat().st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
OUT.chmod(OUT.stat().st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
print(f'outputs_v2.0：{len(rows)} 个文件；未纳入 {len(skipped)}')
for x in skipped: print('未纳入', x)
