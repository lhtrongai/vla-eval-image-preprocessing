#!/usr/bin/env bash
# Pack this pod's logs and remove the pod (draws_and_second_family/RUN_GUIDE.md).
#   bash draws_and_second_family/watchdog.sh <pod label>              run mode: when this pod's chain has finished,
#        when the chain process ended, when no episode or log line has been written for 30 minutes (hang), or at the
#        pod's hard cap (deadline_hours in cells.json, counted from the pod's creation: run_pod.sh writes the time in
#        deadline_epoch.<pod id> in the pod's log folder).
#   bash draws_and_second_family/watchdog.sh <pod label> until <epoch seconds> <reason>  remove the pod at that time:
#        the guard of the setup (for π0.5 also of the installation and the checks) and of a failed setup (run_pod.sh
#        replaces it when it is run again, and stops it when the cells start), and of the pull pod (pull_logs.sh).
#   bash draws_and_second_family/watchdog.sh <pod label> after <minutes> <reason>  remove the pod after <minutes> (tests).
# Before removing the pod it stops a cell that may still run (and a π0.5 policy server or client), packs the pod's logs
# on the network volume (pack_logs.sh pod) and sends a notification. If the removal fails, it notifies every 15 minutes
# and keeps trying until the pod is gone; the check on your computer (check_pods.ps1) also lists the pod.
HERE=$(cd "$(dirname "$0")" && pwd)
LABEL=${1:?pod label}
ROOT=${DRAWS_OUT_ROOT:-$(python3 -c "import json; print(json.load(open('$HERE/cells.json'))['out_root'])")}  # override: tests only
L=$ROOT/pods/$LABEL
mkdir -p "$L"
source /workspace/notify.sh 2>/dev/null || notify() { echo "notify: $*"; }

remove_pod() { # reason
  date "+%F %T watchdog: $1, packing the logs and removing the pod" >> "$L/chain.log"
  tmux kill-window -t draws:chain 2>/dev/null   # a cell still running (hang or deadline) stops here
  pkill -f "pi05_libero_runner.py" 2>/dev/null; pkill -f "pi05_server.py" 2>/dev/null   # π0.5 client and server
  timeout 900 bash "$HERE/pack_logs.sh" pod "$LABEL" >> "$L/pack.log" 2>&1 \
    || echo "$(date '+%F %T') packing failed or timed out" >> "$L/pack.log"
  notify "$LABEL watchdog: $1, logs packed, removing pod"
  bash "$HERE/pod_api.sh" delete "$L" && exit 0
  while true; do   # removal failed: ask for a hand until someone terminates the pod
    notify "$LABEL: could not remove pod $(bash "$HERE/pod_api.sh" pod-id), terminate it by hand now"
    sleep 900
    bash "$HERE/pod_api.sh" delete "$L" && exit 0
  done
}

if [ "${2:-}" = after ]; then
  sleep $(( ${3:?minutes} * 60 ))
  remove_pod "${4:-guard} (after $3 minutes)"
fi
if [ "${2:-}" = until ]; then
  left=$(( ${3:?epoch seconds} - $(date +%s) ))
  [ "$left" -gt 0 ] && sleep "$left"
  remove_pod "${4:-guard} (at $(date -d "@$3" '+%F %T'))"
fi

POD_ID=$(bash "$HERE/pod_api.sh" pod-id)
DEADLINE=$(cat "$L/deadline_epoch.$POD_ID" 2>/dev/null)
if [ -z "$DEADLINE" ]; then   # not started by run_pod.sh: count the cap from now
  DEADLINE=$(( $(date +%s) + $(python3 "$HERE/run_cell.py" --deadline-seconds "$LABEL") ))
  date "+%F %T watchdog: no deadline file for this pod, hard cap counted from now" >> "$L/chain.log"
fi
POLL=${WATCHDOG_POLL_SECONDS:-120}   # override: tests only
sleep "$POLL"
while true; do
  now=$(date +%s)
  # chain.log holds the lines of every earlier pod of this label: only this pod's finish line counts
  grep -q "chain finished $LABEL pod $POD_ID\$" "$L/chain.log" 2>/dev/null && { sleep $((POLL / 2)); remove_pod "chain finished"; }
  pgrep -f "run_cell.py --pod $LABEL" > /dev/null || remove_pod "the chain process ended without 'chain finished'"
  [ "$now" -ge "$DEADLINE" ] && remove_pod "deadline (hard cap of the pod)"
  # the cell this pod is running: the last 'start' line after this pod's 'chain start' line
  cell_dir=$(awk -v pod="$POD_ID" '$3 == "chain" && $4 == "start" { mine = ($7 == pod":") } mine && $3 == "start" { d = $5 } END { print d }' "$L/chain.log" 2>/dev/null)
  newest=$now
  if [ -n "$cell_dir" ]; then
    newest=$(stat -c %Y "$cell_dir/run.log" "$cell_dir/episodes.jsonl" 2>/dev/null | sort -n | tail -1)
    newest=${newest:-$now}
  fi
  [ $((now - newest)) -gt 1800 ] && remove_pod "no new episode or log line in $cell_dir for 30 min (hang)"
  sleep "$POLL"
done
