#!/usr/bin/env bash
# Pack the logs of the cells on the network volume, without rollout videos, saved input images or the pod setup log of
# the OpenVLA pods, with the md5 of every packed file (draws_and_second_family/RUN_GUIDE.md).
#   bash draws_and_second_family/pack_logs.sh pod <pod label>   by the watchdog, when the pod ends: the cells this pod
#        ran (from its lines in chain.log) and the cells of its label (every attempt), its pod logs and, on a π0.5 pod,
#        the π0.5 check records -> outbox/<label>__<pod id>.tar.gz with .md5 (every packed file), .cells.md5 (the files
#        of the cell folders) and .tar.gz.md5
#   bash draws_and_second_family/pack_logs.sh all               once, on the pull pod after the last pod: every cell,
#        pod log and π0.5 check record -> outbox/draws_logs.tar.gz, draws_logs.md5 and draws_logs.tar.gz.md5, after
#        checking that every cell file a pod packed when it ended is unchanged since (outbox/unchanged_since_pods.txt)
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=${DRAWS_OUT_ROOT:-$(python3 -c "import json; print(json.load(open('$HERE/cells.json'))['out_root'])")}  # override: tests only
cd "$ROOT"
mkdir -p outbox
KEEP=(-name episodes.jsonl -o -name '*.json' -o -name 'EVAL-*.txt' -o -name run.log -o -name chain.log
      -o -name lscpu.txt -o -name nvidia-smi.txt -o -name gpu_name.txt -o -name image_check.log -o -name code_check.txt
      -o -name api_check.txt -o -name api.log -o -name setup.txt -o -name driver.txt -o -name stack_check.log
      -o -name prefetch.log -o -name libero_copy.log -o -name pack.log -o -name 'deadline_epoch.*' -o -name rule.txt
      -o -name 'server*.log' -o -name checks.log -o -name '*.npz' -o -name 'pi05_*.txt' -o -name 'pi05_*.log')

case "${1:-}" in
  pod)
    LABEL=${2:?pod label}
    ID=$(bash "$HERE/pod_api.sh" pod-id 2>/dev/null || true); ID=${ID:-unknown}
    NAME=${LABEL}__${ID}
    CELLS=$(python3 -c "import json, sys; print(' '.join(c['name'] for c in json.load(open('$HERE/cells.json'))['cells'] if c['pod'] == sys.argv[1]))" "$LABEL")
    RAN=$(awk -v pod="$ID" '$3 == "chain" && $4 == "start" { mine = ($7 == pod":") } mine && $3 == "start" { print $5 }' \
      "pods/$LABEL/chain.log" 2>/dev/null | sed "s|^$ROOT/||" | xargs -r -n 1 basename || true)
    dirs=()
    for c in $CELLS; do for d in "$c" "$c"__attempt*; do [ -d "$d" ] && dirs+=("$d"); done; done
    for d in $RAN; do [ -d "$d" ] && [[ ! " ${dirs[*]} " =~ " $d " ]] && dirs+=("$d"); done
    : > "outbox/$NAME.cells.files"
    if [ ${#dirs[@]} -gt 0 ]; then
      find "${dirs[@]}" -type f \( "${KEEP[@]}" \) -print | sort > "outbox/$NAME.cells.files"
    fi
    { cat "outbox/$NAME.cells.files"; find "pods/$LABEL" -type f \( "${KEEP[@]}" \) ! -name pack.log -print | sort
      if [ -d pi05 ]; then find pi05 -type f \( "${KEEP[@]}" \) -print | sort; fi; } > "outbox/$NAME.files"
    xargs -r -d '\n' md5sum < "outbox/$NAME.cells.files" > "outbox/$NAME.cells.md5"
    xargs -r -d '\n' md5sum < "outbox/$NAME.files" > "outbox/$NAME.md5"
    tar -czf "outbox/$NAME.tar.gz" -T "outbox/$NAME.files" "outbox/$NAME.md5"
    (cd outbox && md5sum "$NAME.tar.gz" > "$NAME.tar.gz.md5")
    echo "$(date '+%F %T') $(wc -l < "outbox/$NAME.files") files packed in outbox/$NAME.tar.gz"
    ;;
  all)
    : > outbox/unchanged_since_pods.txt
    lists=$(ls outbox/*__*.cells.md5 2>/dev/null | wc -l)
    [ "$lists" -gt 0 ] || echo "NO POD ARCHIVE FOUND: every pod packs its cells when it ends; look for the missing ones" \
      >> outbox/unchanged_since_pods.txt
    for list in outbox/*__*.cells.md5; do
      [ -e "$list" ] || continue
      if [ ! -s "$list" ]; then   # a pod that ended before any cell started
        echo "$list: no cell files (this pod ran no cell)" >> outbox/unchanged_since_pods.txt
      elif md5sum -c --quiet "$list" >> outbox/unchanged_since_pods.txt 2>&1; then
        echo "$list: every cell file unchanged since the pod packed it" >> outbox/unchanged_since_pods.txt
      else
        echo "$list: SOME CELL FILES CHANGED OR WENT MISSING AFTER THE POD PACKED THEM (lines above)" >> outbox/unchanged_since_pods.txt
      fi
    done
    find . -path ./outbox -prune -o -type f \( "${KEEP[@]}" \) -print | sort > outbox/draws_logs.files
    xargs -r -d '\n' md5sum < outbox/draws_logs.files > outbox/draws_logs.md5
    tar -czf outbox/draws_logs.tar.gz -T outbox/draws_logs.files outbox/draws_logs.md5 outbox/unchanged_since_pods.txt
    (cd outbox && md5sum draws_logs.tar.gz > draws_logs.tar.gz.md5)   # bare name: checked next to the download
    echo "$(wc -l < outbox/draws_logs.files) files packed:"; cat outbox/draws_logs.tar.gz.md5
    cat outbox/unchanged_since_pods.txt
    ;;
  *) sed -n '2,11p' "$0"; exit 2 ;;
esac
