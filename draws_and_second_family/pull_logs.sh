#!/usr/bin/env bash
# Pull the logs of the batch from the network volume (draws_and_second_family/RUN_GUIDE.md, "Pull the logs"). Run on one
# short pod named pull-logs, in the data center of the volume, after the last run pod has ended:
#   bash draws_and_second_family/pull_logs.sh
# Checks the RunPod API first (if it fails, terminate this pod by hand), starts a guard that removes this pod at the
# deadline of the label pull-logs in cells.json (counted from the pod's creation), packs everything (pack_logs.sh all)
# and serves outbox/ on port 8888 until Ctrl-c. Then remove the pod at once:
#   bash draws_and_second_family/pod_api.sh delete /workspace/runs/draws_and_second_family/pods/pull-logs
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(python3 -c "import json; print(json.load(open('$HERE/cells.json'))['out_root'])")
LOG=$ROOT/pods/pull-logs
mkdir -p "$LOG"
bash "$HERE/pod_api.sh" check "$LOG" pull-logs || { echo "API check failed: terminate this pod by hand"; exit 1; }
CREATED=$(sed -n 's/^created_epoch: //p' "$LOG/api_check.txt"); CREATED=${CREATED:-$(date +%s)}
END=$(( CREATED + $(python3 "$HERE/run_cell.py" --deadline-seconds pull-logs) ))
nohup bash "$HERE/watchdog.sh" pull-logs until "$END" "deadline of the pull pod" > /dev/null 2>&1 &
echo "guard started: this pod removes itself at $(date -d "@$END" '+%F %T')"
bash "$HERE/pack_logs.sh" all || { echo "packing failed"; exit 1; }
ID=$(bash "$HERE/pod_api.sh" pod-id)
echo "Download https://$ID-8888.proxy.runpod.net/draws_logs.tar.gz and .../draws_logs.tar.gz.md5,"
echo "then press Ctrl-c and run: bash $HERE/pod_api.sh delete $LOG"
cd "$ROOT/outbox" && python3 -m http.server 8888
