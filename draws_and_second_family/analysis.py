"""Validity and reading of the cells of draws_and_second_family/PLAN.md.

This script is part of the plan's code and was committed before any of these cells ran. It loads the new cells from
results/draws_and_second_family/<cell>/ (with the π0.5 check records in pi05/ and the pod logs in pods/) and the cells
already run from results/, checks that every new cell is valid (section 5) and that the reference of experiment 2 lies
within its band (section 3.7), and only when every new cell is valid (or the budget is spent, --budget-spent) computes:
  - experiment 1 (section 2): the change of the four-run averages with the exact stratified paired bootstrap, the
    decision, the sentences of section 2.5 and what section 2.6 also reports;
  - experiment 2 (section 3.8): the redraw shares, the reading, the sentences of section 3.9 and the title;
  - section 4: redraw shares, episodes failing in every run and per-task stability for every set of cells, old and
    new (labelled descriptive for the cells already run).
The bootstrap of experiment 1 is exact (no random draws); the interval of the pooled redraw share is a bootstrap with
a fixed seed (descriptive).

Usage: python draws_and_second_family/analysis.py [--results DIR] [--old-results DIR] [--json OUT] [--budget-spent]
                                                  [--validity-only]
  --validity-only  print only the validity of every new cell and whether each reference of experiment 2 lies inside
                   its band (no success count, flip or reading).
  --budget-spent   the GPU budget of the plan is used up: read with the valid cells under the rules of sections 2.4
                   and 3.8; a part without them is not read.
Exit code: 0 read (or, with --validity-only, every cell of the active plan valid and the references inside their
bands); 1 some cell is missing or invalid (listed), or a part could not be read; 2 a file listed in
draws_and_second_family/code_sha256.txt differs from the committed plan.
"""
import argparse
import collections
import fractions
import glob
import hashlib
import json
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "scripts"))
import exact_bootstrap  # noqa: E402  (the registered single-run rule and its quantile)

CFG = json.load(open(os.path.join(HERE, "cells.json")))
CELLS = {c["name"]: c for c in CFG["cells"]}
PI = CFG["pi05"]
KEYS = [(t, i) for t in range(10) for i in range(50)]
N = len(KEYS)
MARGIN = 3                       # points: the registered question (section 2.4)
FLOOR_CUT, MOST_CUT = fractions.Fraction(1, 10), fractions.Fraction(1, 2)   # section 3.8
MIN_MEAN_E = 20                  # section 3.8: estimable if the mean E of the noise draws is at least 20
MAX_FRAME_DIFFER = 5
BOOT_SEED, BOOT_DRAWS = 20261201, 20000
WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}
NAME = {"openvla7b": "OpenVLA-7B", "oft": "OpenVLA-OFT", "pi05": "π0.5"}
POLICY_CAMERAS = {"openvla7b": ("agentview_image",), "oft": ("agentview_image", "robot0_eye_in_hand_image"),
                  "pi05": ("agentview_image", "robot0_eye_in_hand_image")}
EXP1_ON = ["openvla7b_spatial_reference", "openvla7b_spatial_sham_noise_seed1", "openvla7b_spatial_sham_noise_seed2",
           "openvla7b_spatial_sham_noise_seed3"]
EXP1_OFF = ["openvla7b_spatial_jpeg_off", "openvla7b_spatial_jpeg_off_noise_seed4",
            "openvla7b_spatial_jpeg_off_noise_seed5", "openvla7b_spatial_jpeg_off_noise_seed6"]
EXP1_NEW = ["openvla7b_spatial_sham_noise_seed3", "openvla7b_spatial_jpeg_off_noise_seed4",
            "openvla7b_spatial_jpeg_off_noise_seed5", "openvla7b_spatial_jpeg_off_noise_seed6"]
EXP2 = {"pi05": ["pi05_libero10_reference", "pi05_libero10_rerun", "pi05_libero10_noise_seed1",
                 "pi05_libero10_noise_seed2", "pi05_libero10_noise_seed3"],
        "oft": ["oft_libero10_reference", "oft_libero10_rerun", "oft_libero10_noise_seed1", "oft_libero10_noise_seed2",
                "oft_libero10_noise_seed3"]}
FALLBACK_REASON = {1: "openpi did not run on the evaluation GPU", 2: "its actions were not identical for identical inputs",
                   4: "its projected run time exceeded the budget",
                   "band": "its reference cell lay outside the band around its published success rate"}
# Cells already run (section 4): where they are, relative to the old results folder.
OLD = {
    ("openvla7b", "libero_spatial"): {
        "reference": "openvla7b_spatial_reference", "rerun": "openvla7b_spatial_rerun",
        "jpeg_off": "openvla7b_spatial_jpeg_off", "crop_off": "openvla7b_spatial_crop_off",
        "bilinear": "openvla7b_spatial_bilinear", "render224": "openvla7b_spatial_render224",
        "noise1": "controls/openvla7b_spatial_sham_noise_seed1", "noise2": "controls/openvla7b_spatial_sham_noise_seed2",
        "jpeg_q94": "controls/openvla7b_spatial_sham_jpeg_q94",
        "render224_cpu_control": "controls/openvla7b_spatial_render224_cpu_control"},
    ("oft", "libero_spatial"): {
        "reference": "oft_spatial_reference", "rerun": "oft_spatial_rerun", "jpeg_off": "oft_spatial_jpeg_off",
        "crop_off": "oft_spatial_crop_off", "bilinear": "oft_spatial_bilinear", "render224": "oft_spatial_render224",
        "crop_off_cpu_control": "oft_spatial_crop_off_cpu_control",
        "noise1": "controls/oft_spatial_sham_noise_seed1", "noise2": "controls/oft_spatial_sham_noise_seed2",
        "jpeg_q94": "controls/oft_spatial_sham_jpeg_q94", "rerun_stack_check": "controls/oft_spatial_rerun_stack_check"},
    ("openvla7b", "libero_object"): {k: f"second_suite/openvla7b_object_{v}" for k, v in (
        ("reference", "reference"), ("rerun", "rerun"), ("jpeg_off", "jpeg_off"), ("bilinear", "bilinear"),
        ("noise1", "sham_noise_seed1"), ("noise2", "sham_noise_seed2"), ("jpeg_q94", "sham_jpeg_q94"))},
    ("oft", "libero_object"): {k: f"second_suite/oft_object_{v}" for k, v in (
        ("reference", "reference"), ("rerun", "rerun"), ("jpeg_off", "jpeg_off"), ("bilinear", "bilinear"),
        ("noise1", "sham_noise_seed1"), ("noise2", "sham_noise_seed2"), ("jpeg_q94", "sham_jpeg_q94"))},
}
# Identical reruns and repeats of a cell on other hardware: left out of the count over every cell (section 4).
REPEATS = {"rerun", "render224_cpu_control", "crop_off_cpu_control", "rerun_stack_check"}
# The registered LIBERO-Spatial OpenVLA-7B cells rendered at 256 x 256: the majority of first frames and fixtures for
# experiment 1 (section 5, item 2); the render-at-224 cells render other frames and the October reference has none.
EXP1_FRAME_CELLS = ["rerun", "jpeg_off", "crop_off", "bilinear", "noise1", "noise2", "jpeg_q94"]


# ------------------------------------------------------------------ loading
def load_rows(path):
    rows = {}
    for line in open(path):
        r = json.loads(line)
        rows[(r["task_id"], r.get("initial_state", r["episode_idx"]))] = r
    return rows


