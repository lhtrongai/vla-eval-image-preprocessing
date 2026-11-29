"""How far each sham control moves the policy input on LIBERO-Object, next to the image steps (CPU, no rollout).

The LIBERO-Object version of controls/measure_sham_sizes.py (second_suite/PLAN.md, section 2). Two parts:

  render   python second_suite/measure_sham_sizes.py render <LIBERO root with the training-look textures>
           The first policy frame of initial state 0 of every LIBERO-Object task (the observation after the 10 settle
           steps, rotated by 180 degrees as the official code does), third-person and wrist camera at 256 x 256 and
           third-person at 224 x 224, rendered on CPU (Mesa llvmpipe) as paper/scripts/eda_frames.py renders the
           LIBERO-Spatial frames, stored as lossless PNGs in second_suite/frames/ with their SHA-1 in frames.json.
           The LIBERO folder must be the copy whose four sRGB-tagged textures have the tag removed
           (libero-vla-eval env/make_linear_texture_assets.py), as on the pods; the script stops otherwise.
  measure  python second_suite/measure_sham_sizes.py measure
           Reads the stored frames and writes second_suite/sham_sizes.json: the mean absolute difference to the
           official policy input over all pixels and the three channels, in intensity levels (0-255), and the share
           of pixels that change, for JPEG off, bilinear, render at 224 and crop off (image steps) and for JPEG quality
           94 and the noise of one level (shams, the noise with the LIBERO-Object key of scripts/image_pipeline.py).
           Third-person camera at the 224 x 224 policy input (the table of the plan) and wrist camera (OpenVLA-OFT).

The resize and crop functions are those of controls/measure_sham_sizes.py (the official TensorFlow steps); the
measure part checks that the official input computed here equals the image code of the runners
(image_pipeline.resize_with_jpeg) pixel for pixel.
Needs tensorflow, Pillow and numpy; render also needs LIBERO, robosuite 1.4.1 and MuJoCo 3.3.7.
"""
import hashlib
import json
import os
import struct
import sys

import numpy as np

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(REPO, "second_suite")
FRAMES = os.path.join(HERE, "frames")
sys.path.insert(0, os.path.join(REPO, "scripts"))
import image_pipeline as ip  # noqa: E402

SUITE = "libero_object"
TAGGED = ("textures/light-gray-floor-tile.png", "textures/tile_grigia_caldera_porcelain_floor.png",
          "stable_hope_objects/salad_dressing/texture_map.png", "stable_hope_objects/new_salad_dressing/texture_map.png")


def has_srgb_chunk(path):
    with open(path, "rb") as f:
        assert f.read(8) == b"\x89PNG\r\n\x1a\n", path
        while True:
            head = f.read(8)
            if len(head) < 8:
                return False
            length, kind = struct.unpack(">I4s", head)
            if kind == b"sRGB":
                return True
            if kind == b"IDAT":
                return False
            f.seek(length + 4, 1)


