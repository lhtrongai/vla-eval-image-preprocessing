#!/usr/bin/env python3
"""Run the cells of draws_and_second_family/cells.json on this pod (draws_and_second_family/RUN_GUIDE.md).

Standard library only (system python3 of the pod). Before a cell starts: the host CPU and GPU must be the required ones,
the GPU driver must be the driver of the batch (the first pod of the batch writes it to driver_file), and the code must
be byte-identical to code_sha256.txt (the repository files and their copies in code_dir) and to external_code_sha256
(the libero-vla-eval helpers). Each cell runs as one evaluation process (for π0.5: one policy server and one LIBERO
client), then OUT/cell.json records what ran, exit codes and hardware. Notifications carry exit codes and episode counts
only. No success is shown anywhere in this script: the band check of a reference (PLAN.md section 3.7) prints only
BAND_INSIDE or BAND_OUTSIDE, and the π0.5 checks (section 3.5) record no success.

OpenVLA-7B and OpenVLA-OFT cells (system python3 calls the venvs of the volume):
    python3 run_cell.py --pod <label> [--only <cell> ...]   run the cells of a pod in order (or the listed cells again,
                                                       each as its next attempt); writes the pod's chain.log
    python3 run_cell.py --cell <name> [--attempt N] [--dry-run]
    python3 run_cell.py --driver-lock | --prefetch | --code-check
    python3 run_cell.py --stack-check <label> | --image-check <label>
π0.5 (PLAN.md sections 3.2 to 3.5):
    python3 run_cell.py --pi05-home <label>            folder of the π0.5 installation this pod uses (prints it)
    python3 run_cell.py --pi05-verify <folder>         commits, versions, checkpoint and tokenizer (sizes, CRC32C,
                                                       SHA-256 against the first π0.5 pod of the batch)
    python3 run_cell.py --pi05-checks <label> <folder> [--single]   checks 1 to 4 (first π0.5 pod, or the single pod)
                                                       or check 5 (every later π0.5 pod); prints PI05_GO or
                                                       PI05_FALLBACK: <check>
    python3 run_cell.py --pod pi05-reference --single  the five π0.5 cells on one pod (only after check 5 failed on
                                                       two pods for one cell)
Rules of the plan, checked from the records on the volume:
    python3 run_cell.py --pi05-ready <label>           the reference checks passed and its band check is inside
    python3 run_cell.py --fallback-allowed             OpenVLA-OFT on LIBERO-10 may start (section 3.6)
    python3 run_cell.py --single-allowed               the single π0.5 pod may start (section 3.5)
    python3 run_cell.py --deadline-seconds <label> [--single] | --expected-hours <label> [--single]
                        | --setup-limit-seconds <label> [--single]
"""
import argparse
import fractions
import hashlib
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CFG = json.load(open(os.path.join(HERE, "cells.json")))
CELLS = {c["name"]: c for c in CFG["cells"]}
PI = CFG["pi05"]
OUT_ROOT = os.environ.get("DRAWS_OUT_ROOT", CFG["out_root"])       # override: tests only
CODE_DIR = os.environ.get("DRAWS_CODE_DIR", CFG["code_dir"])       # override: tests only
CHECKS_DIR = os.environ.get("DRAWS_PI05_CHECKS_DIR", PI["checks_dir"])   # override: tests only
CLEARED = ("IMAGE_VARIANT", "NOISE_SEED", "JPEG_ROUNDTRIP", "INIT_OFFSET", "OUT_DIR", "CAMERA_TEXTURE_LOOKS",
           "ENV_SEED", "OPENVLA_ROOT", "OFT_ROOT", "ATTN_IMPL", "PYTHONPATH", "LIBERO_CONFIG_PATH", "XLA_FLAGS",
           "OPENPI_DATA_HOME", "VIRTUAL_ENV", "PYTHONHOME", "RUNPOD_API_KEY", "SELF_DELETE_API_KEY", "JAX_PLATFORMS")
# the API keys never reach an evaluation process, a policy server or a check
ALL_PODS = {**CFG["pods"], **CFG["other_pods"]}
SINGLE = CFG["pi05_single_pod"]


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
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp{os.getpid()}"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=2)
    os.replace(tmp, path)


def create_once(path, obj):
    """Write obj to path only if path does not exist yet (several pods may try at once). Returns what the file holds."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        with os.fdopen(fd, "w") as f:
            json.dump(obj, f, indent=2)
        return obj
    except FileExistsError:
        for _ in range(20):
            try:
                return json.load(open(path))
            except ValueError:   # being written by the other pod
                time.sleep(1)
        return json.load(open(path))


def pod_id():
    return os.environ.get("RUNPOD_POD_ID") or "unknown"


def notify(message):
    """ntfy message through the volume's notify.sh; never carries successes."""
    subprocess.run(["bash", "-c", 'source /workspace/notify.sh 2>/dev/null && notify "$1"', "_", message], check=False)


# ------------------------------------------------------------------ pods, labels, caps
def pod_cells(label, single=False):
    if single:
        assert label == SINGLE["label"], f"only {SINGLE['label']} runs as the single π0.5 pod"
        return list(SINGLE["cells"])
    return [c["name"] for c in CFG["cells"] if c["pod"] == label]


def pod_entry(label, single=False):
    if single:
        assert label == SINGLE["label"], f"only {SINGLE['label']} runs as the single π0.5 pod"
        return SINGLE
    return ALL_PODS[label]


def pod_models(label, single=False):
    return sorted({CELLS[n]["model"] for n in pod_cells(label, single)})


# ------------------------------------------------------------------ code, hardware
def expected_sha256():
    """code_sha256.txt: '<sha256>  <path in the repository>' per line."""
    out = {}
    with open(os.path.join(HERE, "code_sha256.txt")) as f:
        for line in f:
            if line.strip():
                digest, path = line.split()
                out[path] = digest
    return out


