"""Tests of the π0.5 code of draws_and_second_family/PLAN.md sections 3.2 to 3.5 (no pod, no checkpoint, no GPU).

A. Always (numpy only): the sampling noise of a key (fixed digest, float32, 10 x 32, other keys other noise); the server
   wrapper refuses a request without a key, passes the key's noise to the policy and reports what it received; the
   client sends the sampling key of every query and, in a noise cell, moves every value of both images by one level
   with the calls 2q and 2q + 1, and counts any answer that names another key or other images.
B. With the two π0.5 environments built as pi05_setup.sh builds them (set PI05_TEST_SERVER_VENV and PI05_TEST_CLIENT_VENV
   to their folders, PI05_TEST_OPENPI = an openpi checkout at the commit of cells.json with its LIBERO submodule, PI05_TEST_LIBERO_CONFIG
   = a folder with LIBERO's config.yaml, PI05_TEST_EPISODE_LOGGING = libero-vla-eval's scripts folder; MuJoCo renders
   with EGL, a GPU or Mesa): run_cell.py's checks 1 to 4 and check 5 with openpi's websocket server serving the test
   policy of pi05_server.py and the real LIBERO client (the test policy reports the device kind the test sets: the
   plan's GPU, or "cpu" to show that a server answering from the CPU fails check 1, and fails check 5 as a bad host),
   the rules built on their records, two π0.5 cells of two episodes each, and the band check. The time limit of check 4
   is raised for the test machine.
C. With PI05_TEST_SERVER_VENV and PI05_TEST_DUMMY_MODEL=1: openpi's Policy with a small randomly initialised π0.5 model (dummy Gemma
   sizes) behind the server wrapper: the same key gives bit-identical actions of shape (10, 7), another key other ones.
Usage: python draws_and_second_family/test_pi05.py      (prints OK at the end; B and C print SKIP without their setup)
"""
import hashlib
import importlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
NOISE_DIGEST = "bf83ecfc76e25cba8c5040f6c35288e7101291e0"   # numpy 1.22.4, 1.26.4 and 2.5.3 alike


def check(name, cond):
    assert cond, name
    print(f"ok  {name}")


def import_runner():
    """The client runner with a stand-in for libero-vla-eval's episode_logging (part A uses none of it)."""
    for k in ("IMAGE_VARIANT", "NOISE_SEED", "JPEG_ROUNDTRIP"):
        os.environ.pop(k, None)
    sys.path.insert(0, os.path.join(REPO, "scripts"))
    if "episode_logging" not in sys.modules:
        sys.modules["episode_logging"] = types.ModuleType("episode_logging")
    import pi05_libero_runner
    return importlib.reload(pi05_libero_runner)


class RecordingPolicy:
    metadata = {}

    def __init__(self):
        self.seen = []

    def infer(self, obs, *, noise=None):
        self.seen.append((dict(obs), noise))
        return {"actions": np.zeros((10, 7)) + noise[:, :7]}


class FakeClient:
    """Stands in for the websocket client: answers with what a server running the wrapper would answer."""

    def __init__(self, server_cls, wrong_key=False, wrong_image=False):
        import pi05_server
        self.policy = pi05_server.KeyedSamplingPolicy(server_cls())
        self.wrong_key, self.wrong_image = wrong_key, wrong_image
        self.sent = []

    def infer(self, obs):
        self.sent.append(obs)
        out = self.policy.infer(obs)
        if self.wrong_key:
            out["sampling_key"] = "pi05-sampling|other"
        if self.wrong_image:
            out["received_sha1"] = dict(out["received_sha1"], **{"observation/image": "0"})
        return out


