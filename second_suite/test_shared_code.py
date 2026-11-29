"""The LIBERO-Spatial behaviour of the shared scripts is unchanged by second_suite/PLAN.md (section 8).

Against the versions that ran the registered LIBERO-Spatial controls (the git blobs of the run commit e6ec1c2, read with
`git show`):
  - the four changed scripts (image_pipeline.py, the two runners, check_image_variants.py) differ from them in exactly
    the lines listed in EXPECTED_DIFF and in no other line (noise_key and settings take the suite, the runners pass it,
    the check takes the suite);
  - scripts/image_pipeline.py, run in separate processes for every image setting: the noise draws of LIBERO-Spatial
    keys are identical (keys, signs and noisy images, many tasks, states and calls); mean_abs_diff, noise_signs and
    add_noise give identical output on the same inputs; settings() gives the registered dictionary, plus only the new
    field noise_key_first for noise runs; the LIBERO-Object key carries the suite name and its draw differs.
Usage: python second_suite/test_shared_code.py      (numpy and git; prints OK at the end)
"""
import difflib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RUN_COMMIT = "e6ec1c2ee91cd246427c0a4a98a28a8ec0be2cd5"   # run commit of the LIBERO-Spatial controls (PROVENANCE.md)

EXPECTED_DIFF = {   # every line removed and added against the run commit; nothing else may change
    'scripts/image_pipeline.py': {
        "removed": [
            '#                state, processor call), reflected at 0 and 255; every image step stays official.',
            'def noise_key(task_id, initial_state, call_index):',
            '    """Key of the noise drawn for one processor call; the same key gives the same noise on every machine."""',
            '    return f"noise-control|seed={NOISE_SEED}|task={int(task_id)}|state={int(initial_state)}|call={int(call_index)}"',
            'def settings(center_crop):',
            '                      "the key noise-control|seed|task|state|call, reflected at 0 and 255")',
        ],
        "added": [
            '#                state, processor call; for every suite other than LIBERO-Spatial also the suite name, see',
            '#                noise_key), reflected at 0 and 255; every image step stays official.',
            'def noise_key(task_id, initial_state, call_index, suite, seed=None):',
            '    """Key of the noise drawn for one processor call; the same key gives the same noise on every machine.',
            '',
            '    LIBERO-Spatial keeps the key of controls/PLAN.md, which has no suite field, so a Spatial cell run from this',
            '    version draws exactly the noise of the registered Spatial cells. Every other suite has its name in the key',
            '    (second_suite/PLAN.md), so two suites never share a draw. `seed` defaults to NOISE_SEED."""',
            '    seed = NOISE_SEED if seed is None else seed',
            '    head = "noise-control|" if suite == "libero_spatial" else f"noise-control|suite={suite}|"',
            '    return f"{head}seed={int(seed)}|task={int(task_id)}|state={int(initial_state)}|call={int(call_index)}"',
            'def settings(center_crop, suite=None):',
            '    """Image settings of a run, for run_meta.json. With a suite, a noise run also records the key of its first',
            '    processor call (task 0, initial state 0, call 0), which shows the key format that ran."""',
            '        fields = "seed|task|state|call" if suite in (None, "libero_spatial") else "suite|seed|task|state|call"',
            '                      f"the key noise-control|{fields}, reflected at 0 and 255")',
            '        if suite is not None:',
            '            s["noise_key_first"] = noise_key(0, 0, 0, suite)',
        ],
    },
    'scripts/run_openvla_libero_logged.py': {
        "removed": [
            '    """Key of the next processor call of this episode (task, initial state, call index); counts the call."""',
            '    return ip.noise_key(T.task_id, T.episode_idx, index), index',
            '        "image_pipeline": ip.settings(args.center_crop),',
        ],
        "added": [
            '    """Key of the next processor call of this episode (task, initial state, call index, suite); counts the call."""',
            '    return ip.noise_key(T.task_id, T.episode_idx, index, args.task_suite_name), index',
            '        "image_pipeline": ip.settings(args.center_crop, args.task_suite_name),',
        ],
    },
    'scripts/run_oft_libero_logged.py': {
        "removed": [
            '    """Key of the next processor call of this episode (task, initial state, call index); counts the call."""',
            '    return ip.noise_key(T.task_id, INIT_OFFSET + T.episode_idx, index), index',
            '        "image_pipeline": ip.settings(args.center_crop),',
        ],
        "added": [
            '    """Key of the next processor call of this episode (task, initial state, call index, suite); counts the call."""',
            '    return ip.noise_key(T.task_id, INIT_OFFSET + T.episode_idx, index, args.task_suite_name), index',
            '        "image_pipeline": ip.settings(args.center_crop, args.task_suite_name),',
        ],
    },
    'scripts/check_image_variants.py': {
        "removed": [
            'On a real LIBERO-Spatial frame (task 0, initial state 0), rendered at 256x256:',
            'the noisy image on.',
            'Usage: python check_image_variants.py openvla|oft',
            'suite = benchmark.get_benchmark_dict()["libero_spatial"]()',
        ],
        "added": [
            'On a real frame of the suite (default LIBERO-Spatial; task 0, initial state 0), rendered at 256x256:',
            'the noisy image on. The key of the suite is checked too: LIBERO-Spatial keeps the registered key without a suite',
            'field, every other suite has its name in the key and its own fixed digest.',
            'Usage: python check_image_variants.py openvla|oft [suite, default libero_spatial]',
            'suite_name = sys.argv[2] if len(sys.argv) > 2 else "libero_spatial"',
            'suite = benchmark.get_benchmark_dict()[suite_name]()',
            '# Key of the suite: LIBERO-Spatial keeps the registered key; other suites carry their name (second_suite/PLAN.md).',
            'assert ip.noise_key(0, 0, 0, "libero_spatial", seed=1) == KEY, "the LIBERO-Spatial key differs from the registered one"',
            'SUITE_DIGEST = {"libero_object": "988c79d4af697ff4f2f9a1e8143b70fb0081230321ba86b91681ca3a5a67e277"}',
            'if suite_name != "libero_spatial":',
            '    suite_key = ip.noise_key(0, 0, 0, suite_name, seed=1)',
            '    assert suite_key == f"noise-control|suite={suite_name}|seed=1|task=0|state=0|call=0", suite_key',
            '    assert suite_name in SUITE_DIGEST, f"no reference digest for {suite_name}"',
            '    assert hashlib.sha256(ip.noise_signs((224, 224, 3), suite_key).astype("<i2").tobytes()).hexdigest() == \\',
            '        SUITE_DIGEST[suite_name], "noise draw of the suite key differs from the reference draw"',
            '    print(f"{which}: noise key of {suite_name}: {suite_key}")',
        ],
    },
}