def runs_from_code_dir(path):
    """Files that the pods run from code_dir: the shared scripts and the π0.5 runner."""
    return path.startswith("scripts/") or path == "draws_and_second_family/pi05_libero_runner.py"


def code_problems():
    """Differences between the code that would run and the plan's hashes (empty list: identical)."""
    problems = []
    for path, digest in expected_sha256().items():
        if not os.path.exists(os.path.join(REPO, path)) or sha256(os.path.join(REPO, path)) != digest:
            problems.append(f"{path} in the repository differs from draws_and_second_family/code_sha256.txt")
        if runs_from_code_dir(path):
            copy = os.path.join(CODE_DIR, os.path.basename(path))
            if not os.path.exists(copy) or sha256(copy) != digest:
                problems.append(f"{copy} is not the file of draws_and_second_family/code_sha256.txt")
    for name, digest in CFG["external_code_sha256"].items():
        copy = os.path.join(CODE_DIR, name)
        if not os.path.exists(copy) or sha256(copy) != digest:
            problems.append(f"{copy} is not the libero-vla-eval file of the earlier runs (external_code_sha256)")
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


# ------------------------------------------------------------------ OpenVLA-7B and OpenVLA-OFT
def base_env(model):
    env = {k: v for k, v in os.environ.items() if k not in CLEARED}
    env.update(CFG["env"])
    env.update(CFG["model_env"][model])
    return env


def cell_env(cell, segment, out_dir):
    env = base_env(cell["model"])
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
    """For each OpenVLA model of the pod, with the cells' environment: the LIBERO package of the plan with its expected
    textures, the cached checkpoint at the revision of the plan, the evaluation code at its commit."""
    problems = []
    for model in pod_models(label):
        if model == "pi05":
            continue
        lib, ck = CFG["libero"][model], CFG["checkpoints"][model]
        res = subprocess.run([CFG["python"][model], "-c", STACK_PROBE, json.dumps(list(lib["textures_sha1"])), ck["repo"]],
                             env=base_env(model), capture_output=True, text=True, stdin=subprocess.DEVNULL)
        try:
            probe = json.loads(res.stdout.strip().splitlines()[-1])
        except (IndexError, ValueError):
            problems.append(f"{model}: stack probe failed: {(res.stderr or res.stdout)[-300:]}")
            continue
        print(f"{model}: {json.dumps(probe)}")
        if probe["package"] != lib["package"]:
            problems.append(f"{model}: LIBERO package {probe['package']}, the plan needs {lib['package']}")
        if probe["textures"] != lib["textures_sha1"]:
            problems.append(f"{model}: textures of {probe['package']} are not the files of the plan")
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


def prefetch(models=("openvla7b",)):
    """Download the checkpoint of each listed model (main) into HF_HOME once and check the revision."""
    problems = []
    for model in models:
        ck = CFG["checkpoints"][model]
        code = ("import sys; from huggingface_hub import snapshot_download; "
                "print(snapshot_download(sys.argv[1]))")
        res = subprocess.run([CFG["python"][model], "-c", code, ck["repo"]], env=base_env(model), capture_output=True,
                             text=True, stdin=subprocess.DEVNULL)
        path = (res.stdout.strip().splitlines() or [""])[-1]
        print(f"{ck['repo']}: {path}")
        if res.returncode != 0 or not path.rstrip("/").endswith(ck["revision"]):
            problems.append(f"{ck['repo']}: got {path!r} (rc {res.returncode}), the plan needs revision {ck['revision']}; "
                            "if the Hub has a newer revision, stop: that needs a correction of the plan")
    if not problems:
        write_json(os.path.join(OUT_ROOT, f"prefetch_{'_'.join(models)}.json"),
                   {"time": now(), "checkpoints": {m: CFG["checkpoints"][m] for m in models}})
    return problems


def image_check(label):
    """check_image_variants.py <model> <suite> for each OpenVLA model of the pod, with the cells' environment."""
    ok = True
    for model in pod_models(label):
        if model == "pi05":
            continue
        which, suite = CFG["image_check"][model]
        res = subprocess.run([CFG["python"][model], os.path.join(CODE_DIR, "check_image_variants.py"), which,
                              suite], env=base_env(model), capture_output=True, text=True, stdin=subprocess.DEVNULL)
        print(res.stdout + res.stderr)
        ok = ok and res.returncode == 0 and "CHECK_OK" in res.stdout
    return ok


def cell_dir(name, attempt):
    return os.path.join(OUT_ROOT, name if attempt == 1 else f"{name}__attempt{attempt}")


def next_attempt(name):
    attempt = 1
    while os.path.exists(cell_dir(name, attempt)):
        attempt += 1
    return attempt


def base_record(name, attempt, out):
    return {"cell": name, "attempt": attempt, "out_dir": out, "config": CELLS[name], "cpu": cpu_model(),
            "gpu": nvidia_query("name"), "gpu_driver": nvidia_query("driver_version"), "pod_id": os.environ.get("RUNPOD_POD_ID"),
            "start": now(), "segments": [],
            "repo_commit": subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True,
                                          text=True).stdout.strip(),
            "code_sha256": {p: sha256(os.path.join(REPO, p)) for p in expected_sha256()}}


def finish_record(record, out, rc_all, chain_log):
    path = os.path.join(out, "episodes.jsonl")
    n = sum(1 for _ in open(path)) if os.path.exists(path) else 0
    record.update(end=now(), rc=rc_all, episodes=n)
    write_json(os.path.join(out, "cell.json"), record)
    if chain_log:
        chain_log.write(f"{now()} end {record['cell']} rc={rc_all} episodes={n}\n")
        chain_log.flush()
    notify(f"{record['cell']}: exit {rc_all}, {n} episodes")
    return 0 if (rc_all == 0 and n == 500) else 1


