"""Tests of draws_and_second_family/analysis.py on made-up new cells (no outcome of a new cell exists or is read).

The cells already run come from results/ as committed; the new cells are fake folders that look like the runs of
cells.json (episodes, run metadata, evaluation or run logs, cell records, π0.5 check records), with outcomes placed by
hand. Checks: the numbers the plan quotes from the cells already run; the exact stratified bootstrap against brute
force; the validity rules of section 5 (one planted problem at a time); that no outcome is computed while a cell is
missing or invalid; the decision of experiment 1 and its sentences for each outcome, the budget rule and the case not
read; the reading of experiment 2 for each branch, the cutoffs, the estimability rule, the band, the fallback and its
reasons, the single pod; that every sentence template is word for word in PLAN.md; that --validity-only prints no
success count; the stop when a file of the plan differs from code_sha256.txt.
Usage: python draws_and_second_family/test_analysis.py      (numpy only; prints OK at the end)
"""
import contextlib
import copy
import io
import itertools
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import analysis as an  # noqa: E402

OLD = os.path.join(REPO, "results")
KEYS = an.KEYS
DRIVER = "599.10.01"
PLAN_SHA = an.plan_sha256()
PI = an.PI
T7 = an.load_rows(os.path.join(OLD, "controls", "openvla7b_spatial_sham_noise_seed1", "episodes.jsonl"))
M7 = json.load(open(os.path.join(OLD, "controls", "openvla7b_spatial_sham_noise_seed1", "run_meta.json")))
O7 = an.old_sets(OLD)[("openvla7b", "libero_spatial")]


def check(name, cond):
    assert cond, name
    print(f"ok  {name}")


def vec(fail_positions):
    """Success vector with failures at the given positions of every task (a dict task -> positions, or one list)."""
    v = np.ones(500, dtype=int)
    for t in range(10):
        pos = fail_positions.get(t, []) if isinstance(fail_positions, dict) else fail_positions
        for p in pos:
            v[t * 50 + p] = 0
    return v


def with_extra_failures(base, n, seed):
    rng = np.random.default_rng(seed)
    out = base.copy()
    out[rng.choice(np.flatnonzero(out == 1), n, replace=False)] = 0
    return out


def write_eval_log(folder, succ, broken):
    os.makedirs(os.path.join(folder, "experiments", "logs"), exist_ok=True)
    with open(os.path.join(folder, "experiments", "logs", "EVAL-test.txt"), "w") as f:
        for j, s in enumerate(succ):
            if "exception" in broken and j == 7:
                f.write("Caught exception: test\n")
            f.write(f"Success: {bool(s)}\n")


def write_cell_json(folder, pod, broken, **extra):
    rec = {"rc": 1 if "rc" in broken else 0, "episodes": 500, "segments": [{"rc": 0}], "pod_id": pod}
    rec.update(extra)
    json.dump(rec, open(os.path.join(folder, "cell.json"), "w"))


def write_exp1(root, name, succ, broken=()):
    cell = an.CELLS[name]
    env = cell["env"]
    folder = os.path.join(root, name)
    os.makedirs(folder)
    seed = int(env["NOISE_SEED"])
    with open(os.path.join(folder, "episodes.jsonl"), "w") as f:
        for j, k in enumerate(KEYS):
            r = copy.deepcopy(T7[k])
            r["success"] = bool(succ[j])
            r["noise_calls"] = r["env_steps"] - 10 + (1 if "noise_calls" in broken and j == 3 else 0)
            r["noise_first_mad"] = 1.0
            if ("frames6" in broken and j < 6) or ("frames5" in broken and j < 5):
                r["frame_sha1"]["agentview_image"] = "other"
            if "fixture" in broken and j == 9:
                r["fixtures"] = {}
            if "init" in broken and j == 2:
                r["init_state_sha1"] = "other"
            if "steps" in broken and j == 4:
                r["env_steps"] = 231
                r["noise_calls"] = 221
            f.write(json.dumps(r) + "\n")
    m = copy.deepcopy(M7)
    m["gpu_driver"] = "1.0" if "driver" in broken else DRIVER
    m["image_pipeline"] = {"jpeg_roundtrip": "on" if "jpeg_meta" in broken else env["JPEG_ROUNDTRIP"],
                           "center_crop": "True", "save_policy_inputs": True, "resize_method": "lanczos3",
                           "render_resolution": 256, "image_variant": "noise", "jpeg_quality": 95, "noise_seed": seed,
                           "noise": "...", "noise_key_first": (f"noise-control|suite=libero_spatial|seed={seed}|task=0|state=0|call=0"
                                                               if "key_first" in broken else
                                                               f"noise-control|seed={seed}|task=0|state=0|call=0")}
    m["code_sha256"] = {"run_openvla_libero_logged.py": "0" * 64 if "code" in broken else PLAN_SHA["run_openvla_libero_logged.py"],
                        "image_pipeline.py": PLAN_SHA["image_pipeline.py"], "episode_logging.py": PLAN_SHA["episode_logging.py"]}
    json.dump(m, open(os.path.join(folder, "run_meta.json"), "w"))
    write_eval_log(folder, succ, broken)
    write_cell_json(folder, f"pod-{name}", broken)


