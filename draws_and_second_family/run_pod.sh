#!/usr/bin/env bash
# Set up one pod for its cells and start them (draws_and_second_family/RUN_GUIDE.md). Run inside tmux session "draws":
#   bash draws_and_second_family/run_pod.sh <pod label from cells.json> <run commit (RUN_GUIDE.md, rule 1)> [<cell> ...]
#   bash draws_and_second_family/run_pod.sh pi05-reference <run commit> single     the five π0.5 cells on one pod
# With cell names (cells of that pod), only those cells run, each as its next attempt (a rerun of failed or invalid
# cells). The repository clone must be on the container disk (not the network volume) and at the run commit.
#
# The first check is the RunPod API: this pod must see itself through the API (pod_api.sh check), or nothing else is
# done and the pod has to be terminated by hand. Once the API works, the pod's hard cap (deadline_hours in cells.json)
# counts from the pod's creation as the API reports it (createdAt), so it covers the setup and matches the check on
# your computer (check_pods.ps1), and a guard (tmux window idle-guard) removes the pod if the cells have not started
# within the setup limit (setup_limit_minutes; for π0.5 it covers the installation and the checks of PLAN.md section
# 3.5). Then the rules of the plan for this label: a later π0.5 pod only after the π0.5 reference passed its checks and
# lies inside its band, the single π0.5 pod only after check 5 failed on two pods for one cell, OpenVLA-OFT on LIBERO-10
# only when section 3.6 allows it. After a failure the pod removes itself at once when the host is wrong (CPU, GPU,
# GPU driver of the batch), a rule of the plan forbids the pod, or a π0.5 check failed, and after 30 minutes for every
# other failure, so that a mistake can be fixed and this script run again on the same pod meanwhile; never later than
# the hard cap. A pod that has started its cells refuses a second run.
export TZ=ICT-7
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(dirname "$HERE")
LABEL=${1:?pod label}
RUN=${2:?run commit}
shift 2
SINGLE=""
if [ "${1:-}" = single ]; then SINGLE=--single; shift; fi
ONLY=("$@")
cfg() { python3 -c "import json, sys; c = json.load(open('$HERE/cells.json')); print(eval(sys.argv[1]))" "$1"; }
ROOT=${DRAWS_OUT_ROOT:-$(cfg "c['out_root']")}   # override: tests only
LOG=$ROOT/pods/$LABEL
mkdir -p "$LOG"
source /workspace/notify.sh 2>/dev/null || notify() { echo "notify: $*"; }
API_OK=0
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG/setup.txt"; }

guard() { # <minutes> <reason>: (re)start the guard that removes this pod after <minutes>, never after the hard cap
  local end=$(( $(date +%s) + $1 * 60 ))
  [ "$end" -gt "$DEADLINE" ] && end=$DEADLINE
  tmux kill-window -t draws:idle-guard 2>/dev/null
  tmux new-window -d -t draws -n idle-guard "bash $HERE/watchdog.sh $LABEL until $end '$2'; exec bash"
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

remove_now() { # <kind> <reason>: this pod can never run its cells (wrong host, a rule of the plan, a failed π0.5 check)
  say "FAILED ($1): $2"
  notify "$LABEL: $2, removing this pod"
  echo "FAILED: $2. Removing this pod."
  bash "$HERE/pod_api.sh" delete "$LOG" || {
    notify "$LABEL: could not remove pod, terminate it by hand"
    echo "Could not remove this pod: terminate it by hand. A guard keeps trying every 15 minutes."
    guard 0 "$1, and the first removal failed"; }
  exit 1
}

# 0. The label, then the RunPod API, before anything else.
python3 "$HERE/run_cell.py" --setup-limit-seconds "$LABEL" $SINGLE > /dev/null 2>&1 \
  && [ "$LABEL" != api-selftest ] && [ "$LABEL" != pull-logs ] || { echo "FAILED: unknown pod label $LABEL"; exit 1; }
tmux has-session -t draws 2>/dev/null || tmux new-session -d -s draws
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
  echo $(( CREATED + $(python3 "$HERE/run_cell.py" --deadline-seconds "$LABEL" $SINGLE) )) > "$CAP"
fi
DEADLINE=$(cat "$CAP")
API_OK=1
say "API_OK, pod $RUNPOD_POD_ID, hard cap $(date -d "@$DEADLINE" '+%F %T')${SINGLE:+ (single π0.5 pod)}"
guard $(( $(python3 "$HERE/run_cell.py" --setup-limit-seconds "$LABEL" $SINGLE) / 60 )) "the cells did not start within the setup limit"

# 0b. The rules of the plan for this label (PLAN.md sections 3.5 and 3.6), from the records on the volume.
case "$LABEL" in
  pi05-reference)
    if [ -n "$SINGLE" ]; then
      python3 "$HERE/run_cell.py" --single-allowed > "$LOG/rule.txt" 2>&1 || remove_now rule "the single π0.5 pod is not allowed: $(tail -n 1 "$LOG/rule.txt")"
    fi ;;
  pi05-*)
    python3 "$HERE/run_cell.py" --pi05-ready "$LABEL" > "$LOG/rule.txt" 2>&1 || remove_now rule "too early for $LABEL: $(tail -n 1 "$LOG/rule.txt")" ;;
  oft-libero10)
    python3 "$HERE/run_cell.py" --fallback-allowed > "$LOG/rule.txt" 2>&1 || remove_now rule "the fallback is not allowed: $(tail -n 1 "$LOG/rule.txt")" ;;