def load_oft_reference(folder):
    """The OpenVLA-OFT LIBERO-Spatial reference of October: two segments of evaluation logs, no episodes.jsonl."""
    out = {}
    for seg, start, per_task in (("states_0-19", 0, 20), ("states_20-49", 20, 30)):
        txt = open(glob.glob(os.path.join(folder, seg, "EVAL-*.txt"))[0]).read()
        succ = [s == "True" for s in re.findall(r"Success: (True|False)", txt)]
        assert len(succ) == 10 * per_task, (seg, len(succ))
        for k, s in enumerate(succ):
            out[(k // per_task, start + k % per_task)] = {"success": s}
    return out


def load_old(old_root, rel):
    folder = os.path.join(old_root, rel)
    if os.path.exists(os.path.join(folder, "episodes.jsonl")):
        return load_rows(os.path.join(folder, "episodes.jsonl"))
    return load_oft_reference(folder)


def success(rows):
    return np.array([int(bool(rows[k]["success"])) for k in KEYS])


def majority(values):
    """The value held by more than half of the entries, else None."""
    if not values:
        return None
    counts = collections.Counter(json.dumps(v, sort_keys=True) for v in values)
    top, n = counts.most_common(1)[0]
    return json.loads(top) if 2 * n > len(values) else None


def plan_file_problems():
    """Every file listed in code_sha256.txt must be the committed one (exit code 2 otherwise)."""
    problems = []
    for line in open(os.path.join(HERE, "code_sha256.txt")):
        if not line.strip():
            continue
        digest, path = line.split()
        full = os.path.join(REPO, path)
        if not os.path.exists(full):
            problems.append(f"{path} is missing")
        elif hashlib.sha256(open(full, "rb").read()).hexdigest() != digest:
            problems.append(f"{path} differs from draws_and_second_family/code_sha256.txt")
    return problems


def plan_sha256():
    out = {}
    for line in open(os.path.join(HERE, "code_sha256.txt")):
        if line.strip():
            digest, path = line.split()
            out[os.path.basename(path)] = digest
    out.update(CFG["external_code_sha256"])
    return out


# ------------------------------------------------------------------ statistics
def flips(a, b):
    return int((a != b).sum())


def task_rates(x):
    return x.reshape(10, 50).mean(1)


def expected_w(a, b):
    """50 E(A, B), an integer: E is the number of flips of two independent runs at the per-task success rates of A and
    B, sum over tasks of 50 [p_A (1 - p_B) + p_B (1 - p_A)] (section 3.8), so 50 E = sum of kA (50 - kB) + kB (50 - kA)
    with k the successes on the task. Comparisons with the cutoffs use it, so they are exact."""
    ka, kb = a.reshape(10, 50).sum(1).astype(int), b.reshape(10, 50).sum(1).astype(int)
    return int((ka * (50 - kb) + kb * (50 - ka)).sum())


def expected_flips(a, b):
    return expected_w(a, b) / 50


def share(f, e):
    if e > 0:
        return f / e
    return 0.0 if f == 0 else float("inf")


def share_cmp(f, w, cut):
    """Sign of f / E - cut, exactly, with w = 50 E (+1 above, 0 equal, -1 below; f > 0 with E = 0 is above)."""
    if w == 0:
        return 1 if f > 0 else (0 if cut == 0 else -1)
    lhs, rhs = 50 * f * cut.denominator, w * cut.numerator
    return (lhs > rhs) - (lhs < rhs)


def always_fail(runs):
    """Episodes that fail in every run, mean failures per run, and the number expected for independent runs at their
    per-task rates (section 4)."""
    m = np.vstack(runs)
    a = int((m.max(0) == 0).sum())
    rates = np.vstack([task_rates(x) for x in runs])                  # runs x tasks
    expected = float((50 * np.prod(1 - rates, axis=0)).sum())
    return {"always_fail": a, "runs": len(runs), "mean_failures": float(np.mean([N - int(x.sum()) for x in runs])),
            "expected_if_independent": expected}


def stability(runs):
    """Per-task range of failure counts, and the dispersion Dv of section 4."""
    k = np.vstack([50 - x.reshape(10, 50).sum(1) for x in runs]).astype(float)   # runs x tasks: failures
    c = k.shape[0]
    kbar = k.mean(0)
    q = kbar / 50
    den = (c - 1) * float((50 * q * (1 - q)).sum())
    num = float(((k - kbar) ** 2).sum())
    rng = (k.max(0) - k.min(0)).astype(int)
    return {"dv": num / den if den > 0 else None, "range_per_task": rng.tolist(), "max_range": int(rng.max())}


def stratified_distribution(m_d, tasks=range(10), per=50, m=1):
    """Exact distribution of the resampled sum of M d_i, resampling `per` episodes with replacement within each task.

    m_d holds the integers M d_i (from -M to M); the result is (values, probabilities) of the sum over all episodes."""
    total, offset = np.array([1.0]), 0
    for t in tasks:
        v = m_d[t * per:(t + 1) * per]
        pmf = np.bincount(v + m, minlength=2 * m + 1) / per
        res, base, n, res_off, base_off = np.array([1.0]), pmf.copy(), per, 0, -m
        while n:
            if n & 1:
                res = np.convolve(res, base)
                res_off += base_off
            base = np.convolve(base, base)
            base_off *= 2
            n >>= 1
            base = base / base.sum()
        res = res / res.sum()
        total = np.convolve(total, res)
        offset += res_off
    values = np.arange(len(total)) + offset
    return values, total / total.sum()


def change_and_bounds(on_runs, off_runs, tasks=range(10)):
    """Section 2.3: D (points), the 95% interval of D, U and L, in exact integer units and in points."""
    k_on, k_off = len(on_runs), len(off_runs)
    m = k_on * k_off // math.gcd(k_on, k_off)
    a, b = np.sum(on_runs, axis=0), np.sum(off_runs, axis=0)
    md = (m // k_off) * b - (m // k_on) * a                            # M d_i, from -M to M
    idx = np.concatenate([np.arange(t * 50, (t + 1) * 50) for t in tasks])
    n = len(idx)
    vals, probs = stratified_distribution(md[idx], tasks=range(len(list(tasks))), m=m)
    q = exact_bootstrap.quantile
    lo, hi = int(q(vals, probs, 0.025)), int(q(vals, probs, 0.975))
    u = int(q(-vals[::-1], probs[::-1], 0.95))                        # 95th percentile of the loss
    low = int(q(-vals[::-1], probs[::-1], 0.05))                      # 5th percentile of the loss
    unit = fractions.Fraction(100, m * n)                             # points per unit of the sum
    s = int(md[idx].sum())
    pts = lambda x: float(x * unit)  # noqa: E731
    decision = ("ruled out" if u * unit < MARGIN else "shown" if low * unit >= MARGIN else "open")
    return {"D": pts(s), "lo": pts(lo), "hi": pts(hi), "U": pts(u), "L": pts(low), "decision": decision,
            "runs_on": k_on, "runs_off": k_off, "episodes": n}


def single_rule(on, off):
    """The registered single-run rule (scripts/exact_bootstrap.py): change and one-sided 95% upper bound on the loss."""
    lo, hi, ub = exact_bootstrap.paired(on, off)
    return {"change": 100 * (int(off.sum()) - int(on.sum())) / N, "ub_loss": ub, "rules_out": ub < MARGIN}


def boot_pooled_share(ref, draws, seed=BOOT_SEED, n_boot=BOOT_DRAWS):
    """Descriptive 95% interval of the pooled redraw share: episodes resampled within tasks, all cells kept."""
    rng = np.random.default_rng(seed)
    cells = np.stack([ref] + list(draws)).reshape(1 + len(draws), 10, 50).astype(np.int8)
    idx = rng.integers(0, 50, size=(n_boot, 10, 50))
    res = cells[:, np.arange(10)[None, :, None], idx]                 # cells x boot x tasks x 50
    p = res.mean(-1)                                                  # cells x boot x tasks
    f = (res[1:] != res[:1]).sum((-1, -2))                            # draws x boot
    e = (50 * (p[:1] * (1 - p[1:]) + p[1:] * (1 - p[:1]))).sum(-1)    # draws x boot
    fs, es = f.sum(0), e.sum(0)
    ok = es > 0
    r = np.where(ok, fs / np.where(ok, es, 1), np.nan)
    return float(np.nanpercentile(r, 2.5)), float(np.nanpercentile(r, 97.5)), int((~ok).sum())


# ------------------------------------------------------------------ validity (section 5)
def episode_count(path):
    return sum(1 for _ in open(path)) if os.path.exists(path) else 0


def cell_files(res, name):
    folder = os.path.join(res, name)
    meta = os.path.join(folder, "run_meta.json")
    cj = os.path.join(folder, "cell.json")
    return (folder, json.load(open(meta)) if os.path.exists(meta) else None,
            json.load(open(cj)) if os.path.exists(cj) else None)


def common_meta_problems(name, meta, cell_json, batch_driver):
    cell = CELLS[name]
    problems = []
    if meta is None:
        return ["run_meta.json missing"]
    if meta.get("cpu") != CFG["required_cpu"]:
        problems.append(f"host CPU {meta.get('cpu')!r}")
    if meta.get("gpu") != CFG["required_gpu"]:
        problems.append(f"GPU {meta.get('gpu')!r}")
    if meta.get("gpu_driver") != batch_driver:
        problems.append(f"GPU driver {meta.get('gpu_driver')!r}, the batch ran on {batch_driver!r}")
    argv = meta.get("argv", [])
    want = list(cell["segments"][0]["argv"])
    if cell["model"] == "pi05":
        same = argv == want
    else:
        same = len(argv) == len(want) and all(x == y or y == "{OUT}" for x, y in zip(argv, want))
    if not same:
        problems.append(f"command {argv} is not the plan's {want}")
    if cell_json is None:
        problems.append("cell.json missing")
    elif cell_json.get("rc") != 0 or cell_json.get("episodes") != N or any(s.get("rc") != 0 for s in
                                                                           cell_json.get("segments", [])):
        problems.append(f"exit code {cell_json.get('rc')}, {cell_json.get('episodes')} episodes in cell.json")
    return problems


def openvla_meta_problems(name, meta):
    """OpenVLA-7B (experiment 1) and OpenVLA-OFT (fallback) cells: stack, image settings, code that ran."""
    cell = CELLS[name]
    model, env = cell["model"], cell["env"]
    problems = []
    for k, v in CFG["versions"][model].items():
        if (meta.get("versions") or {}).get(k) != v:
            problems.append(f"{k} {(meta.get('versions') or {}).get(k)} instead of {v}")
    ck, lib, ev = CFG["checkpoints"][model], CFG["libero"][model], CFG["eval_code"][model]
    if meta.get("checkpoint") != ck["repo"]:
        problems.append(f"checkpoint {meta.get('checkpoint')!r}")
    if not str(meta.get("checkpoint_snapshot", "")).rstrip("/").endswith(ck["revision"]):
        problems.append(f"checkpoint snapshot {meta.get('checkpoint_snapshot')!r} is not revision {ck['revision']}")
    if meta.get(ev["field"]) != ev["commit"]:
        problems.append(f"evaluation code at {meta.get(ev['field'])!r}, the plan needs {ev['commit']}")
    if meta.get("libero_package") != lib["package"]:
        problems.append(f"LIBERO package {meta.get('libero_package')!r}, the plan needs {lib['package']!r}")
    tex = meta.get("textures") or {}
    files = tex.get("files") or {}
    if tex.get("srgb_tagged_files") != lib["srgb_tagged_files"] or any(
            (files.get(r) or {}).get("sha1") != s for r, s in lib["textures_sha1"].items()):
        problems.append("textures are not the files of the plan")
    suite = "libero_spatial" if model == "openvla7b" else "libero_10"
    if meta.get("suite") != suite:
        problems.append(f"suite {meta.get('suite')!r}")
    seed = int(env["NOISE_SEED"]) if env.get("IMAGE_VARIANT") == "noise" else None
    ipl = meta.get("image_pipeline") or {}
    want = {"image_variant": env.get("IMAGE_VARIANT") or "none", "jpeg_roundtrip": env.get("JPEG_ROUNDTRIP", "on"),
            "center_crop": "True", "jpeg_quality": 95, "render_resolution": 256, "resize_method": "lanczos3",
            "save_policy_inputs": True}
    if seed is not None:
        head = "noise-control|" if suite == "libero_spatial" else f"noise-control|suite={suite}|"
        want.update(noise_seed=seed, noise_key_first=f"{head}seed={seed}|task=0|state=0|call=0")
    for k, v in want.items():
        if ipl.get(k) != v:
            problems.append(f"image_pipeline {k} = {ipl.get(k)!r}, the plan has {v!r}")
    sha, plan = meta.get("code_sha256") or {}, plan_sha256()
    names = ["image_pipeline.py", CFG["runner"][model], "episode_logging.py"] + (
        ["per_camera_textures.py"] if model == "oft" else [])
    for f in names:
        if sha.get(f) != plan.get(f):
            problems.append(f"{f} that ran is not the file of code_sha256.txt")
    if model == "oft":
        if meta.get("init_offset") != 0:
            problems.append(f"init_offset {meta.get('init_offset')}")
        ct = meta.get("camera_textures") or {}
        looks = {k: v.get("look") for k, v in ct.items() if isinstance(v, dict)}
        if "error" in ct or set(looks) != {"agentview", "robot0_eye_in_hand"} or any(v != "training" for v in looks.values()):
            problems.append(f"camera texture looks {looks or ct}, the plan needs the training look on both cameras")
    return problems


def eval_log_problems(folder):
    logs = glob.glob(os.path.join(folder, "EVAL-*.txt")) + glob.glob(os.path.join(folder, "experiments", "logs",
                                                                                  "EVAL-*.txt"))
    if len(logs) != 1:
        return [f"{len(logs)} evaluation logs instead of 1"]
    txt = open(logs[0]).read()
    problems = []
    errors = len(re.findall(r"Caught exception|Episode error", txt))
    ends = len(re.findall(r"Success: (?:True|False)", txt))
    if errors:
        problems.append(f"{errors} episodes ended with an exception in the evaluation log")
    if ends != N:
        problems.append(f"{ends} finished episodes in the evaluation log instead of {N}")
    return problems


def applied_problems(name, rows, meta):
    """Section 5, item 5: the change of the cell was applied in every episode."""
    cell = CELLS[name]
    model, env = cell["model"], cell["env"]
    noise = env.get("IMAGE_VARIANT") == "noise"
    problems = []
    wait = CFG["num_steps_wait"]
    if model in ("openvla7b", "oft") and noise:
        bad = 0
        for k in KEYS:
            r = rows[k]
            q = r["env_steps"] - wait
            want_calls = q if model == "openvla7b" else 2 * math.ceil(q / 8)
            first = r.get("noise_first_mad")
            first_ok = first == 1.0 if model == "openvla7b" else first == {"full_image": 1.0, "wrist_image": 1.0}
            bad += (r.get("noise_calls") != want_calls) or not first_ok
        if bad:
            problems.append(f"noise not applied to every processor input in {bad} episodes")
    if model in ("openvla7b", "oft") and env.get("JPEG_ROUNDTRIP") == "off":
        if (meta or {}).get("image_pipeline", {}).get("jpeg_roundtrip") != "off":
            problems.append("the run does not record the JPEG round trip off")
        bad = sum(not (isinstance(rows[k].get("jpeg_input_mad"), (int, float)) and rows[k]["jpeg_input_mad"] > 0)
                  for k in KEYS)
        if bad:
            problems.append(f"the JPEG round trip does not change the first input in {bad} episodes")
    if model == "pi05":
        seed = int(env["NOISE_SEED"]) if noise else None
        bad_keys = bad_noise = 0
        for (t, i) in KEYS:
            r = rows[(t, i)]
            q = math.ceil((r["env_steps"] - wait) / 5)
            bad_keys += (r.get("queries") != q or r.get("key_mismatch") != 0 or r.get("image_mismatch") != 0
                         or r.get("sampling_key_first") != f"pi05-sampling|suite=libero_10|task={t}|state={i}|query=0")
            if noise:
                bad_noise += (r.get("noise_calls") != 2 * q or r.get("noise_not_one_level") != 0
                              or r.get("noise_first_mad") != {"image": 1.0, "wrist_image": 1.0}
                              or r.get("noise_key_first") != f"noise-control|suite=libero_10|seed={seed}|task={t}|state={i}|call=0")
        if bad_keys:
            problems.append(f"sampling keys, queries or the images the server received are not as planned in {bad_keys} episodes")
        if bad_noise:
            problems.append(f"noise not applied to both images of every query in {bad_noise} episodes")
    return problems


def pi05_meta_problems(name, meta, cell_json, records):
    """π0.5 cells: client and server stacks, checkpoint, XLA settings, checks of the pod (section 5, item 3)."""
    cell = CELLS[name]
    problems = []
    for k, v in CFG["versions"]["pi05_client"].items():
        have = str((meta.get("versions") or {}).get(k))
        if not (have == v or (k == "python" and have.startswith(v + "."))):
            problems.append(f"client {k} {have} instead of {v}")
    if meta.get("libero_commit") != PI["libero_commit"]:
        problems.append(f"LIBERO at {meta.get('libero_commit')!r}")
    if meta.get("suite") != "libero_10":
        problems.append(f"suite {meta.get('suite')!r}")
    server = meta.get("server") or {}
    sha_ck = records.get("checkpoint_sha256") or {}
    checks = (cell_json or {}).get("checks") or {}
    own = (cell_json or {}).get("pod_checks") or {}
    want_xla = PI["xla_flags"] if checks.get("xla_mode") == "flags" else None
    for k, v in (("openpi_commit", PI["openpi_commit"]), ("config", PI["config"]), ("xla_mode", checks.get("xla_mode")),
                 ("xla_flags", want_xla), ("test_fake_policy", False)):
        if server.get(k) != v:
            problems.append(f"server {k} {server.get(k)!r}, the plan needs {v!r}")
    for k, v in CFG["versions"]["pi05_server"].items():
        if server.get(k) != v:
            problems.append(f"server {k} {server.get(k)} instead of {v}")
    if server.get("device_kinds") != [CFG["required_gpu"]]:   # openpi ran on the evaluation GPU (section 3.5, check 1)
        problems.append(f"the server ran on {server.get('devices')} ({server.get('device_kinds')}), not on one "
                        f"{CFG['required_gpu']}")
    if not sha_ck or (server.get("checkpoint_sha256") or {}).get("files") != sha_ck.get("files"):
        problems.append("the checkpoint SHA-256 of the server are not those of the batch")
    if set((server.get("checkpoint_sha256") or {}).get("files") or {}) != set(PI["checkpoint"]["files"]):
        problems.append("the server does not record the SHA-256 of the 16 checkpoint files")
    if checks.get("decision") != "PI05_GO":
        problems.append("the π0.5 checks 1 to 4 had not passed")
    if own.get("decision") != "PI05_GO" or own.get("pod_id") != (cell_json or {}).get("pod_id"):
        problems.append("the pod of this cell had not passed its own checks (checks 1 to 4, or check 5)")
    ipl = meta.get("image_pipeline") or {}
    noise = cell["env"].get("IMAGE_VARIANT") == "noise"
    if ipl.get("image_variant") != ("noise" if noise else "none"):
        problems.append(f"image variant {ipl.get('image_variant')!r}")
    if noise:
        seed = int(cell["env"]["NOISE_SEED"])
        nz = ipl.get("noise") or {}
        if nz.get("seed") != seed or nz.get("key_first") != f"noise-control|suite=libero_10|seed={seed}|task=0|state=0|call=0":
            problems.append(f"noise settings {nz}")
    sha, plan = meta.get("code_sha256") or {}, plan_sha256()
    for f in ("image_pipeline.py", CFG["runner"]["pi05"], "episode_logging.py"):
        if sha.get(f) != plan.get(f):
            problems.append(f"{f} that ran is not the file of code_sha256.txt")
    if server.get("server_code_sha256") != plan.get("pi05_server.py"):
        problems.append("pi05_server.py that ran is not the file of code_sha256.txt")
    if meta.get("episodes") != N:
        problems.append(f"the runner finished {meta.get('episodes')} episodes")
    return problems


def run_log_problems(folder):
    path = os.path.join(folder, "run.log")
    if not os.path.exists(path):
        return ["run.log missing"]
    txt = open(path, errors="replace").read()
    ends = len(re.findall(r"^Success: (?:True|False)$", txt, flags=re.M))
    problems = []
    if "Caught exception" in txt:
        problems.append("an episode ended with a caught exception")
    if ends != N:
        problems.append(f"{ends} finished episodes in run.log instead of {N}")
    return problems


def pi05_records(res):
    """The π0.5 check records pulled from the volume (pi05/ in the results folder)."""
    folder = os.path.join(res, "pi05")
    out = {"runs": [], "bands": [], "checkpoint_sha256": None}
    if not os.path.isdir(folder):
        return out
    p = os.path.join(folder, "checkpoint_sha256.json")
    if os.path.exists(p):
        out["checkpoint_sha256"] = json.load(open(p))
    for f in sorted(glob.glob(os.path.join(folder, "runs", "*.json"))):
        out["runs"].append(json.load(open(f)))
    for f in sorted(glob.glob(os.path.join(folder, "band_*.json"))):
        out["bands"].append(json.load(open(f)))
    return out


def validate(res, old_root, names):
    """Validity of the listed new cells (section 5). Uses hashes, metadata, logs and counts only, no outcome."""
    rows_of = {}
    for name in names:
        path = os.path.join(res, name, "episodes.jsonl")
        if os.path.exists(path):
            rows = load_rows(path)
            if set(rows) == set(KEYS) and episode_count(path) == N:
                rows_of[name] = rows
    drivers = [m.get("gpu_driver") for n in names for m in [cell_files(res, n)[1]] if m]
    batch_driver = majority(drivers)
    records = pi05_records(res)
    old7 = {k: load_old(old_root, v) for k, v in OLD[("openvla7b", "libero_spatial")].items()}
    out = {}
    for name in names:
        cell = CELLS[name]
        model = cell["model"]
        folder, meta, cj = cell_files(res, name)
        if not os.path.exists(os.path.join(folder, "episodes.jsonl")):
            out[name] = (["episodes.jsonl missing"], [])
            continue
        if name not in rows_of:
            out[name] = (["not the 500 (task, initial state) pairs, each once"], [])
            continue
        rows, problems, notes = rows_of[name], [], []
        if model == "openvla7b":
            peers = [old7[k] for k in EXP1_FRAME_CELLS] + [rows_of[n] for n in EXP1_NEW if n in rows_of]
            init_ref = [old7[k] for k in old7]
        else:
            peers = [rows_of[n] for n in EXP2[model] if n in rows_of]
            init_ref = peers
        init_major = {k: majority([r[k]["init_state_sha1"] for r in init_ref if "init_state_sha1" in r[k]]) for k in KEYS}
        if any(rows[k]["init_state_sha1"] != init_major[k] for k in KEYS):
            problems.append("initial-state hash differs from the other cells of the policy and suite in some pairs")
        fix_major = {k: majority([r[k]["fixtures"] for r in peers]) for k in KEYS}
        if any(rows[k].get("fixtures") != fix_major[k] for k in KEYS):
            problems.append("fixture placement differs from the other cells of the policy in some pairs")
        cams = POLICY_CAMERAS[model]
        frame_major = {k: majority([{c: r[k]["frame_sha1"].get(c) for c in cams} for r in peers]) for k in KEYS}
        differ = sum(frame_major[k] is None or any((rows[k].get("frame_sha1") or {}).get(c) != frame_major[k][c]
                                                   for c in cams) for k in KEYS)
        if differ > MAX_FRAME_DIFFER:
            problems.append(f"first frame of the policy cameras differs from the other cells in {differ} pairs (at most "
                            f"{MAX_FRAME_DIFFER})")
        else:
            notes.append(f"first frame differs from the majority in {differ} of 500 pairs")
        suite = {"openvla7b": "libero_spatial"}.get(model, "libero_10")
        if any(rows[k].get("suite") != suite for k in KEYS):
            problems.append(f"suite of some episodes is not {suite}")
        if model == "openvla7b" and any(rows[k].get("env_seed") != 0 for k in KEYS):
            problems.append("env_seed is not 0 in some episodes")
        if model == "pi05" and any(rows[k].get("env_seed") != 7 for k in KEYS):
            problems.append("env_seed is not 7 in some episodes")
        longest = CFG["num_steps_wait"] + CFG["max_policy_steps"][model]
        if any(not isinstance(rows[k].get("env_steps"), int) or rows[k]["env_steps"] > longest for k in KEYS):
            problems.append(f"some episodes have no step count or more than {longest} environment steps")
        problems += common_meta_problems(name, meta, cj, batch_driver)
        if meta is not None:
            if model == "pi05":
                problems += pi05_meta_problems(name, meta, cj, records)
                problems += run_log_problems(folder)
            else:
                problems += openvla_meta_problems(name, meta)
                problems += eval_log_problems(folder)
        problems += applied_problems(name, rows, meta)
        notes.append(f"GPU driver {(meta or {}).get('gpu_driver')}")
        out[name] = (problems, notes)
    # the single π0.5 pod: every π0.5 cell of the reading comes from that one pod (section 3.5)
    singles = [n for n in EXP2["pi05"] if n in out and (cell_files(res, n)[2] or {}).get("single_pod")]
    if singles:
        pods = {(cell_files(res, n)[2] or {}).get("pod_id") for n in EXP2["pi05"] if n in out}
        if len(pods) != 1 or len(singles) != len([n for n in EXP2["pi05"] if n in out]):
            for n in EXP2["pi05"]:
                if n in out:
                    out[n][0].append("the π0.5 cells ran on one pod for some cells and not for others (section 3.5)")
    return out, rows_of, batch_driver, records


# ------------------------------------------------------------------ the band and which policy is read
def reference_band(model):
    rate = fractions.Fraction(CFG["published"][model]["rate"])
    half = fractions.Fraction(CFG["reference_band_points"], 100)
    return max(0, math.ceil(N * (rate - half))), min(N, math.floor(N * (rate + half)))


def exp2_policy(res):
    """π0.5, unless the fallback ran (an OpenVLA-OFT LIBERO-10 cell exists)."""
    return "oft" if any(os.path.isdir(os.path.join(res, n)) for n in EXP2["oft"]) else "pi05"


def fallback_reasons(records):
    failed = {}
    for r in records["runs"]:
        if r.get("failed_check") in (1, 2, 4):
            failed.setdefault(r["pod_id"], r["failed_check"])
    reasons = []
    if len(failed) >= 2:
        reasons += [FALLBACK_REASON[c] for c in sorted(set(failed.values()))]
    pi_bands = [b for b in records["bands"] if b.get("model") == "pi05"]
    if pi_bands and not max(pi_bands, key=lambda b: b["attempt"])["inside"]:
        reasons.append(FALLBACK_REASON["band"])
    return reasons


# ------------------------------------------------------------------ formatting
def p2(x):
    return f"{x:.2f}".replace("-0.00", "0.00")


def signed1(x):
    return f"{x:+.1f}".replace("-0.0", "0.0").replace("+0.0", "0.0")


def pct(x, cuts=(FLOOR_CUT, MOST_CUT)):
    """A share in percent with one decimal, or more when one decimal would print a cutoff the share is not equal to."""
    if not math.isfinite(x):
        return "undefined"
    for d in (1, 2, 3, 4):
        s = f"{100 * x:.{d}f}%"
        if not any(s == f"{100 * float(c):.{d}f}%" and abs(x - float(c)) > 1e-12 for c in cuts):
            return s
    return s


def join_and(items):
    items = [str(i) for i in items]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def code(names):
    return join_and(f"`{n}`" for n in names)


# ------------------------------------------------------------------ the registered sentences (PLAN.md 2.5 and 3.9)
S1 = {
    "budget": "{cells} did not complete validly within the budget, so each pipeline is averaged over {K} runs.",
    "read": "Averaged over {K} runs per pipeline, one without noise and {N} with independent noise of one intensity "
            "level, turning the JPEG round trip off changes OpenVLA-7B on LIBERO-Spatial by {D} points (95% interval "
            "{lo} to {hi}, paired bootstrap over episodes within tasks).",
    "ruled out": "The one-sided 95% upper bound on the loss is {U} points, below the 3 points fixed beforehand, so a "
                 "loss of 3 points is ruled out. This is the second look at that question; over both looks, the chance "
                 "of wrongly ruling out a 3-point loss is at most 10%.",
    "shown": "The one-sided 95% lower bound on the loss is {L} points, so turning the JPEG round trip off costs "
             "OpenVLA-7B at least 3 points.",
    "open": "The one-sided 95% upper bound on the loss is {U} points, at or above the 3 points fixed beforehand, so with "
            "{K} runs per pipeline a loss of 3 points is still not ruled out.",
    "last": "The {Q} pairings of one run per pipeline give changes from {min} to {max} points, and {k} of them would "
            "rule out a 3-point loss on their own.",
    "not read": "The comparison over several runs per pipeline could not be made: {cells} did not complete validly "
                "within the budget, so the single-run result stands.",
}
S2 = {
    "pi05": "π0.5 as released draws its sampling noise at random, so its outcomes vary from run to run by design; here "
            "that noise is fixed per query so that the rerun is identical.",
    "single": "Because π0.5 computed slightly different actions on different machines, its five cells ran one after "
              "another on one machine.",
    "fallback": "π0.5 could not be run as planned ({reason}), so OpenVLA-OFT on LIBERO-10 was run in its place, as fixed "
                "before the runs.",
    "budget": "Only {nd} of the three noise cells of {P} are valid within the budget, and the reading uses them.",
    "estimable": "On LIBERO-10, {P} succeeds in {ref} of 500 reference episodes. An identical rerun flips {F} episodes, "
                 "{rF} of what two independent runs at the same per-task success rates would flip; {nd} draws of "
                 "one-level noise on both camera images flip {s}, {rS} of that level (bootstrap 95% interval {lo} to "
                 "{hi}), against {r7s} and {r7o} for OpenVLA-7B on LIBERO-Spatial and LIBERO-Object.",
    "most": "For {P} too, an identical rerun repeats almost every outcome, while a meaningless change redraws most of "
            "them.",
    "part": "For {P}, an identical rerun repeats almost every outcome, and a meaningless change redraws some outcomes, "
            "but fewer than half.",
    "none": "For {P}, a meaningless change repeats outcomes almost as an identical rerun does, so the finding does not "
            "extend to it.",
    "no floor": "For {P}, not even an identical rerun repeats the outcomes on this stack, so a meaningless change cannot "
                "be told apart from a rerun.",
    "close one": "The interval contains {cut}, so this reading is close to the cutoff.",
    "close both": "The interval contains both 0.1 and one half, so this reading is close to both cutoffs.",
    "always": "{a} of 500 episodes fail in all {nr} runs without and with noise, against {m} failures per run on "
              "average and {ea} if the runs were independent at the same per-task rates; per-task failure counts move "
              "between these runs {Dv} times as much as binomial sampling at fixed per-task rates would, by at most "
              "{rg} in one task.",
    "band": "A change with no systematic effect therefore moves a 500-episode {P} score within about plus or minus "
            "{band} points (95%).",
    "nets": "The noise cells change the {P} score by {nets} points.",
    "not estimable": "{P} fails too few LIBERO-10 episodes for the share to be estimated ({ref} of 500 reference "
                     "episodes succeed); an identical rerun flips {F} episodes and {nd} noise draws flip {s}.",
    "not read": "{P} could not be read: {cells} did not complete validly within the budget.",
    "oft outside": "The OpenVLA-OFT reference succeeds in {ref} of 500 LIBERO-10 episodes, outside the band of 5 points "
                   "around the published 94.5%, so the second-policy experiment is not read.",
}


# ------------------------------------------------------------------ experiment 1
def read_exp1(succ, valid, budget_spent, old):
    on_noise_new = ["openvla7b_spatial_sham_noise_seed3"]
    off_noise = ["openvla7b_spatial_jpeg_off_noise_seed4", "openvla7b_spatial_jpeg_off_noise_seed5",
                 "openvla7b_spatial_jpeg_off_noise_seed6"]
    missing = [n for n in EXP1_NEW if not valid.get(n)]
    if missing and not budget_spent:
        return {"status": "not computed", "missing_or_invalid": missing}
    on_draws = [("noise1", old["noise1"]), ("noise2", old["noise2"])] + [(n, succ[n]) for n in on_noise_new if valid.get(n)]
    off_draws = [(n, succ[n]) for n in off_noise if valid.get(n)]
    k = min(len(on_draws), len(off_draws))
    if k == 0:
        return {"status": "not read", "missing_or_invalid": missing,
                "sentences": [S1["not read"].format(cells=code(missing))]}
    on_draws, off_draws = on_draws[:k], off_draws[:k]                 # the lowest-numbered draws of each side
    on = [old["reference"]] + [x for _, x in on_draws]
    off = [old["jpeg_off"]] + [x for _, x in off_draws]
    r = change_and_bounds(on, off)
    K = len(on)
    pairs = [dict(single_rule(a, b), on=i, off=j) for i, a in enumerate(on) for j, b in enumerate(off)]
    sent = []
    if missing:
        sent.append(S1["budget"].format(cells=code(missing), K=WORDS[K]))
    v = dict(K=WORDS[K], N=WORDS[K - 1], D=p2(r["D"]), lo=p2(r["lo"]), hi=p2(r["hi"]), U=p2(r["U"]), L=p2(r["L"]))
    sent.append(S1["read"].format(**v))
    sent.append(S1[r["decision"]].format(**v))
    changes = [p["change"] for p in pairs]
    sent.append(S1["last"].format(Q=K * K, min=f"{min(changes):.1f}", max=f"{max(changes):.1f}",
                                  k=sum(p["rules_out"] for p in pairs)))
    also = {"pairings": pairs}
    dec_on = [succ[n] for n in on_noise_new if valid.get(n)]
    if dec_on and off_draws:
        also["december_only"] = change_and_bounds(dec_on, [x for _, x in off_draws])
    also["with_jpeg_q94"] = change_and_bounds(on + [old["jpeg_q94"]], off)
    also["leave_one_task_out"] = {t: change_and_bounds(on, off, tasks=[u for u in range(10) if u != t])
                                  for t in range(10)}
    a, b = np.mean(on, axis=0), np.mean(off, axis=0)
    also["per_task"] = [float(100 * (b[t * 50:(t + 1) * 50] - a[t * 50:(t + 1) * 50]).mean()) for t in range(10)]
    return dict(status="read", runs_per_pipeline=K, cells_on=[n for n, _ in on_draws], cells_off=[n for n, _ in off_draws],
                missing_or_invalid=missing, sentences=sent, also_reported=also, **r)


# ------------------------------------------------------------------ section 4 and experiment 2
def set_quantities(ref, cells, noise_names, every_names):
    """Section 4 for one policy and suite: shares against the reference and between noise draws, always-fail counts,
    per-task stability."""
    shares = {}
    for n, x in cells.items():
        f, e = flips(ref, x), expected_flips(ref, x)
        shares[n] = {"flips": f, "E": e, "share": share(f, e)}
    between = {}
    for i, a in enumerate(noise_names):
        for b in noise_names[i + 1:]:
            f, e = flips(cells[a], cells[b]), expected_flips(cells[a], cells[b])
            between[f"{a} vs {b}"] = {"flips": f, "E": e, "share": share(f, e)}
    runs = [ref] + [cells[n] for n in noise_names]
    fs = sum(flips(ref, cells[n]) for n in noise_names)
    es = sum(expected_flips(ref, cells[n]) for n in noise_names)
    return {"vs_reference": shares, "between_noise_draws": between, "pooled_noise_share": share(fs, es),
            "reference_and_noise": dict(always_fail(runs), **stability(runs)),
            "every_cell_but_repeats": always_fail([ref] + [cells[n] for n in every_names])}


def old_sets(old_root):
    """The sets of section 4 built from the cells already run (descriptive)."""
    out = {}
    for (model, suite), cells in OLD.items():
        rows = {k: load_old(old_root, v) for k, v in cells.items()}
        succ = {k: success(r) for k, r in rows.items()}
        out[(model, suite)] = succ
    return out


def read_exp2(policy, succ, valid, budget_spent, records, r7s, r7o, res):
    names = EXP2[policy]
    ref_n, rerun_n, noise_n = names[0], names[1], names[2:]
    P = NAME[policy]
    first = []
    if policy == "pi05":
        first.append(S2["pi05"])
        if (cell_files(res, ref_n)[2] or {}).get("single_pod"):
            first.append(S2["single"])
    else:
        reasons = fallback_reasons(records)
        first.append(S2["fallback"].format(reason=join_and(reasons) if reasons else "reason not recorded"))
    missing = [n for n in names if not valid.get(n)]
    noise_ok = [n for n in noise_n if valid.get(n)]
    if not valid.get(ref_n) or not valid.get(rerun_n) or len(noise_ok) < (2 if budget_spent else 3):
        return {"status": "not read", "policy": policy, "missing_or_invalid": missing,
                "sentences": first + [S2["not read"].format(P=P, cells=code(missing))]}
    ref = succ[ref_n]
    lo_b, hi_b = reference_band(policy)
    inside = lo_b <= int(ref.sum()) <= hi_b
    if not inside:
        if policy == "oft":
            return {"status": "not read (reference)", "policy": policy, "reference_success": int(ref.sum()),
                    "band": [lo_b, hi_b], "sentences": first + [S2["oft outside"].format(ref=int(ref.sum()))]}
        # π0.5 outside its band and no OpenVLA-OFT cell ran within the budget (section 3.6)
        return {"status": "not read (reference)", "policy": policy, "band": [lo_b, hi_b], "sentences": [
            S2["fallback"].format(reason=FALLBACK_REASON["band"]),
            S2["not read"].format(P=NAME["oft"], cells=code(EXP2["oft"]))]}
    F = flips(ref, succ[rerun_n])
    wF = expected_w(ref, succ[rerun_n])
    rF = share(F, wF / 50)
    fl = [flips(ref, succ[n]) for n in noise_ok]
    ws = [expected_w(ref, succ[n]) for n in noise_ok]
    es = [w / 50 for w in ws]
    rS = share(sum(fl), sum(es))
    nd = len(noise_ok)
    out = {"policy": policy, "reference_success": int(ref.sum()), "band": [lo_b, hi_b], "rerun_flips": F,
           "rho_floor": rF, "noise_cells": noise_ok, "noise_flips": fl, "noise_E": es, "rho_change": rS,
           "mean_E": float(np.mean(es)), "missing_or_invalid": missing}
    sent = list(first)
    if nd < 3:
        sent.append(S2["budget"].format(nd=WORDS[nd], P=P))
    s_txt = join_and(fl)
    if sum(ws) < 50 * MIN_MEAN_E * nd:                                # mean E below 20, exactly
        out["status"] = "not estimable"
        sent.append(S2["not estimable"].format(P=P, ref=int(ref.sum()), F=F, nd=WORDS[nd], s=s_txt))
        out["sentences"] = sent
        return out
    lo, hi, undefined = boot_pooled_share(ref, [succ[n] for n in noise_ok])
    if share_cmp(F, wF, FLOOR_CUT) > 0:
        status = "no floor"
    elif share_cmp(sum(fl), sum(ws), MOST_CUT) >= 0:
        status = "most"
    elif share_cmp(sum(fl), sum(ws), FLOOR_CUT) > 0:
        status = "part"
    else:
        status = "none"
    near = {"most": [0.5], "part": [0.1, 0.5], "none": [0.1], "no floor": []}[status]
    close = [c for c in near if lo <= c <= hi]
    out.update(status=status, rho_change_ci=[lo, hi], undefined_resamples=undefined, close_to=close)
    sent.append(S2["estimable"].format(P=P, ref=int(ref.sum()), F=F, rF=pct(rF), nd=WORDS[nd], s=s_txt, rS=pct(rS),
                                       lo=pct(lo), hi=pct(hi), r7s=pct(r7s), r7o=pct(r7o)))
    sent.append(S2[status].format(P=P))
    if len(close) == 2:
        sent.append(S2["close both"])
    elif close:
        sent.append(S2["close one"].format(cut="one half" if close[0] == 0.5 else "0.1"))
    runs = [ref] + [succ[n] for n in noise_ok]
    af, st = always_fail(runs), stability(runs)
    out.update(always_fail=af, stability=st)
    sent.append(S2["always"].format(a=af["always_fail"], nr=WORDS[nd + 1], m=f"{af['mean_failures']:.1f}",
                                    ea=f"{af['expected_if_independent']:.1f}",
                                    Dv="undefined" if st["dv"] is None else f"{st['dv']:.2f}", rg=st["max_range"]))
    nets = [100 * (int(succ[n].sum()) - int(ref.sum())) / N for n in noise_ok]
    inside_band = all(abs(nt) <= 100 * 1.96 * math.sqrt(f) / N + 1e-9 for nt, f in zip(nets, fl))
    out.update(net_changes=nets, nets_inside_band=inside_band)
    if inside_band:
        band = 100 * 1.96 * math.sqrt(float(np.mean(fl))) / N
        out["band_points"] = band
        sent.append(S2["band"].format(P=P, band=f"{band:.1f}"))
    else:
        sent.append(S2["nets"].format(P=P, nets=join_and(signed1(x) for x in nets)))
    out["sentences"] = sent
    return out


SUITE_NAME = {"libero_spatial": "LIBERO-Spatial", "libero_object": "LIBERO-Object", "libero_10": "LIBERO-10"}
TITLE_MOST = "Outcome Fragility of Three VLA Policies Under Small Evaluation Image Changes on LIBERO"


# ------------------------------------------------------------------ main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(REPO, "results", "draws_and_second_family"))
    ap.add_argument("--old-results", default=os.path.join(REPO, "results"))
    ap.add_argument("--json")
    ap.add_argument("--budget-spent", action="store_true")
    ap.add_argument("--validity-only", action="store_true")
    a = ap.parse_args(argv)
    stop = plan_file_problems()
    if stop:
        print("STOP: the plan's files are not the committed ones: " + "; ".join(stop))
        return 2
    lines = []
    say = lines.append
    policy = exp2_policy(a.results)
    active = EXP1_NEW + EXP2[policy]
    validity, rows_of, batch_driver, records = validate(a.results, a.old_results, active)
    valid = {n: not p for n, (p, _) in validity.items()}
    out = {"batch_gpu_driver": batch_driver, "experiment2_policy": policy,
           "cells": {n: {"valid": valid[n], "problems": p, "notes": nt} for n, (p, nt) in validity.items()}}

    def finish(rc):
        print("\n".join(lines))
        if a.json:
            with open(a.json, "w") as f:
                json.dump(out, f, indent=2, default=float, ensure_ascii=False)
        return rc

    say("# Four runs per pipeline and a second policy family: validity and pre-registered reading\n")
    say("Produced by `python draws_and_second_family/analysis.py` (pre-registered in `draws_and_second_family/PLAN.md`)."
        "\n")
    say(f"## Validity of every new cell (batch GPU driver {batch_driver}; experiment 2: {NAME[policy]})\n")
    for n, (p, nt) in validity.items():
        say(f"- `{n}`: {'valid' if not p else 'INVALID'}" + ("" if not p else ": " + "; ".join(p))
            + ("" if not nt else " (" + "; ".join(nt) + ")"))
    say("")
    ref_n = EXP2[policy][0]
    band = None
    if valid.get(ref_n):
        lo_b, hi_b = reference_band(policy)
        k = int(success(rows_of[ref_n]).sum())
        band = {"band": [lo_b, hi_b], "inside": lo_b <= k <= hi_b}
    out["reference_check"] = band
    say("Reference check (PLAN.md section 3.7): " + (
        f"{NAME[policy]} reference {'inside' if band['inside'] else 'OUTSIDE'} its band, {band['band'][0]} to "
        f"{band['band'][1]} of 500" if band else f"{NAME[policy]} reference not valid, not checked") + ".\n")
    all_valid = all(valid.values())
    if a.validity_only:
        return finish(0 if all_valid and band and band["inside"] else 1)
    if not all_valid and not a.budget_spent:
        say("Some cells are missing or invalid, so no outcome is computed: run them again (RUN_GUIDE.md, step 6), or, "
            "once the budget is spent, read with `--budget-spent` (PLAN.md sections 2.4 and 3.8).")
        return finish(1)
    if band and not band["inside"] and policy == "pi05" and not a.budget_spent:
        say("No outcome is computed: the π0.5 reference lies outside its band, so the fallback of PLAN.md section 3.6 "
            "runs first.")
        return finish(1)
    succ = {n: success(rows_of[n]) for n in rows_of if valid[n]}
    old = old_sets(a.old_results)
    o7s = old[("openvla7b", "libero_spatial")]
    # Section 4: every set, old and new.
    sets = {}
    q7_on_names = ["noise1", "noise2"] + (["noise3"] if "openvla7b_spatial_sham_noise_seed3" in succ else [])
    cells7 = dict(o7s)
    if "openvla7b_spatial_sham_noise_seed3" in succ:
        cells7["noise3"] = succ["openvla7b_spatial_sham_noise_seed3"]
    off_names = [n for n in EXP1_OFF[1:] if n in succ]
    for n in off_names:   # every OpenVLA-7B LIBERO-Spatial cell enters the count over every cell
        cells7[n.replace("openvla7b_spatial_jpeg_off_noise_seed", "jpeg_off_noise")] = succ[n]
    every7 = [k for k in cells7 if k != "reference" and k not in REPEATS]
    sets["OpenVLA-7B, LIBERO-Spatial, JPEG round trip on"] = set_quantities(o7s["reference"], cells7, q7_on_names, every7)
    if off_names:   # the count over every cell is that of the policy and suite, given once above
        q = set_quantities(o7s["jpeg_off"], {n: succ[n] for n in off_names}, off_names, off_names)
        q["every_cell_but_repeats"] = sets["OpenVLA-7B, LIBERO-Spatial, JPEG round trip on"]["every_cell_but_repeats"]
        sets["OpenVLA-7B, LIBERO-Spatial, JPEG round trip off"] = q
    for (model, suite) in (("oft", "libero_spatial"), ("openvla7b", "libero_object"), ("oft", "libero_object")):
        c = old[(model, suite)]
        every = [k for k in c if k != "reference" and k not in REPEATS]
        sets[f"{NAME[model]}, {SUITE_NAME[suite]}"] = set_quantities(c["reference"], c, ["noise1", "noise2"], every)
    e2 = [n for n in EXP2[policy] if n in succ]
    if EXP2[policy][0] in succ:
        c2 = {n: succ[n] for n in e2[1:]}
        nn = [n for n in EXP2[policy][2:] if n in succ]
        sets[f"{NAME[policy]}, LIBERO-10"] = set_quantities(succ[EXP2[policy][0]], c2, nn,
                                                           [n for n in nn])
    r7s = sets["OpenVLA-7B, LIBERO-Spatial, JPEG round trip on"]["pooled_noise_share"]
    r7o = sets["OpenVLA-7B, LIBERO-Object"]["pooled_noise_share"]
    out["section4"] = sets
    # Experiment 1.
    e1 = read_exp1(succ, valid, a.budget_spent, o7s)
    out["experiment1"] = e1
    # Experiment 2.
    r2 = read_exp2(policy, succ, valid, a.budget_spent, records, r7s, r7o, a.results)
    out["experiment2"] = r2
    out["title"] = TITLE_MOST if (policy == "pi05" and r2.get("status") == "most") else None
    rc = 0 if all_valid and e1["status"] == "read" and r2.get("status") not in ("not read", "not read (reference)") else 1
    say("## Experiment 1: four runs per pipeline (PLAN.md section 2)\n")
    if e1["status"] == "read":
        say(f"Runs per pipeline: {e1['runs_per_pipeline']} (JPEG on: reference, {', '.join(e1['cells_on'])}; JPEG off: "
            f"October run, {', '.join(e1['cells_off'])}). D = {p2(e1['D'])} points, 95% interval {p2(e1['lo'])} to "
            f"{p2(e1['hi'])}, U = {p2(e1['U'])}, L = {p2(e1['L'])}: **{e1['decision']}**.\n")
        for p in e1["also_reported"]["pairings"]:
            say(f"- pairing JPEG-on run {p['on']} with JPEG-off run {p['off']}: change {p['change']:+.1f} points, "
                f"one-sided upper bound on the loss {p['ub_loss']:.1f}" + (" (rules out on its own)" if p["rules_out"] else ""))
        dec = e1["also_reported"].get("december_only")
        if dec:
            say(f"- December only (noise draw 3 against draws 4 to 6): D = {p2(dec['D'])}, U = {p2(dec['U'])}, "
                f"{dec['decision']}")
        q = e1["also_reported"]["with_jpeg_q94"]
        say(f"- with JPEG quality 94 as a fifth JPEG-on run: D = {p2(q['D'])}, U = {p2(q['U'])}, {q['decision']}")
        loo = e1["also_reported"]["leave_one_task_out"]
        say("- each task left out: " + "; ".join(f"task {t}: {v['decision']} (U = {p2(v['U'])})" for t, v in loo.items()))
        say("- change per task, points: " + ", ".join(f"{x:+.1f}" for x in e1["also_reported"]["per_task"]))
        say("")
    else:
        say(f"Not read: {e1['status']} ({', '.join(e1.get('missing_or_invalid', []))}).\n")
    say("**Registered sentences (section 2.5):** " + " ".join(e1.get("sentences", [])) + "\n")
    say(f"## Experiment 2: {NAME[policy]} on LIBERO-10 (PLAN.md section 3)\n")
    say(f"Status: **{r2.get('status')}**.")
    if r2.get("status") in ("most", "part", "none", "no floor", "not estimable"):
        say(f"Reference {r2['reference_success']}/500 (band {r2['band'][0]} to {r2['band'][1]}); rerun flips "
            f"{r2['rerun_flips']}, floor share {r2['rho_floor']:.3f}; noise flips {r2['noise_flips']}, E "
            f"{[round(e, 1) for e in r2['noise_E']]}, pooled share {r2['rho_change']:.3f}"
            + (f" (interval {r2['rho_change_ci'][0]:.3f} to {r2['rho_change_ci'][1]:.3f})" if "rho_change_ci" in r2 else "")
            + ".")
    say("\n**Registered sentences (section 3.9):** " + " ".join(r2.get("sentences", [])) + "\n")
    say("**Title:** " + (out["title"] or "unchanged") + "\n")
    say("## Section 4: every set of cells (cells run before this plan: descriptive)\n")
    for label, s in sets.items():
        rn = s["reference_and_noise"]
        say(f"### {label}\n")
        say(f"- pooled redraw share of the noise draws: {s['pooled_noise_share']:.3f}")
        say("- against the reference: " + "; ".join(f"{n} {v['flips']} flips, E {v['E']:.1f}, share {v['share']:.3f}"
                                                   for n, v in s["vs_reference"].items()))
        if s["between_noise_draws"]:
            say("- between noise draws: " + "; ".join(f"{n}: {v['flips']} flips, share {v['share']:.3f}"
                                                     for n, v in s["between_noise_draws"].items()))
        dv = "undefined" if rn["dv"] is None else f"{rn['dv']:.2f}"
        say(f"- reference and noise draws ({rn['runs']} runs): {rn['always_fail']} episodes fail in every run, "
            f"{rn['mean_failures']:.1f} failures per run, {rn['expected_if_independent']:.1f} expected if independent; "
            f"Dv {dv}, per-task ranges {rn['range_per_task']}")
        ev = s["every_cell_but_repeats"]
        say(f"- every cell but identical reruns ({ev['runs']} runs): {ev['always_fail']} fail in every run, "
            f"{ev['expected_if_independent']:.1f} expected if independent\n")
    return finish(rc)


if __name__ == "__main__":
    sys.exit(main())