def run_cell(name, attempt=1, dry_run=False, chain_log=None, pi05_home=None, label=None, single=False):
    cell = CELLS[name]
    if cell["model"] == "pi05":
        return run_pi05_cell(name, attempt, dry_run, chain_log, pi05_home, label, single)
    out = cell_dir(name, attempt)
    problems = hardware_problems() + code_problems()
    if os.path.exists(out):
        problems.append(f"{out} exists; a new attempt needs --attempt {attempt + 1}")
    if problems and not dry_run:
        for p in problems:
            print("REFUSED:", p)
        notify(f"{name}: not started ({problems[0]})")
        return 2
    python = CFG["python"][cell["model"]]
    runner = os.path.join(CODE_DIR, CFG["runner"][cell["model"]])
    record = base_record(name, attempt, out)
    rc_all = 0
    for seg in cell["segments"]:
        seg_dir = out if seg["dir"] == "." else os.path.join(out, seg["dir"])
        argv = [python, runner] + [a.replace("{OUT}", seg_dir) for a in seg["argv"]]
        env = cell_env(cell, seg, seg_dir)
        shown = {k: env[k] for k in sorted(set(CFG["env"]) | set(CFG["model_env"][cell["model"]]) | set(cell["env"])
                                          | set(seg["env"]) | {"OUT_DIR"})}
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
    return finish_record(record, out, rc_all, chain_log)


# ------------------------------------------------------------------ reference band (PLAN.md section 3.7)
def reference_band(model):
    """Successes within 5 points of the published rate, in whole episodes (exact arithmetic)."""
    rate = fractions.Fraction(CFG["published"][model]["rate"])
    half = fractions.Fraction(CFG["reference_band_points"], 100)
    return max(0, math.ceil(500 * (rate - half))), min(500, math.floor(500 * (rate + half)))


def band_check(name, attempt):
    """Writes band.json next to the cell (inside or outside, and the band; no count) and prints only the verdict."""
    model = CELLS[name]["model"]
    out = cell_dir(name, attempt)
    lo, hi = reference_band(model)
    rows = [json.loads(line) for line in open(os.path.join(out, "episodes.jsonl"))]
    valid = len(rows) == 500 and len({(r["task_id"], r.get("initial_state", r["episode_idx"])) for r in rows}) == 500
    inside = valid and lo <= sum(bool(r["success"]) for r in rows) <= hi
    verdict = "BAND_INSIDE" if inside else "BAND_OUTSIDE"
    rec = {"cell": name, "attempt": attempt, "dir": out, "model": model, "band": [lo, hi], "inside": inside,
           "complete": valid, "pod_id": pod_id(), "time": now()}
    write_json(os.path.join(out, "band.json"), rec)
    write_json(os.path.join(CHECKS_DIR, f"band_{name}__attempt{attempt}.json"), rec)
    print(verdict)
    notify(f"{name}: {verdict}")
    return inside


def latest_band(model):
    """The band record of the last attempt of the model's reference cell, or None."""
    name = {"pi05": "pi05_libero10_reference", "oft": "oft_libero10_reference"}[model]
    recs = []
    if os.path.isdir(CHECKS_DIR):
        for f in os.listdir(CHECKS_DIR):
            if f.startswith(f"band_{name}__attempt") and f.endswith(".json"):
                recs.append(json.load(open(os.path.join(CHECKS_DIR, f))))
    return max(recs, key=lambda r: r["attempt"]) if recs else None


# ------------------------------------------------------------------ π0.5: installation
def volume_space_ok():
    """Section 6: install on the volume only if it has 40 GB free. A RunPod network volume shows its own size to df only
    when its quota is visible; a filesystem larger than 4 TB is the shared storage, whose free space says nothing about
    this volume's quota, so the space counts as unknown and the install goes to the container disk."""
    try:
        st = os.statvfs("/workspace")
    except OSError:
        return False, "no /workspace"
    total, free = st.f_blocks * st.f_frsize, st.f_bavail * st.f_frsize
    if total > 4 * 10 ** 12:
        return False, f"df shows {total / 1e12:.0f} TB (the shared storage, not this volume's quota)"
    return free >= PI["volume_min_free_gb"] * 10 ** 9, f"{free / 1e9:.0f} GB free of {total / 1e9:.0f} GB"


def pi05_home(label):
    """The folder of the π0.5 installation this pod uses."""
    vol, cont = PI["homes"]["volume"], PI["homes"]["container"]
    if os.path.exists(os.path.join(vol, "INSTALL_OK.json")):
        return vol, "installed on the volume by an earlier π0.5 pod"
    if label == "pi05-reference" and not os.path.exists(vol):
        ok, why = volume_space_ok()
        if ok:
            return vol, f"volume: {why}"
        return cont, f"container disk: {why}"
    return cont, "container disk"


VERIFY_SERVER = r"""
import base64, hashlib, json, os, platform, sys
import google_crc32c
files = json.loads(sys.argv[1])
out = {}
for path, want in files.items():
    c, h, m, size = google_crc32c.Checksum(), hashlib.sha256(), hashlib.md5(), 0
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 24), b""):
            c.update(block); h.update(block); m.update(block); size += len(block)
    out[path] = {"size": size, "crc32c": base64.b64encode(c.digest()).decode(), "md5": base64.b64encode(m.digest()).decode(),
                 "sha256": h.hexdigest()}
import importlib.metadata as md
vers = {k: md.version(k) for k in ("jax", "jaxlib", "flax", "numpy")}
vers["python"] = platform.python_version()
print(json.dumps({"files": out, "versions": vers}))
"""

