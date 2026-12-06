#!/usr/bin/env bash
# Runs on the server, inside the research folder. Downloads ClinVar monthly archives
# newest-first and shrinks each month in a throwaway, resource-capped container
# using the existing app image. Holds at most MAX_RAW raw months on disk.
# Usage: nohup ./run.sh 2026-12 2023-01 > run.log 2>&1 &
set -uo pipefail
cd "$(dirname "$0")"
FROM=$1; TO=$2; MAX_RAW=${MAX_RAW:-2}
BASE=https://ftp.ncbi.nlm.nih.gov/pub/clinvar/tab_delimited/archive
mkdir -p raw out

months() {  # newest to oldest
  local y=${FROM%-*} m=${FROM#*-}; y=$((10#$y)); m=$((10#$m))
  local ty=${TO%-*} tm=${TO#*-}; ty=$((10#$ty)); tm=$((10#$tm))
  while (( y*12+m >= ty*12+tm )); do printf '%04d-%02d\n' $y $m; m=$((m-1)); (( m==0 )) && { m=12; y=$((y-1)); }; done
}
url() { local y=${2%-*}; (( 10#$y < 2025 )) && echo "$BASE/$y/$1_$2.txt.gz" || echo "$BASE/$1_$2.txt.gz"; }

fetch() {  # resumable download with size check against Content-Length
  local kind=$1 month=$2 u; u=$(url "$kind" "$month"); local f="raw/${kind}_${month}.txt.gz"
  local hdr size mod; hdr=$(curl -sSIL --max-time 60 "$u"); size=$(echo "$hdr" | tr -d '\r' | awk -F': ' 'tolower($1)=="content-length"{v=$2} END{print v}')
  mod=$(echo "$hdr" | tr -d '\r' | awk -F': ' 'tolower($1)=="last-modified"{v=$2} END{print v}')
  for attempt in 1 2 3 4 5 6; do
    [[ -f $f && $(stat -c %s "$f") == "$size" ]] && break
    curl -sS --fail --retry 5 --retry-delay 10 -C - -o "$f" "$u" || sleep $((attempt*10))
  done
  [[ $(stat -c %s "$f") == "$size" ]] || { echo "FAILED $u"; return 1; }
  printf '{"url":"%s","last_modified":"%s","content_length":%s}\n' "$u" "$mod" "$size" > "$f.meta.json"
}

downloader() {
  for month in $(months); do
    [[ -f out/receipt_$month.json || -f out/pulled_$month ]] && continue
    while (( $(ls raw/*.ready 2>/dev/null | wc -l) >= MAX_RAW )); do sleep 15; done
    echo "$(date -Is) download $month"
    fetch variant_summary "$month" & a=$!; fetch submission_summary "$month" & b=$!
    if wait $a && wait $b; then touch "raw/$month.ready"; echo "$(date -Is) downloaded $month"; else echo "$(date -Is) ERROR download $month"; fi
  done
  touch raw/ALL_DOWNLOADED
}

processor() {
  while true; do
    next=$(ls raw/*.ready 2>/dev/null | sed 's#raw/##; s#.ready##' | sort -r | head -1)
    if [[ -z $next ]]; then [[ -f raw/ALL_DOWNLOADED ]] && break; sleep 10; continue; fi
    echo "$(date -Is) shrink $next"
    if sudo -n docker run --rm --cpus 1.8 --memory 1500m --network none -u "$(id -u):$(id -g)" \
        -v "$PWD:/work" -w /work kerykeion-app:latest python /work/shrink.py /work/raw /work/out "$next"; then
      rm -f "raw/variant_summary_$next.txt.gz"* "raw/submission_summary_$next.txt.gz"* "raw/$next.ready"
      echo "$(date -Is) done $next"
    else
      echo "$(date -Is) ERROR shrink $next"; mv "raw/$next.ready" "raw/$next.failed"
    fi
  done
  echo "$(date -Is) ALL DONE"
}

downloader & processor; wait
