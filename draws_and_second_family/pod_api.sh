#!/usr/bin/env bash
# Calls of a pod to the RunPod API about itself (REST API v2, https://api.runpod.io/v2), for draws_and_second_family/RUN_GUIDE.md.
#   bash draws_and_second_family/pod_api.sh check <log dir> [<pod label>]
#        GET this pod. Exit 0 only if the API answers 200 with this pod's id and status RUNNING; writes
#        <log dir>/api_check.txt (time, pod id, which variable held the key, HTTP code, status, name, creation time;
#        never the key). The line "created_epoch: <seconds>" is the pod's creation (createdAt), from which run_pod.sh
#        counts the pod's hard cap.
#   bash draws_and_second_family/pod_api.sh delete <log dir>
#        Terminate this pod (DELETE /pods/{id}), up to 5 tries one minute apart, then the terminate and stop actions;
#        a 404 counts as removed only if a GET of the pod confirms it is gone. HTTP codes go to <log dir>/api.log.
#        Exit 1 if every try failed (on success the pod is gone).
#   bash draws_and_second_family/pod_api.sh selftest <log dir>
#        check, then delete this pod: tests the whole path on a throwaway pod before a batch.
#   bash draws_and_second_family/pod_api.sh pod-id
#        print this pod's id.
# The pod id and the key come from environment variables only: RUNPOD_POD_ID, and SELF_DELETE_API_KEY if it is set
# (an account key given to the pod as an environment variable, for example from a RunPod secret), else RUNPOD_API_KEY
# (the pod-scoped key RunPod sets in every pod). A shell opened over SSH or the web terminal does not always inherit the
# container's environment (on 23 November 2026 neither variable reached the watchdog, and runpodctl found no key), so a
# variable missing from this process is read from the environment the container was started with (/proc/1/environ).
# The key is never printed, logged or put on a command line: curl reads the header from its standard input.
# API: RunPod REST API v2 (https://docs.runpod.io/api-reference-v2, checked on 29 November 2026): GET and DELETE
# /v2/pods/{id}, POST /v2/pods/{id}/action with {"action": "terminate" | "stop"}; the pod object has id, name, status
# (PROVISIONING, STARTING, RUNNING, EXITED, ERROR, TERMINATED) and createdAt.
# POD_API_BASE, POD_API_RETRY_SECONDS and POD_CONTAINER_ENVIRON exist only for draws_and_second_family/test_pod_scripts.py.
set -u
API=${POD_API_BASE:-https://api.runpod.io/v2}
RETRY=${POD_API_RETRY_SECONDS:-60}
ENVIRON=${POD_CONTAINER_ENVIRON:-/proc/1/environ}

from_container() { # name -> value in the container's start environment, or nothing
  [ -r "$ENVIRON" ] || return 0
  tr '\0' '\n' < "$ENVIRON" | sed -n "s/^$1=//p" | head -n 1
}
value_of() { # name -> value in this process, else in the container's start environment
  local v="${!1:-}"
  [ -n "$v" ] || v=$(from_container "$1")
  printf '%s' "$v"
}
POD_ID=$(value_of RUNPOD_POD_ID)
if [ -n "$(value_of SELF_DELETE_API_KEY)" ]; then KEY_VAR=SELF_DELETE_API_KEY; else KEY_VAR=RUNPOD_API_KEY; fi
umask 077
RESP=$(mktemp -p /dev/shm 2>/dev/null || mktemp)   # response bodies hold the pod's environment: memory only, removed
trap 'rm -f "$RESP"' EXIT

api() { # METHOD PATH [JSON BODY] -> prints the HTTP code (000 when there is no answer or no key)
  local key code
  key=$(value_of "$KEY_VAR")
  [ -n "$key" ] || { echo 000; return; }
  if [ -n "${3:-}" ]; then
    code=$(printf 'header = "Authorization: Bearer %s"\n' "$key" | curl -sS --max-time 30 --config - -o "$RESP" \
      -w '%{http_code}' -X "$1" -H 'Content-Type: application/json' --data "$3" "$API$2" 2>/dev/null)
  else
    code=$(printf 'header = "Authorization: Bearer %s"\n' "$key" | curl -sS --max-time 30 --config - -o "$RESP" \
      -w '%{http_code}' -X "$1" "$API$2" 2>/dev/null)
  fi
  echo "${code:-000}"
}

field() { # JSON field of the last response (id, status, name)
  python3 -c 'import json, sys
try:
    print(json.load(open(sys.argv[1])).get(sys.argv[2], ""))
except Exception:
    print("")' "$RESP" "$1"
}

created_epoch() { # createdAt of the last response as epoch seconds, or nothing
  python3 -c 'import datetime, json, sys
try:
    v = json.load(open(sys.argv[1])).get("createdAt") or ""
    print(int(datetime.datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp()))
except Exception:
    print("")' "$RESP"
}

check() {
  local log=$1 label=${2:-} code id status name created ok=1 why=""
  mkdir -p "$log"
  if [ -z "$POD_ID" ]; then why="RUNPOD_POD_ID is not set in this shell or in the container environment"; ok=0
  elif [ -z "$(value_of "$KEY_VAR")" ]; then why="no API key in $KEY_VAR (shell or container environment)"; ok=0
  else
    code=$(api GET "/pods/$POD_ID")
    id=$(field id); status=$(field status); name=$(field name); created=$(created_epoch)
    : > "$RESP"
    if [ "$code" != 200 ]; then why="the API answered HTTP $code"; ok=0
    elif [ "$id" != "$POD_ID" ]; then why="the API returned pod '$id', not this pod"; ok=0
    elif [ "$status" != RUNNING ]; then why="the API says this pod is '$status'"; ok=0
    fi
  fi
  {
    date '+%F %T %Z'
    echo "pod id: ${POD_ID:-missing}"
    echo "key from: $KEY_VAR ($([ -n "$(value_of "$KEY_VAR")" ] && echo present || echo missing))"
    echo "GET /pods/{id}: HTTP ${code:-not sent}, status ${status:-?}, name ${name:-?}"
    [ -n "${created:-}" ] && echo "created_epoch: $created"
    if [ -n "$label" ] && [ -n "${name:-}" ] && [ "$name" != "$label" ]; then
      echo "WARNING: the pod is named '$name', not '$label'; the overdue check on your computer matches pods by name"
    fi
    [ $ok = 1 ] && echo API_OK || echo "API_FAILED: $why"
  } > "$log/api_check.txt"
  cat "$log/api_check.txt"
  [ $ok = 1 ]
}

delete_self() {
  local log=$1 code try status
  mkdir -p "$log"
  [ -n "$POD_ID" ] || { echo "$(date '+%F %T') delete: no pod id" >> "$log/api.log"; return 1; }
  for try in 1 2 3 4 5; do
    code=$(api DELETE "/pods/$POD_ID")
    echo "$(date '+%F %T') DELETE /pods/$POD_ID (key from $KEY_VAR): HTTP $code" >> "$log/api.log"
    case $code in 204|200) return 0 ;; esac
    if [ "$code" = 404 ]; then   # gone already, or a wrong path: only a GET that cannot find the pod settles it
      code=$(api GET "/pods/$POD_ID"); status=$(field status); : > "$RESP"
      echo "$(date '+%F %T') GET /pods/$POD_ID after 404: HTTP $code, status ${status:-?}" >> "$log/api.log"
      { [ "$code" = 404 ] || [ "$status" = TERMINATED ]; } && return 0
    fi
    sleep "$RETRY"
  done
  for action in terminate stop; do   # stop releases the GPU if terminating is refused
    code=$(api POST "/pods/$POD_ID/action" "{\"action\": \"$action\"}")
    echo "$(date '+%F %T') POST /pods/$POD_ID/action $action: HTTP $code" >> "$log/api.log"
    case $code in 204|200) [ $action = terminate ] && return 0 ;; esac
  done
  return 1
}

case "${1:-}" in
  check) check "${2:?log dir}" "${3:-}" ;;
  delete) delete_self "${2:?log dir}" ;;
  selftest)
    check "${2:?log dir}" api-selftest || { echo "terminate this pod by hand: the API check failed"; exit 1; }
    echo "deleting this pod now; if it is still listed after two minutes, this key cannot delete pods"
    delete_self "$2" || { echo "DELETE FAILED, see $2/api.log; terminate this pod by hand"; exit 1; } ;;
  pod-id) printf '%s\n' "$POD_ID" ;;
  *) sed -n '2,11p' "$0"; exit 2 ;;
esac
