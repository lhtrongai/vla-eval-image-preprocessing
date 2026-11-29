"""Run OpenVLA-OFT's original LIBERO evaluation script unchanged and add a per-episode record.

Same idea as run_openvla_libero_logged.py: the wrapper imports experiments/robot/libero/run_libero_eval.py
from the OFT repo and replaces only names that script imported (get_libero_env, save_rollout_video,
prepare_observation to record the first input, resize_image_for_policy, unchanged unless a variant is set, and,
with IMAGE_VARIANT=noise only, get_processor). Every episode is appended to episodes.jsonl in OUT_DIR;
the initial state passed to the environment is checked against the LIBERO init file for (task_id, episode_idx).
With the default initial states, --num_trials_per_task N runs initial states 0..N-1 of every task.

Optional control (image steps: see image_pipeline.py):
    JPEG_ROUNDTRIP=off    resize third-person and wrist images without the JPEG round trip.
    IMAGE_VARIANT=bilinear|render224  change one more image step (render224 needs --env_img_res 224).
    IMAGE_VARIANT=jpeg_q94  sham control: the JPEG round trip of both images at quality 94 instead of 95.
    IMAGE_VARIANT=noise NOISE_SEED=k  sham control: every image the processor receives (third-person and wrist,
                          after the crop step) moves by one intensity level in every value.
    SAVE_POLICY_INPUTS=1  save each episode's first third-person and wrist input images as PNGs.
    CAMERA_TEXTURE_LOOKS="agentview=dark,robot0_eye_in_hand=training"  render each listed camera with its own
        texture look (see per_camera_textures.py); the looks go to run_meta.json and to every record.
Each record holds jpeg_input_mad (third-person and wrist): the mean absolute difference between the first
input images with and without the JPEG round trip; with bilinear or jpeg_q94, variant_input_mad is the same
difference between the official and the changed first inputs. With noise, noise_calls counts the processor calls of
the episode (two per query: third-person, then wrist) and noise_first_mad is the change on the first two calls.
run_meta.json holds camera_textures in every run: each camera's look and a hash of the texture content it renders.

Usage: OUT_DIR=/path/to/output python run_oft_libero_logged.py <OFT run_libero_eval.py arguments>
"""
import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import episode_logging as el  # noqa: E402
import image_pipeline as ip  # noqa: E402
import per_camera_textures as pct  # noqa: E402

CAMERA_LOOKS = pct.install_from_env()  # before any env is built; None (nothing patched) without the variable
OFT_ROOT = os.environ.get("OFT_ROOT", "/workspace/openvla-oft")
OUT_DIR = os.path.abspath(os.environ["OUT_DIR"])
sys.path.insert(0, OFT_ROOT)

import experiments.robot.libero.run_libero_eval as rle  # noqa: E402
import libero.libero as libero_pkg  # noqa: E402
from libero.libero import benchmark  # noqa: E402

parser = argparse.ArgumentParser(add_help=False)
parser.add_argument("--task_suite_name", default="libero_spatial")
parser.add_argument("--pretrained_checkpoint", default="")
parser.add_argument("--seed", default="7")
parser.add_argument("--num_steps_wait", type=int, default=10)
parser.add_argument("--center_crop", default="True")
parser.add_argument("--initial_states_path", default="DEFAULT")
parser.add_argument("--env_img_res", type=int, default=256)
args, _ = parser.parse_known_args()
assert args.initial_states_path == "DEFAULT", "the initial-state check assumes the default LIBERO init files"
assert args.env_img_res == ip.RENDER_RESOLUTION, "pass --env_img_res 224 exactly when IMAGE_VARIANT=render224"

# INIT_OFFSET=k: every task starts at stored initial state k (the same mechanism as
# instructions/run_with_instructions.py, used for the initial states 20-49 runs); episode i uses state k+i.
INIT_OFFSET = int(os.environ.get("INIT_OFFSET", "0"))
if INIT_OFFSET:
    from libero.libero.benchmark import Benchmark

    _original_get_task_init_states = Benchmark.get_task_init_states

    def _get_task_init_states_offset(self, i):
        return _original_get_task_init_states(self, i)[INIT_OFFSET:]

    Benchmark.get_task_init_states = _get_task_init_states_offset
