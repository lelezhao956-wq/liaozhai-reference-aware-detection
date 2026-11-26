#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=Asia/Kuala_Lumpur
PY="$PWD/.venv/bin/python"
if [[ "${1:-}" == "--smoke" ]]; then exec "$PY" scripts/explore_v5.py z12 --smoke; fi
DEVICE=$("$PY" -c 'import torch; print("mps" if torch.backends.mps.is_available() else "cpu")')
T0=$(date +%s)
[[ -f results_v5/.done_z12 ]] || {
  S=$(date +%s)
  if ! "$PY" scripts/explore_v5.py z12 --device "$DEVICE" > logs/v5_z12.log 2>&1; then
    printf '%s Codex stage=z12 FAILED device=%s\n' "$(date '+%F %T %Z')" "$DEVICE" >> logs/run_log.txt
    exit 1
  fi
  ELAPSED=$(( $(date +%s)-S ))
  printf '%s Codex stage=z12 elapsed=%ss device=%s\n' "$(date '+%F %T %Z')" "$ELAPSED" "$DEVICE" >> logs/run_log.txt
  touch results_v5/.done_z12
  git add results_v5/z12_scores.csv results_v5/z12_metadata.json logs/run_log.txt
  git add -f results_v5/.done_z12
  git -c user.name=Codex -c user.email=codex@local commit -m 'Complete v5 z12 scoring' -m 'Executed-by: Codex'
}
echo "v5 stage z12 complete; device=$DEVICE; elapsed=$(( $(date +%s)-T0 ))s"
