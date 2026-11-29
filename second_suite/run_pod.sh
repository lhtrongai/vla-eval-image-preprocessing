#!/usr/bin/env bash
# Set up one pod for its LIBERO-Object cells and start them (second_suite/RUN_GUIDE.md). Run inside tmux session
# "second_suite":
#   bash second_suite/run_pod.sh <pod label from second_suite/cells.json> <run commit (RUN_GUIDE.md, rule 1)> [<cell> ...]
# With cell names (cells of that pod), only those cells run, each as its next attempt (a rerun of failed or invalid
# cells). The repository clone must be on the container disk (not the network volume) and at the run commit.
#
# The first check is the RunPod API: this pod must see itself through the API (second_suite/pod_api.sh check), or
# nothing else is done and the pod has to be terminated by hand. Once the API works, the pod's hard cap (deadline_hours
# in cells.json) counts from the pod's creation as the API reports it (createdAt), so it covers the setup and matches
# the check on your computer (check_pods.ps1), and a guard (tmux window idle-guard) removes the pod if the cells have
# not started within the setup limit (setup_limit_minutes), hung setup included. After a failure the pod removes itself
# at once when the host is wrong (CPU, GPU, GPU driver of the batch), and after 30 minutes for every other failure, so
# that a mistake can be fixed and this script run again on the same pod meanwhile; never later than the hard cap. A pod
# that has started its cells refuses a second run.
export TZ=ICT-7
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(dirname "$HERE")
LABEL=${1:?pod label}
RUN=${2:?run commit}
shift 2
ONLY=("$@")
ROOT=${SECOND_SUITE_OUT_ROOT:-$(python3 -c "import json; print(json.load(open('$HERE/cells.json'))['out_root'])")}  # override: tests only
LOG=$ROOT/pods/$LABEL
mkdir -p "$LOG"
source /workspace/notify.sh 2>/dev/null || notify() { echo "notify: $*"; }
API_OK=0
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG/setup.txt"; }

guard() { # <minutes> <reason>: (re)start the guard that removes this pod after <minutes>, never after the hard cap
  local end=$(( $(date +%s) + $1 * 60 ))
  [ "$end" -gt "$DEADLINE" ] && end=$DEADLINE
  tmux kill-window -t second_suite:idle-guard 2>/dev/null
  tmux new-window -d -t second_suite -n idle-guard "bash $HERE/watchdog.sh $LABEL until $end '$2'; exec bash"
}

fail() { # an error that this pod could still get past: keep the pod 30 minutes for a fix, then remove it
  say "FAILED: $1"
  notify "$LABEL: $1, nothing started"
  if [ $API_OK = 1 ]; then
    guard 30 "setup failed and was not run again"
    echo "FAILED: $1. Fix it and run this script again within 30 minutes, or this pod removes itself."
  else
    echo "FAILED: $1. Terminate this pod by hand now: no watchdog runs and the RunPod API did not answer."
  fi
  exit 1
}

host_fail() { # this host can never run the cells: remove the pod at once (its logs stay on the volume)
  say "FAILED (host): $1"
  notify "$LABEL: $1, removing this pod"
  echo "FAILED: $1. Removing this pod; create another one."
  bash "$HERE/pod_api.sh" delete "$LOG" || {
    notify "$LABEL: could not remove pod, terminate it by hand"
    echo "Could not remove this pod: terminate it by hand. A guard keeps trying every 15 minutes."
    guard 0 "wrong host, and the first removal failed"; }
  exit 1
}

# 0. The label, then the RunPod API, before anything else.
python3 "$HERE/run_cell.py" --setup-limit-seconds "$LABEL" > /dev/null 2>&1 || { echo "FAILED: unknown pod label $LABEL"; exit 1; }
tmux has-session -t second_suite 2>/dev/null || tmux new-session -d -s second_suite
bash "$HERE/pod_api.sh" check "$LOG" "$LABEL" > /dev/null || fail "the RunPod API check failed ($(tail -n 1 "$LOG/api_check.txt"))"
RUNPOD_POD_ID=$(bash "$HERE/pod_api.sh" pod-id)
export RUNPOD_POD_ID
if pgrep -f "run_cell.py --pod" > /dev/null || grep -q "chain start $LABEL pod $RUNPOD_POD_ID:" "$LOG/chain.log" 2>/dev/null; then
  echo "FAILED: this pod has already started its cells; a cell run again needs a new pod (RUN_GUIDE.md, step 6)."
  exit 1   # the running chain and its watchdog are left alone
