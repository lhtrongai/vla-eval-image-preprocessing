"""Reading of the LIBERO-Object cells (second_suite/PLAN.md).

This script is part of the plan and was committed with it, before any of these cells ran. It loads the 14 cells from
results/second_suite/<cell>/, checks that every cell is valid and that each reference cell lies within the band around
the success rate published for its checkpoint (section 5 of the plan), and only when all 14 cells are valid and both
references inside their bands (or the budget is spent, --budget-spent) prints the numbers and the readings that the
plan fixes (sections 3 and 4) and the sentences of the writing branch (section 6), filled with the numbers. The readings use no random draws; the
bootstrap interval of the ratio is descriptive only (fixed seed). The ratio, the paired statistics and the bootstrap
are the functions of scripts/sham_control_analysis.py, imported unchanged, so the ratio is computed exactly as for
LIBERO-Spatial.

Usage: python second_suite/analysis.py [--results DIR] [--json OUT.json] [--budget-spent] [--validity-only]
  --validity-only  check the cells and print only their validity, and whether each reference lies inside its band
                   (no success count, flip or reading).
  --budget-spent   the GPU budget of the plan is used up: read each model whose reference, rerun and two steps are
                   valid, and whose reference lies inside its band, with the valid sham cells it has (at least two); a
                   model without them is not read.
Without --budget-spent, a missing or invalid cell, or a reference outside its band, stops the script before any
outcome is computed.
Exit code: 0 read (or, with --validity-only, every cell valid); 1 some cell is missing or invalid (listed), or a model
could not be read; 2 a file listed in second_suite/code_sha256.txt (the plan, this script, its code) differs from the
committed plan.
"""
import argparse
import collections
import glob
import json
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "scripts"))
import sham_control_analysis as sca  # noqa: E402  (the LIBERO-Spatial functions: compare, mcnemar, boot_ratio)

CFG = json.load(open(os.path.join(HERE, "cells.json")))
SUITE = CFG["suite"]
KEYS = sca.KEYS                  # 10 tasks x 50 stored initial states, as for LIBERO-Spatial
N = sca.N
CUTOFF = 0.5                     # PLAN.md section 4: many flips when R >= 1/2
MIN_EXCESS = 10                  # R is estimated only when the steps flip at least 10 more episodes than the rerun
FLOOR_SHARE = 0.25               # floor caveat when the rerun flips more than a quarter of the steps' flips
MAX_FRAME_DIFFER = 5             # pairs whose first frame may differ from the majority of the model's cells
VERSIONS = sca.VERSIONS          # torch 2.8.0+cu128, MuJoCo 3.3.7, robosuite 1.4.1, numpy 1.26.4, ...
MODELS = ("openvla7b", "oft")
NAME = {"openvla7b": "OpenVLA-7B", "oft": "OpenVLA-OFT"}
POLICY_CAMERAS = sca.POLICY_CAMERAS
SHAMS = ["sham_noise_seed1", "sham_noise_seed2", "sham_jpeg_q94"]
STEPS = ["jpeg_off", "bilinear"]
SHAM_LABEL = {"sham_noise_seed1": "noise draw 1", "sham_noise_seed2": "noise draw 2", "sham_jpeg_q94": "JPEG quality 94"}
PUBLISHED = {m: CFG["published_object_success"][m]["rate"] for m in ("openvla7b", "oft")}
BAND = CFG["reference_band_points"] * N // 100       # 5 points of 500 episodes = 25 episodes


def reference_band(model):
    """PLAN.md section 5: the reference must succeed within 5 points of the published rate (in whole episodes)."""
    centre = round(PUBLISHED[model] * N)
    return max(0, centre - BAND), min(N, centre + BAND)
BRANCHES = ("repeats", "does not repeat", "the two policies differ", "not answered")


def cell_name(model, kind):
    return f"{model}_object_{kind}"


# ------------------------------------------------------------------ loading
def load_rows(path):
    rows = {}
    for line in open(path):
        r = json.loads(line)
        rows[(r["task_id"], r.get("initial_state", r["episode_idx"]))] = r
    return rows


def success(rows):
    return np.array([int(rows[k]["success"]) for k in KEYS])


def steps(rows):
    return np.array([rows[k].get("env_steps") or -1 for k in KEYS])


def plan_sha256():
    out = {}
    for line in open(os.path.join(HERE, "code_sha256.txt")):
        if line.strip():
            digest, path = line.split()
            out[os.path.basename(path)] = digest
    out.update(CFG["external_code_sha256"])
    return out


def plan_file_problems():
    """Every file listed in second_suite/code_sha256.txt must be the committed one (exit code 2 otherwise)."""
    import hashlib
    problems = []
    for line in open(os.path.join(HERE, "code_sha256.txt")):
        if not line.strip():
            continue
        digest, path = line.split()
        full = os.path.join(REPO, path)
        if not os.path.exists(full):
            problems.append(f"{path} is missing")
        elif hashlib.sha256(open(full, "rb").read()).hexdigest() != digest:
            problems.append(f"{path} differs from second_suite/code_sha256.txt")
    return problems


