"""π0.5 policy server of draws_and_second_family/PLAN.md, sections 3.2 and 3.4.

openpi's own server (scripts/serve_policy.py at the commit of cells.json: create_trained_policy with the config
pi05_libero, served by openpi.serving.websocket_policy_server) with one change: the policy is wrapped by
KeyedSamplingPolicy, which turns the sampling key that the client sends with each observation into the 10 x 32 array of
standard normal noise that π0.5 integrates into an action chunk, and passes it to openpi's Policy.infer(obs, noise=...).
A request without a key is refused, so no query can fall back on JAX's own generator.

The noise of a key: numpy's PCG64 generator seeded with the integer of the 32 bytes of SHAKE-256(key) (big-endian),
standard_normal of shape (action horizon, action dimension) in float64, cast to float32 (the dtype of JAX's default
draw). The same key gives the same noise on every machine.

Each answer also carries, for the client to log: the key it used, the SHA-1 of the noise, and the SHA-1 of the two
images as the server received them (so the client can show that the images it sent are the images the policy got).

XLA: the settings of section 3.4 must be in the environment before JAX starts. --xla-mode flags requires XLA_FLAGS to be
exactly the flags of cells.json; --xla-mode none requires XLA_FLAGS to be unset (the repeat of check 1 without them,
section 3.5). The server refuses to start otherwise. Its metadata, sent to every client on connection, records the
XLA settings, the JAX, jaxlib and numpy versions, the devices, the openpi commit and the SHA-256 of the checkpoint files.

Usage (python of the openpi environment):
    XLA_FLAGS="..." python pi05_server.py --checkpoint-dir DIR --checkpoint-sha256 FILE --openpi-root DIR \
        --xla-mode flags|none [--port 8000]
--test-fake-policy (test_pi05.py only) serves FakePolicy instead of π0.5: no checkpoint is loaded, the metadata says so
(with the device kind given in DRAWS_TEST_FAKE_DEVICE_KIND, if any), and analysis.py rejects any cell whose server ran it.
run_cell.py starts the server with JAX_PLATFORMS="cuda,cpu", so that a JAX which cannot load CUDA stops instead of
answering from the CPU; check 1 then requires that JAX saw exactly one device, of the plan's GPU type.
"""
import argparse
import hashlib
import json
import os
import platform
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGE_KEYS = ("observation/image", "observation/wrist_image")
KEY_FIELD = "sampling_key"


def sampling_noise(key, horizon=10, dim=32):
    """Standard normal noise of one query, fixed by its key (PLAN.md section 3.4)."""
    seed = int.from_bytes(hashlib.shake_256(key.encode()).digest(32), "big")
    rng = np.random.Generator(np.random.PCG64(seed))
    return rng.standard_normal((horizon, dim)).astype(np.float32)


def sha1(a):
    return hashlib.sha1(np.ascontiguousarray(np.asarray(a)).tobytes()).hexdigest()


class KeyedSamplingPolicy:
    """Wraps openpi's Policy: the noise of every query comes from the key the client sends with it."""

    def __init__(self, policy, horizon=10, dim=32):
        self._policy = policy
        self._horizon = horizon
        self._dim = dim

    @property
    def metadata(self):
        return self._policy.metadata

    def reset(self):
        pass

    def infer(self, obs):
        obs = dict(obs)
        key = obs.pop(KEY_FIELD, None)
        if not isinstance(key, str) or not key.startswith("pi05-sampling|"):
            raise ValueError(f"request without a sampling key refused (got {key!r}); see draws_and_second_family/PLAN.md "
                             "section 3.4")
        received = {k: sha1(obs[k]) for k in IMAGE_KEYS}
        noise = sampling_noise(key, self._horizon, self._dim)
        out = dict(self._policy.infer(obs, noise=noise))
        out["sampling_key"] = key
        out["noise_sha1"] = sha1(noise)
        out["received_sha1"] = received
        return out


