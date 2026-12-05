#!/usr/bin/env bash
# Chains the all-gene pipeline once every month is pulled and parsed:
# build -> label sanity check -> training cache -> development runs (fixed
# feature rule) -> final runs. Each step's log is in $ALLGENES_DATA/logs.
set -euo pipefail
R=${ALLGENES_DATA:-/Volumes/SamsungSSD/kerykeion-allgenes}; PY=$R/.venv/bin/python
HERE=$(cd "$(dirname "$0")" && pwd); cd "$HERE"; mkdir -p "$R/logs"
export OMP_NUM_THREADS=${OMP_NUM_THREADS:-6}
step() { echo "$(date '+%F %T') START $1"; shift; "$@" > "$R/logs/$(echo "$*" | tr ' /' '__' | cut -c1-80).log" 2>&1 \
         && echo "$(date '+%F %T') DONE" || { echo "$(date '+%F %T') FAILED (see logs)"; exit 1; }; }

# RESUME_AFTER_CHECK=1 skips the wait, build and spike check (used after the
# spikes were inspected and accepted as real ClinVar relabelling, 5 Dec 2026).
if [ -z "${RESUME_AFTER_CHECK:-}" ]; then
until grep -q "ALL PULLED" "$R/pull.log" 2>/dev/null && grep -q "all months parsed" "$R/stage0.log" 2>/dev/null; do sleep 60; done
echo "$(date '+%F %T') all 48 months pulled and parsed"

step build $PY build.py all
# Sanity check: a release-format change can create artificial label changes.
$PY - "$R" <<'EOF'
import json, sys, statistics
info = json.load(open(sys.argv[1] + '/build/stage2.json')); rates = info['monthly_change_rate']
med = statistics.median(rates.values()); spikes = {m: r for m, r in rates.items() if r > 5 * med}
print(json.dumps(dict(variants=info['variants'], genes=info['genes'], median_monthly_change=med, spikes=spikes)))
if spikes: sys.exit('STOP: change-rate spike(s) above 5x median; inspect before training')
EOF
fi
step cache $PY train_all.py cache
step devgenes $PY train_all.py devgenes
step dev_baselines $PY train_all.py dev baselines
step dev_variant_facts $PY train_all.py dev variant_facts
step final_table1 $PY train_all.py final table1
step final_ablation $PY train_all.py final ablation
step final_unseen $PY train_all.py final unseen
echo "$(date '+%F %T') ALL FINAL RUNS DONE"
# Robustness check only (sampling rate), after the main results.
step cache_p025 env P_NEG=0.025 $PY train_all.py cache
step dev_sampling_p025 env P_NEG=0.025 $PY train_all.py dev sampling
echo "$(date '+%F %T') SAMPLING CHECK DONE"