def part_a():
    import pi05_server as srv
    key = "pi05-sampling|suite=libero_10|task=3|state=17|query=4"
    n = srv.sampling_noise(key)
    check("sampling noise: float32, 10 x 32, the same for the same key", n.dtype == np.float32 and n.shape == (10, 32)
          and np.array_equal(n, srv.sampling_noise(key)))
    check("sampling noise: fixed digest of numpy's PCG64 stream", hashlib.sha1(n.tobytes()).hexdigest() == NOISE_DIGEST)
    check("sampling noise: another query, state or task gives other noise", all(
        not np.array_equal(n, srv.sampling_noise(k)) for k in (key.replace("query=4", "query=5"),
                                                                key.replace("state=17", "state=18"),
                                                                key.replace("task=3", "task=4"))))
    check("sampling noise: standard normal", abs(float(np.mean([srv.sampling_noise(f"pi05-sampling|{i}") for i in range(200)]))) < 0.02)
    pol = RecordingPolicy()
    wrapped = srv.KeyedSamplingPolicy(pol)
    obs = {"observation/image": np.zeros((224, 224, 3), np.uint8), "observation/wrist_image": np.ones((224, 224, 3), np.uint8),
           "observation/state": np.zeros(8), "prompt": "p"}
    for bad in (None, "noise-control|x"):
        try:
            wrapped.infer(dict(obs, sampling_key=bad) if bad else obs)
            refused = False
        except ValueError:
            refused = True
        check(f"the wrapper refuses a request with sampling key {bad!r}", refused and not pol.seen)
    out = wrapped.infer(dict(obs, sampling_key=key))
    got_obs, got_noise = pol.seen[-1]
    check("the wrapper passes the key's noise and no key to the policy", np.array_equal(got_noise, n)
          and "sampling_key" not in got_obs and out["sampling_key"] == key)
    check("the wrapper reports the SHA-1 of the noise and of the images it received",
          out["noise_sha1"] == hashlib.sha1(n.tobytes()).hexdigest()
          and out["received_sha1"]["observation/wrist_image"] == hashlib.sha1(obs["observation/wrist_image"].tobytes()).hexdigest())
    fake = srv.FakePolicy()
    a = fake.infer(obs, noise=n)
    check("the test policy answers like openpi's Policy (actions 10 x 7)", a["actions"].shape == (10, 7))

    run = import_runner()
    import image_pipeline as ip
    check("the sampling key format of the plan", run.sampling_key("libero_10", 3, 17, 4) == key)
    rng = np.random.default_rng(0)
    img = rng.integers(0, 256, size=(224, 224, 3), dtype=np.uint8)
    img[0, 0], img[0, 1] = 0, 255
    elem = {"observation/image": img, "observation/wrist_image": img[::-1].copy(), "observation/state": np.zeros(8),
            "prompt": "p"}
    client = FakeClient(srv.FakePolicy)
    stats = run.new_stats()
    run.Query(client, "libero_10", None)(elem, 2, 7, 0, stats)
    sent = client.sent[-1]
    check("no noise cell: the images go out unchanged, with the sampling key", np.array_equal(sent["observation/image"], img)
          and sent["sampling_key"] == "pi05-sampling|suite=libero_10|task=2|state=7|query=0" and stats["queries"] == 1
          and stats["noise_calls"] == 0 and stats["key_mismatch"] == 0 and stats["image_mismatch"] == 0)
    stats = run.new_stats()
    q = run.Query(client, "libero_10", 2)
    for qq in range(3):
        q(elem, 2, 7, qq, stats)
    sent = client.sent[-1]
    want = {k: ip.add_noise(elem[k], ip.noise_key(2, 7, 2 * 2 + j, "libero_10", seed=2))
            for j, k in enumerate(("observation/image", "observation/wrist_image"))}
    check("noise cell: both images of query q get the noise of calls 2q and 2q + 1, key with suite=libero_10",
          all(np.array_equal(sent[k], want[k]) for k in want) and stats["noise_calls"] == 6 and stats["queries"] == 3
          and stats["noise_not_one_level"] == 0 and stats["noise_first_mad"] == {"image": 1.0, "wrist_image": 1.0}
          and stats["image_mismatch"] == 0)
    check("noise cell: every value moved by exactly one level", all(
        np.abs(sent[k].astype(int) - elem[k].astype(int)).min() == 1 and np.abs(sent[k].astype(int) - elem[k].astype(int)).max() == 1
        for k in want))
    stats = run.new_stats()
    run.Query(FakeClient(srv.FakePolicy, wrong_key=True), "libero_10", None)(elem, 0, 0, 0, stats)
    run.Query(FakeClient(srv.FakePolicy, wrong_image=True), "libero_10", None)(elem, 0, 0, 1, stats)
    check("an answer naming another key or other images is counted", stats["key_mismatch"] == 1 and stats["image_mismatch"] == 1)