fi
# The hard cap counts from the pod's creation (createdAt from the API), written once per pod: a new try keeps it.
CAP=$LOG/deadline_epoch.$RUNPOD_POD_ID
if [ ! -s "$CAP" ]; then
  CREATED=$(sed -n 's/^created_epoch: //p' "$LOG/api_check.txt")
  [ -n "$CREATED" ] || { CREATED=$(date +%s); say "no creation time from the API: hard cap counted from now"; }
  echo $(( CREATED + $(python3 "$HERE/run_cell.py" --deadline-seconds "$LABEL") )) > "$CAP"
fi
DEADLINE=$(cat "$CAP")
API_OK=1
say "API_OK, pod $RUNPOD_POD_ID, hard cap $(date -d "@$DEADLINE" '+%F %T')"
guard $(( $(python3 "$HERE/run_cell.py" --setup-limit-seconds "$LABEL") / 60 )) "the cells did not start within the setup limit"

# 1. Hardware: CPU, GPU and the GPU driver of the batch (the first pod of the batch records it).
lscpu > "$LOG/lscpu.txt"; nvidia-smi > "$LOG/nvidia-smi.txt" 2>&1
CPU=$(grep '^Model name' "$LOG/lscpu.txt" | sed 's/.*: *//')
grep -q "^Model name: *AMD EPYC 7663 56-Core Processor" "$LOG/lscpu.txt" || host_fail "CPU is not an EPYC 7663 ($CPU)"
nvidia-smi --query-gpu=name --format=csv,noheader > "$LOG/gpu_name.txt" 2>&1
# The nvidia-smi table cuts long names ("NVIDIA RTX PRO 4500 Blac..."), so the check reads the query form.
[ "$(wc -l < "$LOG/gpu_name.txt")" -eq 1 ] && grep -qx "NVIDIA RTX PRO 4500 Blackwell" "$LOG/gpu_name.txt" \
  || host_fail "GPU is not one RTX PRO 4500 Blackwell ($(tr '\n' ';' < "$LOG/gpu_name.txt"))"
python3 "$HERE/run_cell.py" --driver-lock > "$LOG/driver.txt" 2>&1 || host_fail "$(tail -n 1 "$LOG/driver.txt")"
nvidia-smi --query-gpu=driver_version --format=csv,noheader >> "$LOG/driver.txt"

# 2. Run commit: the last commit of origin/main that changed second_suite/code_sha256.txt (RUN_GUIDE.md, rule 1).
WANT=$(git -C "$REPO" log -1 --format=%H origin/main -- second_suite/code_sha256.txt 2>/dev/null)
[ -n "$WANT" ] && [ "$(git -C "$REPO" rev-parse "$RUN^{commit}" 2>/dev/null)" = "$WANT" ] \
  && [ "$(git -C "$REPO" rev-parse HEAD)" = "$WANT" ] || fail "repository is not at the run commit ${WANT:-of origin/main}"
git -C "$REPO" diff --quiet HEAD || fail "repository has local changes"

# 3. Environment, as for the cells of 22-23 November (controls/run_pod.sh).
source /workspace/.prompt.sh 2>/dev/null
grep -v '^python-apt' /workspace/libero-vla-eval/env/requirements-lock.txt > /root/lock.txt   # python-apt is not on PyPI
export LOCK=/root/lock.txt
say "pod setup"
bash /workspace/setup_pod.sh > "$LOG/setup_pod.log" 2>&1 || fail "pod setup failed (see $LOG/setup_pod.log)"

