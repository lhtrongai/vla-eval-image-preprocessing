#!/usr/bin/env python3
"""Run the LIBERO-Object cells of second_suite/cells.json on this pod (second_suite/RUN_GUIDE.md).

Before a cell starts: the host CPU and GPU must be the required ones, the GPU driver must be the driver of the batch
(the first pod of the batch writes it to driver_file), and the evaluation code in code_dir must be byte-identical to
second_suite/code_sha256.txt (the files of this repository) and to external_code_sha256 (the two libero-vla-eval
helpers the runners import). Each cell runs as one evaluation process, then OUT/cell.json records what ran, exit codes
and hardware. The notification of a finished cell holds only its exit code and number of episodes. Successes are not
shown anywhere in this script, so that no result is read before every cell of the plan is valid.

Usage (system python3 on the pod):
    python3 run_cell.py --pod <pod label> [--only <cell> ...]   run the cells of one pod in order (or the listed cells
                                                     again, each as its next attempt); writes the pod's chain.log
    python3 run_cell.py --cell <name> [--attempt N] [--dry-run]
    python3 run_cell.py --driver-lock                write the batch driver (first pod) or compare with it
    python3 run_cell.py --prefetch                   download both checkpoints into HF_HOME, check the revisions
    python3 run_cell.py --stack-check <pod label>    LIBERO copy with the training-look textures, checkpoint revisions,
                                                     commits of the evaluation code
    python3 run_cell.py --code-check                 the repository files and their copies in code_dir against
                                                     code_sha256.txt, and the two libero-vla-eval helpers
    python3 run_cell.py --image-check <pod label>    check_image_variants.py <model> libero_object for the pod's models
    python3 run_cell.py --deadline-seconds <label> | --expected-hours <label> | --setup-limit-seconds <label>
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CFG = json.load(open(os.path.join(HERE, "cells.json")))
CELLS = {c["name"]: c for c in CFG["cells"]}
CLEARED = ("IMAGE_VARIANT", "NOISE_SEED", "JPEG_ROUNDTRIP", "INIT_OFFSET", "OUT_DIR", "CAMERA_TEXTURE_LOOKS",
           "ENV_SEED", "OPENVLA_ROOT", "OFT_ROOT", "ATTN_IMPL", "PYTHONPATH", "LIBERO_CONFIG_PATH",
           "RUNPOD_API_KEY", "SELF_DELETE_API_KEY")   # the API keys never reach an evaluation process
ALL_PODS = {**CFG["pods"], **CFG["other_pods"]}


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def cpu_model():
    with open("/proc/cpuinfo") as f:
        for line in f:
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return "unknown"


def nvidia_query(field):
    try:
        out = subprocess.run(["nvidia-smi", f"--query-gpu={field}", "--format=csv,noheader"], capture_output=True,
                             text=True, check=False).stdout
    except FileNotFoundError:
        return []
    return [line.strip() for line in out.splitlines() if line.strip()]


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def expected_sha256():
    """second_suite/code_sha256.txt: '<sha256>  <path in the repository>' per line."""
    out = {}
    with open(os.path.join(HERE, "code_sha256.txt")) as f:
        for line in f:
            if line.strip():
                digest, path = line.split()
                out[path] = digest
    return out


def code_problems():
    """Differences between the code that would run and the plan's hashes (empty list: identical)."""
    problems = []
    for path, digest in expected_sha256().items():
        if not os.path.exists(os.path.join(REPO, path)) or sha256(os.path.join(REPO, path)) != digest:
            problems.append(f"{path} in the repository differs from second_suite/code_sha256.txt")
        if path.startswith("scripts/"):
            copy = os.path.join(CFG["code_dir"], os.path.basename(path))
            if not os.path.exists(copy) or sha256(copy) != digest:
                problems.append(f"{copy} is not the file of second_suite/code_sha256.txt")
    for name, digest in CFG["external_code_sha256"].items():
        copy = os.path.join(CFG["code_dir"], name)
        if not os.path.exists(copy) or sha256(copy) != digest:
            problems.append(f"{copy} is not the libero-vla-eval file of the Spatial runs (external_code_sha256)")
    return problems


