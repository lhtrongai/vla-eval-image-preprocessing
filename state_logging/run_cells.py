#!/usr/bin/env python3
"""Run the cells of state_logging/PLAN.md on this pod, one evaluation process at a time (standard library only).

    python3 run_cells.py checks <out dir>     stack, checkpoint and image checks of the earlier LIBERO-Spatial cells
    python3 run_cells.py smoke <out dir>      10 episodes (initial state 0 of every task) with and without state logging:
                                              every logged field must be equal, or nothing else runs
    python3 run_cells.py cells <out dir>      the two cells of 500 episodes, reference first
The environment, command and checks are those of the earlier OpenVLA-7B noise cell in draws_and_second_family/cells.json;
only the runner (run_openvla_libero_states.py) and the noise seed differ.
"""
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CODE_DIR = os.environ["DRAWS_CODE_DIR"]    # /root/... folder with the runners (run_pod.sh)
sys.path.insert(0, os.path.join(REPO, "draws_and_second_family"))
import run_cell as rc  # noqa: E402

LABEL = "openvla7b-spatial-noise-seed3"    # its cell: same model, suite, checkpoint, command and software
BASE = rc.CELLS["openvla7b_spatial_sham_noise_seed3"]
CELLS = [   # name, change against the official pipeline, earlier cell with the same configuration
    ("openvla7b_spatial_reference_states", {"JPEG_ROUNDTRIP": "on"}, "openvla7b_spatial_rerun"),
    ("openvla7b_spatial_sham_noise_seed2_states",
     {"JPEG_ROUNDTRIP": "on", "IMAGE_VARIANT": "noise", "NOISE_SEED": "2"}, "controls/openvla7b_spatial_sham_noise_seed2"),
]
HANG_SECONDS = 1800
FREE_FIELDS = ("wall_time_s", "policy_input_png")   # not part of the comparison of two runs


def episodes(path):
    return {(e["task_id"], e["episode_idx"]): e for e in map(json.loads, open(os.path.join(path, "episodes.jsonl")))}


def differences(a, b):
    """{field: number of episodes that differ} over the episodes and the fields both runs have."""
    out = {}
    for k in sorted(set(a) & set(b)):
        for f in set(a[k]) & set(b[k]) - set(FREE_FIELDS):
            if a[k][f] != b[k][f]:
                out[f] = out.get(f, 0) + 1
    return out


def run(name, runner, env_change, trials, out):
    """One evaluation process. Returns True if it ended with exit code 0 and every episode."""
    out = os.path.join(out, name)
    os.makedirs(out)
    env = rc.base_env("openvla7b")
    env.update(env_change)
    env["OUT_DIR"] = out
    argv = [rc.CFG["python"]["openvla7b"], os.path.join(CODE_DIR, runner)] + list(BASE["segments"][0]["argv"])
    argv[argv.index("--num_trials_per_task") + 1] = str(trials)
    record = {"cell": name, "argv": argv[1:], "env": env_change, "start": rc.now(), "cpu": rc.cpu_model(),
              "gpu": rc.nvidia_query("name"), "gpu_driver": rc.nvidia_query("driver_version"), "pod_id": rc.pod_id(),
              "repo_commit": subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True,
                                            text=True).stdout.strip()}
    print(rc.now(), "start", name, flush=True)
    log_path, ep_path = os.path.join(out, "run.log"), os.path.join(out, "episodes.jsonl")
    with open(log_path, "w") as log:
        proc = subprocess.Popen(argv, env=env, cwd=out, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        while proc.poll() is None:
            time.sleep(20)
            newest = max(os.path.getmtime(p) for p in (log_path, ep_path) if os.path.exists(p))
            if time.time() - newest > HANG_SECONDS:
                print(rc.now(), "no new log line or episode for 30 minutes, stopping", name, flush=True)
                proc.kill()
    n = len(episodes(out)) if os.path.exists(ep_path) else 0
    record.update(end=rc.now(), rc=proc.returncode, episodes=n)
    rc.write_json(os.path.join(out, "cell.json"), record)
    print(rc.now(), "end", name, "rc", proc.returncode, "episodes", n, flush=True)
    rc.notify(f"{name}: exit {proc.returncode}, {n} episodes")
    return proc.returncode == 0 and n == 10 * trials


def checks(out):
    ok = rc.report(rc.prefetch(("openvla7b",))) == 0
    ok = ok and rc.report(rc.stack_problems(LABEL)) == 0
    return ok and rc.image_check(LABEL)


def smoke(out):
    plain = run("smoke_plain", "run_openvla_libero_logged.py", {"JPEG_ROUNDTRIP": "on"}, 1, out)
    states = plain and run("smoke_states", "run_openvla_libero_states.py", {"JPEG_ROUNDTRIP": "on"}, 1, out)
    if not states:
        return False
    a, b = episodes(os.path.join(out, "smoke_plain")), episodes(os.path.join(out, "smoke_states"))
    earlier = episodes(os.path.join(REPO, "results", CELLS[0][2]))
    result = {"plain_vs_states": differences(a, b), "states_vs_earlier_rerun": differences(b, earlier),
              "state_files": len([f for f in os.listdir(os.path.join(out, "smoke_states", "states")) if f.endswith(".npz")])}
    rc.write_json(os.path.join(out, "smoke.json"), result)
    print(json.dumps(result), flush=True)
    return not result["plain_vs_states"] and result["state_files"] == 10


def cells(out):
    ok = True
    for name, env_change, earlier in CELLS:
        ok = run(name, "run_openvla_libero_states.py", env_change, 50, out) and ok
        if os.path.exists(os.path.join(out, name, "episodes.jsonl")):
            rc.write_json(os.path.join(out, name, "vs_earlier_cell.json"),
                          {"earlier": earlier, "episodes_that_differ": differences(
                              episodes(os.path.join(out, name)), episodes(os.path.join(REPO, "results", earlier)))})
    return ok


if __name__ == "__main__":
    step, out_dir = sys.argv[1], os.path.abspath(sys.argv[2])
    assert shutil.which("nvidia-smi"), "no GPU on this machine"
    sys.exit(0 if {"checks": checks, "smoke": smoke, "cells": cells}[step](out_dir) else 1)