def setup_b():
    need = ("PI05_TEST_SERVER_VENV", "PI05_TEST_CLIENT_VENV", "PI05_TEST_OPENPI", "PI05_TEST_LIBERO_CONFIG",
            "PI05_TEST_EPISODE_LOGGING")
    if not all(os.environ.get(k) for k in need):
        return None
    tmp = tempfile.mkdtemp()
    home = os.path.join(tmp, "home")
    os.makedirs(os.path.join(home, "checkpoints", "pi05_libero"))
    for name, var in (("openpi", "PI05_TEST_OPENPI"), ("libero_config", "PI05_TEST_LIBERO_CONFIG"),
                      ("venv-server", "PI05_TEST_SERVER_VENV"), ("venv-client", "PI05_TEST_CLIENT_VENV")):
        os.symlink(os.environ[var], os.path.join(home, name))
    json.dump({"files": {}, "tokenizer": "test"}, open(os.path.join(home, "checkpoint_sha256.json"), "w"))
    json.dump({"test": True}, open(os.path.join(home, "INSTALL_OK.json"), "w"))
    code = os.path.join(tmp, "code")
    os.makedirs(code)
    for f in os.listdir(os.path.join(REPO, "scripts")):
        if f.endswith(".py"):
            shutil.copy(os.path.join(REPO, "scripts", f), code)
    shutil.copy(os.path.join(HERE, "pi05_libero_runner.py"), code)
    shutil.copy(os.path.join(os.environ["PI05_TEST_EPISODE_LOGGING"], "episode_logging.py"), code)
    os.environ.update(DRAWS_OUT_ROOT=os.path.join(tmp, "out"), DRAWS_CODE_DIR=code,
                      DRAWS_PI05_CHECKS_DIR=os.path.join(tmp, "out", "pi05"), DRAWS_TEST_FAKE_POLICY="1",
                      DRAWS_TEST_FAKE_DEVICE_KIND=json.load(open(os.path.join(HERE, "cells.json")))["required_gpu"],
                      RUNPOD_POD_ID="podR")
    for k in ("IMAGE_VARIANT", "NOISE_SEED", "JPEG_ROUNDTRIP"):
        os.environ.pop(k, None)
    import run_cell
    rc = importlib.reload(run_cell)
    rc.PI["timing"]["max_projected_hours"] = 1e6      # a CPU test machine is slower than the evaluation GPU
    rc.PI["timing"]["policy_steps"] = 10
    return tmp, home, rc