def driver_lock():
    """The first pod of the batch writes its GPU driver to driver_file; every later pod must have the same one."""
    drivers = nvidia_query("driver_version")
    if len(drivers) != 1:
        return [f"GPU driver query gave {drivers}"]
    path = CFG["driver_file"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        with os.fdopen(fd, "w") as f:
            f.write(drivers[0] + "\n")
        return []
    except FileExistsError:
        batch = ""
        for _ in range(10):   # another pod may have created the file a moment ago and not written it yet
            batch = open(path).read().strip()
            if batch:
                break
            time.sleep(1)
        return [] if batch == drivers[0] else [f"GPU driver {drivers[0]}, the batch runs on {batch!r}, terminate this pod"]


def hardware_problems():
    problems = []
    if cpu_model() != CFG["required_cpu"]:
        problems.append(f"CPU is {cpu_model()!r}, the plan needs {CFG['required_cpu']!r}")
    gpus = nvidia_query("name")
    if len(gpus) != 1 or gpus[0] != CFG["required_gpu"]:
        problems.append(f"GPU is {gpus}, the plan needs one {CFG['required_gpu']!r}")
    if not os.path.exists(CFG["driver_file"]):
        problems.append("no batch driver recorded (run --driver-lock first)")
    else:
        batch, here = open(CFG["driver_file"]).read().strip(), nvidia_query("driver_version")
        if here != [batch]:
            problems.append(f"GPU driver {here}, the batch runs on {batch}")
    return problems


def notify(message):
    """ntfy message through the volume's notify.sh; never carries successes."""
    subprocess.run(["bash", "-c", 'source /workspace/notify.sh 2>/dev/null && notify "$1"', "_", message], check=False)


def base_env():
    env = {k: v for k, v in os.environ.items() if k not in CLEARED}
    env.update(CFG["env"])
    return env


def cell_env(cell, segment, out_dir):
    env = base_env()
    env.update(cell["env"])
    env.update(segment["env"])
    env["OUT_DIR"] = out_dir
    return env


STACK_PROBE = r"""
import hashlib, json, os, sys
import libero.libero as lp
from huggingface_hub import snapshot_download
pkg = os.path.dirname(os.path.abspath(lp.__file__))
tex = {rel: hashlib.sha1(open(os.path.join(pkg, "assets", rel), "rb").read()).hexdigest() for rel in json.loads(sys.argv[1])}
paths = {k: os.path.abspath(lp.get_libero_path(k)) for k in ("benchmark_root", "bddl_files", "init_states", "assets")}
try:
    snap = snapshot_download(sys.argv[2], local_files_only=True)
except Exception as e:
    snap = "missing: " + type(e).__name__
print(json.dumps({"package": pkg, "textures": tex, "paths": paths, "snapshot": snap}))
"""


def stack_problems(label):
    """For each model of the pod, with the cells' environment: the LIBERO package is the training-look copy with the
    expected textures, and the cached checkpoint is the revision of the plan."""
    problems, lib = [], CFG["libero"]
    for model in sorted({CELLS[n]["model"] for n in pod_cells(label)}):
        ck = CFG["checkpoints"][model]
        res = subprocess.run([CFG["python"][model], "-c", STACK_PROBE, json.dumps(list(lib["textures_sha1"])), ck["repo"]],
                             env=base_env(), capture_output=True, text=True, stdin=subprocess.DEVNULL)
        try:
            probe = json.loads(res.stdout.strip().splitlines()[-1])
        except (IndexError, ValueError):
            problems.append(f"{model}: stack probe failed: {(res.stderr or res.stdout)[-300:]}")
            continue
        print(f"{model}: {json.dumps(probe)}")
        if probe["package"] != lib["package"]:
            problems.append(f"{model}: LIBERO package {probe['package']}, the plan needs {lib['package']}")
        if probe["textures"] != lib["textures_sha1"]:
            problems.append(f"{model}: textures of {probe['package']} are not the training-look files of the plan")
        root = os.path.dirname(os.path.dirname(lib["package"])) + "/"
        if any(not p.startswith(root) for p in probe["paths"].values()):
            problems.append(f"{model}: LIBERO reads {probe['paths']}, not only files of {root} (LIBERO_CONFIG_PATH)")
        if not probe["snapshot"].rstrip("/").endswith(ck["revision"]):
            problems.append(f"{model}: cached checkpoint {probe['snapshot']}, the plan needs revision {ck['revision']} "
                            f"of {ck['repo']} (run the prefetch on pod {CFG['prefetch_pod']} first)")
        ev = CFG["eval_code"][model]
        head = subprocess.run(["git", "-C", ev["root"], "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        if head != ev["commit"]:
            problems.append(f"{model}: evaluation code {ev['root']} at {head or 'no commit'}, the plan needs {ev['commit']}")
    return problems


def prefetch():
    """Download both checkpoints (main) into HF_HOME once, before the other pods start, and check the revisions."""
    problems = []
    for model, ck in CFG["checkpoints"].items():
        code = ("import sys; from huggingface_hub import snapshot_download; "
                "print(snapshot_download(sys.argv[1]))")
        res = subprocess.run([CFG["python"]["oft"], "-c", code, ck["repo"]], env=base_env(), capture_output=True, text=True,
                             stdin=subprocess.DEVNULL)
        path = (res.stdout.strip().splitlines() or [""])[-1]
        print(f"{ck['repo']}: {path}")
        if res.returncode != 0 or not path.rstrip("/").endswith(ck["revision"]):
            problems.append(f"{ck['repo']}: got {path!r} (rc {res.returncode}), the plan needs revision {ck['revision']}; "
                            "if the Hub has a newer revision, stop: that needs a correction of the plan")
    if not problems:
        with open(os.path.join(CFG["out_root"], "prefetch.json"), "w") as f:
            json.dump({"time": now(), "checkpoints": CFG["checkpoints"]}, f, indent=2)
    return problems


def run_cell(name, attempt=1, dry_run=False, chain_log=None):
    cell = CELLS[name]
    out = os.path.join(CFG["out_root"], name if attempt == 1 else f"{name}__attempt{attempt}")
    problems = hardware_problems() + code_problems()
    if os.path.exists(out):
        problems.append(f"{out} exists; a new attempt needs --attempt {attempt + 1}")
    if problems and not dry_run:
        for p in problems:
            print("REFUSED:", p)
        notify(f"{name}: not started ({problems[0]})")
        return 2
    python = CFG["python"][cell["model"]]
    runner = os.path.join(CFG["code_dir"], CFG["runner"][cell["model"]])
    record = {"cell": name, "attempt": attempt, "out_dir": out, "config": cell, "cpu": cpu_model(),
              "gpu": nvidia_query("name"), "gpu_driver": nvidia_query("driver_version"),
              "pod_id": os.environ.get("RUNPOD_POD_ID"), "start": now(), "segments": [],
              "repo_commit": subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True,
                                            text=True).stdout.strip(),
              "code_sha256": {p: sha256(os.path.join(REPO, p)) for p in expected_sha256()}}
    rc_all = 0
    for seg in cell["segments"]:
        seg_dir = out if seg["dir"] == "." else os.path.join(out, seg["dir"])
        argv = [python, runner] + [a.replace("{OUT}", seg_dir) for a in seg["argv"]]
        env = cell_env(cell, seg, seg_dir)
        shown = {k: env[k] for k in sorted(set(CFG["env"]) | set(cell["env"]) | set(seg["env"]) | {"OUT_DIR"})}
        if dry_run:
            print(f"[dry run] {name} / {seg['dir']}\n  env: {json.dumps(shown)}\n  cmd: {' '.join(argv)}")
            for p in problems:
                print("  would refuse:", p)
            continue
        os.makedirs(seg_dir, exist_ok=True)
        if chain_log:
            chain_log.write(f"{now()} start {name} {seg_dir}\n")
            chain_log.flush()
        t0 = now()
        with open(os.path.join(seg_dir, "run.log"), "w") as log:
            rc = subprocess.run(argv, env=env, cwd=seg_dir, stdout=log, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL).returncode  # a LIBERO config prompt fails instead of waiting
        record["segments"].append({"dir": seg["dir"], "argv": argv[1:], "env": shown, "rc": rc, "start": t0, "end": now()})
        rc_all = rc_all or rc
        if rc != 0:
            break
    if dry_run:
        return 0
    path = os.path.join(out, "episodes.jsonl")
    n = sum(1 for _ in open(path)) if os.path.exists(path) else 0
    record.update(end=now(), rc=rc_all, episodes=n)
    with open(os.path.join(out, "cell.json"), "w") as f:
        json.dump(record, f, indent=2)
    if chain_log:
        chain_log.write(f"{now()} end {name} rc={rc_all} episodes={n}\n")
        chain_log.flush()
    notify(f"{name}: exit {rc_all}, {n} episodes")
    return 0 if (rc_all == 0 and n == 500) else 1


def pod_cells(label):
    return [c["name"] for c in CFG["cells"] if c["pod"] == label]


def run_pod(label, only=None):
    """Run the cells of a pod in order (or only the listed ones, each as a new attempt); the watchdog reads chain.log."""
    log_dir = os.path.join(CFG["out_root"], "pods", label)
    os.makedirs(log_dir, exist_ok=True)
    names = [n for n in pod_cells(label) if not only or n in only]
    assert names and (not only or len(names) == len(set(only))), f"cells {only} are not all on pod {label}"
    # chain.log is shared by every pod of this label (a cell run again runs on a new pod with the same label), so the
    # start and finish lines name this pod: its watchdog reads only its own.
    pod_id = os.environ.get("RUNPOD_POD_ID") or "unknown"
    with open(os.path.join(log_dir, "chain.log"), "a") as chain_log:
        chain_log.write(f"{now()} chain start {label} pod {pod_id}: {' '.join(names)}\n")
        chain_log.flush()
        for name in names:
            attempt = 1
            while os.path.exists(os.path.join(CFG["out_root"], name if attempt == 1 else f"{name}__attempt{attempt}")):
                attempt += 1
            rc = run_cell(name, attempt, chain_log=chain_log)
            if rc == 2:  # refused: hardware or code is not the plan's; stop the chain, the watchdog removes the pod
                chain_log.write(f"{now()} refused {name}\n")
                break
        chain_log.write(f"{now()} chain finished {label} pod {pod_id}\n")


def image_check(label):
    """check_image_variants.py <model> libero_object for each model of the pod, with the cells' environment."""
    ok = True
    for model in sorted({CELLS[n]["model"] for n in pod_cells(label)}):
        res = subprocess.run([CFG["python"][model], os.path.join(CFG["code_dir"], "check_image_variants.py"),
                              CFG["image_check"][model], CFG["suite"]], env=base_env(), capture_output=True, text=True,
                             stdin=subprocess.DEVNULL)
        print(res.stdout + res.stderr)
        ok = ok and res.returncode == 0 and "CHECK_OK" in res.stdout
    return ok


def report(problems):
    for p in problems:
        print("PROBLEM:", p)
    return 0 if not problems else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--pod")
    g.add_argument("--cell")
    g.add_argument("--driver-lock", action="store_true")
    g.add_argument("--prefetch", action="store_true")
    g.add_argument("--stack-check")
    g.add_argument("--code-check", action="store_true")
    g.add_argument("--image-check")
    g.add_argument("--deadline-seconds")
    g.add_argument("--expected-hours")
    g.add_argument("--setup-limit-seconds")
    ap.add_argument("--only", nargs="+", help="with --pod: run only these cells of the pod, each as its next attempt")
    ap.add_argument("--attempt", type=int, default=1)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.pod:
        assert a.pod in CFG["pods"], f"unknown pod label {a.pod}"
        run_pod(a.pod, a.only)
    elif a.cell:
        sys.exit(run_cell(a.cell, a.attempt, a.dry_run))
    elif a.driver_lock:
        sys.exit(report(driver_lock()))
    elif a.prefetch:
        sys.exit(report(prefetch()))
    elif a.stack_check:
        sys.exit(report(stack_problems(a.stack_check)))
    elif a.code_check:
        sys.exit(report(code_problems()))
    elif a.image_check:
        sys.exit(0 if image_check(a.image_check) else 1)
    elif a.deadline_seconds:
        print(int(ALL_PODS[a.deadline_seconds]["deadline_hours"] * 3600))
    elif a.setup_limit_seconds:
        print(int(CFG["pods"][a.setup_limit_seconds]["setup_limit_minutes"] * 60))
    else:
        print(ALL_PODS[a.expected_hours]["expected_hours"])