VERIFY_CLIENT = r"""
import json, platform
import numpy, mujoco, robosuite, torch
import libero.libero as lp
from libero.libero import benchmark
import openpi_client
s = benchmark.get_benchmark_dict()["libero_10"]()
print(json.dumps({"python": platform.python_version(), "numpy": numpy.__version__, "mujoco": mujoco.__version__,
                  "robosuite": robosuite.__version__, "torch": torch.__version__, "libero_package": lp.__file__,
                  "tasks": s.n_tasks, "openpi_client": openpi_client.__file__}))
"""


def pi05_paths(home):
    return {"server_py": os.path.join(home, "venv-server", "bin", "python"),
            "client_py": os.path.join(home, "venv-client", "bin", "python"),
            "openpi": os.path.join(home, "openpi"), "checkpoint": os.path.join(home, "checkpoints", "pi05_libero"),
            "data_home": os.path.join(home, "openpi_data"), "libero_config": os.path.join(home, "libero_config"),
            "sha_file": os.path.join(home, "checkpoint_sha256.json")}


def client_env(home, extra=None):
    p = pi05_paths(home)
    env = {k: v for k, v in os.environ.items() if k not in CLEARED}
    env.update(PI["client_env"])
    env["PYTHONPATH"] = ":".join([p["openpi"], os.path.join(p["openpi"], "packages", "openpi-client", "src"),
                                  os.path.join(p["openpi"], "third_party", "libero")])
    env["LIBERO_CONFIG_PATH"] = p["libero_config"]
    env.update(extra or {})
    return env


def server_env(home, xla_mode):
    env = {k: v for k, v in os.environ.items() if k not in CLEARED}
    env["OPENPI_DATA_HOME"] = pi05_paths(home)["data_home"]
    env["TZ"] = PI["client_env"]["TZ"]
    # Without JAX_PLATFORMS, a JAX that cannot load its CUDA backend answers from the CPU; with it, JAX stops instead.
    # The CPU backend stays listed, as JAX initialises it by default. gpu_problem() below decides check 1.
    env["JAX_PLATFORMS"] = "cuda,cpu"
    if xla_mode == "flags":
        env["XLA_FLAGS"] = PI["xla_flags"]
    return env


def gpu_problem(summary):
    """Section 3.5, check 1: openpi runs on the evaluation GPU, i.e. the JAX of the policy server sees exactly one
    device, of the plan's GPU type. None if so, else the reason. `summary` is the QUERY_SUMMARY of a client query."""
    server = (summary or {}).get("server") or {}
    if server.get("device_kinds") == [CFG["required_gpu"]]:
        return None
    return (f"openpi did not run on the evaluation GPU (server devices {server.get('devices')}, kinds "
            f"{server.get('device_kinds')}; the plan needs one {CFG['required_gpu']})")


