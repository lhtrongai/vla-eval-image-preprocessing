"""Tests of the pod scripts against a local stand-in for the RunPod API (no pod, no real key, no network).

The scripts of draws_and_second_family are those of second_suite with this batch's labels, caps and tmux session, plus
the rules of the plan for the π0.5 and fallback pods. Covered: pod_api.sh finds the pod id and the key in the container's
start environment when the shell lacks them, refuses to go on when the API does not show this pod, never writes the
key anywhere, retries a refused removal and falls back to the terminate and stop actions, and counts a 404 only when a
GET cannot find the pod; the watchdog packs the logs before it removes the pod, removes it at the setup limit, at the
hard cap and when this pod's chain (not an earlier pod's of the same label) has finished, and watches for a hang only
the cell this pod runs; pack_logs.sh packs every cell a pod ran (the single π0.5 pod runs cells of other labels) and the
π0.5 check records, and the final pack reports a cell file changed after its pod ended; run_pod.sh checks the API first,
counts the cap from the pod's creation once per pod, starts the setup guard, refuses a second run on a pod whose cells
run, removes a wrong host at once and leaves a guard when that removal fails, and removes at once a pod that the plan
does not allow yet (a later π0.5 pod before the reference passed its checks and its band, the single π0.5 pod before
check 5 failed on two pods, the fallback before section 3.6 allows it).
Usage: python draws_and_second_family/test_pod_scripts.py   (needs bash, curl, python3, md5sum, tar, tmux; prints OK)
"""
import http.server
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = "test-key-7f3a9c"          # a made-up value; must never appear in a log
POD = "testpod123"
CREATED = int(time.time()) - 600  # the stand-in pod was created ten minutes ago (createdAt of the API)
CREATED_ISO = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(CREATED))
SESSION = "draws"


class Api(http.server.BaseHTTPRequestHandler):
    plan = {}                    # set by each test: codes to answer
    calls = []

    def log_message(self, *a):
        pass

    def answer(self, code, body=None):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if body is not None:
            self.wfile.write(json.dumps(body).encode())

    def authorized(self):
        return self.headers.get("Authorization") == f"Bearer {KEY}"

    def do_GET(self):
        Api.calls.append(("GET", self.path))
        if not self.authorized():
            return self.answer(401, {"error": "unauthorized"})
        pod_id = self.path.rsplit("/", 1)[-1]
        body = {"id": Api.plan.get("id", pod_id), "status": Api.plan.get("status", "RUNNING"),
                "name": Api.plan.get("name", "openvla7b-spatial-noise-seed3"), "env": {"SELF_DELETE_API_KEY": KEY},
                "createdAt": Api.plan.get("createdAt", CREATED_ISO)}
        if body["createdAt"] is None:
            del body["createdAt"]
        self.answer(Api.plan.get("get", 200), body)

    def do_DELETE(self):
        Api.calls.append(("DELETE", self.path))
        codes = Api.plan.setdefault("delete", [204])
        self.answer(codes.pop(0) if len(codes) > 1 else codes[0])

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        Api.calls.append(("POST", self.path, body))
        self.answer(Api.plan.get("action", {}).get(json.loads(body)["action"], 403))


def start_server():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Api)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def run(args, env_extra, cwd=None):
    env = {k: v for k, v in os.environ.items() if k not in ("RUNPOD_POD_ID", "RUNPOD_API_KEY", "SELF_DELETE_API_KEY")}
    env.update(env_extra)
    return subprocess.run(["bash"] + args, env=env, capture_output=True, text=True, cwd=cwd, timeout=180)


def check(name, cond):
    assert cond, name
    print(f"ok  {name}")


def no_key_in(folder):
    for base, _, files in os.walk(folder):
        for f in files:
            with open(os.path.join(base, f), "rb") as fh:
                if KEY.encode() in fh.read():
                    return False
    return True


def windows():
    return subprocess.run(["tmux", "list-windows", "-t", SESSION, "-F", "#W"], capture_output=True, text=True).stdout.split()