esac
[ -s "$LOG/rule.txt" ] && say "rule: $(tail -n 1 "$LOG/rule.txt")"

# 1. Hardware: CPU, GPU and the GPU driver of the batch (the first pod of the batch records it).
lscpu > "$LOG/lscpu.txt"; nvidia-smi > "$LOG/nvidia-smi.txt" 2>&1
CPU=$(grep '^Model name' "$LOG/lscpu.txt" | sed 's/.*: *//')
grep -q "^Model name: *AMD EPYC 7663 56-Core Processor" "$LOG/lscpu.txt" || remove_now host "CPU is not an EPYC 7663 ($CPU)"
nvidia-smi --query-gpu=name --format=csv,noheader > "$LOG/gpu_name.txt" 2>&1
# The nvidia-smi table cuts long names ("NVIDIA RTX PRO 4500 Blac..."), so the check reads the query form.
[ "$(wc -l < "$LOG/gpu_name.txt")" -eq 1 ] && grep -qx "NVIDIA RTX PRO 4500 Blackwell" "$LOG/gpu_name.txt" \
  || remove_now host "GPU is not one RTX PRO 4500 Blackwell ($(tr '\n' ';' < "$LOG/gpu_name.txt"))"
python3 "$HERE/run_cell.py" --driver-lock > "$LOG/driver.txt" 2>&1 || remove_now host "$(tail -n 1 "$LOG/driver.txt")"
nvidia-smi --query-gpu=driver_version --format=csv,noheader >> "$LOG/driver.txt"

# 2. Run commit: the last commit of origin/main that changed draws_and_second_family/code_sha256.txt (RUN_GUIDE.md, rule 1).
WANT=$(git -C "$REPO" log -1 --format=%H origin/main -- draws_and_second_family/code_sha256.txt 2>/dev/null)
[ -n "$WANT" ] && [ "$(git -C "$REPO" rev-parse "$RUN^{commit}" 2>/dev/null)" = "$WANT" ] \
  && [ "$(git -C "$REPO" rev-parse HEAD)" = "$WANT" ] || fail "repository is not at the run commit ${WANT:-of origin/main}"
git -C "$REPO" diff --quiet HEAD || fail "repository has local changes"

# 3. Environment. OpenVLA pods: the pod setup of the volume, as for the cells of 22-23 November and 29-30 November.
#    π0.5 pods: openpi, its two environments, the checkpoint and the tokenizer (pi05_setup.sh), then their check.
case "$LABEL" in
  pi05-*)
    PI05_HOME=$(python3 "$HERE/run_cell.py" --pi05-home "$LABEL" 2>> "$LOG/setup.txt")
    VOLUME_HOME=$(cfg "c['pi05']['homes']['volume']")
    say "π0.5 installation in $PI05_HOME"
    if ! bash "$HERE/pi05_setup.sh" "$PI05_HOME" > "$LOG/pi05_setup.log" 2>&1; then
      if [ "$PI05_HOME" = "$VOLUME_HOME" ] && [ ! -f "$VOLUME_HOME/INSTALL_OK.json" ]; then
        say "the installation on the volume failed: removing it, installing on the container disk"
        rm -rf "$VOLUME_HOME"
        PI05_HOME=$(cfg "c['pi05']['homes']['container']")
        bash "$HERE/pi05_setup.sh" "$PI05_HOME" >> "$LOG/pi05_setup.log" 2>&1 || fail "π0.5 setup failed (see $LOG/pi05_setup.log)"
      else
        fail "π0.5 setup failed (see $LOG/pi05_setup.log)"
      fi
    fi
    python3 "$HERE/run_cell.py" --pi05-verify "$PI05_HOME" > "$LOG/pi05_verify.log" 2>&1 \
      || fail "the π0.5 installation is not the plan's (see $LOG/pi05_verify.log)"
    ;;
  *)
    source /workspace/.prompt.sh 2>/dev/null
    grep -v '^python-apt' /workspace/libero-vla-eval/env/requirements-lock.txt > /root/lock.txt   # python-apt is not on PyPI
    export LOCK=/root/lock.txt
    say "pod setup"
    bash /workspace/setup_pod.sh > "$LOG/setup_pod.log" 2>&1 || fail "pod setup failed (see $LOG/setup_pod.log)"
    ;;
esac

