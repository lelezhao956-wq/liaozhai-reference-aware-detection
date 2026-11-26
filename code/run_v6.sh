#!/bin/bash
# v6 full run (plan repro/EXPLORATORY_PLAN_v6.md). Stops at the first failing stage.
set -e
cd "$(dirname "$0")/.."
PY=.venv/bin/python
for st in analysis f1 z3 final; do
  echo "=== $(date '+%F %T') stage $st start"
  $PY scripts/explore_v6.py $st
  echo "=== $(date '+%F %T') stage $st done"
  echo "$(date '+%F %T') +08 v6 stage=$st done (terminal run)" >> logs/run_log.txt
done
echo "=== $(date '+%F %T') ALL DONE"