suite = benchmark.get_benchmark_dict()[args.task_suite_name]()


class Tracker:
    task_id = -1
    episode_idx = -1
    expected_states = None
    init_hash = None
    steps = 0
    t0 = None
    fixtures = None
    frame_sha1 = None
    first_input_pending = False
    jpeg_input_mad = None
    variant_input_mad = None
    policy_input_png = None
    camera_looks = None
    noise_calls = 0
    noise_first_mad = None


T = Tracker()


class EnvRecorder:
    """Thin proxy around the LIBERO env: records the initial state, fixture poses and first frame, counts steps."""

    def __init__(self, env):
        self._env = env

    def __getattr__(self, name):
        return getattr(self._env, name)

    def set_init_state(self, state):
        T.episode_idx += 1
        T.init_hash = el.state_hash(state)
        expected = el.state_hash(T.expected_states[T.episode_idx])
        assert T.init_hash == expected, f"Initial state mismatch at task {T.task_id}, episode {T.episode_idx}"
        T.steps = 0
        T.t0 = time.time()
        T.frame_sha1 = None
        T.first_input_pending = True
        T.jpeg_input_mad = None
        T.variant_input_mad = None
        T.policy_input_png = None
        T.noise_calls = 0
        T.noise_first_mad = {}
        obs = self._env.set_init_state(state)
        T.fixtures = el.fixture_poses(self._env.env)
        T.camera_looks = pct.episode_record(self._env.env.sim)  # after the first render: plan built and checked
        return obs

    def step(self, action):
        T.steps += 1
        out = self._env.step(action)
        if T.steps == args.num_steps_wait:  # last settle step: its observation is the policy's first input
            obs = out[0]
            T.frame_sha1 = el.frame_hashes({k: obs[k] for k in ("agentview_image", "robot0_eye_in_hand_image")
                                            if k in obs})
        return out


_original_get_libero_env = rle.get_libero_env
_original_save_rollout_video = rle.save_rollout_video
_original_resize = rle.resize_image_for_policy
_original_prepare_observation = rle.prepare_observation
_original_get_processor = rle.get_processor


def get_libero_env(task, *a, **kw):
    T.task_id += 1
    T.episode_idx = -1
    assert task.name == suite.get_task(T.task_id).name, f"Task order mismatch at task {T.task_id}"
    T.expected_states = suite.get_task_init_states(T.task_id)
    env, task_description = _original_get_libero_env(task, *a, **kw)
    return EnvRecorder(env), task_description


def resize_image_for_policy(img, resize_size):
    if ip.JPEG_ROUNDTRIP == "off":
        return ip.resize_without_jpeg(img, resize_size)
    if ip.IMAGE_VARIANT == "bilinear":
        return ip.resize_with_jpeg(img, resize_size, "bilinear")
    if ip.IMAGE_VARIANT == "jpeg_q94":
        return ip.guarded(ip.resize_with_jpeg, img, resize_size, "lanczos3", quality=ip.JPEG_QUALITY)
    return _original_resize(img, resize_size)


def prepare_observation(obs, resize_size):
    observation, img = _original_prepare_observation(obs, resize_size)
    if T.first_input_pending:
        T.first_input_pending = False
        raw = {"full_image": rle.get_libero_image(obs), "wrist_image": rle.get_libero_wrist_image(obs)}
        T.jpeg_input_mad = {k: ip.mean_abs_diff(_original_resize(v, resize_size), ip.resize_without_jpeg(v, resize_size))
                            for k, v in raw.items()}
        if ip.IMAGE_VARIANT in ("bilinear", "jpeg_q94"):
            T.variant_input_mad = {k: ip.mean_abs_diff(_original_resize(v, resize_size), resize_image_for_policy(v, resize_size))
                                   for k, v in raw.items()}
        if ip.SAVE_POLICY_INPUTS:
            T.policy_input_png = {}
            for k, name in (("full_image", "agentview"), ("wrist_image", "wrist")):
                rel = f"policy_inputs/task{T.task_id:02d}_ep{T.episode_idx:02d}_{name}.png"
                ip.save_png(os.path.join(OUT_DIR, rel), observation[k])
                T.policy_input_png[k] = rel
    return observation, img