# 4. Code: the libero-vla-eval scripts with this repository's scripts and the π0.5 runner copied over them, checked byte
#    for byte against code_sha256.txt and the libero-vla-eval helpers against cells.json.
CODE=$(cfg "c['code_dir']")
rm -rf "$CODE"; mkdir -p "$CODE"
cp -r /workspace/libero-vla-eval/scripts/. "$CODE/" && cp "$REPO"/scripts/*.py "$HERE/pi05_libero_runner.py" "$CODE/" \
  || fail "could not copy the code"
python3 "$HERE/run_cell.py" --code-check > "$LOG/code_check.txt" 2>&1 || fail "code differs from code_sha256.txt (see $LOG/code_check.txt)"
sha256sum "$CODE"/*.py >> "$LOG/code_check.txt"

# 5. Checkpoints of the OpenVLA pods: the prefetch pod downloads (or confirms) the OpenVLA-7B checkpoint once per batch;
#    oft-libero10 makes the training-look LIBERO copy if the volume lacks it and downloads its own checkpoint.
if [ "$LABEL" = "$(cfg "c['prefetch_pod']")" ]; then
  say "prefetch of the OpenVLA-7B checkpoint"
  python3 "$HERE/run_cell.py" --prefetch openvla7b > "$LOG/prefetch.log" 2>&1 || fail "prefetch failed (see $LOG/prefetch.log)"
  notify "$LABEL: PREFETCH_OK, start the other OpenVLA-7B pods"
  echo "PREFETCH_OK"
fi
if [ "$LABEL" = oft-libero10 ]; then
  read -r LIBCOPY LIBSRC MAKER CONFDIR <<< "$(cfg "' '.join([c['libero']['oft']['package'].rsplit('/libero/libero', 1)[0], c['libero']['oft']['copy_of'], c['libero']['oft']['make_copy'], c['libero']['oft']['config_dir']])")"
  if [ ! -d "$LIBCOPY" ]; then
    say "making $LIBCOPY"
    (cp -al "$LIBSRC" "$LIBCOPY" && python3 "$MAKER" "$LIBCOPY/libero/libero/assets" "$LIBCOPY/libero/libero/assets") \
      > "$LOG/libero_copy.log" 2>&1 || fail "could not make $LIBCOPY (see $LOG/libero_copy.log)"
  fi
  if [ ! -f "$CONFDIR/config.yaml" ]; then   # every LIBERO path of the cells points into the copy
    mkdir -p "$CONFDIR"
    printf '%s\n' "benchmark_root: $LIBCOPY/libero/libero" "bddl_files: $LIBCOPY/libero/libero/bddl_files" \
      "init_states: $LIBCOPY/libero/libero/init_files" "datasets: $LIBCOPY/libero/datasets" \
      "assets: $LIBCOPY/libero/libero/assets" > "$CONFDIR/config.yaml"
  fi
  say "download of the OpenVLA-OFT LIBERO-10 checkpoint"
  python3 "$HERE/run_cell.py" --prefetch oft > "$LOG/prefetch.log" 2>&1 || fail "prefetch failed (see $LOG/prefetch.log)"
fi

# 6. OpenVLA pods: stack (LIBERO package, textures, checkpoint revision, evaluation code) and image code.
#    π0.5 pods: the checks of PLAN.md section 3.5 (checks 1 to 4 on the first π0.5 pod and on the single pod, check 5
#    on every other π0.5 pod); a failed check removes the pod.
case "$LABEL" in
  pi05-*)
    say "π0.5 checks"
    python3 "$HERE/run_cell.py" --pi05-checks "$LABEL" "$PI05_HOME" $SINGLE > "$LOG/pi05_checks.$RUNPOD_POD_ID.txt" 2>&1
    grep -q "^PI05_GO$" "$LOG/pi05_checks.$RUNPOD_POD_ID.txt" \
      || remove_now check "$(grep -m1 '^PI05_FALLBACK' "$LOG/pi05_checks.$RUNPOD_POD_ID.txt" || echo 'the π0.5 checks did not finish') (see $LOG/pi05_checks.$RUNPOD_POD_ID.txt)"
    say "PI05_GO"
    echo "PI05_GO"
    ARGS="--home $PI05_HOME $SINGLE"
    ;;
  *)
    python3 "$HERE/run_cell.py" --stack-check "$LABEL" > "$LOG/stack_check.log" 2>&1 || fail "stack check failed (see $LOG/stack_check.log)"
    python3 "$HERE/run_cell.py" --image-check "$LABEL" > "$LOG/image_check.log" 2>&1 || fail "image check failed (see $LOG/image_check.log)"
    ARGS=""
    ;;
esac

# 7. The cells, one after the other, and the watchdog that packs the logs and removes the pod at the end.
[ ${#ONLY[@]} -gt 0 ] && ARGS="$ARGS --only ${ONLY[*]}"
tmux kill-window -t draws:idle-guard 2>/dev/null   # from here the watchdog guards the pod, up to the same cap
tmux new-window -d -t draws -n chain "RUNPOD_POD_ID=$RUNPOD_POD_ID python3 $HERE/run_cell.py --pod $LABEL $ARGS; exec bash"
tmux new-window -d -t draws -n watchdog "sleep 30; bash $HERE/watchdog.sh $LABEL; exec bash"
notify "$LABEL: started on $CPU"
say "STARTED"
echo "STARTED $LABEL"
