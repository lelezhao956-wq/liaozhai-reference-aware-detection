"""根据日志自动生成 STATUS.md 开头的总结（夜间无人值守时由 auto_batch.sh 每轮调用）。"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
R = C.ROOT; t = C.ledger_totals()
cps = []
for name in ['deepseek_full', 'openai_round1', 'openai_round2', 'openai_round3', 'final']:
    p = R / 'qc' / f'checkpoint_{name}.md'
    if p.exists():
        m = re.search(r'\*\*结论：(.+?)\*\*', p.read_text(encoding='utf-8')); cps.append(f'{name}={m.group(1) if m else "?"}')
interim = R / 'qc' / 'interim_deepseek.md'
iv = ''
if interim.exists():
    m = re.search(r'\*\*中期判断：(.+?)\*\*', interim.read_text(encoding='utf-8')); iv = m.group(1) if m else '已完成'
st = json.loads((R / 'logs' / 'openai_batch' / 'state.json').read_text()) if (R / 'logs' / 'openai_batch' / 'state.json').exists() else {'batches': []}
b = st['batches'][-1] if st['batches'] else None
pause = (R / 'logs' / 'pause_reason.txt').read_text(encoding='utf-8').strip() if (R / 'logs' / 'pause_reason.txt').exists() else ''
done = (R / 'outputs_v1.0' / 'MANIFEST.csv').exists()
now = C.myt(C.utcnow()).strftime('%m-%d %H:%M')
lines = [f'## 夜间进展总结（自动生成，{now} 马来西亚时间）']
if pause: lines.append(f'**⚠ 已暂停，等你处理：{pause}**')
lines.append(f'已完成：DeepSeek 全量（774 次有效调用）；检查点结论：{"；".join(cps) or "无"}。'
             + (f'中期查看结论：{iv.rstrip("。")}。' if iv else ''))
lines.append(f'花费：OpenAI ${t["openai"]:.2f}（上限 $35），DeepSeek ${t["deepseek"]:.2f}（上限 $15）。')
if done: lines.append('第一阶段已全部完成：译文已冻结到 outputs_v1.0/，备份在 backups/。下一步：等你确认是否开始 S4、S5、SPAR。')
elif b:
    rerun = all(c.endswith('-rerun1') for c in b.get('cids', []))
    k = sum(1 for x in st['batches'] if not all(c.endswith('-rerun1') for c in x.get('cids', [])))
    lab = f'第 {k} 轮的重发批次' if rerun else f'第 {k} 轮'
    lines.append(f'现在：OpenAI Batch {lab}（{b["n"]} 个请求）状态 {b["status"]}，提交于 {b["submitted_utc"]}（UTC）。下一步：取回 → 检查点 → ' + ('提交下一轮。' if k < 3 else '总检查和冻结。'))
pend = R / 'logs' / 'pending_user_items.md'
if pend.exists(): lines.append('待你处理：' + ' '.join(l.strip('- ').strip() for l in pend.read_text(encoding='utf-8').splitlines() if l.strip()))
C.write_atomic(R / 'logs' / 'status_header.md', '\n'.join(lines) + '\n')