def pi05_row(t, i, s, noise_seed, broken, j):
    steps = 10 + ((60 + (t * 7 + i) % 200) if s else 520)
    q = math.ceil((steps - 10) / 5)
    r = {"suite": "libero_10", "task_id": t, "task_description": "task", "episode_idx": i, "initial_state": i,
         "init_state_sha1": f"init-{t}-{i}", "success": bool(s), "env_steps": steps, "wall_time_s": 1.0,
         "global_episode": j + 1, "env_seed": 7, "fixtures": {"cabinet": {"pos": [t, i, 0.9], "quat": [1, 0, 0, 0]}},
         "frame_sha1": {"agentview_image": f"a-{t}-{i}", "robot0_eye_in_hand_image": f"w-{t}-{i}"},
         "queries": q, "sampling_key_first": f"pi05-sampling|suite=libero_10|task={t}|state={i}|query=0",
         "key_mismatch": 1 if ("key_mismatch" in broken and j == 5) else 0, "image_mismatch": 0}
    if "queries" in broken and j == 6:
        r["queries"] = q + 1
    if noise_seed is not None:
        r.update(noise_calls=2 * q, noise_not_one_level=1 if ("one_level" in broken and j == 8) else 0,
                 noise_first_mad={"image": 1.0, "wrist_image": 1.0},
                 noise_key_first=f"noise-control|suite=libero_10|seed={noise_seed}|task={t}|state={i}|call=0")
    return r


def ck_sha():
    import hashlib
    return {"files": {rel: hashlib.sha256(rel.encode()).hexdigest() for rel in PI["checkpoint"]["files"]},
            "tokenizer": "tok"}


