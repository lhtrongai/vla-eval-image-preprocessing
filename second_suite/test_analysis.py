"""Tests of second_suite/analysis.py on made-up cells (no real outcome is used or read).

Builds fake result folders that look like the runs of second_suite/cells.json (episodes, run metadata, evaluation logs,
cell records), with flips placed by hand, and checks the validity rules, that no outcome is computed while a cell is
missing or invalid, the reading rule, the boundaries of the rule, the estimability rule, the branch, the sentences of
section 6 of the plan for each branch, the fallback when the budget is spent, and the stop when a file of the plan
differs from second_suite/code_sha256.txt.
Usage: python second_suite/test_analysis.py      (numpy only; prints OK at the end)
"""
import contextlib
import copy
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analysis as an  # noqa: E402

CFG = an.CFG
KEYS = an.KEYS
DRIVER = "595.112.07"


def base_success(seed, rate):
    rng = np.random.default_rng(seed)
    return (rng.random(len(KEYS)) < rate).astype(int)


def flip(vec, idx):
    out = vec.copy()
    out[list(idx)] = 1 - out[list(idx)]
    return out


def write_cell(root, cell, succ, broken=None):
    """One fake cell folder. `broken` names one validity problem to plant."""
    broken = broken or set()
    model, env = cell["model"], cell["env"]
    variant = env.get("IMAGE_VARIANT", "")
    folder = os.path.join(root, cell["name"])
    os.makedirs(folder)
    rows = []
    for j, (t, i) in enumerate(KEYS):
        s = bool(succ[j])
        steps = 10 + 100 + (t * 7 + i) % 90 if s else 10 + CFG["max_steps"]
        q = steps - 10
        r = {"suite": CFG["suite"], "task_id": t, "episode_idx": i, "init_state_sha1": f"init-{t}-{i}", "success": s,
             "env_steps": steps, "fixtures": {}, "frame_sha1": {"agentview_image": f"a-{t}-{i}",
                                                                "robot0_eye_in_hand_image": f"w-{t}-{i}"}}
        if "frames" in broken and j < 6:
            r["frame_sha1"]["agentview_image"] = f"other-{t}-{i}"
        if "frames_all" in broken:
            r["frame_sha1"]["agentview_image"] = f"other-{t}-{i}"
        if model == "openvla7b":
            r["env_seed"] = 0
            r["jpeg_input_mad"] = 1.3
            if variant in ("bilinear", "jpeg_q94"):
                r["variant_input_mad"] = 0.9
            if variant == "noise":
                r["noise_calls"], r["noise_first_mad"] = q, 1.0
        else:
            r["initial_state"] = i
            r["init_offset"] = 0
            r["jpeg_input_mad"] = {"full_image": 1.3, "wrist_image": 1.2}
            if variant in ("bilinear", "jpeg_q94"):
                r["variant_input_mad"] = {"full_image": 0.9, "wrist_image": 0.8}
            if variant == "noise":
                r["noise_calls"] = 2 * math.ceil(q / 8)
                r["noise_first_mad"] = {"full_image": 1.0, "wrist_image": 1.0}
        if "noise" in broken and variant == "noise" and j == 0:
            r["noise_calls"] = 0
        if "long_episode" in broken and j == 0:
            r["env_steps"] = 10 + CFG["max_steps"] + 1
        rows.append(r)
    if "missing_episode" in broken:
        rows = rows[:-1]
    with open(os.path.join(folder, "episodes.jsonl"), "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    ck = CFG["checkpoints"][model]
    sha = an.plan_sha256()
    names = ["image_pipeline.py", CFG["runner"][model], "episode_logging.py"] + (["per_camera_textures.py"] if model == "oft" else [])
    ipl = {"jpeg_roundtrip": env.get("JPEG_ROUNDTRIP", "on"), "center_crop": "True", "save_policy_inputs": True,
           "resize_method": "bilinear" if variant == "bilinear" else "lanczos3", "render_resolution": 256,
           "image_variant": variant or "none", "jpeg_quality": 94 if variant == "jpeg_q94" else 95}
    if variant == "noise":
        seed = int(env["NOISE_SEED"])
        ipl.update(noise_seed=seed, noise="...",
                   noise_key_first=(f"noise-control|seed={seed}|task=0|state=0|call=0" if "key" in broken else
                                    f"noise-control|suite={CFG['suite']}|seed={seed}|task=0|state=0|call=0"))
    meta = {"argv": [a.replace("{OUT}", folder) for a in cell["segments"][0]["argv"]], "suite": CFG["suite"],
            "checkpoint": ck["repo"], "image_pipeline": ipl,
            "versions": dict(an.VERSIONS, gymnasium=None),
            "libero_package": "/workspace/LIBERO/libero/libero" if "textures" in broken else CFG["libero"]["package"],
            "textures": {"files": {r: {"sha1": s, "srgb_tag": False} for r, s in CFG["libero"]["textures_sha1"].items()},
                         "srgb_tagged_files": 0},
            "code_sha256": {n: sha[n] for n in names},
            "gpu": CFG["required_gpu"], "gpu_driver": "595.999.99" if "driver" in broken else DRIVER,
            "cpu": "AMD EPYC 7443 24-Core Processor" if "cpu" in broken else CFG["required_cpu"],
            "checkpoint_snapshot": f"/workspace/hf_cache/hub/x/snapshots/{'0' * 40 if 'revision' in broken else ck['revision']}"}
    ev = CFG["eval_code"][model]
    meta[ev["field"]] = "0" * 40 if "commit" in broken else ev["commit"]
    if model == "oft":
        meta["init_offset"] = 0
        meta["camera_textures"] = {"agentview": {"look": "training"}, "robot0_eye_in_hand": {"look": "training"}}
        if "one_camera" in broken:
            del meta["camera_textures"]["robot0_eye_in_hand"]
    with open(os.path.join(folder, "run_meta.json"), "w") as f:
        json.dump(meta, f)
    logdir = os.path.join(folder, "experiments", "logs") if model == "openvla7b" else folder
    os.makedirs(logdir, exist_ok=True)
    with open(os.path.join(logdir, "EVAL-libero_object-openvla-2026_12_06-10_00_00.txt"), "w") as f:
        for j in range(len(rows)):
            f.write(f"Task: x\nSuccess: {bool(succ[j])}\n")
    with open(os.path.join(folder, "cell.json"), "w") as f:
        json.dump({"rc": 0, "episodes": len(rows), "segments": [{"rc": 0}]}, f)


def make_batch(root, outcomes, broken=None):
    """outcomes: {cell name: success vector}; broken: {cell name: set of planted problems}."""
    for cell in CFG["cells"]:
        if cell["name"] in outcomes:
            write_cell(root, cell, outcomes[cell["name"]], (broken or {}).get(cell["name"]))


def exact_success(seed, k):
    """A reference with exactly k successes, at random places."""
    ref = np.zeros(len(KEYS), dtype=int)
    ref[:k] = 1
    return np.random.default_rng(seed).permutation(ref)


def scenario(f7, fo, shams7, shamso, rate7=0.88, rateo=0.98, seed=0):
    """Outcomes with given flip counts: f = (rerun, jpeg_off, bilinear), shams = (noise1, noise2, q94). A rate that is
    an integer is the exact number of reference successes."""
    out = {}
    for model, f, shams, rate in (("openvla7b", f7, shams7, rate7), ("oft", fo, shamso, rateo)):
        s_ = seed + (1 if model == "oft" else 0)
        ref = exact_success(s_, rate) if isinstance(rate, int) else base_success(s_, rate)
        rng = np.random.default_rng(seed + 10 + (1 if model == "oft" else 0))
        out[f"{model}_object_reference"] = ref
        for kind, n in zip(["rerun", "jpeg_off", "bilinear"] + an.SHAMS, list(f) + list(shams)):
            out[f"{model}_object_{kind}"] = flip(ref, rng.choice(len(KEYS), size=n, replace=False))
    return out


def run(outcomes, broken=None, args=()):
    root = tempfile.mkdtemp()
    try:
        make_batch(root, outcomes, broken)
        js = os.path.join(root, "out.json")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = an.main(["--results", root, "--json", js] + list(args))
        return rc, json.load(open(js)), buf.getvalue()
    finally:
        shutil.rmtree(root)


def check(name, cond):
    assert cond, name
    print(f"ok  {name}")


def text_of(out):
    w = out.get("writing") or {}
    return " ".join([w.get("title", "")] + w.get("methods", []) + w.get("abstract", []) + w.get("results", [])
                    + [w.get("discussion") or "", w.get("conclusion") or ""])


def main():
    T0, T2, T7 = an.TITLE["spatial"], an.TITLE["both"], an.TITLE["7b"]
    # 1. Both models read many: the Spatial finding repeats; title with both suites and both policies.
    rc, out, txt = run(scenario((3, 78, 82), (0, 12, 10), (70, 76, 74), (9, 11, 10)))
    r7, ro = out["readings"]["openvla7b"], out["readings"]["oft"]
    check("all cells valid", rc == 0 and all(c["valid"] for c in out["cells"].values()))
    check("7B ratio = (S - F) / (C - F)", abs(r7["ratio"] - ((70 + 76 + 74) / 3 - 3) / (80 - 3)) < 1e-12)
    check("both many -> repeats", r7["status"] == "many" and ro["status"] == "many" and out["readings"]["branch"] == "repeats")
    w = out["writing"]
    check("repeats, both many: title names both suites and both policies", w["title"] == T2)
    check("abstract sentence of 7B filled as in the plan",
          "a meaningless change of the same size flips 70 to 76 OpenVLA-7B episodes, 91% of the steps' flips above an "
          "identical-rerun floor of 3." in " ".join(w["abstract"])
          and w["abstract"][-1] == "The finding therefore holds on a second suite.")
    check("results sentences filled as in the plan",
          "For OpenVLA-7B, the identical rerun flips 3 of 500 episodes, JPEG off and bilinear flip 78 and 82, and the sham "
          "cells flip 70 (noise draw 1), 76 (noise draw 2) and 74 (JPEG quality 94)." in w["results"]
          and any(x.startswith("The shams flip 91% of the steps' flips above the rerun floor") and x.endswith(
              "against 94% on LIBERO-Spatial: at least half, as on LIBERO-Spatial.") for x in w["results"]))
    check("the sentences are printed", w["title"] in txt and "## Writing branch: repeats" in txt)
    k7, ko = r7["reference_success"], ro["reference_success"]
    check("methods state the textures, LIBERO-Spatial and the reference check",
          w["methods"][0] == an.METHODS["textures"] and w["methods"][1] == an.METHODS["spatial"]
          and w["methods"][2] == "Before any LIBERO-Object outcome was read, the reference cell of each policy had to lie "
                                 f"within 5 points of the success rate published for its checkpoint: OpenVLA-7B {k7} of 500 "
                                 f"against 88.4% and OpenVLA-OFT {ko} of 500 against 98.4%."
          and w["results"][-1] == an.RESULTS["spatial rule"] and "R = 0.63" in w["results"][-1])
    # 2. Both few: does not repeat; title unchanged.
    rc, out, _ = run(scenario((3, 78, 82), (0, 12, 10), (15, 20, 18), (1, 2, 2)))
    check("both few -> does not repeat, title unchanged", out["readings"]["branch"] == "does not repeat"
          and out["writing"]["title"] == T0 and "less than half" in text_of(out))
    # 3. The two policies differ, both ways.
    rc, out, _ = run(scenario((3, 78, 82), (0, 12, 10), (70, 76, 74), (1, 2, 2)))
    check("7B many, OFT few -> the two policies differ, OpenVLA-7B title",
          out["readings"]["branch"] == "the two policies differ" and out["writing"]["title"] == T7
          and "on LIBERO-Object it does for OpenVLA-7B and not for OpenVLA-OFT" in out["writing"]["discussion"]
          and out["writing"]["conclusion"] == "... on both suites for OpenVLA-7B, and on LIBERO-Spatial only for OpenVLA-OFT.")
    rc, out, _ = run(scenario((3, 78, 82), (0, 12, 10), (15, 20, 18), (9, 11, 10)))
    check("7B few, OFT many -> the two policies differ, title unchanged",
          out["readings"]["branch"] == "the two policies differ" and out["writing"]["title"] == T0
          and out["writing"]["abstract"][-1] == "The finding therefore holds on a second suite for OpenVLA-OFT and not "
                                                "for OpenVLA-7B.")
    # 4. OFT near the ceiling: not estimable; the branch follows OpenVLA-7B alone.
    rc, out, txt = run(scenario((3, 78, 82), (1, 6, 7), (70, 76, 74), (5, 6, 4)))
    ro = out["readings"]["oft"]
    check("C - F = 5.5 < 10 -> not estimable", ro["status"] == "not estimable" and "ratio" not in ro)
    check("not estimable model leaves the branch to the other, OpenVLA-7B title",
          out["readings"]["branch"] == "repeats" and out["writing"]["title"] == T7
          and out["writing"]["abstract"][-1] == "The finding therefore holds on a second suite for OpenVLA-7B.")
    check("not estimable sentence states the counts and the reference success, no ratio",
          f"Its image steps flip 6.5 episodes on average against 1 for the rerun, fewer than 10 above the floor, so its "
          f"ratio is not estimated (OpenVLA-OFT succeeds in {ro['reference_success']} of 500 reference episodes)."
          in out["writing"]["results"] and "not estimated" in txt)
    # 4b. OpenVLA-7B without a reading, OpenVLA-OFT many: repeats for OpenVLA-OFT only, title unchanged.
    rc, out, _ = run(scenario((3, 8, 9), (0, 12, 10), (7, 8, 9), (9, 11, 10)))
    check("7B not estimable, OFT many -> repeats for OpenVLA-OFT, title unchanged",
          out["readings"]["openvla7b"]["status"] == "not estimable" and out["readings"]["branch"] == "repeats"
          and out["writing"]["title"] == T0
          and out["writing"]["abstract"][-1] == "The finding therefore holds on a second suite for OpenVLA-OFT."
          and "the fragility of OpenVLA-OFT belongs" in out["writing"]["discussion"])
    # 5. Exactly at the estimability threshold: J + B - 2F = 20 is estimable, 19 is not.
    rc, out, _ = run(scenario((3, 78, 82), (2, 12, 12), (70, 76, 74), (9, 8, 9)))
    check("C - F = 10 is estimable", out["readings"]["oft"]["status"] in ("many", "few"))
    rc, out, _ = run(scenario((3, 78, 82), (2, 12, 11), (70, 76, 74), (9, 8, 9)))
    check("C - F = 9.5 is not estimable", out["readings"]["oft"]["status"] == "not estimable")
    # 6. Cutoff in integers: F = 3, J = 78, B = 82 -> many from 4 * total >= 3 * (6 + 160) = 498, total >= 124.5 -> 125.
    rc, out, _ = run(scenario((3, 78, 82), (0, 12, 10), (41, 42, 42), (9, 11, 10)))
    check("total 125 is many (R just above 1/2)", out["readings"]["openvla7b"]["status"] == "many"
          and out["readings"]["openvla7b"]["total_needed"] == 125)
    rc, out, _ = run(scenario((3, 78, 82), (0, 12, 10), (41, 42, 41), (9, 11, 10)))
    check("total 124 is few", out["readings"]["openvla7b"]["status"] == "few")
    # exact R = 1/2: F = 2, J = 40, B = 40 -> 4 * total >= 3 * 84 = 252 -> total 63 gives R exactly 1/2 -> many
    rc, out, _ = run(scenario((2, 40, 40), (0, 12, 10), (21, 21, 21), (9, 11, 10)))
    check("R exactly 1/2 is many", out["readings"]["openvla7b"]["status"] == "many"
          and abs(out["readings"]["openvla7b"]["ratio"] - 0.5) < 1e-12)
    # 7. Floor caveat: F > C / 4, only for an estimated ratio.
    rc, out, txt = run(scenario((25, 78, 82), (0, 12, 10), (70, 76, 74), (9, 11, 10)))
    check("floor caveat when 8F > J + B", out["readings"]["openvla7b"]["floor_high"]
          and "An identical rerun already flips 25 of 500 OpenVLA-7B episodes" in txt)
    rc, out, txt = run(scenario((3, 78, 82), (5, 12, 14), (70, 76, 74), (9, 11, 10)))
    check("no floor caveat for a ratio that is not estimated", out["readings"]["oft"]["status"] == "not estimable"
          and not out["readings"]["oft"]["floor_high"] and "already flips 5 of 500" not in txt)
    # 8. A missing or invalid cell stops the script before any outcome; validity-only prints no outcome.
    sc = scenario((3, 78, 82), (0, 12, 10), (70, 76, 74), (9, 11, 10))
    target = "openvla7b_object_sham_noise_seed1"
    for bad in ("cpu", "driver", "revision", "textures", "key", "noise", "missing_episode", "commit", "long_episode"):
        rc, out, txt = run(sc, {target: {bad}})
        check(f"planted problem '{bad}': the cell is invalid and no outcome is computed",
              rc == 1 and not out["cells"][target]["valid"] and not out["readings"]
              and "R =" not in txt and "/500" not in txt and "no outcome is computed" in txt)
    rc, out, _ = run(sc, {"oft_object_bilinear": {"one_camera"}})
    check("OFT with the training look on one camera only is invalid", not out["cells"]["oft_object_bilinear"]["valid"])
    rc, out, txt = run(sc, {target: {"cpu"}}, ["--validity-only"])
    check("validity-only shows no success or flip", rc == 1 and "Success" not in txt and "flips" not in txt.lower()
          and "R =" not in txt and not out["readings"])
    # 8b. Reference check: inside 417 to 467 (OpenVLA-7B) and 467 to 500 (OpenVLA-OFT), whole episodes.
    check("bands from the published rates", an.reference_band("openvla7b") == (417, 467)
          and an.reference_band("oft") == (467, 500))
    rc, out, _ = run(scenario((3, 78, 82), (0, 12, 10), (70, 76, 74), (9, 11, 10), rate7=417, rateo=467))
    check("references exactly at the lower edges are inside", rc == 0 and out["readings"]["branch"] == "repeats")
    rc, out, txt = run(scenario((3, 78, 82), (0, 12, 10), (70, 76, 74), (9, 11, 10), rate7=416), None, ["--validity-only"])
    check("validity-only: a reference one episode below the band fails, its count is not shown",
          rc == 1 and "OpenVLA-7B reference OUTSIDE its band" in txt and "416" not in txt and not out["readings"])
    rc, out, txt = run(scenario((3, 78, 82), (0, 12, 10), (70, 76, 74), (9, 11, 10), rate7=350))
    check("a reference outside its band stops the script before any outcome", rc == 1 and not out["readings"]
          and "the reference of OpenVLA-7B succeeds in 350 of 500, outside 417 to 467" in txt and "R =" not in txt)
    rc, out, txt = run(scenario((3, 78, 82), (0, 12, 10), (70, 76, 74), (9, 11, 10), rate7=350), None, ["--budget-spent"])
    w = out["writing"]
    check("budget spent: the policy outside its band is not read, the branch follows the other",
          out["readings"]["openvla7b"]["status"] == "not read" and out["readings"]["openvla7b"]["reason"] == "reference"
          and out["readings"]["branch"] == "repeats" and w["title"] == T0
          and "The reference cell of OpenVLA-7B succeeds in 350 of 500 LIBERO-Object episodes, outside the band of 5 "
              "points around the 88.4% published for its checkpoint, so OpenVLA-7B is not read on that suite."
          in w["results"]
          and "OpenVLA-7B 350 of 500 against 88.4%, outside the band" in w["methods"][2])
    # 9. Frames: one cell off in 6 pairs is invalid; a reference off in every pair is the one invalid cell.
    rc, out, _ = run(sc, {"openvla7b_object_bilinear": {"frames"}})
    check("6 pairs off the majority -> invalid", not out["cells"]["openvla7b_object_bilinear"]["valid"])
    rc, out, _ = run(sc, {"openvla7b_object_reference": {"frames_all"}})
    others = [c for c in out["cells"] if c.startswith("openvla7b") and c != "openvla7b_object_reference"]
    check("odd reference is invalid, the other cells stay valid",
          not out["cells"]["openvla7b_object_reference"]["valid"] and all(out["cells"][c]["valid"] for c in others))
    # 10. Budget spent: two valid sham cells are read, with the totals for two cells.
    rc, out, _ = run(sc, {"openvla7b_object_sham_jpeg_q94": {"cpu"}}, ["--budget-spent"])
    r7 = out["readings"]["openvla7b"]
    check("budget spent reads two sham cells", r7["status"] == "many" and r7["fallback"] and len(r7["cells"]) == 2
          and r7["total_needed"] == math.ceil(2 * (3 + 0.5 * 77) - 1e-9)
          and "Only 2 of the three sham cells of OpenVLA-7B are valid within the budget, and the reading uses them."
          in out["writing"]["results"])
    rc, out, _ = run(sc, {"openvla7b_object_reference": {"cpu"}}, ["--budget-spent"])
    check("budget spent with an invalid reference: that model is not read", out["readings"]["openvla7b"]["status"] == "not read"
          and out["readings"]["branch"] == "repeats" and out["writing"]["title"] == T0)
    # 11. Missing OFT cells: no outcome without --budget-spent; with it, OFT not read and the branch from OpenVLA-7B.
    sc2 = {k: v for k, v in sc.items() if not k.startswith("oft_object_sham")}
    rc, out, txt = run(sc2)
    check("OFT shams missing, budget not spent -> no outcome", rc == 1 and not out["readings"] and "R =" not in txt)
    rc, out, _ = run(sc2, None, ["--budget-spent"])
    check("OFT shams missing, budget spent -> OFT not read, exit 1", rc == 1 and out["readings"]["oft"]["status"] == "not read"
          and out["readings"]["branch"] == "repeats" and out["writing"]["title"] == T7
          and "On LIBERO-Object OpenVLA-OFT could not be read within the budget." in out["writing"]["abstract"])
    # 12. Neither readable: not answered, by estimability and by missing cells.
    rc, out, _ = run(scenario((3, 8, 9), (1, 6, 7), (7, 8, 9), (5, 6, 4)))
    check("both not estimable -> not answered", out["readings"]["branch"] == "not answered" and out["writing"]["title"] == T0
          and out["writing"]["abstract"][-1].startswith("The second suite therefore neither supports nor contradicts")
          and out["writing"]["discussion"] is None and out["writing"]["conclusion"] is None)
    sc3 = {k: v for k, v in sc.items() if not k.endswith("_reference")}
    rc, out, _ = run(sc3, None, ["--budget-spent"])
    check("both not read -> not answered, both said", out["readings"]["branch"] == "not answered"
          and sum("could not be read within the budget" in x for x in out["writing"]["abstract"]) == 2)
    # 13. The ratio is the LIBERO-Spatial function: Spatial totals reproduce the registered cutoff 123 and 13.
    check("Spatial cutoffs from the same formula", math.ceil(3 * (3 + 0.5 * (78.5 - 3)) - 1e-9) == 123
          and math.ceil(3 * (0 + 0.5 * 8.5) - 1e-9) == 13)
    # 14. Every sentence the script prints is a sentence of PLAN.md section 6, word for word.
    plan = open(os.path.join(HERE, "PLAN.md")).read()
    names = {"{P_many}": "{the policy reading many}", "{P_few}": "{the policy reading few}", "{Ps}": "{policies}",
             "{as_spatial}": "as on LIBERO-Spatial", "{for_ps}": "", "{of_ps}": ""}
    templates = (list(an.TITLE.values()) + list(an.ABSTRACT.values()) + list(an.ABSTRACT_END.values())
                 + [an.RESULTS_LEAD] + list(an.RESULTS.values()) + [t for t in an.DISCUSSION.values() if t]
                 + [t for t in an.CONCLUSION.values() if t] + [an.LIMITATIONS] + list(an.METHODS.values())
                 + list(an.CHECK_ITEM.values()))
    missing = []
    for t in templates:
        for a, b in names.items():
            t = t.replace(a, b)
        if t not in plan:
            missing.append(t)
    check(f"all {len(templates)} sentence templates are in PLAN.md section 6", not missing)
    # 15. A file of the plan that differs from code_sha256.txt stops the script with exit code 2.
    tmp = tempfile.mkdtemp()
    try:
        repo = an.REPO
        for d in ("second_suite", "scripts", "controls"):
            shutil.copytree(os.path.join(repo, d), os.path.join(tmp, d), ignore=shutil.ignore_patterns("__pycache__"))
        empty = os.path.join(tmp, "empty")
        os.makedirs(empty)
        cmd = [sys.executable, os.path.join(tmp, "second_suite", "analysis.py"), "--results", empty, "--validity-only"]
        same = subprocess.run(cmd, capture_output=True, text=True)
        with open(os.path.join(tmp, "second_suite", "PLAN.md"), "a") as f:
            f.write("\n")
        changed = subprocess.run(cmd, capture_output=True, text=True)
        check("exit code 2 only when a file of the plan differs from code_sha256.txt", same.returncode == 1
              and changed.returncode == 2 and "second_suite/PLAN.md differs" in changed.stdout)
    finally:
        shutil.rmtree(tmp)
    print("OK")


if __name__ == "__main__":
    main()