PROBE = r"""
import hashlib, json, sys
import numpy as np
sys.path.insert(0, sys.argv[1])
import image_pipeline as ip
new = len(sys.argv) > 2 and sys.argv[2] == "new"
out = {"settings": ip.settings("True", "libero_spatial") if new else ip.settings("True")}
if ip.IMAGE_VARIANT == "noise":
    rng = np.random.default_rng(0)
    img = rng.integers(0, 256, size=(224, 224, 3), dtype=np.uint8)
    img[0, 0] = 0; img[0, 1] = 255
    draws = {}
    for t in (0, 3, 9):
        for s in (0, 17, 49):
            for c in (0, 1, 219):
                key = ip.noise_key(t, s, c, "libero_spatial") if new else ip.noise_key(t, s, c)
                draws[key] = hashlib.sha256(ip.add_noise(img, key).tobytes()).hexdigest()
    out["draws"] = draws
    if new:
        k = ip.noise_key(0, 0, 0, "libero_object")
        out["object_key"] = k
        out["object_equals_spatial"] = bool((ip.noise_signs((224, 224, 3), k) ==
                                             ip.noise_signs((224, 224, 3), ip.noise_key(0, 0, 0, "libero_spatial"))).all())
a = np.arange(60, dtype=np.uint8).reshape(4, 5, 3)
out["mad"] = ip.mean_abs_diff(a, a[::-1])
out["signs"] = hashlib.sha256(ip.noise_signs((7, 5, 3), "k").tobytes()).hexdigest()
out["noise_k"] = hashlib.sha256(ip.add_noise(a, "k").tobytes()).hexdigest()
print(json.dumps(out))
"""