def write_pi05(root, name, succ, pod, broken=(), single=False, checks_pod="pod-ref", xla="flags"):
    cell = an.CELLS[name]
    env = cell["env"]
    seed = int(env["NOISE_SEED"]) if env.get("IMAGE_VARIANT") == "noise" else None
    folder = os.path.join(root, name)
    os.makedirs(folder)
    with open(os.path.join(folder, "episodes.jsonl"), "w") as f:
        for j, (t, i) in enumerate(KEYS):
            f.write(json.dumps(pi05_row(t, i, succ[j], seed, broken, j)) + "\n")
    sha = ck_sha()
    if "ckpt" in broken:
        sha["files"]["params/_METADATA"] = "0" * 64
    server = {"config": "pi05_libero", "openpi_commit": PI["openpi_commit"], "checkpoint_dir": "/root/pi05/x",
              "checkpoint_sha256": sha, "xla_mode": xla, "xla_flags": PI["xla_flags"] if xla == "flags" else None,
              "jax": "0.5.3", "jaxlib": "0.5.3", "flax": "0.10.2", "numpy": "1.26.4", "python": "3.11.9",
              "devices": ["cuda:0"], "device_kinds": ["NVIDIA RTX PRO 4500 Blackwell"],
              "server_code_sha256": PLAN_SHA["pi05_server.py"], "test_fake_policy": "fake" in broken}
    if "xla" in broken:
        server["xla_flags"] = None
    if "cpu" in broken:   # JAX could not start CUDA and answered from the CPU
        server["devices"], server["device_kinds"] = ["TFRT_CPU_0"], ["cpu"]
    m = {"argv": list(cell["segments"][0]["argv"]), "suite": "libero_10", "policy": "pi05", "seed": 7, "env_seed": 7,
         "image_pipeline": {"policy_images": "openpi", "image_variant": "noise" if seed else "none",
                            "noise": {"seed": seed, "key_first": f"noise-control|suite=libero_10|seed={seed}|task=0|state=0|call=0",
                                      "what": "..."} if seed else None},
         "sampling_key_first": "pi05-sampling|suite=libero_10|task=0|state=0|query=0", "server": server,
         "libero_package": "/root/pi05/openpi/third_party/libero/libero/libero", "libero_commit": PI["libero_commit"],
         "versions": {"torch": "1.11.0+cu113", "mujoco": "3.2.3", "robosuite": "1.4.1", "numpy": "1.22.4",
                      "gymnasium": None, "transformers": None, "python": "3.8.20"},
         "code_sha256": {"pi05_libero_runner.py": PLAN_SHA["pi05_libero_runner.py"],
                         "image_pipeline.py": PLAN_SHA["image_pipeline.py"], "episode_logging.py": PLAN_SHA["episode_logging.py"]},
         "cpu": an.CFG["required_cpu"], "gpu": an.CFG["required_gpu"], "gpu_driver": DRIVER, "episodes": 500}
    json.dump(m, open(os.path.join(folder, "run_meta.json"), "w"))
    with open(os.path.join(folder, "run.log"), "w") as f:
        for j, s in enumerate(succ):
            if "exception" in broken and j == 3:
                f.write("Caught exception: x\n")
            f.write(f"Success: {bool(s)}\n")
    checks = {"decision": "PI05_GO", "xla_mode": xla, "pod_id": checks_pod}
    own = {} if "pod_checks" in broken else {"decision": "PI05_GO", "pod_id": pod}
    write_cell_json(folder, pod, broken, single_pod=single, checks=checks, pod_checks=own)


def oft_row(t, i, s, seed, j):
    steps = 10 + ((80 + (t * 7 + i) % 200) if s else 520)
    q = steps - 10
    r = {"suite": "libero_10", "task_id": t, "episode_idx": i, "init_offset": 0, "initial_state": i,
         "init_state_sha1": f"oinit-{t}-{i}", "success": bool(s), "env_steps": steps, "fixtures": {},
         "frame_sha1": {"agentview_image": f"oa-{t}-{i}", "robot0_eye_in_hand_image": f"ow-{t}-{i}"},
         "jpeg_input_mad": {"full_image": 1.2, "wrist_image": 1.1}}
    if seed is not None:
        r.update(noise_calls=2 * math.ceil(q / 8), noise_first_mad={"full_image": 1.0, "wrist_image": 1.0})
    return r


def write_oft(root, name, succ, broken=()):
    cell = an.CELLS[name]
    env = cell["env"]
    seed = int(env["NOISE_SEED"]) if env.get("IMAGE_VARIANT") == "noise" else None
    folder = os.path.join(root, name)
    os.makedirs(folder)
    with open(os.path.join(folder, "episodes.jsonl"), "w") as f:
        for j, (t, i) in enumerate(KEYS):
            f.write(json.dumps(oft_row(t, i, succ[j], seed, j)) + "\n")
    lib = an.CFG["libero"]["oft"]
    ipl = {"jpeg_roundtrip": "on", "center_crop": "True", "save_policy_inputs": True, "resize_method": "lanczos3",
           "render_resolution": 256, "image_variant": "noise" if seed else "none", "jpeg_quality": 95}
    if seed:
        ipl.update(noise_seed=seed, noise_key_first=f"noise-control|suite=libero_10|seed={seed}|task=0|state=0|call=0")
    m = {"argv": [a.replace("{OUT}", folder) for a in cell["segments"][0]["argv"]], "suite": "libero_10",
         "checkpoint": an.CFG["checkpoints"]["oft"]["repo"],
         "checkpoint_snapshot": "/workspace/hf_cache/x/snapshots/" + an.CFG["checkpoints"]["oft"]["revision"],
         "oft_commit": an.CFG["eval_code"]["oft"]["commit"], "init_offset": 0, "image_pipeline": ipl,
         "versions": an.CFG["versions"]["oft"], "libero_package": lib["package"],
         "textures": {"files": {r: {"sha1": s, "srgb_tag": False} for r, s in lib["textures_sha1"].items()},
                      "srgb_tagged_files": 0},
         "camera_textures": {"agentview": {"look": "training"}, "robot0_eye_in_hand": {"look": "training"}},
         "code_sha256": {"run_oft_libero_logged.py": PLAN_SHA["run_oft_libero_logged.py"],
                         "image_pipeline.py": PLAN_SHA["image_pipeline.py"], "episode_logging.py": PLAN_SHA["episode_logging.py"],
                         "per_camera_textures.py": PLAN_SHA["per_camera_textures.py"]},
         "cpu": an.CFG["required_cpu"], "gpu": an.CFG["required_gpu"], "gpu_driver": DRIVER}
    json.dump(m, open(os.path.join(folder, "run_meta.json"), "w"))
    write_eval_log(folder, succ, broken)
    write_cell_json(folder, "pod-oft", broken)


