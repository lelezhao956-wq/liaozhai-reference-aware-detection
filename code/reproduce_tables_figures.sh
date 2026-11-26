#!/bin/bash
# Regenerate the paper's tables and figures from the saved result files in this repository (no model is called).
# The analysis scripts use the original project layout (results_v5/, papers/paper1/rewrite/...), so this script
# builds that layout in a scratch workspace (default: ./workspace) from the repository folders, runs the scripts,
# and compares the regenerated tables with paper/tables/.
set -e
REPO="$(cd "$(dirname "$0")/.." && pwd)"
WS="${1:-$REPO/workspace}"
rm -rf "$WS"; mkdir -p "$WS/papers/paper1/rewrite/tables" "$WS/papers/paper1/rewrite/figures"
cp -R "$REPO/code/scripts" "$WS/scripts"
for d in "$REPO"/results/results_v*; do ln -s "$d" "$WS/$(basename "$d")"; done
ln -s "$REPO/qc" "$WS/qc"
cd "$WS"
PY="${PYTHON:-python3}"
$PY scripts/paper1_tables.py
for f in 1 2 3 4; do $PY scripts/paper1_fig$f.py; done
echo "--- regenerated tables vs paper/tables:"
fail=0
for t in "$REPO"/paper/tables/*.csv; do
  n=$(basename "$t")
  if [ ! -f "papers/paper1/rewrite/tables/$n" ]; then echo "MISSING $n"; fail=1
  elif cmp -s "$t" "papers/paper1/rewrite/tables/$n"; then echo "identical $n"
  else echo "DIFFERS $n"; fail=1; fi
done
echo "figures written to $WS/papers/paper1/rewrite/figures/"
exit $fail