def render(libero_root):
    os.environ.setdefault("MUJOCO_GL", "egl")
    sys.path.insert(0, libero_root)
    from PIL import Image
    import mujoco
    from libero.libero import benchmark, get_libero_path
    import libero.libero as libero_pkg
    from libero.libero.envs import OffScreenRenderEnv

    assets = os.path.join(os.path.dirname(os.path.abspath(libero_pkg.__file__)), "assets")
    tagged = [rel for rel in TAGGED if has_srgb_chunk(os.path.join(assets, rel))]
    assert not tagged, f"{assets} still has sRGB-tagged textures {tagged}: use the training-look copy"
    os.makedirs(FRAMES, exist_ok=True)
    suite = benchmark.get_benchmark_dict()[SUITE]()
    import subprocess
    commit = subprocess.run(["git", "-C", libero_root, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    meta = {"suite": SUITE, "libero_commit": commit or None, "textures_look": "training (sRGB tag removed)",
            "mujoco": mujoco.__version__, "mujoco_gl": os.environ.get("MUJOCO_GL"),
            "textures": {rel: hashlib.sha1(open(os.path.join(assets, rel), "rb").read()).hexdigest() for rel in TAGGED},
            "frames": {}}
    for task_id in range(suite.n_tasks):
        task = suite.get_task(task_id)
        bddl = os.path.join(get_libero_path("bddl_files"), task.problem_folder, task.bddl_file)
        state = suite.get_task_init_states(task_id)[0]
        for res in (256, 224):
            env = OffScreenRenderEnv(bddl_file_name=bddl, camera_heights=res, camera_widths=res)
            env.seed(0)
            env.reset()
            obs = env.set_init_state(state)
            for _ in range(10):  # the official evaluation waits 10 steps for objects to settle
                obs, _, _, _ = env.step([0, 0, 0, 0, 0, 0, -1])
            cams = (("agentview_image", "agentview"), ("robot0_eye_in_hand_image", "wrist")) if res == 256 else \
                (("agentview_image", "agentview"),)
            for key, name in cams:
                img = np.ascontiguousarray(obs[key][::-1, ::-1])
                fname = f"task{task_id}_state0_{name}{res}.png"
                Image.fromarray(img).save(os.path.join(FRAMES, fname))
                meta["frames"][fname] = {"task": task_id, "task_description": task.language,
                                         "sha1": hashlib.sha1(img.tobytes()).hexdigest()}
            env.close()
        print(f"task {task_id} rendered: {task.language}", flush=True)
    with open(os.path.join(FRAMES, "frames.json"), "w") as f:
        json.dump(meta, f, indent=2)
        f.write("\n")


def resize(img, jpeg=True, method="lanczos3", quality=95):
    import tensorflow as tf
    t = tf.convert_to_tensor(np.ascontiguousarray(img), dtype=tf.uint8)
    if jpeg:
        t = tf.io.decode_image(tf.image.encode_jpeg(t, quality=quality), expand_animations=False, dtype=tf.uint8)
    t = tf.image.resize(t, (224, 224), method=method, antialias=True)
    return tf.cast(tf.clip_by_value(tf.round(t), 0, 255), tf.uint8).numpy()


def crop(img, scale=0.9):
    import tensorflow as tf
    t = tf.image.convert_image_dtype(tf.convert_to_tensor(img), tf.float32)[None]
    side = float(np.sqrt(scale)); off = (1 - side) / 2
    t = tf.image.crop_and_resize(t, [[off, off, off + side, off + side]], [0], (224, 224))
    return tf.image.convert_image_dtype(tf.clip_by_value(t[0], 0, 1), tf.uint8, saturate=True).numpy()


def changed(a, b):
    return float((np.abs(a.astype(np.int16) - b.astype(np.int16)).max(axis=2) > 0).mean())


def measure():
    import tensorflow as tf
    from PIL import Image

    meta = json.load(open(os.path.join(FRAMES, "frames.json")))

    def load(name):
        img = np.asarray(Image.open(os.path.join(FRAMES, name)).convert("RGB"))
        assert hashlib.sha1(np.ascontiguousarray(img).tobytes()).hexdigest() == meta["frames"][name]["sha1"], name
        return img

    rows = {"agentview": [], "wrist": []}
    tasks = sorted({v["task"] for v in meta["frames"].values()})
    for task in tasks:
        for cam in ("agentview", "wrist"):
            raw = load(f"task{task}_state0_{cam}256.png")
            pre = resize(raw)
            assert np.array_equal(pre, ip.resize_with_jpeg(raw, 224, "lanczos3")), "official resize differs from the runners"
            ref = crop(pre)
            r = {"task": task}
            for name, img in (("jpeg_off", crop(resize(raw, jpeg=False))), ("bilinear", crop(resize(raw, method="bilinear"))),
                              ("crop_off", pre), ("jpeg_q94", crop(resize(raw, quality=94))),
                              ("noise", ip.add_noise(ref, ip.noise_key(task, 0, 0, SUITE, seed=1)))):
                r[name] = ip.mean_abs_diff(ref, img)
                r[name + "_changed"] = changed(ref, img)
            r["jpeg_q94_before_crop"] = ip.mean_abs_diff(pre, resize(raw, quality=94))
            if cam == "agentview":
                r224 = crop(resize(load(f"task{task}_state0_agentview224.png")))
                r["render224"] = ip.mean_abs_diff(ref, r224)
                r["render224_changed"] = changed(ref, r224)
            rows[cam].append(r)
    out = {}
    for cam, rs in rows.items():
        out[cam] = {k: {"mean": float(np.mean([r[k] for r in rs])), "min": float(np.min([r[k] for r in rs])),
                        "max": float(np.max([r[k] for r in rs]))} for k in rs[0] if k != "task"}
    out["_frames"] = ("first policy frame of initial state 0 of the 10 LIBERO-Object tasks, CPU render with the "
                      "training-look textures (second_suite/frames/)")
    out["_noise_key"] = ip.noise_key(0, 0, 0, SUITE, seed=1).replace("task=0", "task=<task>")
    out["_tensorflow"] = tf.__version__
    with open(os.path.join(HERE, "sham_sizes.json"), "w") as f:
        json.dump(out, f, indent=2)
        f.write("\n")
    for cam in ("agentview", "wrist"):
        print(cam)
        for k, v in out[cam].items():
            print(f"  {k:22s} mean {v['mean']:.3f}  range {v['min']:.3f}-{v['max']:.3f}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["render"]:
        render(sys.argv[2])
    elif sys.argv[1:2] == ["measure"]:
        measure()
    else:
        sys.exit(__doc__)