def majority(values):
    """The value held by more than half of the entries, else None."""
    if not values:
        return None
    counts = collections.Counter(json.dumps(v, sort_keys=True) for v in values)
    top, n = counts.most_common(1)[0]
    return json.loads(top) if 2 * n > len(values) else None


# ------------------------------------------------------------------ validity
def expected_argv(seg):
    return list(seg["argv"])


def applied_problems(cell, rows):
    """The change of the cell was applied in every episode (PLAN.md section 5, check 4)."""
    model, env = cell["model"], cell["env"]
    variant = env.get("IMAGE_VARIANT", "")
    problems = []

    def both_positive(v):
        if model == "openvla7b":
            return isinstance(v, (int, float)) and v > 0
        return isinstance(v, dict) and len(v) == 2 and all(isinstance(x, (int, float)) and x > 0 for x in v.values())

    if variant == "noise":
        bad = 0
        for k in KEYS:
            r = rows[k]
            q = r["env_steps"] - CFG["num_steps_wait"]
            want_calls = q if model == "openvla7b" else 2 * math.ceil(q / 8)
            first = r.get("noise_first_mad")
            first_ok = first == 1.0 if model == "openvla7b" else first == {"full_image": 1.0, "wrist_image": 1.0}
            bad += (r.get("noise_calls") != want_calls) or not first_ok
        if bad:
            problems.append(f"noise not applied to every processor input in {bad} episodes")
    if variant in ("jpeg_q94", "bilinear"):
        bad = sum(not both_positive(rows[k].get("variant_input_mad")) for k in KEYS)
        if bad:
            problems.append(f"{variant} did not change the first input in {bad} episodes")
    if env.get("JPEG_ROUNDTRIP") == "off":
        bad = sum(not both_positive(rows[k].get("jpeg_input_mad")) for k in KEYS)
        if bad:
            problems.append(f"the JPEG round trip does not change the first input in {bad} episodes")
    return problems


def meta_problems(cell, folder, batch_driver):
    problems, notes = [], []
    model, env = cell["model"], cell["env"]
    variant = env.get("IMAGE_VARIANT", "")
    want_sha = plan_sha256()
    ck = CFG["checkpoints"][model]
    lib = CFG["libero"]
    seg = cell["segments"][0]
    mp = os.path.join(folder, "run_meta.json")
    if not os.path.exists(mp):
        return ["run_meta.json missing"], notes
    m = json.load(open(mp))
    if m.get("suite") != SUITE:
        problems.append(f"suite {m.get('suite')!r}")
    if m.get("cpu") != CFG["required_cpu"]:
        problems.append(f"host CPU {m.get('cpu')!r}")
    if m.get("gpu") != CFG["required_gpu"]:
        problems.append(f"GPU {m.get('gpu')!r}")
    if m.get("gpu_driver") != batch_driver:
        problems.append(f"GPU driver {m.get('gpu_driver')!r}, the batch ran on {batch_driver!r}")
    for k, v in VERSIONS.items():
        if (m.get("versions") or {}).get(k) != v:
            problems.append(f"{k} {(m.get('versions') or {}).get(k)} instead of {v}")
    ipl = m.get("image_pipeline", {})
    want = {"image_variant": variant or "none", "jpeg_roundtrip": env.get("JPEG_ROUNDTRIP", "on"), "center_crop": "True",
            "jpeg_quality": 94 if variant == "jpeg_q94" else 95, "render_resolution": 256,
            "resize_method": "bilinear" if variant == "bilinear" else "lanczos3"}
    if variant == "noise":
        want["noise_seed"] = int(env["NOISE_SEED"])
        want["noise_key_first"] = f"noise-control|suite={SUITE}|seed={int(env['NOISE_SEED'])}|task=0|state=0|call=0"
    for k, v in want.items():
        if ipl.get(k) != v:
            problems.append(f"image_pipeline {k} = {ipl.get(k)!r}, the plan has {v!r}")
    argv, exp = m.get("argv", []), expected_argv(seg)
    if not (len(argv) == len(exp) and all(a == e or e == "{OUT}" for a, e in zip(argv, exp))):
        problems.append(f"command {argv} is not the plan's {exp}")
    if model == "oft" and m.get("init_offset") != 0:
        problems.append(f"init_offset {m.get('init_offset')}")
    if m.get("checkpoint") != ck["repo"]:
        problems.append(f"checkpoint {m.get('checkpoint')!r}")
    if not str(m.get("checkpoint_snapshot", "")).rstrip("/").endswith(ck["revision"]):
        problems.append(f"checkpoint snapshot {m.get('checkpoint_snapshot')!r} is not revision {ck['revision']}")
    if m.get("libero_package") != lib["package"]:
        problems.append(f"LIBERO package {m.get('libero_package')!r}, the plan needs {lib['package']!r}")
    tex = m.get("textures") or {}
    files = tex.get("files") or {}
    if tex.get("srgb_tagged_files") != 0 or any((files.get(r) or {}).get("sha1") != s for r, s in lib["textures_sha1"].items()):
        problems.append("textures are not the training-look files of the plan")
    sha = m.get("code_sha256", {})
    names = ["image_pipeline.py", CFG["runner"][model], "episode_logging.py"] + (["per_camera_textures.py"] if model == "oft" else [])
    for f in names:
        if sha.get(f) != want_sha.get(f):
            problems.append(f"{f} that ran is not the file of second_suite/code_sha256.txt")
    ev = CFG["eval_code"][model]
    if m.get(ev["field"]) != ev["commit"]:
        problems.append(f"evaluation code at {m.get(ev['field'])!r}, the plan needs {ev['commit']}")
    if model == "oft":
        ct = m.get("camera_textures") or {}
        looks = {k: v.get("look") for k, v in ct.items() if isinstance(v, dict)}
        if ("error" in ct or set(looks) != {"agentview", "robot0_eye_in_hand"}
                or any(v != "training" for v in looks.values())):
            problems.append(f"camera texture looks {looks or ct}, the plan needs the training look on both cameras")
    logs = glob.glob(os.path.join(folder, "EVAL-*.txt")) + glob.glob(os.path.join(folder, "experiments", "logs", "EVAL-*.txt"))
    if len(logs) != 1:
        problems.append(f"{len(logs)} evaluation logs instead of 1")
    else:
        txt = open(logs[0]).read()
        errors = len(re.findall(r"Caught exception|Episode error", txt))
        ends = len(re.findall(r"Success: (?:True|False)", txt))
        if errors:
            problems.append(f"{errors} episodes ended with an exception in the evaluation log")
        if ends != N:
            problems.append(f"{ends} finished episodes in the evaluation log instead of {N}")
    notes.append(f"GPU driver {m.get('gpu_driver')}")
    return problems, notes