def probe(folder, env, new):
    full = {k: v for k, v in os.environ.items() if k not in ("IMAGE_VARIANT", "NOISE_SEED", "JPEG_ROUNDTRIP")}
    full.update(env)
    res = subprocess.run([sys.executable, "-c", PROBE, folder] + (["new"] if new else []), env=full,
                         capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def check(name, cond):
    assert cond, name
    print(f"ok  {name}")


def main():
    old_dir = tempfile.mkdtemp()
    blob = subprocess.run(["git", "-C", REPO, "show", f"{RUN_COMMIT}:scripts/image_pipeline.py"], capture_output=True,
                          text=True)
    if blob.returncode != 0:   # a shallow clone may not hold the run commit: fetch it, or give its path
        sys.exit("git cannot show the run commit; run `git fetch --depth=50 origin main` first")
    with open(os.path.join(old_dir, "image_pipeline.py"), "w") as f:
        f.write(blob.stdout)
    for path, want in EXPECTED_DIFF.items():
        old_lines = subprocess.run(["git", "-C", REPO, "show", f"{RUN_COMMIT}:{path}"], capture_output=True, text=True,
                                   check=True).stdout.splitlines()
        new_lines = open(os.path.join(REPO, path)).read().splitlines()
        removed, added = [], []
        for line in difflib.unified_diff(old_lines, new_lines, lineterm="", n=0):
            if not line.startswith(("---", "+++", "@@")):
                (removed if line.startswith("-") else added).append(line[1:])
        check(f"{path}: only the listed lines differ from the run commit",
              removed == want["removed"] and added == want["added"])
    new_dir = os.path.join(REPO, "scripts")
    settings = [{}, {"JPEG_ROUNDTRIP": "off"}, {"IMAGE_VARIANT": "bilinear"}, {"IMAGE_VARIANT": "render224"},
                {"IMAGE_VARIANT": "jpeg_q94"}, {"IMAGE_VARIANT": "noise", "NOISE_SEED": "1"},
                {"IMAGE_VARIANT": "noise", "NOISE_SEED": "2"}]
    for env in settings:
        old, new = probe(old_dir, env, False), probe(new_dir, env, True)
        tag = json.dumps(env) or "{}"
        extra = set(new["settings"]) - set(old["settings"])
        check(f"{tag}: settings as registered" + (" plus noise_key_first" if extra else ""),
              {k: new["settings"][k] for k in old["settings"]} == old["settings"]
              and extra == ({"noise_key_first"} if env.get("IMAGE_VARIANT") == "noise" else set()))
        check(f"{tag}: helper functions unchanged", all(old[k] == new[k] for k in ("mad", "signs", "noise_k")))
        if env.get("IMAGE_VARIANT") == "noise":
            check(f"{tag}: Spatial keys and noisy images identical ({len(old['draws'])} draws)", old["draws"] == new["draws"])
            check(f"{tag}: noise_key_first is the registered Spatial key",
                  new["settings"]["noise_key_first"] == f"noise-control|seed={env['NOISE_SEED']}|task=0|state=0|call=0")
            check(f"{tag}: the Object key names the suite and draws other noise",
                  new["object_key"].startswith(f"noise-control|suite=libero_object|seed={env['NOISE_SEED']}|")
                  and not new["object_equals_spatial"])
    print("OK")


if __name__ == "__main__":
    main()
