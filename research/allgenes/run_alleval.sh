#!/usr/bin/env bash
# Final evaluation on every gene (6 Dec 2026). Design choices are unchanged: they
# come from the development runs, which read 2025 outcomes only, so 2026 is unseen
# for every gene. Results go to $ALLGENES_DATA/reports_all; the earlier results
# (development genes held out) stay in reports/.
set -euo pipefail
R=${ALLGENES_DATA:-/Volumes/SamsungSSD/kerykeion-allgenes}; PY=$R/.venv/bin/python
HERE=$(cd "$(dirname "$0")" && pwd); cd "$HERE"; mkdir -p "$R/logs"
export OMP_NUM_THREADS=${OMP_NUM_THREADS:-6} ALLGENES_EVAL=all ALLGENES_REPORTS=reports_all
export HIST_WINDOW=$($PY -c "import json;print(json.load(open('$R/reports_all/history_window_decision.json'))['window'])")
step() { echo "$(date '+%F %T') START $1"; shift; "$@" > "$R/logs/alleval_$(echo "$*" | tr ' /' '__' | cut -c1-80).log" 2>&1 \
         && echo "$(date '+%F %T') DONE" || { echo "$(date '+%F %T') FAILED (see logs)"; exit 1; }; }
echo "$(date '+%F %T') history window: $HIST_WINDOW months"
step final_table1 $PY train_all.py final table1
step final_ablation $PY train_all.py final ablation
step final_unseen $PY train_all.py final unseen
step bulk $PY bulk.py
step breakdown $PY breakdown.py
step explain $PY explain.py
step figures $PY figures.py
echo "$(date '+%F %T') ALL DONE"
