#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=Asia/Kuala_Lumpur
PY="$PWD/.venv/bin/python"
if [[ "${1:-}" == "--smoke" ]]; then exec "$PY" scripts/explore_v5.py p2 --smoke; fi
mkdir -p logs
while pgrep -f '[e]xplore_v5.py z12' >/dev/null 2>&1; do sleep 60; done
if [[ ! -s results_v5/z12_scores.csv || ! -s results_v5/z12_metadata.json ]]; then
  printf '%s Codex stage=z12 preflight FAILED: expected z12 outputs missing
' "$(date '+%F %T %Z')" >> logs/run_log.txt
  exit 1
fi
DEVICE=$("$PY" -c 'import torch; print("mps" if torch.backends.mps.is_available() else "cpu")')
START=$(date +%s)
STAGES=(p2 f1 iii compare figures checkpoint)
for i in "${!STAGES[@]}"; do
  S=${STAGES[$i]}; T0=$(date +%s)
  if ! "$PY" scripts/explore_v5.py "$S" --device "$DEVICE" > "logs/v5_${S}.log" 2>&1; then
    printf '%s Codex stage=%s FAILED device=%s; see logs/v5_%s.log\n' "$(date '+%F %T %Z')" "$S" "$DEVICE" "$S" >> logs/run_log.txt
    exit 1
  fi
  ELAPSED=$(( $(date +%s)-T0 ))
  printf '%s Codex stage=%s elapsed=%ss device=%s\n' "$(date '+%F %T %Z')" "$S" "$ELAPSED" "$DEVICE" >> logs/run_log.txt
  "$PY" scripts/v5_status.py "$S" "$((i+1))" "$START" "$DEVICE"
  case "$S" in
    p2) git add results_v5/p2_scores.csv results_v5/p2_metadata.json ;;
    f1) git add results_v5/f1_predictions.json results_v5/f1_summary.md ;;
    iii) git add results_v5/iii_predictions.json results_v5/iii_summary.md ;;
    compare) git add results_v5/metrics.csv results_v5/delta_auroc.csv results_v5/verdicts.json results_v5/SUMMARY.md ;;
    figures) git add results_v5/figures ;;
    checkpoint) git add qc/checkpoint_v5.md ;;
  esac
  git add logs/run_log.txt STATUS.md logs/status_header.md
  git -c user.name=Codex -c user.email=codex@local commit -m "Complete v5 stage $S" -m "Executed-by: Codex"
done
