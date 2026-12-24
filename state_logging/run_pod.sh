#!/usr/bin/env bash
# One unattended RunPod pod for the two cells of state_logging/PLAN.md. As the start command of the pod:
#   bash -c 'git clone https://github.com/lhtrongai/vla-eval-image-preprocessing /root/repo; bash /root/repo/state_logging/run_pod.sh; sleep infinity'
# It checks the RunPod API, starts a guard that removes the pod at the hard cap whatever happens, sets up the software,
# runs run_cells.py (checks, smoke, cells), packs the logs on the network volume and removes the pod. Any failure ends
# the same way: pack, notify, remove. Pod: one RTX PRO 4500, network volume at /workspace.
#   run_pod.sh finish <reason>   pack the logs and remove this pod
#   run_pod.sh serve             on a second short pod: serve the packed logs on port 8888, removed after 45 minutes
# ALLOW_ANY_CPU=1 (environment of the pod) accepts a host other than the EPYC 7663 of the earlier cells. Both cells run on
# the same pod, so their pairing does not need that CPU; only the comparison with the earlier cells does.
export TZ=ICT-7 PIP_BREAK_SYSTEM_PACKAGES=1
CAP_HOURS=${CAP_HOURS:-12.5}
LIBERO_VLA_EVAL=5fdbd6b457fddd9b7a35abee401e427848904518
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(dirname "$HERE")
API=$REPO/draws_and_second_family/pod_api.sh
ID=$(bash "$API" pod-id)
ROOT=/workspace/runs/state_logging
LOG=$ROOT/pods/${ID:-unknown}
OUT=$ROOT/$ID
mkdir -p "$LOG" "$ROOT/outbox"
source /workspace/notify.sh 2>/dev/null || notify() { echo "notify: $*"; }
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG/pod.log"; }

pack() { # states, records and logs in one archive, rollout videos in another
  cd "$ROOT" || return
  [ -d "$OUT" ] || { tar -cf "outbox/$ID.tar" "pods/$ID"; return; }
  tar --exclude='rollouts' --exclude='policy_inputs' -cf "outbox/$ID.tar" "$ID" "pods/$ID"
  find "$ID" -name '*.mp4' -print0 | tar --null -T - -cf "outbox/${ID}_videos.tar"
  (cd outbox && md5sum "$ID"*.tar > "$ID.md5")
}

finish() { # <reason>; once per pod, whoever calls it first (this script or the guard)
  exec 9> /root/finish.lock; flock -n 9 || sleep infinity
  say "finish: $1"
  pkill -f run_cells.py; pkill -f run_openvla_libero
  sleep 5
  pack >> "$LOG/pack.log" 2>&1 || say "packing failed"
  sync
  [ -n "$QUIET" ] || notify "robot-state cells: $1, removing the pod"
  until bash "$API" delete "$LOG"; do
    notify "robot-state cells: could not remove pod $ID, terminate it by hand"
    sleep 600
  done
}

guard() { # <hours from creation> <reason>: a process of its own, so that it outlives this script
  local created end
  created=$(sed -n 's/^created_epoch: //p' "$LOG/api_check.txt"); created=${created:-$(date +%s)}
  end=$(python3 -c "print(int($created + $1 * 3600))")
  setsid nohup bash -c "sleep $(( end - $(date +%s) > 0 ? end - $(date +%s) : 0 )); bash '$HERE/run_pod.sh' finish '$2'" > /dev/null 2>&1 &
  say "guard: this pod removes itself at $(date -d "@$end" '+%F %T') at the latest"
}

if [ "${1:-}" = finish ]; then finish "${2:-finished by hand}"; exit; fi

if ! bash "$API" check "$LOG" > /dev/null; then
  say "the RunPod API check failed: $(tail -n 1 "$LOG/api_check.txt")"
  notify "robot-state cells: pod $ID cannot reach the RunPod API, terminate it by hand"
  exit 1
fi

if [ "${1:-}" = serve ]; then
  guard 0.75 "end of the download pod"
  cd "$ROOT/outbox" && exec python3 -m http.server 8888
fi

guard "$CAP_HOURS" "hard cap of $CAP_HOURS hours"
[ -d "$OUT" ] && { finish "the container restarted during the run"; exit 1; }

# Host
lscpu > "$LOG/lscpu.txt"; nvidia-smi > "$LOG/nvidia-smi.txt" 2>&1
nvidia-smi --query-gpu=name,driver_version --format=csv,noheader | tee "$LOG/gpu.txt"
CPU=$(sed -n 's/^Model name: *//p' "$LOG/lscpu.txt")
say "host CPU $CPU, GPU $(cat "$LOG/gpu.txt")"
grep -q "NVIDIA RTX PRO 4500 Blackwell" "$LOG/gpu.txt" || { QUIET=1 finish "wrong GPU"; exit 1; }
[ "$CPU" = "AMD EPYC 7663 56-Core Processor" ] || [ "${ALLOW_ANY_CPU:-0}" = 1 ] || { QUIET=1 finish "wrong CPU ($CPU)"; exit 1; }
mkdir -p "$OUT"

# Software: the pinned environment of the earlier cells
git clone -q https://github.com/lhtrongai/libero-vla-eval /root/libero-vla-eval && git -C /root/libero-vla-eval checkout -q $LIBERO_VLA_EVAL \
  || { finish "could not get libero-vla-eval"; exit 1; }
grep -v '^python-apt' /root/libero-vla-eval/env/requirements-lock.txt > /root/lock.txt   # python-apt is not on PyPI
say "setup"
LOCK=/root/lock.txt bash /root/libero-vla-eval/env/setup_env.sh > "$LOG/setup_env.log" 2>&1 \
  || LOCK=/root/lock.txt bash /workspace/setup_pod.sh > "$LOG/setup_pod.log" 2>&1 || { finish "setup failed"; exit 1; }
export DRAWS_CODE_DIR=/root/state_code DRAWS_OUT_ROOT=$OUT
mkdir -p "$DRAWS_CODE_DIR"
cp /root/libero-vla-eval/scripts/*.py "$DRAWS_CODE_DIR/"
cp "$REPO"/scripts/*.py "$HERE/run_openvla_libero_states.py" "$DRAWS_CODE_DIR/"
sha256sum "$DRAWS_CODE_DIR"/*.py > "$LOG/code_sha256.txt"
git -C "$REPO" rev-parse HEAD > "$LOG/repo_commit.txt"

for step in checks smoke cells; do
  say "step $step"
  python3 "$HERE/run_cells.py" $step "$OUT" > "$LOG/$step.log" 2>&1 || { finish "step $step failed"; exit 1; }
done
finish "both cells finished"
