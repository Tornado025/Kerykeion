#!/usr/bin/env bash
# Runs on the Mac. Pulls finished months from the VM, verifies them, then frees
# VM disk. Leaves a pulled_<month> marker on the VM so run.sh never redoes it.
# Exits once the VM run says ALL DONE and nothing is left to pull.
set -uo pipefail
VM=${ALLGENES_VM:?set ALLGENES_VM=user@host}; R=${ALLGENES_VM_DIR:?set ALLGENES_VM_DIR=/path/to/research}
DEST=${ALLGENES_DATA:-/Volumes/SamsungSSD/kerykeion-allgenes}/monthly; mkdir -p "$DEST"
ssh_() { ssh -n -o BatchMode=yes -o ServerAliveInterval=30 "$VM" "$@" 2>/dev/null; }
while true; do
  for receipt in $(ssh_ "ls $R/out/receipt_*.json 2>/dev/null"); do
    month=$(basename "$receipt" .json); month=${month#receipt_}
    ok=1
    for f in variant_summary_$month.tsv.gz submission_summary_$month.tsv.gz receipt_$month.json; do
      rsync -q --partial -e "ssh -o BatchMode=yes" "$VM:$R/out/$f" "$DEST/$f" || ok=0
    done
    for f in variant_summary_$month.tsv.gz submission_summary_$month.tsv.gz; do gzip -t "$DEST/$f" 2>/dev/null || ok=0; done
    if (( ok )); then
      ssh_ "touch $R/out/pulled_$month && rm -f $R/out/variant_summary_$month.tsv.gz $R/out/submission_summary_$month.tsv.gz $R/out/receipt_$month.json"
      echo "$(date '+%F %T') pulled $month ($(du -sh "$DEST" | cut -f1) total)"
    else
      echo "$(date '+%F %T') RETRY $month (transfer or gzip check failed)"; rm -f "$DEST/"*"_$month.tsv.gz"
    fi
  done
  if ssh_ "grep -q 'ALL DONE' $R/run.log" && [[ -z $(ssh_ "ls $R/out/receipt_*.json 2>/dev/null") ]]; then echo "$(date '+%F %T') ALL PULLED"; break; fi
  sleep 60
done
