"""Tests of the pod scripts against a local stand-in for the RunPod API (no pod, no real key, no network).

Covers the failure of 23 November 2026 and its fix: second_suite/pod_api.sh finds the pod id and the key in the
container's start environment when the shell lacks them, refuses to go on when the API does not show this pod, never
writes the key anywhere, retries a refused removal and falls back to the terminate and stop actions; the watchdog packs
the logs before it removes the pod (second_suite/watchdog.sh, second_suite/pack_logs.sh), removes it when the setup has
not started the cells in time, at the hard cap, and when this pod's chain (not an earlier pod's of the same label) has
finished; a DELETE answered 404 counts only when a GET cannot find the pod; run_pod.sh counts the cap from the pod's
creation (createdAt) once per pod, starts the setup guard, refuses a second run on a pod whose cells run, and leaves a
guard when the removal of a wrong host fails; the final pack says when no pod packed its logs.
Usage: python second_suite/test_pod_scripts.py     (needs bash, curl, python3, md5sum, tar; prints OK at the end)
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
                "name": "openvla7b-object-reference", "env": {"SELF_DELETE_API_KEY": KEY},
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
    return subprocess.run(["bash"] + args, env=env, capture_output=True, text=True, cwd=cwd, timeout=120)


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

        # 1. The shell has neither variable (the failure of 23 November): read from the container environment.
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
        r = run([api, "check", log, "oft-object"], dict(base, RUNPOD_POD_ID=POD, RUNPOD_API_KEY="pod-scoped",
                                                        SELF_DELETE_API_KEY=KEY))
        check("SELF_DELETE_API_KEY is preferred", r.returncode == 0 and "key from: SELF_DELETE_API_KEY" in r.stdout)
        check("name differing from the label is a warning", "WARNING" in r.stdout and "API_OK" in r.stdout)
        check("the creation time of the pod is recorded", f"created_epoch: {CREATED}" in r.stdout)
        Api.plan = {"createdAt": None}
        r = run([api, "check", log], dict(base, RUNPOD_POD_ID=POD, RUNPOD_API_KEY=KEY))
        check("no createdAt -> no creation line, the check still passes", r.returncode == 0 and "created_epoch" not in r.stdout)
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
        check("api.log holds HTTP codes and no key", no_key_in(tmp) and "HTTP 403" in open(os.path.join(log, "api.log")).read())
        # A 404 counts as removed only when a GET cannot find the pod either.
        Api.plan, Api.calls[:] = {"delete": [404], "get": 404}, []
        r = run([api, "delete", log], dict(base, RUNPOD_POD_ID=POD, RUNPOD_API_KEY=KEY))
        check("DELETE 404 and GET 404 -> removed", r.returncode == 0 and [c[0] for c in Api.calls] == ["DELETE", "GET"])
        Api.plan, Api.calls[:] = {"delete": [404], "action": {"terminate": 204}}, []
        r = run([api, "delete", log], dict(base, RUNPOD_POD_ID=POD, RUNPOD_API_KEY=KEY))
        check("DELETE 404 while GET still shows the pod RUNNING -> not taken as removed", r.returncode == 0
              and [c[0] for c in Api.calls] == ["DELETE", "GET"] * 5 + ["POST"])

        # 6. Watchdog guard: packs this pod's logs on the volume, then removes the pod.
        root = os.path.join(tmp, "volume")
        cell = os.path.join(root, "openvla7b_object_reference")
        os.makedirs(os.path.join(cell, "experiments", "logs"))
        os.makedirs(os.path.join(root, "pods", "openvla7b-object-reference"))
        for name in ("episodes.jsonl", "run_meta.json", "cell.json", "run.log", "experiments/logs/EVAL-x.txt",
                     "policy_inputs.png"):
            with open(os.path.join(cell, name), "w") as f:
                f.write(name)
        with open(os.path.join(root, "pods", "openvla7b-object-reference", "chain.log"), "w") as f:
            f.write("chain finished\n")
        Api.plan, Api.calls[:] = {"delete": [204]}, []
        env = dict(base, RUNPOD_POD_ID=POD, RUNPOD_API_KEY=KEY, SECOND_SUITE_OUT_ROOT=root, PATH=os.environ["PATH"])
        r = run([os.path.join(HERE, "watchdog.sh"), "openvla7b-object-reference", "after", "0", "test"], env)
        packed = subprocess.run(["tar", "-tzf", os.path.join(root, "outbox", f"openvla7b-object-reference__{POD}.tar.gz")],
                                capture_output=True, text=True).stdout.split()
        check("watchdog packs before removing", r.returncode == 0 and any(p.endswith("episodes.jsonl") for p in packed)
              and not any(p.endswith(".png") for p in packed) and [c[0] for c in Api.calls] == ["DELETE"])
        # 6b. Guard of the setup: at its time the watchdog packs the logs and removes the pod.
        Api.plan, Api.calls[:] = {"delete": [204]}, []
        r = run([os.path.join(HERE, "watchdog.sh"), "openvla7b-object-reference", "until", str(int(time.time()) - 5),
                 "the cells did not start within the setup limit"], env)
        chain = open(os.path.join(root, "pods", "openvla7b-object-reference", "chain.log")).read()
        check("setup guard removes the pod at its time", r.returncode == 0 and [c[0] for c in Api.calls] == ["DELETE"]
              and "the cells did not start within the setup limit" in chain)
        # 6c. Run mode: the hard cap counts from the time run_pod.sh wrote at the first API check, and the finish line of
        #     an earlier pod of the same label (a cell run again) does not remove this pod.
        rerun_log = os.path.join(root, "pods", "openvla7b-object-rerun")
        os.makedirs(rerun_log)
        with open(os.path.join(rerun_log, "chain.log"), "w") as f:
            f.write("2026-12-01 01:00:00 chain start openvla7b-object-rerun pod oldpod9: openvla7b_object_rerun\n"
                    "2026-12-01 07:00:00 chain finished openvla7b-object-rerun pod oldpod9\n"
                    f"2026-12-02 01:00:00 chain start openvla7b-object-rerun pod {POD}: openvla7b_object_rerun\n")
        with open(os.path.join(rerun_log, f"deadline_epoch.{POD}"), "w") as f:
            f.write(str(int(time.time()) - 5))
        fake_chain = ["bash", "-c", "exec -a 'python3 run_cell.py --pod openvla7b-object-rerun' sleep 100"]
        fake = subprocess.Popen(fake_chain)
        try:
            Api.plan, Api.calls[:] = {"delete": [204]}, []
            r = run([os.path.join(HERE, "watchdog.sh"), "openvla7b-object-rerun"], dict(env, WATCHDOG_POLL_SECONDS="1"))
        finally:
            fake.kill()
            fake.wait()
        last = open(os.path.join(rerun_log, "chain.log")).read().splitlines()[-1]
        check("run mode: the hard cap of the cap file; an earlier pod's finish line is ignored",
              r.returncode == 0 and "deadline (hard cap of the pod)" in last and [c[0] for c in Api.calls] == ["DELETE"])
        # 6d. Run mode: this pod's own finish line removes it.
        with open(os.path.join(rerun_log, "chain.log"), "a") as f:
            f.write(f"2026-12-02 07:00:00 chain finished openvla7b-object-rerun pod {POD}\n")
        with open(os.path.join(rerun_log, f"deadline_epoch.{POD}"), "w") as f:
            f.write(str(int(time.time()) + 3600))
        fake = subprocess.Popen(fake_chain)
        try:
            Api.plan, Api.calls[:] = {"delete": [204]}, []
            r = run([os.path.join(HERE, "watchdog.sh"), "openvla7b-object-rerun"], dict(env, WATCHDOG_POLL_SECONDS="1"))
        finally:
            fake.kill()
            fake.wait()
        last = open(os.path.join(rerun_log, "chain.log")).read().splitlines()[-1]
        check("run mode: this pod's finish line removes it", r.returncode == 0 and "watchdog: chain finished," in last)
        # 7. Final pack: every cell file unchanged since the pod packed it; a later change is reported.
        r = run([os.path.join(HERE, "pack_logs.sh"), "all"], dict(env))
        report = open(os.path.join(root, "outbox", "unchanged_since_pods.txt")).read()
        check("final pack confirms unchanged files", r.returncode == 0 and "every cell file unchanged" in report
              and "openvla7b-object-rerun" in report and "no cell files" in report and "CHANGED" not in report)
        with open(os.path.join(cell, "episodes.jsonl"), "a") as f:
            f.write("changed later\n")
        r = run([os.path.join(HERE, "pack_logs.sh"), "all"], dict(env))
        report = open(os.path.join(root, "outbox", "unchanged_since_pods.txt")).read()
        check("final pack reports a file changed after the pod ended", "SOME CELL FILES CHANGED" in report)
        check("no key anywhere on the volume", no_key_in(tmp))

        # 8. run_pod.sh: the API check comes first; a wrong host then removes the pod at once (this test machine is not
        #    an EPYC 7663); a failed API check removes nothing and asks for a hand.
        subprocess.run(["tmux", "kill-session", "-t", "second_suite"], capture_output=True)
        Api.plan, Api.calls[:] = {"delete": [204]}, []
        r = run([os.path.join(HERE, "run_pod.sh"), "openvla7b-object-reference", "HEAD"], dict(env))
        setup = open(os.path.join(root, "pods", "openvla7b-object-reference", "setup.txt")).read()
        check("run_pod: API first, then a wrong CPU removes the pod", r.returncode == 1 and "API_OK" in setup
              and "FAILED (host): CPU is not an EPYC 7663" in setup and [c[0] for c in Api.calls] == ["GET", "DELETE"])
        cap = os.path.join(root, "pods", "openvla7b-object-reference", f"deadline_epoch.{POD}")
        first_cap = open(cap).read().strip()
        windows = subprocess.run(["tmux", "list-windows", "-t", "second_suite", "-F", "#W"], capture_output=True,
                                 text=True).stdout.split()
        check("run_pod: the cap counts from the pod's creation (createdAt), and the setup guard runs",
              int(first_cap) == CREATED + 8 * 3600 and windows.count("idle-guard") == 1)
        time.sleep(2)
        r = run([os.path.join(HERE, "run_pod.sh"), "openvla7b-object-reference", "HEAD"], dict(env))
        windows = subprocess.run(["tmux", "list-windows", "-t", "second_suite", "-F", "#W"], capture_output=True,
                                 text=True).stdout.split()
        check("run_pod: a new try on the same pod keeps the cap and replaces the guard",
              r.returncode == 1 and open(cap).read().strip() == first_cap and windows.count("idle-guard") == 1)
        Api.calls[:] = []
        r = run([os.path.join(HERE, "run_pod.sh"), "openvla7b-object-reference", "HEAD"], dict(env, RUNPOD_API_KEY="wrong"))
        check("run_pod: failed API check removes nothing and asks for a hand", r.returncode == 1
              and "Terminate this pod by hand" in r.stdout and all(c[0] == "GET" for c in Api.calls))
        r = run([os.path.join(HERE, "run_pod.sh"), "no-such-label", "HEAD"], dict(env))
        check("run_pod: unknown label stops before anything", r.returncode == 1 and "unknown pod label" in r.stdout)
        # A pod whose cells run already refuses a second run and leaves the chain alone (no guard, no removal).
        fake = subprocess.Popen(["bash", "-c", "exec -a 'python3 run_cell.py --pod openvla7b-object-reference' sleep 100"])
        try:
            Api.calls[:] = []
            r = run([os.path.join(HERE, "run_pod.sh"), "openvla7b-object-reference", "HEAD"], dict(env))
            windows = subprocess.run(["tmux", "list-windows", "-t", "second_suite", "-F", "#W"], capture_output=True,
                                     text=True).stdout.split()
        finally:
            fake.kill()
            fake.wait()
        check("run_pod: a second run on a pod with running cells is refused", r.returncode == 1
              and "already started its cells" in r.stdout and [c[0] for c in Api.calls] == ["GET"]
              and windows.count("idle-guard") == 1)
        # A wrong host whose first removal fails: a guard keeps removing the pod.
        subprocess.run(["tmux", "kill-session", "-t", "second_suite"], capture_output=True)
        Api.plan, Api.calls[:] = {"delete": [500]}, []
        r = run([os.path.join(HERE, "run_pod.sh"), "openvla7b-object-reference", "HEAD"], dict(env))
        windows = subprocess.run(["tmux", "list-windows", "-t", "second_suite", "-F", "#W"], capture_output=True,
                                 text=True).stdout.split()
        check("run_pod: a failed removal of a wrong host leaves a guard that keeps trying", r.returncode == 1
              and "A guard keeps trying" in r.stdout and windows.count("idle-guard") == 1)
        subprocess.run(["tmux", "kill-session", "-t", "second_suite"], capture_output=True)
        check("no key anywhere after run_pod", no_key_in(tmp))
        # 9. The final pack warns when no pod packed its logs.
        bare = os.path.join(tmp, "bare_volume")
        os.makedirs(bare)
        r = run([os.path.join(HERE, "pack_logs.sh"), "all"], dict(env, SECOND_SUITE_OUT_ROOT=bare))
        report = open(os.path.join(bare, "outbox", "unchanged_since_pods.txt")).read()
        check("final pack with no pod archive says so", "NO POD ARCHIVE FOUND" in report)
    finally:
        srv.shutdown()
        shutil.rmtree(tmp)
        shutil.rmtree(env_dir)
    print("OK")


if __name__ == "__main__":
    main()