def part_b():
    got = setup_b()
    if got is None:
        print("SKIP part B: set PI05_TEST_SERVER_VENV, PI05_TEST_CLIENT_VENV, PI05_TEST_OPENPI, PI05_TEST_LIBERO_CONFIG "
              "and PI05_TEST_EPISODE_LOGGING")
        return
    tmp, home, rc = got
    try:
        out = rc.OUT_ROOT
        gpu = os.environ["DRAWS_TEST_FAKE_DEVICE_KIND"]
        # a server whose JAX answers from the CPU fails check 1, with and without the XLA flags, and is filed as check 1
        os.environ.update(RUNPOD_POD_ID="podX", DRAWS_TEST_FAKE_DEVICE_KIND="cpu")
        code_x = rc.pi05_checks("pi05-reference", home)
        rec_x = rc.pod_check_record("pi05-reference")
        check("a server that answers from the CPU fails check 1 in both XLA modes: PI05_FALLBACK: check 1, no GO",
              code_x == 1 and rec_x["failed_check"] == 1 and rec_x["decision"] == "PI05_FALLBACK: check 1"
              and all(rec_x["checks"][f"1_{m}"]["why"].startswith("openpi did not run on the evaluation GPU")
                      for m in ("flags", "none"))
              and rc.checks_record(False) is None and not rc.fallback_allowed()[0])
        os.environ.update(RUNPOD_POD_ID="podR", DRAWS_TEST_FAKE_DEVICE_KIND=gpu)
        code = rc.pi05_checks("pi05-reference", home)
        ref = rc.checks_record(False)
        work = os.path.join(out, "pods", "pi05-reference", "checks.podR")
        check("checks 1 to 4 pass: PI05_GO, with the XLA flags, stored actions and observations", code == 0
              and ref["decision"] == "PI05_GO" and ref["xla_mode"] == "flags"
              and all(ref["checks"][c]["pass"] for c in ("1", "2", "3", "4"))
              and os.path.exists(os.path.join(rc.CHECKS_DIR, "reference", "check_actions.npz"))
              and ref["checks"]["2"]["shape"] == [10, 7])
        check("check 3 ran the noise on both images of the three observations, all at one level",
              ref["checks"]["3"]["summary"]["noise_calls"] == 6 and ref["checks"]["3"]["summary"]["noise_not_one_level"] == 0)
        timing = json.load(open(os.path.join(work, "timing.json")))
        P = 500 * (320 * timing["t_seconds_per_policy_step"] + timing["o_seconds_per_episode_start"]) / 3600 + 0.4
        check("check 4: the projected pod time is the formula of section 3.5", abs(ref["checks"]["4"]["projected_hours"] - P) < 1e-9)
        check("rules: before the band check no later π0.5 pod; the reference pod may run check 5",
              not rc.pi05_ready("pi05-rerun")[0] and rc.pi05_ready("pi05-reference")[0])
        os.environ["RUNPOD_POD_ID"] = "podB"
        code5 = rc.pi05_checks("pi05-rerun", home)
        rec5 = rc.pod_check_record("pi05-rerun")
        check("check 5 on another pod: identical actions, PI05_GO", code5 == 0 and rec5["check"] == 5 and rec5["pass"])
        os.environ["DRAWS_TEST_FAKE_DEVICE_KIND"] = "cpu"
        host = []
        for pod in ("podE", "podF"):
            os.environ["RUNPOD_POD_ID"] = pod
            host.append(rc.pi05_checks("pi05-noise-seed2", home))
        rec_f = rc.pod_check_record("pi05-noise-seed2")
        check("check 5 on a server that answers from the CPU fails as a bad host, not counted toward the single pod",
              host == [1, 1] and rec_f["why"].startswith("openpi did not run on the evaluation GPU")
              and not rec_f["actions_differ"] and not rc.single_allowed()[0])
        os.environ["DRAWS_TEST_FAKE_DEVICE_KIND"] = gpu
        stored = os.path.join(rc.CHECKS_DIR, "reference", "check_actions.npz")
        d = dict(np.load(stored))
        d["actions"] = d["actions"] + np.float64(1e-12)
        np.savez(stored, **d)
        fails = []
        for pod in ("podC", "podD"):
            os.environ["RUNPOD_POD_ID"] = pod
            fails.append(rc.pi05_checks("pi05-noise-seed1", home))
        check("check 5 with other actions fails, and after two pods the single pod is allowed",
              fails == [1, 1] and rc.single_allowed()[0] and not rc.fallback_allowed()[0])
        d["actions"] = d["actions"] - np.float64(1e-12)
        np.savez(stored, **d)
        # two π0.5 cells of two episodes of task 0 (the plan's command plus the test-only option --tasks)
        rc.hardware_problems = lambda: []
        rc.code_problems = lambda: []
        for name in ("pi05_libero10_reference", "pi05_libero10_noise_seed1"):
            rc.CELLS[name]["segments"][0]["argv"] = rc.CELLS[name]["segments"][0]["argv"][:-4] + [
                "--num_trials_per_task", "2", "--seed", "7", "--tasks", "0"]
        os.environ["RUNPOD_POD_ID"] = "podR"
        r1 = rc.run_cell("pi05_libero10_reference", 1, pi05_home=home, label="pi05-reference")
        os.environ["RUNPOD_POD_ID"] = "podB"
        r2 = rc.run_cell("pi05_libero10_noise_seed1", 1, pi05_home=home, label="pi05-rerun")
        rows = {n: [json.loads(l) for l in open(os.path.join(out, n, "episodes.jsonl"))]
                for n in ("pi05_libero10_reference", "pi05_libero10_noise_seed1")}
        cj = json.load(open(os.path.join(out, "pi05_libero10_noise_seed1", "cell.json")))
        meta = json.load(open(os.path.join(out, "pi05_libero10_noise_seed1", "run_meta.json")))
        check("two cells ran: exit 0, two episodes each (fewer than 500, so not a valid cell)", r1 == r2 == 1
              and cj["rc"] == 0 and all(len(v) == 2 for v in rows.values()) and cj["pod_checks"]["check"] == 5)
        ok = True
        for name, rs in rows.items():
            for r in rs:
                q = math.ceil((r["env_steps"] - 10) / 5)
                ok = ok and r["queries"] == q and r["key_mismatch"] == 0 and r["image_mismatch"] == 0 and r["env_steps"] <= 530 \
                    and r["sampling_key_first"] == f"pi05-sampling|suite=libero_10|task=0|state={r['initial_state']}|query=0" \
                    and set(r["frame_sha1"]) == {"agentview_image", "robot0_eye_in_hand_image"} and r["env_seed"] == 7
                if name.endswith("seed1"):
                    ok = ok and r["noise_calls"] == 2 * q and r["noise_not_one_level"] == 0 \
                        and r["noise_first_mad"] == {"image": 1.0, "wrist_image": 1.0} \
                        and r["noise_key_first"] == f"noise-control|suite=libero_10|seed=1|task=0|state={r['initial_state']}|call=0"
        check("every episode logs its queries, keys, frames and (noise cell) one-level noise on both images", ok)
        check("the two cells see the same first frames and initial states",
              [(r["init_state_sha1"], r["frame_sha1"]) for r in rows["pi05_libero10_reference"]]
              == [(r["init_state_sha1"], r["frame_sha1"]) for r in rows["pi05_libero10_noise_seed1"]])
        check("run_meta records the server (XLA flags, openpi commit, test policy), the client stack and the noise",
              meta["server"]["xla_flags"] == rc.PI["xla_flags"] and meta["server"]["openpi_commit"] == rc.PI["openpi_commit"]
              and meta["server"]["test_fake_policy"] is True and meta["versions"]["mujoco"] == "3.2.3"
              and meta["image_pipeline"]["noise"]["key_first"] == "noise-control|suite=libero_10|seed=1|task=0|state=0|call=0"
              and meta["libero_commit"] == rc.PI["libero_commit"] and meta["episodes"] == 2)
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            inside = rc.band_check("pi05_libero10_reference", 1)
        check("band check of an incomplete cell: BAND_OUTSIDE printed alone, no count", not inside
              and buf.getvalue().strip() == "BAND_OUTSIDE" and "inside" in json.load(open(os.path.join(
                  out, "pi05_libero10_reference", "band.json"))))
        check("with the reference outside its band the fallback is allowed", rc.fallback_allowed()[0])
        # --pi05-verify on small stand-in files (their sizes and checksums replace the plan's 12 GB checkpoint)
        files = {"assets/physical-intelligence/libero/norm_stats.json": b'{"norm_stats": {}}', "params/_METADATA": b"m" * 99}
        tok = b"tokenizer bytes"
        sums = subprocess.run([os.path.join(home, "venv-server", "bin", "python"), "-c", (
            "import base64, google_crc32c, hashlib, json, sys\n"
            "out = {}\n"
            "for k, v in json.loads(sys.argv[1]).items():\n"
            "    b = v.encode(); c = google_crc32c.Checksum(); c.update(b)\n"
            "    out[k] = {'size': len(b), 'crc32c': base64.b64encode(c.digest()).decode(),"
            " 'md5': base64.b64encode(hashlib.md5(b).digest()).decode(), 'generation': '1'}\n"
            "print(json.dumps(out))"), json.dumps({**{k: v.decode() for k, v in files.items()}, "tok": tok.decode()})],
            capture_output=True, text=True, check=True).stdout
        sums = json.loads(sums)
        rc.PI["checkpoint"]["files"] = {k: sums[k] for k in files}
        rc.PI["tokenizer"] = dict(rc.PI["tokenizer"], **sums["tok"])
        homes = []
        for j, change in enumerate((None, None, "params/_METADATA")):
            h = os.path.join(tmp, f"verify{j}")
            os.makedirs(h)
            for name in ("openpi", "libero_config", "venv-server", "venv-client"):
                os.symlink(os.path.realpath(os.path.join(home, name)), os.path.join(h, name))
            for rel, b in files.items():
                path = os.path.join(h, "checkpoints", "pi05_libero", rel)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                open(path, "wb").write(b[:-1] + b"x" if rel == change else b)
            os.makedirs(os.path.join(h, "openpi_data", "big_vision"))
            open(os.path.join(h, "openpi_data", "big_vision", "paligemma_tokenizer.model"), "wb").write(tok)
            os.environ["RUNPOD_POD_ID"] = f"podV{j}"
            homes.append((h, rc.pi05_verify(h)))
        (h0, (p0, r0)), (h1, (p1, r1)), (h2, (p2, r2)) = homes
        check("pi05-verify: commits, both environments and the files pass; SHA-256 recorded for the batch", p0 == []
              and os.path.exists(os.path.join(h0, "INSTALL_OK.json")) and json.load(open(os.path.join(
                  rc.CHECKS_DIR, "checkpoint_sha256.json")))["files"] == r0["files"] and len(r0["files"]) == 2)
        check("pi05-verify on a second pod with the same files passes", p1 == [] and r1["files"] == r0["files"])
        check("pi05-verify: a changed file fails and is not recorded", p2 and "not the object of the plan" in p2[0]
              and not os.path.exists(os.path.join(h2, "INSTALL_OK.json")))
    finally:
        shutil.rmtree(tmp)