def validate_all(res):
    """Validity of every cell (PLAN.md section 5). Uses no outcome: hashes, metadata, logs and episode counts only."""
    rows_of, out = {}, {}
    for cell in CFG["cells"]:
        path = os.path.join(res, cell["name"], "episodes.jsonl")
        if os.path.exists(path):
            rows = load_rows(path)
            if set(rows) == set(KEYS) and sum(1 for _ in open(path)) == N:
                rows_of[cell["name"]] = rows
    drivers = []
    for cell in CFG["cells"]:
        mp = os.path.join(res, cell["name"], "run_meta.json")
        if os.path.exists(mp):
            drivers.append(json.load(open(mp)).get("gpu_driver"))
    batch_driver = majority(drivers)
    init_major = {k: majority([r[k]["init_state_sha1"] for r in rows_of.values()]) for k in KEYS}
    for cell in CFG["cells"]:
        name, model, folder = cell["name"], cell["model"], os.path.join(res, cell["name"])
        problems, notes = [], []
        if not os.path.exists(os.path.join(folder, "episodes.jsonl")):
            out[name] = (["episodes.jsonl missing"], notes)
            continue
        if name not in rows_of:
            out[name] = (["not the 500 (task, initial state) pairs, each once"], notes)
            continue
        rows = rows_of[name]
        same_model = [rows_of[c["name"]] for c in CFG["cells"] if c["model"] == model and c["name"] in rows_of]
        if any(rows[k].get("suite") != SUITE for k in KEYS):
            problems.append("suite of some episodes is not libero_object")
        if any(rows[k]["init_state_sha1"] != init_major[k] for k in KEYS):
            problems.append("initial-state hash differs from the other cells in some pairs")
        fix_major = {k: majority([r[k]["fixtures"] for r in same_model]) for k in KEYS}
        if any(rows[k]["fixtures"] != fix_major[k] for k in KEYS):
            problems.append("fixture placement differs from the other cells of the model in some pairs")
        cams = POLICY_CAMERAS[model]
        frame_major = {k: majority([{c: r[k]["frame_sha1"].get(c) for c in cams} for r in same_model]) for k in KEYS}
        differ = sum(frame_major[k] is None or any(rows[k]["frame_sha1"].get(c) != frame_major[k][c] for c in cams)
                      for k in KEYS)
        if differ > MAX_FRAME_DIFFER:
            problems.append(f"first frame of the policy cameras differs from the other cells of the model in {differ} "
                            f"pairs (at most {MAX_FRAME_DIFFER}): the stack renders differently, stop and compare the stacks")
        else:
            notes.append(f"first frame differs from the majority in {differ} of 500 pairs")
        if model == "openvla7b" and any(rows[k].get("env_seed") != 0 for k in KEYS):
            problems.append("env_seed is not 0 in some episodes")
        longest = CFG["num_steps_wait"] + CFG["max_steps"]
        if any(not isinstance(rows[k].get("env_steps"), int) or rows[k]["env_steps"] > longest for k in KEYS):
            problems.append(f"some episodes have no step count or more than {longest} environment steps")
        p, n = meta_problems(cell, folder, batch_driver)
        problems += p
        notes += n
        cj = os.path.join(folder, "cell.json")
        if not os.path.exists(cj):
            problems.append("cell.json missing")
        else:
            c = json.load(open(cj))
            if c.get("rc") != 0 or c.get("episodes") != N or any(s.get("rc") != 0 for s in c.get("segments", [])):
                problems.append(f"exit code {c.get('rc')}, {c.get('episodes')} episodes in cell.json")
        problems += applied_problems(cell, rows)
        out[name] = (problems, notes)
    return out, rows_of, batch_driver