def write_records(root, runs=(), bands=()):
    folder = os.path.join(root, "pi05")
    os.makedirs(os.path.join(folder, "runs"), exist_ok=True)
    json.dump(ck_sha(), open(os.path.join(folder, "checkpoint_sha256.json"), "w"))
    for j, r in enumerate(runs):
        json.dump(r, open(os.path.join(folder, "runs", f"run{j}.json"), "w"))
    for j, b in enumerate(bands):
        json.dump(b, open(os.path.join(folder, f"band_{j}.json"), "w"))


# outcomes of experiment 1 placed by hand (the JPEG-on draws 1 and 2 and the October cells are the real ones)
def exp1_cells(kind):
    ref, n1, n2 = O7["reference"], O7["noise1"], O7["noise2"]
    if kind == "ruled out":
        return {"openvla7b_spatial_sham_noise_seed3": n1, "openvla7b_spatial_jpeg_off_noise_seed4": ref,
                "openvla7b_spatial_jpeg_off_noise_seed5": n2, "openvla7b_spatial_jpeg_off_noise_seed6": n1}
    extra = {"shown": 60, "open": 15}[kind]
    return {"openvla7b_spatial_sham_noise_seed3": n2,
            **{f"openvla7b_spatial_jpeg_off_noise_seed{s}": with_extra_failures(ref, extra, s) for s in (4, 5, 6)}}


REF2 = vec([0, 1, 2, 3])                                              # 460 of 500, inside 437 to 487


def exp2_cells(kind):
    """π0.5 outcomes for each reading (failures moved within tasks keep the per-task rates)."""
    rerun = REF2.copy()
    if kind == "no floor":
        rerun = vec([4, 5, 6, 7])
    if kind == "most":
        draws = [vec([4 * k, 4 * k + 1, 4 * k + 2, 4 * k + 3]) for k in (1, 2, 3)]
    elif kind in ("part", "no floor"):
        draws = [vec([0, 1, 2, 9 + k]) for k in (1, 2, 3)]
    elif kind == "none":
        draws = [vec({**{t: [0, 1, 2, 3] for t in range(10)}, 0: [0, 1, 2, 9 + k]}) for k in (1, 2, 3)]
    elif kind == "near half":
        draws = [vec({t: ([0, 1, 20 + k, 30 + k] if t < 8 else [0, 1, 2, 3]) for t in range(10)}) for k in (1, 2, 3)]
    elif kind == "not estimable":
        ref = vec({0: list(range(13))})                                 # 487 of 500, all failures in one task
        return {"pi05_libero10_reference": ref, "pi05_libero10_rerun": ref.copy(),
                **{f"pi05_libero10_noise_seed{k}": vec({0: list(range(k, 13 + k))}) for k in (1, 2, 3)}}
    elif kind == "outside":
        ref = vec(list(range(10)))                                      # 400 of 500
        return {n: ref.copy() for n in an.EXP2["pi05"]}
    return {"pi05_libero10_reference": REF2, "pi05_libero10_rerun": rerun,
            **{f"pi05_libero10_noise_seed{k}": d for k, d in zip((1, 2, 3), draws)}}


