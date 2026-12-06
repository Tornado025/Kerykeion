#!/usr/bin/env bash
# Rerun after the history-window fix (5 Dec 2026): choose the window on
# development genes, redo the development checks with it, then the final runs
# and figures. Logs in $ALLGENES_DATA/logs, progress in run_all.log.
set -euo pipefail
R=${ALLGENES_DATA:-/Volumes/SamsungSSD/kerykeion-allgenes}; PY=$R/.venv/bin/python
HERE=$(cd "$(dirname "$0")" && pwd); cd "$HERE"; mkdir -p "$R/logs"
export OMP_NUM_THREADS=${OMP_NUM_THREADS:-6}
step() { echo "$(date '+%F %T') START $1"; shift; "$@" > "$R/logs/fix_$(echo "$*" | tr ' /' '__' | cut -c1-80).log" 2>&1 \
         && echo "$(date '+%F %T') DONE" || { echo "$(date '+%F %T') FAILED (see logs)"; exit 1; }; }
step dev_history_window $PY train_all.py dev history_window
export HIST_WINDOW=$($PY -c "import json;print(json.load(open('$R/reports/history_window_decision.json'))['window'])")
echo "$(date '+%F %T') history window chosen: $HIST_WINDOW months"
step dev_baselines $PY train_all.py dev baselines
step dev_variant_facts $PY train_all.py dev variant_facts
step final_table1 $PY train_all.py final table1
step final_ablation $PY train_all.py final ablation
step final_unseen $PY train_all.py final unseen
step figures $PY figures.py
echo "$(date '+%F %T') ALL FINAL RUNS DONE"