# ------------------------------------------------------------------ reading of one model
def read_model(model, succ, rows_of, valid, budget_spent, ref_check=None):
    """Readings of PLAN.md section 4 for one model. Returns a dict; 'status' is many, few, not estimable or not read."""
    need = ["reference", "rerun"] + STEPS
    missing = [cell_name(model, k) for k in need if not valid.get(cell_name(model, k))]
    shams = [cell_name(model, s) for s in SHAMS if valid.get(cell_name(model, s))]
    if missing or len(shams) < (2 if budget_spent else 3):
        return {"status": "not read", "reason": "cells",
                "missing_or_invalid": missing + [cell_name(model, s) for s in SHAMS if cell_name(model, s) not in shams]}
    if ref_check is not None and not ref_check["inside"]:   # the stack does not reproduce the checkpoint
        return {"status": "not read", "reason": "reference", "reference_success": ref_check["successes"],
                "band": ref_check["band"], "missing_or_invalid": []}
    ref = succ[cell_name(model, "reference")]
    flips = {k: int((succ[cell_name(model, k)] != ref).sum()) for k in ["rerun"] + STEPS}
    F, J, B = flips["rerun"], flips["jpeg_off"], flips["bilinear"]
    C = (J + B) / 2
    D = C - F
    sham_flips = [int((succ[n] != ref).sum()) for n in shams]
    k, total = len(shams), sum(sham_flips)
    out = dict(floor=F, jpeg_off=J, bilinear=B, comparator=C, excess=D, cells=shams, sham_flips=sham_flips,
               total_flips=total, fallback=len(shams) < 3, reference_success=int(ref.sum()), floor_high=False)
    if J + B - 2 * F < 2 * MIN_EXCESS:                     # D < 10
        out.update(status="not estimable")
        return out
    out["floor_high"] = bool(8 * F > J + B)                # the floor caveat applies only to an estimated ratio
    r = sca.ratio(sham_flips, [J, B], F)
    many = 4 * total >= k * (2 * F + J + B)                 # exactly R >= 1/2, in integers
    lo, hi, undefined = sca.boot_ratio(ref, [succ[n] for n in shams], [succ[cell_name(model, s)] for s in STEPS],
                                       succ[cell_name(model, "rerun")])
    rr = succ[cell_name(model, "rerun")]
    r_vs_rerun_ref = sca.ratio([int((succ[n] != rr).sum()) for n in shams],
                               [int((succ[cell_name(model, s)] != rr).sum()) for s in STEPS], F)
    out.update(status="many" if many else "few", ratio=float(r), ratio_ci=[lo, hi], ratio_undefined_draws=undefined,
               total_needed=math.ceil(k * (F + CUTOFF * D) - 1e-9), close_to_cutoff=bool(lo <= CUTOFF <= hi),
               ratio_vs_rerun_as_reference=float(r_vs_rerun_ref))
    return out


# ------------------------------------------------------------------ writing branch
def spatial_readings():
    path = os.path.join(REPO, "results", "controls", "summary.json")
    if not os.path.exists(path):
        return {}
    s = json.load(open(path))["readings"]
    return {m: {"ratio": s[m]["ratio"], "ci": s[m]["ratio_ci"], "reading": s[m]["reading"]} for m in MODELS if m in s}


def branch_of(readings):
    """PLAN.md section 4: the branch from the models with a reading (many or few)."""
    st = {m: readings[m]["status"] for m in MODELS}
    readable = [m for m in MODELS if st[m] in ("many", "few")]
    if not readable:
        return "not answered"
    kinds = {st[m] for m in readable}
    if len(kinds) == 2:
        return "the two policies differ"
    return "repeats" if kinds == {"many"} else "does not repeat"


def pct(x):
    return f"{100 * x:.0f}%"


