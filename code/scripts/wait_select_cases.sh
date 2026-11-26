#!/bin/bash
# 等第二阶段冻结到 outputs_v2.0/ 且编排脚本结束后，按 CASE_STUDY_PLAN.md 运行 ⑥–⑧ 的选择程序并提交 INDEX.csv。
cd "$(dirname "$0")/.." || exit 1
while [ ! -f outputs_v2.0/MANIFEST.csv ] || pgrep -f "auto_stage2.sh" >/dev/null; do
  [ -f logs/status_header.md ] && grep -q "已暂停" logs/status_header.md && { echo "$(date -u +%FT%TZ) select_cases: stage 2 paused, waiting" >> logs/run_log.txt; sleep 600; continue; }
  sleep 120; done
.venv/bin/python scripts/select_cases.py stage2 > logs/select_cases_stage2.log 2>&1; rc=$?
echo "$(date -u +%FT%TZ) select_cases stage2 rc=$rc" >> logs/run_log.txt
echo "| $(date '+%m-%d %H:%M') | 案例 ⑥–⑧ 按 CASE_STUDY_PLAN.md 由程序自动选出（outputs_v2.0 冻结后运行；运行前未查看相关篇目层面结果），结果追加到 cases/ 与 cases/INDEX.csv（rc=${rc}） | 预先写定的规则 | 用户（预先授权） |" >> repro/LAB_NOTEBOOK.md
git add -A && git -c user.name=Lelezhao -c user.email=355891474+lelezhao956-wq@users.noreply.github.com commit -q -m "Case selection ⑥–⑧ (stage 2), run automatically after outputs_v2.0 freeze

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