DUMMY = r"""
import dataclasses, hashlib, json, sys
import jax, numpy as np
sys.path.insert(0, sys.argv[1])
import pi05_server as srv
from openpi.models import model as _model
from openpi.policies import policy as _policy
from openpi.training import config as _config
from openpi import transforms
from openpi.shared import normalize
cfg = _config.get_config("pi05_libero")
mc = dataclasses.replace(cfg.model, paligemma_variant="dummy", action_expert_variant="dummy")
cfg = dataclasses.replace(cfg, model=mc)
model = mc.create(jax.random.key(0))
dc = cfg.data.create(cfg.assets_dirs, mc)
ns = {"state": normalize.NormStats(mean=np.zeros(8), std=np.ones(8), q01=-np.ones(8), q99=np.ones(8)),
      "actions": normalize.NormStats(mean=np.zeros(32), std=np.ones(32), q01=-np.ones(32), q99=np.ones(32))}
policy = _policy.Policy(model, transforms=[transforms.InjectDefaultPrompt(None), *dc.data_transforms.inputs,
                                           transforms.Normalize(ns, use_quantiles=dc.use_quantile_norm), *dc.model_transforms.inputs],
                        output_transforms=[*dc.model_transforms.outputs, transforms.Unnormalize(ns, use_quantiles=dc.use_quantile_norm),
                                           *dc.data_transforms.outputs])
w = srv.KeyedSamplingPolicy(policy)
rng = np.random.default_rng(0)
obs = {"observation/image": rng.integers(0, 256, (224, 224, 3), dtype=np.uint8),
       "observation/wrist_image": rng.integers(0, 256, (224, 224, 3), dtype=np.uint8),
       "observation/state": rng.random(8), "prompt": "put both the alphabet soup and the tomato sauce in the basket"}
k = "pi05-sampling|suite=libero_10|task=0|state=0|query=0"
a1 = np.asarray(w.infer(dict(obs, sampling_key=k))["actions"])
a2 = np.asarray(w.infer(dict(obs, sampling_key=k))["actions"])
a3 = np.asarray(w.infer(dict(obs, sampling_key=k.replace("query=0", "query=1")))["actions"])
print(json.dumps({"shape": list(a1.shape), "same": a1.tobytes() == a2.tobytes(), "other": a1.tobytes() != a3.tobytes(),
                  "dtype": str(a1.dtype)}))
"""


def part_c():
    venv = os.environ.get("PI05_TEST_SERVER_VENV")
    if not (venv and os.environ.get("PI05_TEST_DUMMY_MODEL") == "1"):
        print("SKIP part C: set PI05_TEST_SERVER_VENV and PI05_TEST_DUMMY_MODEL=1")
        return
    py = os.path.join(venv, "bin", "python")
    env = {k: v for k, v in os.environ.items() if k not in ("XLA_FLAGS",)}
    env["JAX_PLATFORMS"] = env.get("JAX_PLATFORMS", "cpu")
    res = subprocess.run([py, "-c", DUMMY, HERE], capture_output=True, text=True, env=env, timeout=3600)
    try:
        out = json.loads(res.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        raise AssertionError(f"the dummy model run failed: {res.stderr[-2000:]}")
    check("openpi's Policy behind the wrapper: actions (10, 7), bit-identical for one key, other for another key",
          out["shape"] == [10, 7] and out["same"] and out["other"])


def main():
    part_a()
    part_b()
    part_c()
    print("OK")


if __name__ == "__main__":
    main()