# 4. Code: the libero-vla-eval scripts with this repository's scripts copied over them, checked byte for byte.
CODE=$(python3 -c "import json; print(json.load(open('$HERE/cells.json'))['code_dir'])")
rm -rf "$CODE"; mkdir -p "$CODE"
cp -r /workspace/libero-vla-eval/scripts/. "$CODE/" && cp "$REPO"/scripts/*.py "$CODE/" || fail "could not copy the code"
# the repository files, their copies in $CODE and the two libero-vla-eval helpers against the plan's hashes
python3 "$HERE/run_cell.py" --code-check > "$LOG/code_check.txt" 2>&1 || fail "code differs from second_suite/code_sha256.txt (see $LOG/code_check.txt)"
sha256sum "$CODE"/*.py >> "$LOG/code_check.txt"

# 5. Once per batch, on the prefetch pod: the LIBERO copy with the training-look textures and both checkpoints.
PREFETCH_POD=$(python3 -c "import json; print(json.load(open('$HERE/cells.json'))['prefetch_pod'])")
if [ "$LABEL" = "$PREFETCH_POD" ]; then
  LIB=$(python3 -c "import json; c = json.load(open('$HERE/cells.json'))['libero']; print(c['package'].rsplit('/libero/libero', 1)[0], c['copy_of'], c['make_copy'])")
  read -r LIBCOPY LIBSRC MAKER <<< "$LIB"
  if [ ! -d "$LIBCOPY" ]; then
    say "making $LIBCOPY"
    (cp -al "$LIBSRC" "$LIBCOPY" && python3 "$MAKER" "$LIBCOPY/libero/libero/assets" "$LIBCOPY/libero/libero/assets") \
      > "$LOG/libero_copy.log" 2>&1 || fail "could not make $LIBCOPY (see $LOG/libero_copy.log)"
  fi
  CONFDIR=$(python3 -c "import json; print(json.load(open('$HERE/cells.json'))['libero']['config_dir'])")
  if [ ! -f "$CONFDIR/config.yaml" ]; then   # every LIBERO path of the cells points into the copy
    mkdir -p "$CONFDIR"
    printf '%s\n' "benchmark_root: $LIBCOPY/libero/libero" "bddl_files: $LIBCOPY/libero/libero/bddl_files" \
      "init_states: $LIBCOPY/libero/libero/init_files" "datasets: $LIBCOPY/libero/datasets" \
      "assets: $LIBCOPY/libero/libero/assets" > "$CONFDIR/config.yaml"
  fi
  git -C "$LIBCOPY" rev-parse HEAD >> "$LOG/libero_copy.log" 2>&1
  say "prefetch of the checkpoints"
  python3 "$HERE/run_cell.py" --prefetch > "$LOG/prefetch.log" 2>&1 || fail "prefetch failed (see $LOG/prefetch.log)"
  notify "$LABEL: PREFETCH_OK, start the other pods"
  echo "PREFETCH_OK"
fi

# 6. Stack (LIBERO copy, textures, checkpoint revisions) and image code, for the models of this pod.
python3 "$HERE/run_cell.py" --stack-check "$LABEL" > "$LOG/stack_check.log" 2>&1 || fail "stack check failed (see $LOG/stack_check.log)"
python3 "$HERE/run_cell.py" --image-check "$LABEL" > "$LOG/image_check.log" 2>&1 || fail "image check failed (see $LOG/image_check.log)"

# 7. The cells, one after the other, and the watchdog that packs the logs and removes the pod at the end.
ARGS=""
[ ${#ONLY[@]} -gt 0 ] && ARGS="--only ${ONLY[*]}"
tmux kill-window -t second_suite:idle-guard 2>/dev/null   # from here the watchdog guards the pod, up to the same cap
tmux new-window -d -t second_suite -n chain "RUNPOD_POD_ID=$RUNPOD_POD_ID python3 $HERE/run_cell.py --pod $LABEL $ARGS; exec bash"
tmux new-window -d -t second_suite -n watchdog "sleep 30; bash $HERE/watchdog.sh $LABEL; exec bash"
notify "$LABEL: started on $CPU"
say "STARTED"
echo "STARTED $LABEL"