class FakePolicy:
    """test_pi05.py only: answers like openpi's Policy (actions of shape (10, 7)) from the noise it is given."""
    metadata = {"test_fake_policy": True}

    def infer(self, obs, *, noise=None):
        assert noise is not None and noise.shape == (10, 32) and noise.dtype == np.float32
        state = np.asarray(obs["observation/state"])
        assert state.shape == (8,) and isinstance(obs["prompt"], str)
        return {"state": state, "actions": (0.01 * noise[:, :7]).astype(np.float64), "policy_timing": {"infer_ms": 0.0}}


def file_sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--checkpoint-dir", required=True)
    ap.add_argument("--checkpoint-sha256", required=True, help="JSON written by run_cell.py --pi05-verify")
    ap.add_argument("--openpi-root", required=True)
    ap.add_argument("--xla-mode", choices=("flags", "none"), required=True)
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--test-fake-policy", action="store_true", help="test_pi05.py only")
    a = ap.parse_args(argv)
    cfg = json.load(open(os.path.join(HERE, "cells.json")))
    pi = cfg["pi05"]
    have = os.environ.get("XLA_FLAGS")
    if a.xla_mode == "flags" and have != pi["xla_flags"]:
        sys.exit(f"XLA_FLAGS is {have!r}, the plan needs {pi['xla_flags']!r}")
    if a.xla_mode == "none" and have is not None:
        sys.exit(f"XLA_FLAGS is {have!r}; --xla-mode none needs it unset")

    import logging
    import subprocess

    from openpi.serving import websocket_policy_server

    logging.basicConfig(level=logging.INFO, force=True)
    commit = subprocess.run(["git", "-C", a.openpi_root, "rev-parse", "HEAD"], capture_output=True,
                            text=True).stdout.strip()
    if commit != pi["openpi_commit"]:
        sys.exit(f"openpi at {commit!r}, the plan needs {pi['openpi_commit']}")
    checkpoint_sha256 = json.load(open(a.checkpoint_sha256))
    if a.test_fake_policy:   # test_pi05.py sets the device kind the fake server reports, to test the GPU requirement
        kind = os.environ.get("DRAWS_TEST_FAKE_DEVICE_KIND")
        policy, versions = FakePolicy(), {"jax": None, "jaxlib": None, "flax": None,
                                          "devices": ["fake:0"] if kind else [], "device_kinds": [kind] if kind else []}
    else:
        import flax
        import jax
        import jaxlib
        from openpi.policies import policy_config as _policy_config
        from openpi.training import config as _config

        policy = _policy_config.create_trained_policy(_config.get_config(pi["config"]), a.checkpoint_dir)
        versions = {"jax": jax.__version__, "jaxlib": jaxlib.__version__, "flax": flax.__version__,
                    "devices": [str(d) for d in jax.devices()], "device_kinds": [d.device_kind for d in jax.devices()]}
    meta = dict(policy.metadata or {})
    meta["draws_server"] = {
        "config": pi["config"], "openpi_commit": commit, "checkpoint_dir": os.path.abspath(a.checkpoint_dir),
        "checkpoint_sha256": checkpoint_sha256, "xla_mode": a.xla_mode, "xla_flags": have, **versions,
        "numpy": np.__version__, "python": platform.python_version(),
        "server_code_sha256": file_sha256(os.path.abspath(__file__)), "test_fake_policy": a.test_fake_policy,
        "sampling": "numpy PCG64 seeded with SHAKE-256(sampling key), standard_normal (10, 32) float64 cast to float32",
    }
    print("DRAWS_SERVER_META " + json.dumps(meta["draws_server"]), flush=True)
    server = websocket_policy_server.WebsocketPolicyServer(
        policy=KeyedSamplingPolicy(policy, pi["action_horizon"], pi["action_dim"]), host="127.0.0.1", port=a.port,
        metadata=meta)
    server.serve_forever()


if __name__ == "__main__":
    main()
