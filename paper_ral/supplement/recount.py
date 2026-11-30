"""Recount the paired outcomes behind Table I and Figs. 1 and 3 from the per-episode files.

For each policy (OpenVLA-7B, OpenVLA-OFT) and suite (LIBERO-Spatial, LIBERO-Object), every cell is paired with the
reference cell of the same policy and suite by (task, initial state), and the script prints the successes, the episodes
lost and gained, the flips, the net change, the exact two-sided McNemar p-value and, per policy and suite, the ratio
R = (S - F) / (C - F): S the mean flips of the three meaningless changes (shams), C the mean flips of JPEG off and the
bilinear kernel, F the flips of the identical rerun.

Usage: python3 recount.py [results_dir]        (default: results/ next to this file)
Needs Python 3.8 or later and nothing else.
"""
import glob
import json
import math
import os
import re
import sys

RES = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
KEYS = [(t, i) for t in range(10) for i in range(50)]
SHAMS = ["sham_noise_seed1", "sham_noise_seed2", "sham_jpeg_q94"]
STEPS = {"spatial": ["jpeg_off", "bilinear", "crop_off", "render224"], "object": ["jpeg_off", "bilinear"]}


def from_episodes(path):
    out = {}
    for line in open(path):
        r = json.loads(line)
        out[(r["task_id"], r.get("initial_state", r["episode_idx"]))] = (int(r["success"]), r.get("init_state_sha1"))
    return out


def from_oft_logs(folder):
    """OpenVLA-OFT reference on LIBERO-Spatial: logs of the original evaluation script, initial states 0-19 and 20-49."""
    out = {}
    for seg, start, per_task in (("states_0-19", 0, 20), ("states_20-49", 20, 30)):
        txt = open(glob.glob(os.path.join(folder, seg, "EVAL-*.txt"))[0]).read()
        succ = re.findall(r"Success: (True|False)", txt)
        assert len(succ) == 10 * per_task, (seg, len(succ))
        for k, s in enumerate(succ):
            out[(k // per_task, start + k % per_task)] = (int(s == "True"), None)
    return out


def path(model, suite, kind):
    if suite == "object":
        return os.path.join(RES, "second_suite", f"{model}_object_{kind}", "episodes.jsonl")
    if kind.startswith("sham"):
        return os.path.join(RES, "controls", f"{model}_spatial_{kind}", "episodes.jsonl")
    return os.path.join(RES, f"{model}_spatial_{kind}", "episodes.jsonl")


def mcnemar(b, c):
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


print("| Policy | Suite | Cell | Successes | Lost | Gained | Flips | Net (points) | McNemar p |")
print("|---|---|---|---:|---:|---:|---:|---:|---:|")
for model, name in (("openvla7b", "OpenVLA-7B"), ("oft", "OpenVLA-OFT")):
    for suite in ("spatial", "object"):
        if model == "oft" and suite == "spatial":
            ref = from_oft_logs(os.path.join(RES, "oft_spatial_reference"))
        else:
            ref = from_episodes(path(model, suite, "reference"))
        assert set(ref) == set(KEYS), "a reference must hold the 500 (task, initial state) pairs"
        print(f"| {name} | LIBERO-{suite.capitalize()} | reference | {sum(ref[k][0] for k in KEYS)} | | | | | |")
        flips = {}
        for kind in ["rerun"] + SHAMS + STEPS[suite]:
            x = from_episodes(path(model, suite, kind))
            assert set(x) == set(KEYS), kind
            for k in KEYS:                                   # same initial state on both sides of every pair
                assert None in (ref[k][1], x[k][1]) or ref[k][1] == x[k][1], (kind, k)
            lost = sum(ref[k][0] == 1 and x[k][0] == 0 for k in KEYS)
            gained = sum(ref[k][0] == 0 and x[k][0] == 1 for k in KEYS)
            flips[kind] = lost + gained
            print(f"| {name} | LIBERO-{suite.capitalize()} | {kind} | {sum(x[k][0] for k in KEYS)} | {lost} | {gained} | "
                  f"{lost + gained} | {100 * (gained - lost) / len(KEYS):+.1f} | {mcnemar(lost, gained):.3g} |")
        F, C = flips["rerun"], (flips["jpeg_off"] + flips["bilinear"]) / 2
        S = sum(flips[s] for s in SHAMS) / 3
        print(f"| {name} | LIBERO-{suite.capitalize()} | ratio R = (S - F) / (C - F) | "
              f"S = {S:.2f}, C = {C:.1f}, F = {F} | | | | R = {(S - F) / (C - F):.3f} | |")