def build(exp1="ruled out", exp2="most", broken=None, skip=(), single=False, oft=None, runs=(), bands=()):
    root = tempfile.mkdtemp()
    broken = broken or {}
    for n, s in exp1_cells(exp1).items():
        if n not in skip:
            write_exp1(root, n, s, broken.get(n, ()))
    if oft is None:
        for n, s in exp2_cells(exp2).items():
            if n not in skip:
                pod = "pod-single" if single else f"pod-{n}"
                write_pi05(root, n, s, pod, broken.get(n, ()), single=single,
                           checks_pod="pod-single" if single else "pod-ref")
    else:
        for n, s in oft.items():
            if n not in skip:
                write_oft(root, n, s, broken.get(n, ()))
    write_records(root, runs, bands)
    return root


def run(root, *args):
    buf = io.StringIO()
    jpath = os.path.join(root, "out.json")
    with contextlib.redirect_stdout(buf):
        rc = an.main(["--results", root, "--old-results", OLD, "--json", jpath] + list(args))
    out = json.load(open(jpath))
    return rc, buf.getvalue(), out


def main():
    # 1. Numbers the plan quotes from the cells already run (sections 2.2, 2.3 and 3.8).
    r = an.change_and_bounds([O7["reference"]], [O7["jpeg_off"]])
    import exact_bootstrap
    reg = exact_bootstrap.paired(O7["reference"], O7["jpeg_off"])
    check("October pair: stratified bounds -4.2 to 2.6 and U 3.6, as the registered bootstrap",
          (r["lo"], r["hi"], r["U"], r["D"]) == (-4.2, 2.6, 3.6, -0.8) and tuple(float(x) for x in reg) == (-4.2, 2.6, 3.6))
    check("noise draws 1 and 2 differ in 78 episodes, 61 and 83 from the reference",
          (an.flips(O7["noise1"], O7["noise2"]), an.flips(O7["reference"], O7["noise1"]),
           an.flips(O7["reference"], O7["noise2"])) == (78, 61, 83))
    check("OpenVLA-7B Spatial rerun: 3 flips against E = 117.0",
          an.flips(O7["reference"], O7["rerun"]) == 3 and an.expected_w(O7["reference"], O7["rerun"]) == 117 * 50)
    oo = an.old_sets(OLD)[("oft", "libero_object")]
    check("OpenVLA-OFT JPEG q94 on LIBERO-Object: 7 flips against E = 23.5 (share 0.30)",
          an.flips(oo["reference"], oo["jpeg_q94"]) == 7 and round(an.expected_flips(oo["reference"], oo["jpeg_q94"]), 1) == 23.5
          and round(an.share(7, an.expected_flips(oo["reference"], oo["jpeg_q94"])), 2) == 0.30)
    # 2. The exact stratified bootstrap equals brute-force enumeration on a small case, and matches a large Monte Carlo.
    rng = np.random.default_rng(1)
    md = rng.integers(-2, 3, size=4)
    vals, probs = an.stratified_distribution(md, tasks=range(2), per=2, m=2)
    brute = {}
    for a in itertools.product(range(2), repeat=2):
        for b in itertools.product(range(2), repeat=2):
            s = sum(md[x] for x in a) + sum(md[2 + x] for x in b)
            brute[s] = brute.get(s, 0) + 1 / 16
    check("exact stratified bootstrap = enumeration", all(abs(dict(zip(vals, probs)).get(k, 0) - v) < 1e-12 for k, v in brute.items()))
    on = [O7["reference"], O7["noise1"], O7["noise2"], O7["noise1"]]
    off = [O7["jpeg_off"], O7["reference"], O7["noise2"], O7["noise1"]]
    ex = an.change_and_bounds(on, off)
    d4 = np.sum(off, 0) - np.sum(on, 0)
    idx = np.concatenate([t * 50 + rng.integers(0, 50, size=(40000, 50)) for t in range(10)], axis=1)
    mc = 100 * d4[idx].sum(1) / 2000
    check("exact bounds agree with 40,000 Monte Carlo resamples within 0.1 point",
          abs(np.percentile(mc, 2.5) - ex["lo"]) < 0.11 and abs(np.percentile(mc, 97.5) - ex["hi"]) < 0.11
          and abs(-np.percentile(mc, 5) - ex["U"]) < 0.11)
    # 3. A valid batch reads; --validity-only prints no success count.
    root = build("ruled out", "most")
    rc, txt, out = run(root, "--validity-only")
    check("validity-only: every cell valid, reference inside its band, exit 0",
          rc == 0 and all(c["valid"] for c in out["cells"].values()) and out["reference_check"]["inside"])
    check("validity-only prints no success count", "460" not in txt and "Success" not in txt and "/500" not in txt
          and "experiment1" not in out and "section4" not in out)
    rc, txt, out = run(root)
    e1, e2 = out["experiment1"], out["experiment2"]
    check("experiment 1 ruled out: four runs, U below 3", rc == 0 and e1["decision"] == "ruled out" and e1["U"] < 3
          and e1["runs_per_pipeline"] == 4)
    check("experiment 1 sentences (read, ruled out, last)", e1["sentences"][0].startswith("Averaged over four runs per "
          "pipeline, one without noise and three with independent noise") and "is ruled out" in e1["sentences"][1]
          and e1["sentences"][2].startswith("The 16 pairings of one run per pipeline give changes from"))
    check("experiment 2 most: π0.5 first sentence, then the reading", e2["status"] == "most" and e2["sentences"][0] ==
          an.S2["pi05"] and e2["sentences"][1].startswith("On LIBERO-10, π0.5 succeeds in 460 of 500")
          and e2["sentences"][2] == an.S2["most"].format(P="π0.5") and out["title"] == an.TITLE_MOST)
    check("experiment 2: floor 0, noise flips 80 each, E 73.6, the band sentence",
          e2["rerun_flips"] == 0 and e2["noise_flips"] == [80, 80, 80] and [round(e, 1) for e in e2["noise_E"]] == [73.6] * 3
          and e2["sentences"][-1].startswith("A change with no systematic effect therefore moves a 500-episode π0.5 score"))
    check("section 4: every set, the LIBERO-Spatial JPEG-on set with three noise draws",
          len(out["section4"]) == 6 and out["section4"]["OpenVLA-7B, LIBERO-Spatial, JPEG round trip on"]
          ["reference_and_noise"]["runs"] == 4)
    shutil.rmtree(root)
    # 4. Experiment 1: shown and open, each with its sentence.
    for kind in ("shown", "open"):
        root = build(kind, "most")
        rc, txt, out = run(root)
        e1 = out["experiment1"]
        want = an.S1[kind].format(K="four", U=an.p2(e1["U"]), L=an.p2(e1["L"]))
        check(f"experiment 1 {kind}: decision and sentence", e1["decision"] == kind and e1["sentences"][1] == want
              and ((e1["L"] >= 3) if kind == "shown" else (e1["U"] >= 3 > e1["L"])))
        shutil.rmtree(root)
    # 5. No outcome while a cell is missing or invalid; the budget rule; not read.
    root = build("ruled out", "most", skip=("openvla7b_spatial_jpeg_off_noise_seed6",))
    rc, txt, out = run(root)
    check("a missing cell stops the reading", rc == 1 and "experiment1" not in out and "no outcome is computed" in txt)
    rc, txt, out = run(root, "--budget-spent")
    e1 = out["experiment1"]
    check("budget spent: three runs per pipeline, highest draws left out, the cell named first",
          e1["runs_per_pipeline"] == 3 and e1["cells_on"] == ["noise1", "noise2"]
          and e1["cells_off"] == ["openvla7b_spatial_jpeg_off_noise_seed4", "openvla7b_spatial_jpeg_off_noise_seed5"]
          and e1["sentences"][0] == an.S1["budget"].format(cells="`openvla7b_spatial_jpeg_off_noise_seed6`", K="three")
          and e1["sentences"][-1].startswith("The 9 pairings"))
    shutil.rmtree(root)
    root = build("ruled out", "most", skip=tuple(f"openvla7b_spatial_jpeg_off_noise_seed{s}" for s in (4, 5, 6)))
    rc, txt, out = run(root, "--budget-spent")
    check("budget spent without a JPEG-off noise draw: experiment 1 not read", out["experiment1"]["status"] == "not read"
          and out["experiment1"]["sentences"][0].startswith("The comparison over several runs per pipeline could not be made"))
    shutil.rmtree(root)
    # 6. Validity: each planted problem makes its cell invalid and stops the reading.
    plants = [("openvla7b_spatial_jpeg_off_noise_seed4", p) for p in
              ("noise_calls", "frames6", "fixture", "init", "driver", "steps", "exception", "rc", "key_first",
               "jpeg_meta", "code")] + [("pi05_libero10_noise_seed2", p) for p in
                                        ("key_mismatch", "queries", "one_level", "fake", "ckpt", "pod_checks", "xla",
                                         "cpu", "exception", "rc")]
    for name, p in plants:
        root = build("ruled out", "most", broken={name: {p}})
        rc, txt, out = run(root)
        others = [n for n, c in out["cells"].items() if n != name and not c["valid"]]
        check(f"{p} in {name}: that cell invalid, no outcome", rc == 1 and not out["cells"][name]["valid"] and not others
              and "experiment1" not in out)
        shutil.rmtree(root)
    root = build("ruled out", "most", broken={"openvla7b_spatial_jpeg_off_noise_seed4": {"frames5"}})
    rc, txt, out = run(root, "--validity-only")
    check("first frame differing in 5 pairs is still valid", rc == 0)
    shutil.rmtree(root)
    root = build("ruled out", "most", single=True)
    rc, txt, out = run(root)
    check("single pod: the second sentence says so", rc == 0 and out["experiment2"]["sentences"][1] == an.S2["single"])
    shutil.rmtree(root)
    root = build("ruled out", "most")
    cj = os.path.join(root, "pi05_libero10_rerun", "cell.json")
    rec = json.load(open(cj))
    rec["single_pod"] = True
    json.dump(rec, open(cj, "w"))
    rc, txt, out = run(root, "--validity-only")
    check("some π0.5 cells on the single pod and some not: invalid", rc == 1 and not out["cells"]["pi05_libero10_rerun"]["valid"])
    shutil.rmtree(root)
    # 7. Experiment 2: every branch, the cutoffs, estimability, the band.
    for kind, status in (("part", "part"), ("none", "none"), ("no floor", "no floor"), ("not estimable", "not estimable"),
                         ("near half", "part")):
        root = build("ruled out", kind)
        rc, txt, out = run(root)
        e2 = out["experiment2"]
        ok = e2["status"] == status
        if status in ("part", "none", "no floor"):
            ok = ok and e2["sentences"][2] == an.S2[status].format(P="π0.5")
            lo, hi = e2["rho_change_ci"]
            near = {"part": [0.1, 0.5], "none": [0.1], "no floor": []}[status]
            close = [c for c in near if lo <= c <= hi]
            want = (an.S2["close both"] if len(close) == 2 else an.S2["close one"].format(
                cut="one half" if close[0] == 0.5 else "0.1") if close else None)
            ok = ok and (want is None or want in e2["sentences"]) and e2["close_to"] == close
            if kind == "near half":
                ok = ok and close == [0.5]
        if status == "not estimable":
            ok = ok and e2["sentences"][1] == an.S2["not estimable"].format(P="π0.5", ref=487, F=0, nd="three",
                                                                            s="2, 4 and 6") and e2["mean_E"] < 20
        check(f"experiment 2 {kind}: {status}" + (" and its sentences" if status != "not estimable" else ""), ok and
              out["title"] is None)
        shutil.rmtree(root)
    # exact boundaries of the cutoffs
    check("share cutoffs are exact (f / E against 0.1 and one half)",
          an.share_cmp(10, 5000, an.FLOOR_CUT) == 0 and an.share_cmp(11, 5000, an.FLOOR_CUT) == 1
          and an.share_cmp(50, 5000, an.MOST_CUT) == 0 and an.share_cmp(49, 5000, an.MOST_CUT) == -1)
    check("percent shares never print a cutoff they are not", an.pct(0.10004) != "10.0%" and an.pct(0.1) == "10.0%"
          and an.pct(0.49996) != "50.0%" and an.pct(0.273) == "27.3%")
    # 8. Budget rule of experiment 2: two noise draws read with --budget-spent.
    root = build("ruled out", "most", skip=("pi05_libero10_noise_seed3",))
    rc, txt, out = run(root, "--budget-spent")
    e2 = out["experiment2"]
    check("π0.5 with two noise draws under the budget rule", e2["status"] == "most" and e2["sentences"][1] ==
          an.S2["budget"].format(nd="two", P="π0.5") and "fail in all three runs" in " ".join(e2["sentences"]))
    shutil.rmtree(root)
    root = build("ruled out", "most", skip=("pi05_libero10_noise_seed3", "pi05_libero10_noise_seed2"))
    rc, txt, out = run(root, "--budget-spent")
    check("π0.5 with one noise draw: not read", out["experiment2"]["status"] == "not read"
          and out["experiment2"]["sentences"][-1].startswith("π0.5 could not be read: "))
    shutil.rmtree(root)
    # 9. Reference outside its band: π0.5 stops the reading; the fallback with its reasons; OpenVLA-OFT outside its band.
    root = build("ruled out", "outside")
    rc, txt, out = run(root, "--validity-only")
    check("π0.5 reference outside its band: validity-only says so, no count", rc == 1 and not out["reference_check"]["inside"]
          and "400" not in txt)
    rc, txt, out = run(root)
    check("π0.5 reference outside its band: no outcome before the fallback", rc == 1 and "experiment2" not in out)
    shutil.rmtree(root)
    oft_ref = vec({t: [0, 1, 2] for t in range(10)})                  # 470 of 500, inside 448 to 497
    oft = {"oft_libero10_reference": oft_ref, "oft_libero10_rerun": oft_ref.copy(),
           **{f"oft_libero10_noise_seed{k}": vec({t: [0, 1, 2 + 3 * k] for t in range(10)}) for k in (1, 2, 3)}}
    runs = [{"pod_id": "p1", "failed_check": 2}, {"pod_id": "p2", "failed_check": 2}, {"pod_id": "p3", "failed_check": 3}]
    root = build("ruled out", oft=oft, runs=runs)
    rc, txt, out = run(root)
    e2 = out["experiment2"]
    check("fallback after check 2 failed on two pods: OpenVLA-OFT read, the reason named", rc == 0 and
          out["experiment2_policy"] == "oft" and e2["sentences"][0] == an.S2["fallback"].format(
              reason="its actions were not identical for identical inputs") and e2["status"] in ("most", "part")
          and out["title"] is None)
    shutil.rmtree(root)
    bands = [{"model": "pi05", "attempt": 1, "inside": False}]
    root = build("ruled out", oft=dict(oft, oft_libero10_reference=vec({t: list(range(6)) for t in range(10)})), bands=bands)
    rc, txt, out = run(root, "--budget-spent")
    e2 = out["experiment2"]
    check("fallback after the π0.5 band; OpenVLA-OFT reference outside its band: not read, with its sentence",
          e2["status"] == "not read (reference)" and e2["sentences"][0] == an.S2["fallback"].format(
              reason=an.FALLBACK_REASON["band"]) and e2["sentences"][1] == an.S2["oft outside"].format(ref=440))
    shutil.rmtree(root)
    check("reference bands of the plan: π0.5 437 to 487, OpenVLA-OFT 448 to 497",
          an.reference_band("pi05") == (437, 487) and an.reference_band("oft") == (448, 497))
    # 10. Every sentence template is in PLAN.md word for word.
    plan = open(os.path.join(HERE, "PLAN.md")).read()
    templates = list(an.S1.values()) + list(an.S2.values()) + [an.TITLE_MOST] + [
        v for v in an.FALLBACK_REASON.values()]
    check(f"all {len(templates)} sentence templates are in PLAN.md", all(t in plan for t in templates))
    # 11. A file of the plan that differs from code_sha256.txt stops the script with exit code 2.
    tmp = tempfile.mkdtemp()
    try:
        for d in ("draws_and_second_family", "scripts"):
            shutil.copytree(os.path.join(REPO, d), os.path.join(tmp, d), ignore=shutil.ignore_patterns("__pycache__"))
        empty = os.path.join(tmp, "empty")
        os.makedirs(empty)
        cmd = [sys.executable, os.path.join(tmp, "draws_and_second_family", "analysis.py"), "--results", empty,
               "--old-results", OLD, "--validity-only"]
        same = subprocess.run(cmd, capture_output=True, text=True)
        with open(os.path.join(tmp, "draws_and_second_family", "PLAN.md"), "a") as f:
            f.write("\n")
        changed = subprocess.run(cmd, capture_output=True, text=True)
        check("exit code 2 only when a file of the plan differs from code_sha256.txt", same.returncode == 1
              and changed.returncode == 2 and "draws_and_second_family/PLAN.md differs" in changed.stdout)
    finally:
        shutil.rmtree(tmp)
    print("OK")


if __name__ == "__main__":
    main()