def join_and(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


TITLE = {"spatial": "Outcome Fragility of Two OpenVLA Policies Under Small Evaluation Image Changes in LIBERO-Spatial",
         "both": "Outcome Fragility of Two OpenVLA Policies Under Small Evaluation Image Changes in LIBERO-Spatial and "
                 "LIBERO-Object",
         "7b": "Outcome Fragility of OpenVLA-7B Under Small Evaluation Image Changes in LIBERO-Spatial and LIBERO-Object"}
ABSTRACT = {
    "many": "On LIBERO-Object, with every cell run anew, a meaningless change of the same size flips {range} {P} episodes, "
            "{R} of the steps' flips above an identical-rerun floor of {F}.",
    "few": "On LIBERO-Object, with every cell run anew, the same meaningless changes flip {range} {P} episodes, only {R} "
           "of the steps' flips above an identical-rerun floor of {F}.",
    "not estimable": "On LIBERO-Object the image steps flip too few {P} episodes above an identical-rerun floor of {F} "
                     "to estimate the ratio.",
    "not read": "On LIBERO-Object {P} could not be read within the budget.",
    "not read (reference)": "On LIBERO-Object the reference cell of {P} lies outside the band around its published "
                            "success rate, so {P} is not read."}
ABSTRACT_END = {
    "repeats": "The finding therefore holds on a second suite{for_ps}.",
    "does not repeat": "The finding therefore does not carry over to a second suite{for_ps}: there, most of the steps' "
                       "flips above the floor are specific to the steps.",
    "the two policies differ": "The finding therefore holds on a second suite for {P_many} and not for {P_few}.",
    "not answered": "The second suite therefore neither supports nor contradicts the LIBERO-Spatial finding; its counts "
                    "are reported."}
RESULTS_LEAD = ("On LIBERO-Object (10 tasks x 50 stored initial states, the per-suite checkpoints of both policies, the "
                "same hardware and software as on LIBERO-Spatial, every cell run anew in one batch):")
RESULTS = {
    "counts": "For {P}, the identical rerun flips {F} of 500 episodes, JPEG off and bilinear flip {J} and {B}, and the "
              "sham cells flip {shams}.",
    "many": "The shams flip {R} of the steps' flips above the rerun floor (bootstrap 95% interval {lo} to {hi}), against "
            "{Rs} on LIBERO-Spatial: at least half, {as_spatial}.",
    "few": "The shams flip {R} of the steps' flips above the rerun floor (bootstrap 95% interval {lo} to {hi}), against "
           "{Rs} on LIBERO-Spatial: less than half, so on LIBERO-Object most of the steps' flips above the floor are "
           "specific to the steps.",
    "not estimable": "Its image steps flip {C} episodes on average against {F} for the rerun, fewer than 10 above the "
                     "floor, so its ratio is not estimated ({P} succeeds in {ref} of 500 reference episodes).",
    "not read": "The cells {cells} of {P} on LIBERO-Object did not complete validly within the budget, so {P} is not "
                "read on that suite.",
    "not read (reference)": "The reference cell of {P} succeeds in {ref} of 500 LIBERO-Object episodes, outside the "
                            "band of 5 points around the {pub} published for its checkpoint, so {P} is not read on that "
                            "suite.",
    "spatial rule": "Under the estimability rule of the LIBERO-Object plan, the LIBERO-Spatial ratio of OpenVLA-OFT, "
                    "whose steps flip 8.5 episodes on average against 0 for its rerun, would count as not estimable; "
                    "its registered reading (R = 0.63, many flips, close to the cutoff) is kept.",
    "close": "The interval contains one half, so this reading is close to the cutoff.",
    "floor": "An identical rerun already flips {F} of 500 {P} episodes, more than a quarter of the steps' mean of {C}; "
             "the ratio is computed above this floor.",
    "fallback": "Only {n} of the three sham cells of {P} are valid within the budget, and the reading uses them."}
DISCUSSION = {
    "repeats": "The same reading on two suites with different scenes and tasks makes it unlikely that the "
               "fragility{of_ps} belongs to one set of scenes.",
    "does not repeat": "Whether a meaningless change flips as many episodes as a real step depends on the suite. The "
                       "recommendation to measure the floor with a meaningless change of the size of the change being "
                       "compared stands, but the size of that floor cannot be carried from one suite to another.",
    "the two policies differ": "Whether a meaningless change flips as many episodes as a real step depends on the policy "
                               "as well as the suite: on LIBERO-Object it does for {P_many} and not for {P_few}. The "
                               "recommendation to measure the floor with a meaningless change of the size of the change "
                               "being compared stands for both.",
    "not answered": None}
CONCLUSION = {
    "repeats": "... on two LIBERO suites, a meaningless change of about one intensity level flips at least half as many "
               "{Ps} episodes above an identical-rerun floor as the image steps of the evaluator.",
    "does not repeat": "... on LIBERO-Spatial; on LIBERO-Object a meaningless change of the same size flips less than "
                       "half as many {Ps} episodes above the floor as the steps, so most of their flips there are "
                       "specific to the steps.",
    "the two policies differ": "... on both suites for {P_many}, and on LIBERO-Spatial only for {P_few}.",
    "not answered": None}
LIMITATIONS = "Two suites of one benchmark, with one fine-tuned checkpoint per suite and policy."
METHODS = {
    "textures": "LIBERO-Object renders with the training-look textures: with the textures as shipped, MuJoCo 3.3.3 and "
                "later render its scenes about 26% darker than the images the training data was rendered from, and "
                "OpenVLA-7B falls from the published 88.4% to about 69%.",
    "spatial": "LIBERO-Spatial keeps the shipped textures: there the tag changes under 0.3% of the pixels, and the "
               "registered reference cells reproduce the published rates (OpenVLA-7B 425 of 500, 85.0%, against 84.7%; "
               "OpenVLA-OFT 495 of 500, 99.0%, against 97.6%).",
    "check": "Before any LIBERO-Object outcome was read, the reference cell of each policy had to lie within 5 points "
             "of the success rate published for its checkpoint: {checks}."}
CHECK_ITEM = {"inside": "{P} {ref} of 500 against {pub}",
              "outside": "{P} {ref} of 500 against {pub}, outside the band",
              "missing": "{P} without a valid reference cell"}


def writing_text(readings, branch, spatial, ref_check):
    """The sentences of PLAN.md section 6 for this branch, filled with the numbers of this reading."""
    st = {m: readings[m]["status"] for m in MODELS}
    readable = [m for m in MODELS if st[m] in ("many", "few")]
    many = [NAME[m] for m in readable if st[m] == "many"]
    few = [NAME[m] for m in readable if st[m] == "few"]
    one = "" if len(readable) == len(MODELS) else NAME[readable[0]] if readable else ""
    fill = dict(for_ps=f" for {one}" if one else "", of_ps=f" of {one}" if one else "",
                P_many=join_and(many) if many else "", P_few=join_and(few) if few else "",
                Ps=join_and(NAME[m] for m in readable) if readable else "")
    if st["openvla7b"] == "many":
        title = TITLE["both"] if st["oft"] == "many" else TITLE["7b"]
    else:
        title = TITLE["spatial"]
    abstract, results = [], [RESULTS_LEAD]
    for m in MODELS:
        r, P = readings[m], NAME[m]
        if r["status"] == "not read" and r["reason"] == "reference":
            abstract.append(ABSTRACT["not read (reference)"].format(P=P))
            results.append(RESULTS["not read (reference)"].format(P=P, ref=r["reference_success"],
                                                                  pub=f"{100 * PUBLISHED[m]:.1f}%"))
            continue
        if r["status"] == "not read":
            abstract.append(ABSTRACT["not read"].format(P=P))
            results.append(RESULTS["not read"].format(P=P, cells=join_and(f"`{c}`" for c in r["missing_or_invalid"])))
            continue
        flips = dict(zip(r["cells"], r["sham_flips"]))
        lo_s, hi_s = min(r["sham_flips"]), max(r["sham_flips"])
        v = dict(P=P, F=r["floor"], J=r["jpeg_off"], B=r["bilinear"], C=f"{r['comparator']:g}", ref=r["reference_success"],
                 n=len(r["cells"]), range=f"{lo_s} to {hi_s}" if lo_s != hi_s else f"{lo_s}",
                 shams=join_and(f"{flips[c]} ({SHAM_LABEL[c.split('_object_')[1]]})" for c in r["cells"]))
        if r["status"] in ("many", "few"):
            sp = spatial.get(m, {})
            v.update(R=pct(r["ratio"]), lo=pct(r["ratio_ci"][0]), hi=pct(r["ratio_ci"][1]),
                     Rs=pct(sp["ratio"]) if sp else "the registered ratio",
                     as_spatial="as on LIBERO-Spatial" if sp.get("reading") == "many" else "unlike on LIBERO-Spatial")
        abstract.append(ABSTRACT[r["status"]].format(**v))
        results.append(RESULTS["counts"].format(**v))
        results.append(RESULTS[r["status"]].format(**v))
        if r.get("close_to_cutoff"):
            results.append(RESULTS["close"])
        if r.get("floor_high"):
            results.append(RESULTS["floor"].format(**v))
        if r.get("fallback"):
            results.append(RESULTS["fallback"].format(**v))
    abstract.append(ABSTRACT_END[branch].format(**fill))
    results.append(RESULTS["spatial rule"])
    discussion = DISCUSSION[branch].format(**fill) if DISCUSSION[branch] else None
    conclusion = CONCLUSION[branch].format(**fill) if CONCLUSION[branch] else None
    items = []
    for m in MODELS:
        c = ref_check.get(m)
        kind = "missing" if c is None else "inside" if c["inside"] else "outside"
        items.append(CHECK_ITEM[kind].format(P=NAME[m], ref=c["successes"] if c else "",
                                             pub=f"{100 * PUBLISHED[m]:.1f}%"))
    methods = [METHODS["textures"], METHODS["spatial"], METHODS["check"].format(checks=join_and(items))]
    return {"branch": branch, "title": title, "methods": methods, "abstract": abstract, "results": results,
            "discussion": discussion, "conclusion": conclusion, "limitations": LIMITATIONS}


# ------------------------------------------------------------------ main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(REPO, "results", "second_suite"))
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
    validity, rows_of, batch_driver = validate_all(a.results)
    valid = {n: not p for n, (p, _) in validity.items()}
    out = {"batch_gpu_driver": batch_driver, "cells": {n: {"valid": valid[n], "problems": p, "notes": nt}
                                                       for n, (p, nt) in validity.items()}, "readings": {}}

    def finish(rc):
        print("\n".join(lines))
        if a.json:
            with open(a.json, "w") as f:
                json.dump(out, f, indent=2, default=float)
        return rc

    say("# LIBERO-Object: validity and pre-registered reading\n")
    say("Produced by `python second_suite/analysis.py` (pre-registered in `second_suite/PLAN.md`).\n")
    say(f"## Validity of every cell (batch GPU driver {batch_driver})\n")
    for n, (p, nt) in validity.items():
        say(f"- `{n}`: {'valid' if not p else 'INVALID'}" + ("" if not p else ": " + "; ".join(p))
            + ("" if not nt else " (" + "; ".join(nt) + ")"))
    say("")
    ref_check = {}
    for m in MODELS:
        n = cell_name(m, "reference")
        if valid.get(n):
            k = int(success(rows_of[n]).sum())
            lo, hi = reference_band(m)
            ref_check[m] = {"successes": k, "band": [lo, hi], "inside": lo <= k <= hi}
    out["reference_check"] = {m: {"band": v["band"], "inside": v["inside"]} for m, v in ref_check.items()}
    say("Reference check (PLAN.md section 5): " + "; ".join(
        f"{NAME[m]} reference {'inside' if v['inside'] else 'OUTSIDE'} its band, {v['band'][0]} to {v['band'][1]} "
        f"of 500 around the published {100 * PUBLISHED[m]:.1f}%" if (v := ref_check.get(m)) else
        f"{NAME[m]} reference not valid, not checked" for m in MODELS) + ".\n")
    refs_ok = all(m in ref_check and ref_check[m]["inside"] for m in MODELS)
    if a.validity_only:
        return finish(0 if all(valid.values()) and refs_ok else 1)
    if not all(valid.values()) and not a.budget_spent:
        say("Some cells are missing or invalid, so no outcome is computed: run them again (RUN_GUIDE.md, step 6), or, "
            "once the budget is spent, read with `--budget-spent` (PLAN.md section 5).")
        return finish(1)
    outside = [m for m in MODELS if m in ref_check and not ref_check[m]["inside"]]
    if outside and not a.budget_spent:
        say("No outcome is computed: " + "; ".join(
            f"the reference of {NAME[m]} succeeds in {ref_check[m]['successes']} of 500, outside {ref_check[m]['band'][0]} "
            f"to {ref_check[m]['band'][1]}" for m in outside) + ". Compare the stacks (PLAN.md section 5); once the "
            "budget is spent, `--budget-spent` reads the other policy and reports this one as not read.")
        return finish(1)
    succ = {n: success(rows_of[n]) for n in rows_of if valid[n]}
    rc = 0 if all(valid.values()) else 1
    say("## Per model\n")
    say("Flips: pairs whose outcome differs from the model's LIBERO-Object reference cell. F: flips of the identical "
        "rerun; C: mean flips of JPEG off and bilinear; S: mean flips of the sham cells; R = (S - F) / (C - F), "
        f"estimated only when C - F >= {MIN_EXCESS}, read as many flips when R >= {CUTOFF}.\n")
    for m in MODELS:
        r = read_model(m, succ, rows_of, valid, a.budget_spent, ref_check.get(m))
        out["readings"][m] = r
        say(f"### {NAME[m]}\n")
        if r["status"] == "not read" and r["reason"] == "reference":
            say(f"Not read: the reference succeeds in {r['reference_success']} of 500, outside {r['band'][0]} to "
                f"{r['band'][1]}.\n")
            rc = 1
            continue
        if r["status"] == "not read":
            say(f"Not read: missing or invalid {', '.join(r['missing_or_invalid'])}.\n")
            rc = 1
            continue
        ref = succ[cell_name(m, "reference")]
        rr = succ[cell_name(m, "rerun")]
        say(f"Reference: {int(ref.sum())}/500.\n")
        say("| Cell | Success | Lost / gained | Flips | Difference, points (95% CI) | McNemar p | Band, points | Inside band |")
        say("|---|---|---|---|---|---|---|---|")
        stats = {}
        for kind in ["rerun"] + STEPS + SHAMS:
            n = cell_name(m, kind)
            if n not in succ:
                continue
            s_ = sca.compare(ref, succ[n])
            stats[n] = s_
            out["cells"][n].update({k: v for k, v in s_.items()})
            say(f"| `{n}` | {s_['k']}/500 | {s_['lost']} / {s_['gained']} | {s_['flips']} | {s_['diff']:+.1f} "
                f"[{s_['lo']:+.1f}, {s_['hi']:+.1f}] | {s_['p']:.3g} | ±{s_['band']:.1f} | "
                f"{'yes' if s_['inside_band'] else 'no'} |")
        say("")
        line = (f"F = {r['floor']}, JPEG off {r['jpeg_off']}, bilinear {r['bilinear']}, C = {r['comparator']:g}, "
                f"C - F = {r['excess']:g}; sham flips {r['sham_flips']} (total {r['total_flips']}).")
        if r["status"] == "not estimable":
            line += f" **Not estimable** (C - F < {MIN_EXCESS}): only the flip counts are reported."
        else:
            lo, hi = r["ratio_ci"]
            line += (f" R = {r['ratio']:.2f} (bootstrap 95% interval {lo:.2f} to {hi:.2f}, descriptive; many from a total "
                     f"of {r['total_needed']}): **{r['status']} flips**"
                     + (" (close to the cutoff: the interval contains it)" if r["close_to_cutoff"] else "")
                     + f". With the rerun as the reference: {r['ratio_vs_rerun_as_reference']:.2f}.")
            if r["floor_high"]:
                line += " Floor caveat: F > C / 4."
        if r["fallback"]:
            line += " Read with the valid sham cells only (budget spent)."
        say(line)
        # also reported, without changing any reading (PLAN.md section 7)
        pool_m = np.vstack([ref] + [succ[cell_name(m, s)] for s in STEPS])
        pool = pool_m.min(0) != pool_m.max(0)
        st_ref = steps(rows_of[cell_name(m, "reference")])
        per_cell = {}
        for n in r["cells"]:
            f_ref = succ[n] != ref
            both = (ref == 1) & (succ[n] == 1)
            per_cell[n] = {"flips_vs_rerun": int((succ[n] != rr).sum()),
                           "share_of_flips_in_pool": float((f_ref & pool).sum() / max(int(f_ref.sum()), 1)),
                           "same_success_step_share": (float((steps(rows_of[n])[both] == st_ref[both]).mean())
                                                       if both.any() else float("nan")),
                           "flips_per_task": stats[n]["flips_per_task"], "inside_band": stats[n]["inside_band"]}
        extra = {"pool_episodes": int(pool.sum()), "pool_share_of_episodes": float(pool.mean()), "per_sham_cell": per_cell}
        n1, n2 = cell_name(m, "sham_noise_seed1"), cell_name(m, "sham_noise_seed2")
        if n1 in succ and n2 in succ:
            extra["noise1_vs_noise2_flips"] = int((succ[n1] != succ[n2]).sum())
        out["readings"][m]["also_reported"] = extra
        say(f"\nAlso reported: fragile pool (reference, JPEG off, bilinear disagree) {extra['pool_episodes']} episodes "
            f"({100 * extra['pool_share_of_episodes']:.0f}% of the pairs)"
            + (f"; noise draw 1 against draw 2: {extra['noise1_vs_noise2_flips']} flips" if "noise1_vs_noise2_flips" in extra else "")
            + ".")
        for n, v in per_cell.items():
            say(f"- `{n}`: {v['flips_vs_rerun']} flips against the rerun; {100 * v['share_of_flips_in_pool']:.0f}% of its "
                f"flips in the fragile pool; same success step as the reference in "
                f"{100 * v['same_success_step_share']:.0f}% of the episodes both solve; flips per task "
                f"{v['flips_per_task']}; net change {'inside' if v['inside_band'] else 'outside'} the band.")
        say("")
    branch = branch_of(out["readings"])
    spatial = spatial_readings()
    out["readings"]["branch"] = branch
    out["readings"]["spatial"] = spatial
    text = writing_text(out["readings"], branch, spatial, ref_check)
    out["writing"] = text
    say(f"## Writing branch: {branch} (PLAN.md section 6)\n")
    if spatial:
        say("LIBERO-Spatial, as registered: " + "; ".join(
            f"{NAME[m]} R = {v['ratio']:.2f} [{v['ci'][0]:.2f}, {v['ci'][1]:.2f}], {v['reading']} flips"
            for m, v in spatial.items()) + ".\n")
    say(f"- **Title:** {text['title']}")
    say("- **Methods:** " + " ".join(text["methods"]))
    say("- **Abstract**, after the LIBERO-Spatial sham sentence: " + " ".join(text["abstract"]))
    say("- **Results**, paragraph \"Second suite\": " + " ".join(text["results"]))
    say("- **Discussion:** " + (text["discussion"] or "no sentence for this branch."))
    say("- **Conclusion:** " + (text["conclusion"] or "unchanged."))
    say(f"- **Limitations:** {text['limitations']}")
    return finish(rc)


if __name__ == "__main__":
    sys.exit(main())
