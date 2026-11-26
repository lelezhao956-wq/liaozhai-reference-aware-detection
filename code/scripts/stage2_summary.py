"""第二阶段完成时，在 STATUS.md 开头写三五句总结（logs/status_header.md）。"""
import json, re, statistics, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
R = C.ROOT; t = C.ledger_totals()
cps = []
for n in ['deepseek_full2', 'openai_roundA', 'final2']:
    p = R / 'qc' / f'checkpoint_{n}.md'
    if p.exists(): m = re.search(r'\*\*结论：(.+?)\*\*', p.read_text(encoding='utf-8')); cps.append(f'{n}={m.group(1) if m else "?"}')
ch = {}
for l in (R / 'logs' / 'stage2' / 'chains.jsonl').read_text(encoding='utf-8').splitlines():
    r = json.loads(l); ch[(r['model'], r['system'], r['run'], r['story'])] = r
def rate(m, s):
    v = [r for k, r in ch.items() if k[0] == m and k[1] == s]; tr = [r for r in v if r.get('triggered')]
    return len(tr), len(v), tr
parts = []
for m, lab in [('openai', 'gpt-5.5'), ('deepseek', 'DeepSeek')]:
    a, n, tr = rate(m, 'SPAR'); dd = statistics.mean(r['D0'] - r['final_D'] for r in tr) if tr else 0
    b, n2, tr2 = rate(m, 'S5')
    parts.append(f'{lab}：SPAR 触发 {a}/{n}（D 平均下降 {dd:.2f}），S5 触发 {b}/{n2}')
v2 = (R / 'outputs_v2.0' / 'VERSION.txt').read_text(encoding='utf-8').splitlines()[2] if (R / 'outputs_v2.0' / 'VERSION.txt').exists() else ''
lines = [f'## 第二阶段完成总结（{C.myt(C.utcnow()).strftime("%m-%d %H:%M")} 马来西亚时间）',
         f'**第二阶段已完成**：S5 阈值校准 → DeepSeek 全量（含 SPAR_q50/q90 敏感性分析）→ OpenAI Batch 与 S5 普通调用 → 总检查 → 冻结 outputs_v2.0（{v2}）、git 提交、备份。检查点：{"；".join(cps)}。',
         '；'.join(parts) + '。S5 阈值见 qc/s5_calibration.md。',
         f'花费：OpenAI ${t["openai"]:.2f}（上限 $45），DeepSeek ${t["deepseek"]:.2f}（上限 $15）。',
         '下一步：等你确认后再开始评估（分类器 AUROC、COMET、特征）和交叉评审；未自动开始。']
C.write_atomic(R / 'logs' / 'status_header.md', '\n'.join(lines) + '\n')
s = (R / 'STATUS.md').read_text(encoding='utf-8'); body = s[s.find('# STATUS'):] if '# STATUS' in s else s
C.write_atomic(R / 'STATUS.md', '\n'.join(lines) + '\n\n' + body)