def noise_key_and_count():
    """Key of the next processor call of this episode (task, initial state, call index, suite); counts the call."""
    index = T.noise_calls
    T.noise_calls += 1
    return ip.noise_key(T.task_id, INIT_OFFSET + T.episode_idx, index, args.task_suite_name), index


def record_noise(index, before, after):
    if index < 2:  # the first query: third-person image, then wrist image
        T.noise_first_mad[("full_image", "wrist_image")[index]] = ip.mean_abs_diff(before, after)


def get_processor(cfg):
    """The original processor, wrapped so that every image it receives gets the noise control (IMAGE_VARIANT=noise)."""
    return ip.NoisyProcessor(_original_get_processor(cfg), noise_key_and_count, record_noise)


def save_rollout_video(rollout_images, idx, success, task_description, log_file=None):
    record = {
        "suite": args.task_suite_name,
        "task_id": T.task_id,
        "task_description": task_description,
        "episode_idx": T.episode_idx,
        "init_offset": INIT_OFFSET,
        "initial_state": INIT_OFFSET + T.episode_idx,
        "init_state_sha1": T.init_hash,
        "success": bool(success),
        "env_steps": T.steps,
        "wall_time_s": round(time.time() - T.t0, 2),
        "global_episode": idx,
        "fixtures": T.fixtures,
        "frame_sha1": T.frame_sha1,
        "jpeg_input_mad": T.jpeg_input_mad,
        "policy_input_png": T.policy_input_png,
    }
    if T.camera_looks:
        record["camera_texture_looks"] = T.camera_looks
    if ip.IMAGE_VARIANT in ("bilinear", "jpeg_q94"):
        record["variant_input_mad"] = T.variant_input_mad
    if ip.IMAGE_VARIANT == "noise":
        record["noise_calls"] = T.noise_calls
        record["noise_first_mad"] = T.noise_first_mad
    EPISODES.write(json.dumps(record) + "\n")
    EPISODES.flush()
    return _original_save_rollout_video(rollout_images, idx, success, task_description, log_file=log_file)


def run_metadata():
    libero_dir = os.path.dirname(os.path.abspath(libero_pkg.__file__))
    meta = {
        "argv": sys.argv[1:],
        "suite": args.task_suite_name,
        "checkpoint": args.pretrained_checkpoint,
        "seed": args.seed,
        "image_pipeline": ip.settings(args.center_crop, args.task_suite_name),
        "init_offset": INIT_OFFSET,
        "oft_commit": subprocess.run(["git", "-C", OFT_ROOT, "rev-parse", "HEAD"],
                                     capture_output=True, text=True).stdout.strip(),
        "versions": el.versions(("tensorflow",)),
        "libero_package": libero_dir,
        "textures": el.texture_state(os.path.join(libero_dir, "assets")),
        "camera_textures": pct.camera_texture_identity(os.path.join(libero_dir, "assets")),
        "camera_texture_looks": pct.describe(),
        "start_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "code_sha256": ip.file_sha256([os.path.abspath(__file__), ip.__file__, el.__file__, pct.__file__]),
        **{k: v for k, v in el.host_info().items() if k != "time"},
    }
    try:
        from huggingface_hub import snapshot_download
        meta["checkpoint_snapshot"] = snapshot_download(args.pretrained_checkpoint, local_files_only=True)
    except Exception as e:  # noqa: BLE001
        meta["checkpoint_snapshot"] = f"unresolved: {e}"
    return meta


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    episodes_path = os.path.join(OUT_DIR, "episodes.jsonl")
    assert not os.path.exists(episodes_path), f"{episodes_path} already exists; use a new OUT_DIR"
    os.chdir(OUT_DIR)  # the original script writes rollout videos relative to the working directory
    with open("run_meta.json", "w") as f:
        json.dump(run_metadata(), f, indent=2)
    EPISODES = open(episodes_path, "a")
    rle.get_libero_env = get_libero_env
    rle.save_rollout_video = save_rollout_video
    rle.resize_image_for_policy = resize_image_for_policy
    rle.prepare_observation = prepare_observation
    if ip.IMAGE_VARIANT == "noise":
        rle.get_processor = get_processor
    rle.eval_libero()
    EPISODES.close()