def pi05_verify(home):
    """Commits, versions, and every checkpoint and tokenizer file (size, CRC32C and MD5 of the bucket, SHA-256 equal to
    the first π0.5 pod of the batch). Writes checkpoint_sha256.json and INSTALL_OK.json into the folder."""
    p = pi05_paths(home)
    problems = []
    head = subprocess.run(["git", "-C", p["openpi"], "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    lib = subprocess.run(["git", "-C", os.path.join(p["openpi"], "third_party", "libero"), "rev-parse", "HEAD"],
                         capture_output=True, text=True).stdout.strip()
    if head != PI["openpi_commit"]:
        problems.append(f"openpi at {head!r}, the plan needs {PI['openpi_commit']}")
    if lib != PI["libero_commit"]:
        problems.append(f"LIBERO at {lib!r}, the plan needs {PI['libero_commit']}")
    if subprocess.run(["git", "-C", p["openpi"], "status", "--porcelain", "--untracked-files=no"], capture_output=True,
                      text=True).stdout.strip():
        problems.append("openpi has local changes")
    ck, tok = PI["checkpoint"], PI["tokenizer"]
    want = {os.path.join(p["checkpoint"], rel): f for rel, f in ck["files"].items()}
    tok_path = os.path.join(p["data_home"], tok["bucket"], tok["object"])
    want[tok_path] = tok
    res = subprocess.run([p["server_py"], "-c", VERIFY_SERVER, json.dumps(want)], capture_output=True, text=True,
                         stdin=subprocess.DEVNULL, env=server_env(home, "none"))
    try:
        got = json.loads(res.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return problems + [f"server environment check failed: {(res.stderr or res.stdout)[-400:]}"], None
    for path, w in want.items():
        g = got["files"][path]
        if g["size"] != w["size"] or g["crc32c"] != w["crc32c"] or ("md5" in w and g["md5"] != w["md5"]):
            problems.append(f"{path}: size {g['size']}, crc32c {g['crc32c']}: not the object of the plan")
    for k, v in CFG["versions"]["pi05_server"].items():
        if got["versions"].get(k) != v:
            problems.append(f"server environment: {k} {got['versions'].get(k)}, the plan needs {v}")
    res = subprocess.run([p["client_py"], "-c", VERIFY_CLIENT], capture_output=True, text=True, stdin=subprocess.DEVNULL,
                         env=client_env(home), cwd=home)
    try:
        cl = json.loads(res.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return problems + [f"client environment check failed: {(res.stderr or res.stdout)[-400:]}"], None
    for k, v in CFG["versions"]["pi05_client"].items():
        have = cl.get(k, "")
        if not (have == v or (k == "python" and have.startswith(v + "."))):
            problems.append(f"client environment: {k} {have}, the plan needs {v}")
    if not os.path.abspath(cl["libero_package"]).startswith(os.path.join(p["openpi"], "third_party", "libero") + "/"):
        problems.append(f"client imports LIBERO from {cl['libero_package']}, not openpi's submodule")
    sha = {os.path.relpath(path, p["checkpoint"]): got["files"][path]["sha256"] for path in want if path != tok_path}
    record = {"pod_id": pod_id(), "time": now(), "files": sha, "tokenizer": got["files"][tok_path]["sha256"]}
    if not problems:
        first = create_once(os.path.join(CHECKS_DIR, "checkpoint_sha256.json"), record)
        if first["files"] != sha or first["tokenizer"] != record["tokenizer"]:
            problems.append(f"checkpoint or tokenizer SHA-256 differ from the first π0.5 pod ({first['pod_id']})")
    if not problems:   # a folder on the volume, verified by an earlier pod, is only read
        if not os.path.exists(p["sha_file"]):
            write_json(p["sha_file"], record)
        elif json.load(open(p["sha_file"]))["files"] != sha:
            problems.append(f"{p['sha_file']} does not hold the SHA-256 of these files")
        if not os.path.exists(os.path.join(home, "INSTALL_OK.json")):
            write_json(os.path.join(home, "INSTALL_OK.json"), {"pod_id": pod_id(), "time": now(), "server": got["versions"],
                                                               "client": cl, "openpi": head, "libero": lib})
    return problems, record


# ------------------------------------------------------------------ π0.5: server and client processes
def health(port, timeout=2):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=timeout) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001 - nothing listening yet
        return False


class Server:
    """One π0.5 policy server process (pi05_server.py in the openpi environment)."""

    def __init__(self, home, xla_mode, log_path):
        self.home, self.xla_mode, self.log_path = home, xla_mode, log_path
        self.proc = None

    def start(self, timeout_minutes=None):
        port = PI["port"]
        if health(port):
            raise RuntimeError(f"a server already answers on port {port}: one evaluation process per GPU")
        p = pi05_paths(self.home)
        argv = [p["server_py"], os.path.join(HERE, "pi05_server.py"), "--checkpoint-dir", p["checkpoint"],
                "--checkpoint-sha256", p["sha_file"], "--openpi-root", p["openpi"], "--xla-mode", self.xla_mode,
                "--port", str(port)]
        if os.environ.get("DRAWS_TEST_FAKE_POLICY") == "1":   # test_pi05.py only; analysis.py rejects such a cell
            argv.append("--test-fake-policy")
        self.log = open(self.log_path, "a")
        self.log.write(f"{now()} start: {' '.join(argv)} (XLA mode {self.xla_mode})\n")
        self.log.flush()
        self.proc = subprocess.Popen(argv, env=server_env(self.home, self.xla_mode), stdout=self.log,
                                     stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=self.home,
                                     start_new_session=True)
        end = time.time() + 60 * (timeout_minutes or PI["server_start_timeout_minutes"])
        while time.time() < end:
            if self.proc.poll() is not None:
                return False, f"the server exited with code {self.proc.returncode} (see {self.log_path})"
            if health(port):
                return True, "answers"
            time.sleep(5)
        return False, f"the server did not answer within {timeout_minutes or PI['server_start_timeout_minutes']} minutes"

    def stop(self):
        if self.proc is None:
            return None
        if self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
                self.proc.wait(30)
            except (subprocess.TimeoutExpired, ProcessLookupError):
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.proc.wait()
        self.log.write(f"{now()} stopped, exit code {self.proc.returncode}\n")
        self.log.close()
        rc, self.proc = self.proc.returncode, None
        return rc


def client(home, args, log_path, extra_env=None, timeout=None, cwd=None):
    """Runs pi05_libero_runner.py from code_dir in the client environment; returns (exit code, output)."""
    p = pi05_paths(home)
    argv = [p["client_py"], os.path.join(CODE_DIR, CFG["runner"]["pi05"])] + args
    with open(log_path, "a") as log:
        log.write(f"{now()} client: {' '.join(args)}\n")
        log.flush()
        try:
            res = subprocess.run(argv, env=client_env(home, extra_env), cwd=cwd or home, capture_output=True,
                                 text=True, stdin=subprocess.DEVNULL, timeout=timeout)
        except subprocess.TimeoutExpired:
            log.write(f"{now()} client timed out after {timeout} s\n")
            return 124, ""
        log.write(res.stdout + res.stderr)
    return res.returncode, res.stdout


def tagged(output, tag):
    for line in output.splitlines():
        if line.startswith(tag + " "):
            return json.loads(line[len(tag) + 1:])
    return None


def cell_argv(name):
    return list(CELLS[name]["segments"][0]["argv"])


# ------------------------------------------------------------------ π0.5: checks of section 3.5
def checks_folder(single):
    """Where the passing checks 1 to 4 are kept: those of pi05-reference for every later π0.5 pod, or, for the single
    pod, its own (every cell of the single pod comes from that one machine)."""
    return os.path.join(CHECKS_DIR, f"single_{pod_id()}" if single else "reference")


def checks_record(single):
    path = os.path.join(checks_folder(single), "checks.json")
    return json.load(open(path)) if os.path.exists(path) else None


def pod_check_record(label):
    """The checks this pod ran before its cells (checks 1 to 4, or check 5), or None."""
    path = os.path.join(OUT_ROOT, "pods", label, f"checks.{pod_id()}", "checks.json")
    return json.load(open(path)) if os.path.exists(path) else None


def pi05_checks(label, home, single=False):
    """Checks 1 to 4 on the first π0.5 pod (or the single pod), check 5 on every later π0.5 pod. Returns 0 on PI05_GO."""
    log_dir = os.path.join(OUT_ROOT, "pods", label)
    work = os.path.join(log_dir, f"checks.{pod_id()}")
    os.makedirs(work, exist_ok=True)
    clog = os.path.join(work, "checks.log")
    ref = checks_record(single)
    if not single and ref is not None and ref.get("decision") == "PI05_GO":
        return pi05_check5(label, home, work, clog, ref)
    obs = os.path.join(work, "observations.npz")
    pairs = [f"{t}:{s}" for t, s in PI["check_observations"]]
    res = {"label": label, "pod_id": pod_id(), "time": now(), "mode": "single" if single else "reference",
           "checks": {}, "xla_mode": None}

    def done(decision, failed=None, why=""):
        res["decision"] = decision if failed is None else f"PI05_FALLBACK: check {failed}"
        res["failed_check"] = failed
        res["why"] = why
        write_json(os.path.join(work, "checks.json"), res)
        write_json(os.path.join(CHECKS_DIR, "runs", f"{label}__{pod_id()}__{int(time.time())}.json"), res)
        if failed is None:
            folder = checks_folder(single)
            os.makedirs(folder, exist_ok=True)
            shutil.copy(os.path.join(work, "actions_A.npz"), os.path.join(folder, "check_actions.npz"))
            shutil.copy(obs, os.path.join(folder, "check_observations.npz"))
            write_json(os.path.join(folder, "checks.json"), res)
            print("PI05_GO")
            notify(f"{label}: PI05_GO")
            return 0
        print(res["decision"] + (f" ({why})" if why else ""))
        if failed == 3:
            print("STOP: a failed check 3 is a fault of this repository's code, not of π0.5: the fallback does not start; "
                  "the fault is fixed in a new commit (PLAN.md section 3.5)")
        notify(f"{label}: {res['decision']}")
        return 1

    common = cell_argv("pi05_libero10_reference")
    rc, _ = client(home, ["record", "--out", obs, "--pairs"] + pairs + common, clog, timeout=1800)
    if rc != 0:
        return done(None, 1, "the LIBERO client could not record the observations")
    # Check 1: it runs, with the XLA settings of section 3.4; once more without them if it does not.
    xla = None
    for mode in ("flags", "none"):
        server = Server(home, mode, os.path.join(work, f"server_check1_{mode}.log"))
        ok, why = server.start()
        if ok:
            rc, out = client(home, ["query", "--obs", obs, "--out", os.path.join(work, "actions_A.npz"), "--repeat", "2"]
                             + common, clog, timeout=1800)
            qa = tagged(out, "QUERY_SUMMARY")
            ok = rc == 0 and qa is not None and qa["answers"] == len(pairs)
            why = "answers" if ok else "no chunk returned for the recorded observations"
            if ok and gpu_problem(qa):        # an answer from the CPU is not a pass: the server must run on the GPU
                ok, why = False, gpu_problem(qa)
        res["checks"][f"1_{mode}"] = {"pass": ok, "why": why}
        if ok:
            xla = mode
            break
        server.stop()
    res["xla_mode"] = xla
    res["checks"]["1"] = {"pass": xla is not None, "xla_mode": xla}
    if xla is None:
        return done(None, 1, "openpi did not run on the evaluation GPU")
    # Check 2: the same answers twice in one process, and in a second fresh process.
    server.stop()
    server = Server(home, xla, os.path.join(work, "server_check2.log"))
    ok, why = server.start()
    if not ok:
        server.stop()
        return done(None, 2, f"second server: {why}")
    rc, out = client(home, ["query", "--obs", obs, "--out", os.path.join(work, "actions_B.npz")] + common, clog,
                     timeout=1800)
    qb = tagged(out, "QUERY_SUMMARY")
    if qb is not None and gpu_problem(qb):
        res["checks"]["2"] = {"pass": False, "why": gpu_problem(qb)}
        server.stop()
        return done(None, 1, "openpi did not run on the evaluation GPU")
    rc_cmp, out_cmp = client(home, ["compare", os.path.join(work, "actions_A.npz"), os.path.join(work, "actions_B.npz")],
                             clog, timeout=600)
    same = rc == 0 and qb is not None and qa["repeat_identical"] and rc_cmp == 0 and "IDENTICAL" in out_cmp
    res["checks"]["2"] = {"pass": bool(same), "repeat_identical_in_first_process": qa["repeat_identical"],
                          "second_process_identical": rc_cmp == 0, "dtype": qa["dtype"], "shape": qa["shape"]}
    if not same:
        server.stop()
        return done(None, 2, "its actions were not identical for identical inputs")
    # Check 3: the noise lands on the input, exactly one level on every value of both images, as the server got them.
    rc, out = client(home, ["query", "--obs", obs, "--out", os.path.join(work, "actions_noise.npz"), "--noise-seed", "1"]
                     + common, clog, timeout=1800)
    qn = tagged(out, "QUERY_SUMMARY")
    ok3 = (rc == 0 and qn is not None and qn["noise_calls"] == 2 * len(pairs) and qn["noise_not_one_level"] == 0
           and qn["image_mismatch"] == 0 and qn["key_mismatch"] == 0 and qb["image_mismatch"] == 0)
    res["checks"]["3"] = {"pass": bool(ok3), "summary": qn}
    if not ok3:
        server.stop()
        return done(None, 3, "the noise did not land on the input as planned")
    # Check 4: time of the policy steps and of the episode starts, projected pod time.
    rc, out = client(home, ["timing", "--steps", str(PI["timing"]["policy_steps"]), "--out",
                            os.path.join(work, "timing.json")] + common, clog, timeout=3600)
    server.stop()
    tm = tagged(out, "TIMING")
    if rc != 0 or tm is None:
        return done(None, 4, "the timing run failed")
    T = PI["timing"]
    P = T["episodes"] * (T["steps_per_episode"] * tm["t_seconds_per_policy_step"] + tm["o_seconds_per_episode_start"]) \
        / 3600 + T["setup_hours"]
    res["checks"]["4"] = {"pass": P <= T["max_projected_hours"], "t": tm["t_seconds_per_policy_step"],
                          "o": tm["o_seconds_per_episode_start"], "projected_hours": P}
    if P > T["max_projected_hours"]:
        return done(None, 4, f"its projected run time exceeded the budget ({P:.2f} h)")
    return done("PI05_GO")


def pi05_check5(label, home, work, clog, ref):
    """Check 5: the stored observations give the stored actions bit for bit on this machine."""
    folder = checks_folder(False)
    obs = os.path.join(folder, "check_observations.npz")
    server = Server(home, ref["xla_mode"], os.path.join(work, "server_check5.log"))
    ok, why = server.start()
    same = differ = False
    if ok:
        rc, out = client(home, ["query", "--obs", obs, "--out", os.path.join(work, "actions_check5.npz")]
                         + cell_argv("pi05_libero10_reference"), clog, timeout=1800)
        q5 = tagged(out, "QUERY_SUMMARY")
        why = "no chunk returned for the stored observations" if rc != 0 or q5 is None else gpu_problem(q5)
        if why is None:   # the server answered on the evaluation GPU: compare with the stored actions
            rc_cmp, out_cmp = client(home, ["compare", os.path.join(folder, "check_actions.npz"),
                                            os.path.join(work, "actions_check5.npz")], clog, timeout=600)
            same = rc_cmp == 0 and "IDENTICAL" in out_cmp
            differ = "COMPARE DIFFERENT" in out_cmp
            why = "identical" if same else ("the actions differ from the stored ones" if differ
                                            else "the comparison did not run")
    server.stop()
    cells = pod_cells(label)
    # only "actions_differ" (the server ran on the evaluation GPU and gave other actions) counts toward the single pod;
    # a server that did not start, did not answer or did not run on that GPU is a bad host (single_allowed)
    res = {"label": label, "pod_id": pod_id(), "time": now(), "check": 5, "cells": cells, "pass": bool(same), "why": why,
           "actions_differ": bool(differ), "xla_mode": ref["xla_mode"], "reference_pod": ref["pod_id"],
           "decision": "PI05_GO" if same else "PI05_FALLBACK: check 5"}
    write_json(os.path.join(work, "checks.json"), res)
    write_json(os.path.join(CHECKS_DIR, "runs", f"{label}__{pod_id()}__{int(time.time())}.json"), res)
    print(res["decision"] + ("" if same else f" ({why}): this cell needs a new pod on another host"))
    notify(f"{label}: {res['decision']}")
    return 0 if same else 1


def check_runs():
    folder = os.path.join(CHECKS_DIR, "runs")
    if not os.path.isdir(folder):
        return []
    return [json.load(open(os.path.join(folder, f))) for f in sorted(os.listdir(folder)) if f.endswith(".json")]


def fallback_allowed():
    """Section 3.6: (a) check 1, 2 or 4 failed on two pods, or (b) the π0.5 reference lies outside its band."""
    failed = {}
    for r in check_runs():
        if r.get("failed_check") in (1, 2, 4):
            failed.setdefault(r["pod_id"], r["failed_check"])
    if len(failed) >= 2:
        return True, f"check {sorted(set(failed.values()))} failed on pods {sorted(failed)}"
    band = latest_band("pi05")
    if band is not None and not band["inside"]:
        return True, "the π0.5 reference lies outside its band"
    return False, f"check 1, 2 or 4 failed on {len(failed)} pod(s) and the π0.5 reference is not outside its band"


def single_allowed():
    """Section 3.5: check 5 found other actions than the stored ones on two pods for the same cell. A pod whose server
    did not run on the evaluation GPU (or gave no answer) is a bad host, not a machine that disagrees: not counted."""
    pods_per_cell = {}
    for r in check_runs():
        if r.get("check") == 5 and not r.get("pass") and r.get("actions_differ"):
            for c in r["cells"]:
                pods_per_cell.setdefault(c, set()).add(r["pod_id"])
    two = sorted(c for c, p in pods_per_cell.items() if len(p) >= 2)
    if two:
        return True, f"check 5 found other actions on two pods for {', '.join(two)}"
    return False, "check 5 has not found other actions on two pods for one cell"


def pi05_ready(label):
    """A later π0.5 pod starts only after the reference passed checks 1 to 4 and its band check is inside."""
    ref = checks_record(False)
    if ref is None or ref.get("decision") != "PI05_GO":
        return False, "the π0.5 checks 1 to 4 have not passed on pi05-reference"
    if label == "pi05-reference":
        return True, "checks passed; this pod runs check 5 and the reference again"
    band = latest_band("pi05")
    if band is None or not band["inside"]:
        return False, "the π0.5 reference has no band check inside its band yet"
    return True, "checks passed and the reference lies inside its band"


def run_pi05_cell(name, attempt, dry_run, chain_log, home, label=None, single=False):
    cell = CELLS[name]
    label = label or cell["pod"]
    out = cell_dir(name, attempt)
    problems = hardware_problems() + code_problems()
    if os.path.exists(out):
        problems.append(f"{out} exists; a new attempt needs --attempt {attempt + 1}")
    ref = checks_record(single)
    if ref is None or ref.get("decision") != "PI05_GO":
        problems.append("the π0.5 checks 1 to 4 have not passed" + (" on this single pod" if single else ""))
    own = pod_check_record(label)
    if own is None or own.get("decision") != "PI05_GO":
        problems.append("this pod has not passed its own π0.5 checks (checks 1 to 4, or check 5)")
    if not home or not os.path.exists(os.path.join(home, "INSTALL_OK.json")):
        problems.append(f"no verified π0.5 installation in {home}")
    argv = ["run"] + cell_argv(name)
    extra = dict(cell["env"], OUT_DIR=out)
    if dry_run:
        print(f"[dry run] {name}\n  client env: {json.dumps(extra)}\n  cmd: {' '.join(argv)}")
        for p in problems:
            print("  would refuse:", p)
        return 0
    if problems:
        for p in problems:
            print("REFUSED:", p)
        notify(f"{name}: not started ({problems[0]})")
        return 2
    os.makedirs(out, exist_ok=True)
    record = base_record(name, attempt, out)
    record["pi05_home"] = home
    record["xla_mode"] = ref["xla_mode"]
    record["single_pod"] = single
    record["checks"] = ref
    record["pod_checks"] = own
    if chain_log:
        chain_log.write(f"{now()} start {name} {out}\n")
        chain_log.flush()
    server = Server(home, ref["xla_mode"], os.path.join(out, "server.log"))
    t0 = now()
    ok, why = server.start()
    if not ok:
        rc = 3
        with open(os.path.join(out, "run.log"), "w") as log:
            log.write(f"{now()} the policy server did not start: {why}\n")
    else:
        p = pi05_paths(home)
        with open(os.path.join(out, "run.log"), "w") as log:
            rc = subprocess.run([p["client_py"], os.path.join(CODE_DIR, CFG["runner"]["pi05"])] + argv,
                                env=client_env(home, extra), cwd=out, stdout=log, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL).returncode
    server_rc = server.stop()
    record["segments"].append({"dir": ".", "argv": argv, "env": extra, "rc": rc, "start": t0, "end": now(),
                               "server_exit": server_rc})
    return finish_record(record, out, rc, chain_log)


# ------------------------------------------------------------------ chains
def run_pod(label, only=None, single=False, home=None):
    """Run the cells of a pod in order (or only the listed ones, each as a new attempt); the watchdog reads chain.log.
    After a reference cell of experiment 2 the band check runs, and a reference outside its band ends the chain."""
    log_dir = os.path.join(OUT_ROOT, "pods", label)
    os.makedirs(log_dir, exist_ok=True)
    names = [n for n in pod_cells(label, single) if not only or n in only]
    assert names and (not only or len(names) == len(set(only))), f"cells {only} are not all on pod {label}"
    # chain.log is shared by every pod of this label (a cell run again runs on a new pod with the same label), so the
    # start and finish lines name this pod: its watchdog reads only its own.
    pid = pod_id()
    chain_log = open(os.path.join(log_dir, "chain.log"), "a")
    chain_log.write(f"{now()} chain start {label} pod {pid}: {' '.join(names)}\n")
    chain_log.flush()
    for name in names:
        attempt = next_attempt(name)
        rc = run_cell(name, attempt, chain_log=chain_log, pi05_home=home, label=label, single=single)
        if rc == 2:  # refused: hardware, code or checks are not the plan's; stop the chain, the watchdog removes the pod
            chain_log.write(f"{now()} refused {name}\n")
            break
        if CELLS[name]["role"] == "reference" and CELLS[name]["experiment"] == 2:
            inside = rc == 0 and band_check(name, attempt)
            chain_log.write(f"{now()} band check {name}: {'inside' if inside else 'outside or not complete'}\n")
            if not inside:
                break
    chain_log.write(f"{now()} chain finished {label} pod {pid}\n")
    chain_log.close()


def report(problems):
    for p in problems:
        print("PROBLEM:", p)
    return 0 if not problems else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--pod")
    g.add_argument("--cell")
    g.add_argument("--driver-lock", action="store_true")
    g.add_argument("--prefetch", nargs="+", choices=("openvla7b", "oft"))
    g.add_argument("--stack-check")
    g.add_argument("--code-check", action="store_true")
    g.add_argument("--image-check")
    g.add_argument("--pi05-home")
    g.add_argument("--pi05-verify")
    g.add_argument("--pi05-checks", nargs=2, metavar=("LABEL", "FOLDER"))
    g.add_argument("--pi05-ready")
    g.add_argument("--fallback-allowed", action="store_true")
    g.add_argument("--single-allowed", action="store_true")
    g.add_argument("--deadline-seconds")
    g.add_argument("--expected-hours")
    g.add_argument("--setup-limit-seconds")
    ap.add_argument("--only", nargs="+", help="with --pod: run only these cells of the pod, each as its next attempt")
    ap.add_argument("--single", action="store_true", help="the single π0.5 pod (PLAN.md section 3.5)")
    ap.add_argument("--home", help="with --pod or --cell: the π0.5 installation of this pod")
    ap.add_argument("--attempt", type=int, default=1)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if a.pod:
        assert a.pod in CFG["pods"], f"unknown pod label {a.pod}"
        run_pod(a.pod, a.only, a.single, a.home)
    elif a.cell:
        return run_cell(a.cell, a.attempt, a.dry_run, pi05_home=a.home)
    elif a.driver_lock:
        return report(driver_lock())
    elif a.prefetch:
        return report(prefetch(tuple(a.prefetch)))
    elif a.stack_check:
        return report(stack_problems(a.stack_check))
    elif a.code_check:
        return report(code_problems())
    elif a.image_check:
        return 0 if image_check(a.image_check) else 1
    elif a.pi05_home:
        home, why = pi05_home(a.pi05_home)
        print(home)
        print(why, file=sys.stderr)
    elif a.pi05_verify:
        problems, rec = pi05_verify(a.pi05_verify)
        if rec:
            print(json.dumps(rec, indent=1))
        return report(problems)
    elif a.pi05_checks:
        return pi05_checks(a.pi05_checks[0], a.pi05_checks[1], a.single)
    elif a.pi05_ready:
        ok, why = pi05_ready(a.pi05_ready)
        print(why)
        return 0 if ok else 1
    elif a.fallback_allowed:
        ok, why = fallback_allowed()
        print(why)
        return 0 if ok else 1
    elif a.single_allowed:
        ok, why = single_allowed()
        print(why)
        return 0 if ok else 1
    elif a.deadline_seconds:
        print(int(pod_entry(a.deadline_seconds, a.single)["deadline_hours"] * 3600))
    elif a.setup_limit_seconds:
        print(int(pod_entry(a.setup_limit_seconds, a.single)["setup_limit_minutes"] * 60))
    else:
        print(pod_entry(a.expected_hours, a.single)["expected_hours"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
