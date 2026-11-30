"""The one change of draws_and_second_family/PLAN.md section 7 to the shared scripts, and nothing else.

Against the scripts of the plan commit (PLAN_COMMIT, read with `git show`):
  - scripts/ differs in exactly one line: the assertion of scripts/image_pipeline.py that keeps one image change at a
    time now lets the noise run with the JPEG round trip off;
  - run in separate processes for every earlier image setting and every suite key, the committed and the new
    image_pipeline.py give identical settings, noise keys, noise signs, noisy images and helper outputs;
  - the new setting (JPEG round trip off with the noise) is refused by the committed version and accepted by the new
    one, with the registered LIBERO-Spatial key; every other image change still refuses the JPEG round trip off;
  - the LIBERO-Spatial keys of seeds 3 to 6 have no suite field (the registered format), and the LIBERO-10 key of the
    π0.5 and OpenVLA-OFT cells carries the suite name and draws other noise.
Usage: python draws_and_second_family/test_shared_code.py      (numpy and git; prints OK at the end)
"""
import difflib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PLAN_COMMIT = "80acfc42c14f204c538e7f6d8139bc9248a7e1f4"   # the plan commit of draws_and_second_family/PLAN.md
OLD_LINE = 'assert not (IMAGE_VARIANT and JPEG_ROUNDTRIP == "off"), "change one step at a time"'
NEW_LINE = ('assert not (IMAGE_VARIANT not in ("", "noise") and JPEG_ROUNDTRIP == "off"), "change one step at a time '
            '(only the noise also runs with the JPEG round trip off)"')

PROBE = r"""
import hashlib, json, sys
import numpy as np
sys.path.insert(0, sys.argv[1])
try:
    import image_pipeline as ip
except AssertionError as e:
    print(json.dumps({"refused": str(e)}))
    sys.exit(0)
out = {"settings": {str(s): ip.settings("True", s) for s in (None, "libero_spatial", "libero_object", "libero_10")}}
rng = np.random.default_rng(0)
img = rng.integers(0, 256, size=(224, 224, 3), dtype=np.uint8)
img[0, 0] = 0; img[0, 1] = 255
if ip.IMAGE_VARIANT == "noise":
    draws = {}
    for suite in ("libero_spatial", "libero_object", "libero_10"):
        for t in (0, 3, 9):
            for s in (0, 17, 49):
                for c in (0, 1, 219):
                    key = ip.noise_key(t, s, c, suite)
                    draws[key] = hashlib.sha256(ip.add_noise(img, key).tobytes()).hexdigest()
    out["draws"] = draws
a = np.arange(60, dtype=np.uint8).reshape(4, 5, 3)
out["mad"] = ip.mean_abs_diff(a, a[::-1])
out["signs"] = hashlib.sha256(ip.noise_signs((7, 5, 3), "k").tobytes()).hexdigest()
out["noise_k"] = hashlib.sha256(ip.add_noise(a, "k").tobytes()).hexdigest()
out["keys"] = {str(seed): ip.noise_key(0, 0, 0, "libero_spatial", seed=seed) for seed in range(1, 7)}
out["key10"] = ip.noise_key(2, 7, 5, "libero_10", seed=1)
print(json.dumps(out))
"""


def probe(folder, env):
    full = {k: v for k, v in os.environ.items() if k not in ("IMAGE_VARIANT", "NOISE_SEED", "JPEG_ROUNDTRIP")}
    full.update(env)
    res = subprocess.run([sys.executable, "-c", PROBE, folder], env=full, capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def check(name, cond):
    assert cond, name
    print(f"ok  {name}")


def main():
    diff = subprocess.run(["git", "-C", REPO, "diff", PLAN_COMMIT, "--", "scripts"], capture_output=True, text=True)
    if diff.returncode != 0:
        sys.exit("git cannot diff against the plan commit; fetch it first (git fetch --depth=50 origin main)")
    old_dir = tempfile.mkdtemp()
    old = subprocess.run(["git", "-C", REPO, "show", f"{PLAN_COMMIT}:scripts/image_pipeline.py"], capture_output=True,
                         text=True, check=True).stdout
    with open(os.path.join(old_dir, "image_pipeline.py"), "w") as f:
        f.write(old)
    removed, added = [], []
    for line in difflib.unified_diff(old.splitlines(), open(os.path.join(REPO, "scripts", "image_pipeline.py")).read()
                                     .splitlines(), lineterm="", n=0):
        if not line.startswith(("---", "+++", "@@")):
            (removed if line.startswith("-") else added).append(line[1:])
    check("image_pipeline.py differs from the plan commit in the assertion line only",
          removed == [OLD_LINE] and added == [NEW_LINE])
    changed = [l for l in diff.stdout.splitlines() if l.startswith("+++ ")]
    check("no other file of scripts/ differs from the plan commit", changed == ["+++ b/scripts/image_pipeline.py"])

    new_dir = os.path.join(REPO, "scripts")
    earlier = [{}, {"JPEG_ROUNDTRIP": "off"}, {"IMAGE_VARIANT": "bilinear"}, {"IMAGE_VARIANT": "render224"},
               {"IMAGE_VARIANT": "jpeg_q94"}] + [{"IMAGE_VARIANT": "noise", "NOISE_SEED": str(s)} for s in range(1, 7)]
    for env in earlier:
        o, n = probe(old_dir, env), probe(new_dir, env)
        check(f"{json.dumps(env)}: identical settings, keys, draws and helpers", o == n and "refused" not in o)
    for s in (4, 5, 6):
        env = {"JPEG_ROUNDTRIP": "off", "IMAGE_VARIANT": "noise", "NOISE_SEED": str(s)}
        o, n = probe(old_dir, env), probe(new_dir, env)
        st = n.get("settings", {}).get("libero_spatial", {})
        check(f"JPEG off with noise seed {s}: refused before, accepted now with the registered Spatial key",
              "refused" in o and "refused" not in n and st.get("jpeg_roundtrip") == "off"
              and st.get("image_variant") == "noise" and st.get("noise_seed") == s
              and st.get("noise_key_first") == f"noise-control|seed={s}|task=0|state=0|call=0"
              and st.get("jpeg_quality") == 95 and st.get("resize_method") == "lanczos3")
        on = probe(new_dir, {"IMAGE_VARIANT": "noise", "NOISE_SEED": str(s)})
        check(f"seed {s}: the same noise draws with the JPEG round trip on and off", on["draws"] == n["draws"])
    for v in ("bilinear", "render224", "jpeg_q94"):
        n = probe(new_dir, {"JPEG_ROUNDTRIP": "off", "IMAGE_VARIANT": v})
        check(f"JPEG off with {v}: still refused", "refused" in n)
    n = probe(new_dir, {"IMAGE_VARIANT": "noise", "NOISE_SEED": "3"})
    check("Spatial keys of seeds 1 to 6 have no suite field",
          all(k == f"noise-control|seed={s}|task=0|state=0|call=0" for s, k in n["keys"].items()))
    check("the LIBERO-10 key carries the suite name", n["key10"] == "noise-control|suite=libero_10|seed=1|task=2|state=7|call=5")
    print("OK")


if __name__ == "__main__":
    main()