def main():
    srv = start_server()
    tmp = tempfile.mkdtemp()                               # everything the scripts write: scanned for the key
    env_dir = tempfile.mkdtemp()                           # the stand-in container environment holds the key itself
    try:
        base = {"POD_API_BASE": f"http://127.0.0.1:{srv.server_address[1]}/v2", "POD_API_RETRY_SECONDS": "0"}
        environ = os.path.join(env_dir, "environ")         # stands in for /proc/1/environ
        with open(environ, "wb") as f:
            f.write(f"PATH=/usr/bin\0RUNPOD_POD_ID={POD}\0RUNPOD_API_KEY={KEY}\0".encode())
        log = os.path.join(tmp, "log")
        api = os.path.join(HERE, "pod_api.sh")

        # 1. The shell has neither variable: read from the container environment.
        Api.plan = {}
        r = run([api, "check", log], dict(base, POD_CONTAINER_ENVIRON=environ))
        check("check passes with id and key only in the container environment", r.returncode == 0 and "API_OK" in r.stdout)
        check("the key is written nowhere", no_key_in(tmp) and KEY not in r.stdout + r.stderr)
        # 2. Without the container environment and without variables: the check fails and says why.
        r = run([api, "check", log], dict(base, POD_CONTAINER_ENVIRON=os.path.join(tmp, "missing")))
        check("no pod id -> check fails", r.returncode != 0 and "RUNPOD_POD_ID is not set" in r.stdout)
        # 3. A wrong key, another pod, a pod not running: each makes the check fail.
        r = run([api, "check", log], dict(base, RUNPOD_POD_ID=POD, RUNPOD_API_KEY="wrong"))
        check("wrong key -> HTTP 401, check fails", r.returncode != 0 and "HTTP 401" in r.stdout)
        Api.plan = {"id": "someotherpod"}
        r = run([api, "check", log], dict(base, RUNPOD_POD_ID=POD, RUNPOD_API_KEY=KEY))
        check("API returns another pod -> check fails", r.returncode != 0 and "not this pod" in r.stdout)
        Api.plan = {"status": "EXITED"}
        r = run([api, "check", log], dict(base, RUNPOD_POD_ID=POD, RUNPOD_API_KEY=KEY))
        check("pod not RUNNING -> check fails", r.returncode != 0 and "EXITED" in r.stdout)
        # 4. SELF_DELETE_API_KEY, when set, is the key used; the label mismatch is a warning only.
        Api.plan = {}
        r = run([api, "check", log, "pi05-reference"], dict(base, RUNPOD_POD_ID=POD, RUNPOD_API_KEY="pod-scoped",
                                                            SELF_DELETE_API_KEY=KEY))
        check("SELF_DELETE_API_KEY is preferred", r.returncode == 0 and "key from: SELF_DELETE_API_KEY" in r.stdout)
        check("name differing from the label is a warning", "WARNING" in r.stdout and "API_OK" in r.stdout)
        check("the creation time of the pod is recorded", f"created_epoch: {CREATED}" in r.stdout)
        # 5. Removal: 204 at once; refused five times then terminated by the action; refused everywhere -> exit 1.
        Api.plan, Api.calls[:] = {"delete": [204]}, []
        r = run([api, "delete", log], dict(base, RUNPOD_POD_ID=POD, RUNPOD_API_KEY=KEY))
        check("delete 204 -> exit 0, one call", r.returncode == 0 and [c[0] for c in Api.calls] == ["DELETE"])
        Api.plan, Api.calls[:] = {"delete": [403], "action": {"terminate": 204}}, []
        r = run([api, "delete", log], dict(base, RUNPOD_POD_ID=POD, RUNPOD_API_KEY=KEY))
        check("refused 5 times, then the terminate action", r.returncode == 0
              and [c[0] for c in Api.calls] == ["DELETE"] * 5 + ["POST"] and '"terminate"' in Api.calls[-1][2])
        Api.plan, Api.calls[:] = {"delete": [500], "action": {"stop": 200}}, []
        r = run([api, "delete", log], dict(base, RUNPOD_POD_ID=POD, RUNPOD_API_KEY=KEY))
        check("nothing removes the pod -> stop is tried and the exit is 1", r.returncode == 1
              and [c[2] for c in Api.calls if c[0] == "POST"] == ['{"action": "terminate"}', '{"action": "stop"}'])
        Api.plan, Api.calls[:] = {"delete": [404], "get": 404}, []
        r = run([api, "delete", log], dict(base, RUNPOD_POD_ID=POD, RUNPOD_API_KEY=KEY))
        check("DELETE 404 and GET 404 -> removed", r.returncode == 0 and [c[0] for c in Api.calls] == ["DELETE", "GET"])

        # 6. Watchdog guard: packs this pod's logs on the volume, then removes the pod.
        root = os.path.join(tmp, "volume")
        label = "openvla7b-spatial-noise-seed3"
        cell = os.path.join(root, "openvla7b_spatial_sham_noise_seed3")
        os.makedirs(os.path.join(cell, "experiments", "logs"))
        os.makedirs(os.path.join(root, "pods", label))
        for name in ("episodes.jsonl", "run_meta.json", "cell.json", "run.log", "experiments/logs/EVAL-x.txt",
                     "policy_inputs.png"):
            with open(os.path.join(cell, name), "w") as f:
                f.write(name)
        with open(os.path.join(root, "pods", label, "chain.log"), "w") as f:
            f.write("chain finished\n")
        checks_dir = os.path.join(root, "pi05")
        Api.plan, Api.calls[:] = {"delete": [204]}, []
        env = dict(base, RUNPOD_POD_ID=POD, RUNPOD_API_KEY=KEY, DRAWS_OUT_ROOT=root, DRAWS_PI05_CHECKS_DIR=checks_dir,
                   PATH=os.environ["PATH"])
        r = run([os.path.join(HERE, "watchdog.sh"), label, "after", "0", "test"], env)
        packed = subprocess.run(["tar", "-tzf", os.path.join(root, "outbox", f"{label}__{POD}.tar.gz")],
                                capture_output=True, text=True).stdout.split()
        check("watchdog packs before removing", r.returncode == 0 and any(p.endswith("episodes.jsonl") for p in packed)
              and not any(p.endswith(".png") for p in packed) and [c[0] for c in Api.calls] == ["DELETE"])
        Api.plan, Api.calls[:] = {"delete": [204]}, []
        r = run([os.path.join(HERE, "watchdog.sh"), label, "until", str(int(time.time()) - 5),
                 "the cells did not start within the setup limit"], env)
        chain = open(os.path.join(root, "pods", label, "chain.log")).read()
        check("setup guard removes the pod at its time", r.returncode == 0 and [c[0] for c in Api.calls] == ["DELETE"]
              and "the cells did not start within the setup limit" in chain)
        # 6c. Run mode: the hard cap counts from the cap file, and an earlier pod's finish line does not remove this pod.
        rlabel = "pi05-rerun"
        rerun_log = os.path.join(root, "pods", rlabel)
        os.makedirs(rerun_log)
        with open(os.path.join(rerun_log, "chain.log"), "w") as f:
            f.write(f"2026-12-01 01:00:00 chain start {rlabel} pod oldpod9: pi05_libero10_rerun\n"
                    f"2026-12-01 01:05:00 start pi05_libero10_rerun {root}/pi05_libero10_rerun\n"
                    f"2026-12-01 04:00:00 chain finished {rlabel} pod oldpod9\n"
                    f"2026-12-02 01:00:00 chain start {rlabel} pod {POD}: pi05_libero10_rerun\n")
        with open(os.path.join(rerun_log, f"deadline_epoch.{POD}"), "w") as f:
            f.write(str(int(time.time()) - 5))
        fake_chain = ["bash", "-c", f"exec -a 'python3 run_cell.py --pod {rlabel} --home /x' sleep 100"]
        fake = subprocess.Popen(fake_chain)
        try:
            Api.plan, Api.calls[:] = {"delete": [204]}, []
            r = run([os.path.join(HERE, "watchdog.sh"), rlabel], dict(env, WATCHDOG_POLL_SECONDS="1"))
        finally:
            fake.kill()
            fake.wait()
        last = open(os.path.join(rerun_log, "chain.log")).read().splitlines()[-1]
        check("run mode: the hard cap of the cap file; an earlier pod's finish line is ignored",
              r.returncode == 0 and "deadline (hard cap of the pod)" in last and [c[0] for c in Api.calls] == ["DELETE"])
        # 6d. Run mode: the cell of an earlier pod, untouched for hours, is not a hang of this pod.
        old_cell = os.path.join(root, "pi05_libero10_rerun")
        os.makedirs(old_cell)
        with open(os.path.join(old_cell, "run.log"), "w") as f:
            f.write("old")
        os.utime(os.path.join(old_cell, "run.log"), (time.time() - 7200, time.time() - 7200))
        with open(os.path.join(rerun_log, f"deadline_epoch.{POD}"), "w") as f:
            f.write(str(int(time.time()) + 3600))
        with open(os.path.join(rerun_log, "chain.log"), "a") as f:
            f.write("watchdog line\n")
        fake = subprocess.Popen(fake_chain)
        try:
            Api.plan, Api.calls[:] = {"delete": [204]}, []
            wd = subprocess.Popen(["bash", os.path.join(HERE, "watchdog.sh"), rlabel],
                                  env=dict({k: v for k, v in os.environ.items() if k not in ("RUNPOD_POD_ID",)},
                                           **env, WATCHDOG_POLL_SECONDS="1"),
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(5)
            alive = wd.poll() is None
            # now this pod starts that cell and writes nothing for over 30 minutes: a hang
            with open(os.path.join(rerun_log, "chain.log"), "a") as f:
                f.write(f"2026-12-02 01:10:00 start pi05_libero10_rerun {old_cell}\n")
            wd.wait(timeout=60)
        finally:
            fake.kill()
            fake.wait()
            if wd.poll() is None:
                wd.kill()
        last = open(os.path.join(rerun_log, "chain.log")).read().splitlines()[-1]
        check("run mode: only the cell this pod started counts for a hang", alive and "(hang)" in last
              and [c[0] for c in Api.calls] == ["DELETE"])
        # 6e. Run mode: this pod's own finish line removes it.
        with open(os.path.join(rerun_log, "chain.log"), "a") as f:
            f.write(f"2026-12-02 07:00:00 chain finished {rlabel} pod {POD}\n")
        with open(os.path.join(rerun_log, f"deadline_epoch.{POD}"), "w") as f:
            f.write(str(int(time.time()) + 3600))
        os.utime(os.path.join(old_cell, "run.log"), None)
        fake = subprocess.Popen(fake_chain)
        try:
            Api.plan, Api.calls[:] = {"delete": [204]}, []
            r = run([os.path.join(HERE, "watchdog.sh"), rlabel], dict(env, WATCHDOG_POLL_SECONDS="1"))
        finally:
            fake.kill()
            fake.wait()
        last = open(os.path.join(rerun_log, "chain.log")).read().splitlines()[-1]
        check("run mode: this pod's finish line removes it", r.returncode == 0 and "watchdog: chain finished," in last)
        # 7. The single π0.5 pod (label pi05-reference) packs the cells it ran, of other labels too, and the checks.
        slog = os.path.join(root, "pods", "pi05-reference")
        os.makedirs(slog)
        for name in ("pi05_libero10_reference__attempt2", "pi05_libero10_noise_seed1__attempt2"):
            os.makedirs(os.path.join(root, name))
            with open(os.path.join(root, name, "episodes.jsonl"), "w") as f:
                f.write(name)
        os.makedirs(os.path.join(checks_dir, "runs"))
        with open(os.path.join(checks_dir, "runs", "x.json"), "w") as f:
            f.write("{}")
        with open(os.path.join(checks_dir, "check_actions.npz"), "w") as f:
            f.write("npz")
        with open(os.path.join(slog, "chain.log"), "w") as f:
            f.write(f"2026-12-02 01:00:00 chain start pi05-reference pod {POD}: pi05_libero10_reference ...\n"
                    f"2026-12-02 01:01:00 start pi05_libero10_reference {root}/pi05_libero10_reference__attempt2\n"
                    f"2026-12-02 04:01:00 start pi05_libero10_noise_seed1 {root}/pi05_libero10_noise_seed1__attempt2\n")
        r = run([os.path.join(HERE, "pack_logs.sh"), "pod", "pi05-reference"], env)
        packed = subprocess.run(["tar", "-tzf", os.path.join(root, "outbox", f"pi05-reference__{POD}.tar.gz")],
                                capture_output=True, text=True).stdout.split()
        check("single pod: its cells of other labels and the π0.5 check records are packed", r.returncode == 0
              and "pi05_libero10_noise_seed1__attempt2/episodes.jsonl" in packed
              and "pi05_libero10_reference__attempt2/episodes.jsonl" in packed
              and "pi05/runs/x.json" in packed and "pi05/check_actions.npz" in packed)
        # 8. Final pack: every cell file unchanged since the pod packed it; a later change is reported.
        r = run([os.path.join(HERE, "pack_logs.sh"), "all"], dict(env))
        report = open(os.path.join(root, "outbox", "unchanged_since_pods.txt")).read()
        check("final pack confirms unchanged files", r.returncode == 0 and "every cell file unchanged" in report
              and "CHANGED" not in report)
        with open(os.path.join(cell, "episodes.jsonl"), "a") as f:
            f.write("changed later\n")
        r = run([os.path.join(HERE, "pack_logs.sh"), "all"], dict(env))
        report = open(os.path.join(root, "outbox", "unchanged_since_pods.txt")).read()
        check("final pack reports a file changed after the pod ended", "SOME CELL FILES CHANGED" in report)
        check("no key anywhere on the volume", no_key_in(tmp))

        # 9. run_pod.sh: the API check comes first; a wrong host then removes the pod at once (this test machine is not
        #    an EPYC 7663); a failed API check removes nothing and asks for a hand.
        subprocess.run(["tmux", "kill-session", "-t", SESSION], capture_output=True)
        Api.plan, Api.calls[:] = {"delete": [204]}, []
        r = run([os.path.join(HERE, "run_pod.sh"), label, "HEAD"], dict(env))
        setup = open(os.path.join(root, "pods", label, "setup.txt")).read()
        check("run_pod: API first, then a wrong CPU removes the pod", r.returncode == 1 and "API_OK" in setup
              and "FAILED (host): CPU is not an EPYC 7663" in setup and [c[0] for c in Api.calls] == ["GET", "DELETE"])
        cap = os.path.join(root, "pods", label, f"deadline_epoch.{POD}")
        first_cap = open(cap).read().strip()
        check("run_pod: the cap counts from the pod's creation (createdAt), and the setup guard runs",
              int(first_cap) == CREATED + int(6.5 * 3600) and windows().count("idle-guard") == 1)
        time.sleep(2)
        r = run([os.path.join(HERE, "run_pod.sh"), label, "HEAD"], dict(env))
        check("run_pod: a new try on the same pod keeps the cap and replaces the guard",
              r.returncode == 1 and open(cap).read().strip() == first_cap and windows().count("idle-guard") == 1)
        Api.calls[:] = []
        r = run([os.path.join(HERE, "run_pod.sh"), label, "HEAD"], dict(env, RUNPOD_API_KEY="wrong"))
        check("run_pod: failed API check removes nothing and asks for a hand", r.returncode == 1
              and "Terminate this pod by hand" in r.stdout and all(c[0] == "GET" for c in Api.calls))
        for bad in (["no-such-label"], ["pull-logs"], ["pi05-rerun", "HEAD", "single"]):
            r = run([os.path.join(HERE, "run_pod.sh")] + bad + (["HEAD"] if len(bad) == 1 else []), dict(env))
            check(f"run_pod: {' '.join(bad)} stops before anything", r.returncode == 1 and "unknown pod label" in r.stdout)
        # A pod whose cells run already refuses a second run and leaves the chain alone (no guard, no removal).
        fake = subprocess.Popen(["bash", "-c", f"exec -a 'python3 run_cell.py --pod {label}' sleep 100"])
        try:
            Api.calls[:] = []
            r = run([os.path.join(HERE, "run_pod.sh"), label, "HEAD"], dict(env))
            w = windows()
        finally:
            fake.kill()
            fake.wait()
        check("run_pod: a second run on a pod with running cells is refused", r.returncode == 1
              and "already started its cells" in r.stdout and [c[0] for c in Api.calls] == ["GET"]
              and w.count("idle-guard") == 1)
        # A wrong host whose first removal fails: a guard keeps removing the pod.
        subprocess.run(["tmux", "kill-session", "-t", SESSION], capture_output=True)
        Api.plan, Api.calls[:] = {"delete": [500]}, []
        r = run([os.path.join(HERE, "run_pod.sh"), label, "HEAD"], dict(env))
        check("run_pod: a failed removal of a wrong host leaves a guard that keeps trying", r.returncode == 1
              and "A guard keeps trying" in r.stdout and windows().count("idle-guard") == 1)
        # 10. The rules of the plan, checked before the hardware: each forbidden pod removes itself at once (a new
        #     volume: the pods above already started cells under some of these labels).
        root = os.path.join(tmp, "volume2")
        checks_dir = os.path.join(root, "pi05")
        env = dict(env, DRAWS_OUT_ROOT=root, DRAWS_PI05_CHECKS_DIR=checks_dir)
        rules = [(["pi05-rerun", "HEAD"], "too early for pi05-rerun"),
                 (["pi05-noise-seed2", "HEAD"], "too early for pi05-noise-seed2"),
                 (["pi05-reference", "HEAD", "single"], "the single π0.5 pod is not allowed"),
                 (["oft-libero10", "HEAD"], "the fallback is not allowed")]
        for args, why in rules:
            subprocess.run(["tmux", "kill-session", "-t", SESSION], capture_output=True)
            Api.plan, Api.calls[:] = {"delete": [204], "name": args[0]}, []
            r = run([os.path.join(HERE, "run_pod.sh")] + args, dict(env))
            setup = open(os.path.join(root, "pods", args[0], "setup.txt")).read()
            check(f"run_pod {' '.join(args)}: {why}, removed at once", r.returncode == 1 and "FAILED (rule)" in setup
                  and why in setup and [c[0] for c in Api.calls] == ["GET", "DELETE"])
        # once the records allow it, the same pods pass the rule and stop only at the hardware of this test machine
        os.makedirs(os.path.join(checks_dir, "reference"))
        with open(os.path.join(checks_dir, "reference", "checks.json"), "w") as f:
            json.dump({"decision": "PI05_GO", "xla_mode": "flags", "pod_id": "podR"}, f)
        with open(os.path.join(checks_dir, "band_pi05_libero10_reference__attempt1.json"), "w") as f:
            json.dump({"cell": "pi05_libero10_reference", "attempt": 1, "model": "pi05", "inside": True}, f)
        os.makedirs(os.path.join(checks_dir, "runs"))
        for j, p in enumerate(("podA", "podB")):
            with open(os.path.join(checks_dir, "runs", f"c5_{j}.json"), "w") as f:
                json.dump({"check": 5, "pass": False, "actions_differ": True, "cells": ["pi05_libero10_noise_seed1"],
                           "pod_id": p}, f)
        for args in (["pi05-rerun", "HEAD"], ["pi05-reference", "HEAD", "single"]):
            subprocess.run(["tmux", "kill-session", "-t", SESSION], capture_output=True)
            Api.plan, Api.calls[:] = {"delete": [204], "name": args[0]}, []
            r = run([os.path.join(HERE, "run_pod.sh")] + args, dict(env))
            setup = open(os.path.join(root, "pods", args[0], "setup.txt")).read()
            check(f"run_pod {' '.join(args)}: allowed by the records, then the host check", r.returncode == 1
                  and "FAILED (host)" in setup.splitlines()[-1])
        subprocess.run(["tmux", "kill-session", "-t", SESSION], capture_output=True)
        check("no key anywhere after run_pod", no_key_in(tmp))
        # 11. The final pack warns when no pod packed its logs.
        bare = os.path.join(tmp, "bare_volume")
        os.makedirs(bare)
        r = run([os.path.join(HERE, "pack_logs.sh"), "all"], dict(env, DRAWS_OUT_ROOT=bare))
        report = open(os.path.join(bare, "outbox", "unchanged_since_pods.txt")).read()
        check("final pack with no pod archive says so", "NO POD ARCHIVE FOUND" in report)
    finally:
        srv.shutdown()
        subprocess.run(["tmux", "kill-session", "-t", SESSION], capture_output=True)
        shutil.rmtree(tmp)
        shutil.rmtree(env_dir)
    print("OK")


if __name__ == "__main__":
    main()
