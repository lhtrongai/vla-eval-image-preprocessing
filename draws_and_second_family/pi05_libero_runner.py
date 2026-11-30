"""π0.5 LIBERO client of draws_and_second_family/PLAN.md, sections 3.2 to 3.5 (Python 3.8, openpi's LIBERO environment).

`run` is openpi's examples/libero/main.py (at the openpi commit of cells.json) with the four changes of section 3.2:
  1. every episode is appended to episodes.jsonl in OUT_DIR in the format of the other cells (task, initial state and
     its hash, success, environment steps, fixtures, first frames), and run_meta.json records the run;
  2. with IMAGE_VARIANT=noise and NOISE_SEED=S, the two 224 x 224 images sent at query q move by exactly one level in
     every value (scripts/image_pipeline.py, add_noise and noise_key, unchanged), with call 2q for the third-person
     image and 2q + 1 for the wrist image; every query also carries its sampling key
     pi05-sampling|suite=<suite>|task=T|state=I|query=Q, which the server turns into the policy's sampling noise;
  3. no video is written;
  4. an error stops the run (the original loop catches every exception and scores the episode as a failure).
Everything else is the original loop: the task suite, LIBERO's stored initial states, a new environment per task
rendered at 256 x 256 with env.seed(seed), 10 settle steps with the dummy action, both images rotated by 180 degrees and
resized with pad to 224 x 224 by openpi_client.image_tools, the 8-dimensional state, a chunk of actions every
replan_steps steps, at most 520 policy steps on LIBERO-10.
Each episode also records, for the validity checks of section 5: the queries, the noise calls, whether every noise call
moved every value by exactly one level, and how many answers named another sampling key or reported images that differ
from the ones sent (both must be 0).

Other modes, for the checks of section 3.5 (none of them records a success):
  record  --out F.npz --pairs T:I ...   first policy input (after the settle steps) of each (task, initial state)
  query   --obs F.npz --out G.npz [--noise-seed S] [--repeat N]   send them with their sampling keys (query 0),
          optionally with the noise of seed S on both images; saves actions, server digests and received digests
  timing  --steps 100 --out F.json   from initial state 0 of every task: policy steps with the success signal ignored;
          the first query of the run is sent once before the timing and not counted (it compiles on a new server)
  compare A.npz B.npz   bit-for-bit comparison of the actions (exit 0 identical, 1 not)

Usage: OUT_DIR=... python pi05_libero_runner.py run --host 127.0.0.1 --port 8000 --resize_size 224 --replan_steps 5 \
           --task_suite_name libero_10 --num_steps_wait 10 --num_trials_per_task 50 --seed 7
"""
import argparse
import collections
import hashlib
import json
import math
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import episode_logging as el  # noqa: E402
import image_pipeline as ip  # noqa: E402

LIBERO_DUMMY_ACTION = [0.0] * 6 + [-1.0]
LIBERO_ENV_RESOLUTION = 256  # resolution used to render training data
MAX_STEPS = {"libero_spatial": 220, "libero_object": 280, "libero_goal": 300, "libero_10": 520, "libero_90": 400}
IMAGE_KEYS = ("observation/image", "observation/wrist_image")

assert ip.IMAGE_VARIANT in ("", "noise"), f"π0.5 cells run without an image change or with the noise, not {ip.IMAGE_VARIANT!r}"
assert ip.JPEG_ROUNDTRIP == "on", "JPEG_ROUNDTRIP is an OpenVLA image step; leave it unset for π0.5 (no JPEG step runs)"
NOISE = ip.IMAGE_VARIANT == "noise"


def sampling_key(suite, task_id, state, query):
    return f"pi05-sampling|suite={suite}|task={int(task_id)}|state={int(state)}|query={int(query)}"


def sha1(a):
    return hashlib.sha1(np.ascontiguousarray(np.asarray(a)).tobytes()).hexdigest()


def _quat2axisangle(quat):
    """Copied from openpi's examples/libero/main.py (itself copied from robosuite)."""
    # clip quaternion
    if quat[3] > 1.0:
        quat[3] = 1.0
    elif quat[3] < -1.0:
        quat[3] = -1.0

    den = np.sqrt(1.0 - quat[3] * quat[3])
    if math.isclose(den, 0.0):
        # This is (close to) a zero degree rotation, immediately return
        return np.zeros(3)

    return (quat[:3] * 2.0 * math.acos(quat[3])) / den


def _get_libero_env(task, resolution, seed):
    """Initializes and returns the LIBERO environment, along with the task description (openpi's main.py)."""
    from libero.libero import get_libero_path
    from libero.libero.envs import OffScreenRenderEnv

    task_description = task.language
    task_bddl_file = pathlib.Path(get_libero_path("bddl_files")) / task.problem_folder / task.bddl_file
    env_args = {"bddl_file_name": task_bddl_file, "camera_heights": resolution, "camera_widths": resolution}
    env = OffScreenRenderEnv(**env_args)
    env.seed(seed)  # IMPORTANT: seed seems to affect object positions even when using fixed initial state
    return env, task_description


def policy_images(obs, resize_size):
    """The two images of openpi's main.py: rotated by 180 degrees, resized with pad, uint8."""
    from openpi_client import image_tools

    img = np.ascontiguousarray(obs["agentview_image"][::-1, ::-1])
    wrist_img = np.ascontiguousarray(obs["robot0_eye_in_hand_image"][::-1, ::-1])
    img = image_tools.convert_to_uint8(image_tools.resize_with_pad(img, resize_size, resize_size))
    wrist_img = image_tools.convert_to_uint8(image_tools.resize_with_pad(wrist_img, resize_size, resize_size))
    return img, wrist_img


def element(img, wrist_img, obs, task_description):
    return {
        "observation/image": img,
        "observation/wrist_image": wrist_img,
        "observation/state": np.concatenate(
            (obs["robot0_eef_pos"], _quat2axisangle(obs["robot0_eef_quat"]), obs["robot0_gripper_qpos"])),
        "prompt": str(task_description),
    }


class Query:
    """Sends one observation with its sampling key and, in a noise cell, the noise on both images; checks the answer."""

    def __init__(self, client, suite, noise_seed=None):
        self.client = client
        self.suite = suite
        self.noise_seed = noise_seed

    def __call__(self, elem, task_id, state, q, stats):
        sent = dict(elem)
        if self.noise_seed is not None:
            for j, k in enumerate(IMAGE_KEYS):
                before = np.asarray(elem[k], dtype=np.uint8)
                after = ip.guarded(ip.add_noise, before, ip.noise_key(task_id, state, 2 * q + j, self.suite,
                                                                      seed=self.noise_seed))
                step = np.abs(after.astype(np.int16) - before.astype(np.int16))
                stats["noise_calls"] += 1
                if not (step.min() == 1 and step.max() == 1):
                    stats["noise_not_one_level"] += 1
                if q == 0:
                    stats["noise_first_mad"][k.split("/")[1]] = ip.mean_abs_diff(before, after)
                sent[k] = after
        key = sampling_key(self.suite, task_id, state, q)
        sent["sampling_key"] = key
        out = self.client.infer(sent)
        if out.get("sampling_key") != key:
            stats["key_mismatch"] += 1
        if out.get("received_sha1") != {k: sha1(sent[k]) for k in IMAGE_KEYS}:
            stats["image_mismatch"] += 1
        stats["queries"] += 1
        return out


def new_stats():
    return {"queries": 0, "noise_calls": 0, "noise_not_one_level": 0, "noise_first_mad": {}, "key_mismatch": 0,
            "image_mismatch": 0}


def connect(host, port):
    from openpi_client import websocket_client_policy as _websocket_client_policy

    return _websocket_client_policy.WebsocketClientPolicy(host, port)


def run_metadata(args, argv, server_meta):
    import libero.libero as libero_pkg

    libero_dir = os.path.dirname(os.path.abspath(libero_pkg.__file__))
    noise = None
    if NOISE:
        noise = {"seed": ip.NOISE_SEED, "key_first": ip.noise_key(0, 0, 0, args.task_suite_name),
                 "what": "+1 or -1 on every value of both 224 x 224 images sent at each query (call 2q third-person, "
                         "2q + 1 wrist), from SHAKE-256 of noise-control|suite|seed|task|state|call, reflected at 0 "
                         "and 255"}
    smi = shutil.which("nvidia-smi")
    gpu = subprocess.run([smi, "--query-gpu=name", "--format=csv,noheader"], capture_output=True,
                         text=True).stdout.strip() if smi else None
    # the GPU from nvidia-smi, not from torch: this environment's torch never touches the GPU
    host = {"host": platform.node(), "runpod_pod_id": os.environ.get("RUNPOD_POD_ID"), "gpu": gpu,
            "gpu_driver": el.gpu_driver(), "cpu": el.cpu_model(), "mujoco_gl": os.environ.get("MUJOCO_GL")}
    return {
        "argv": argv,
        "suite": args.task_suite_name,
        "policy": "pi05",
        "seed": args.seed,
        "env_seed": args.seed,
        "image_pipeline": {"policy_images": "openpi: rotate 180 degrees, resize_with_pad to 224 x 224 (PIL bilinear)",
                           "image_variant": ip.IMAGE_VARIANT or "none", "noise": noise},
        "sampling_key_first": sampling_key(args.task_suite_name, 0, 0, 0),
        "server": server_meta.get("draws_server") if isinstance(server_meta, dict) else None,
        "libero_package": libero_dir,
        "libero_commit": el.git_commit(os.path.dirname(os.path.dirname(libero_dir))),
        "openpi_client": os.path.dirname(os.path.abspath(sys.modules["openpi_client"].__file__)),
        "versions": dict(el.versions(), python=platform.python_version()),
        "textures": el.texture_state(os.path.join(libero_dir, "assets")),
        "start_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "code_sha256": ip.file_sha256([os.path.abspath(__file__), ip.__file__, el.__file__]),
        **host,
    }


def run(args, argv):
    from libero.libero import benchmark
    import tqdm

    out_dir = os.path.abspath(os.environ["OUT_DIR"])
    os.makedirs(out_dir, exist_ok=True)
    episodes_path = os.path.join(out_dir, "episodes.jsonl")
    assert not os.path.exists(episodes_path), f"{episodes_path} already exists; use a new OUT_DIR"

    # Set random seed
    np.random.seed(args.seed)

    # Initialize LIBERO task suite
    benchmark_dict = benchmark.get_benchmark_dict()
    task_suite = benchmark_dict[args.task_suite_name]()
    num_tasks_in_suite = task_suite.n_tasks
    max_steps = MAX_STEPS[args.task_suite_name]
    tasks = range(num_tasks_in_suite) if args.tasks is None else args.tasks   # --tasks: tests only

    client = connect(args.host, args.port)
    with open(os.path.join(out_dir, "run_meta.json"), "w") as f:
        json.dump(run_metadata(args, argv, client.get_server_metadata()), f, indent=2)
    query = Query(client, args.task_suite_name, ip.NOISE_SEED if NOISE else None)
    episodes = open(episodes_path, "a")

    # Start evaluation
    total_episodes, total_successes = 0, 0
    for task_id in tqdm.tqdm(tasks):
        # Get task
        task = task_suite.get_task(task_id)

        # Get default LIBERO initial states
        initial_states = task_suite.get_task_init_states(task_id)

        # Initialize LIBERO environment and task description
        env, task_description = _get_libero_env(task, LIBERO_ENV_RESOLUTION, args.seed)

        # Start episodes
        task_episodes, task_successes = 0, 0
        for episode_idx in tqdm.tqdm(range(args.num_trials_per_task)):
            print(f"\nTask: {task_description}", flush=True)
            t0 = time.time()

            # Reset environment
            env.reset()
            action_plan = collections.deque()

            # Set initial states
            obs = env.set_init_state(initial_states[episode_idx])
            fixtures = el.fixture_poses(env.env)
            frame_sha1 = None
            stats = new_stats()
            first_key = None

            # Setup
            t = 0
            steps = 0
            done = False
            print(f"Starting episode {task_episodes + 1}...", flush=True)
            while t < max_steps + args.num_steps_wait:
                # IMPORTANT: Do nothing for the first few timesteps because the simulator drops objects
                # and we need to wait for them to fall
                if t < args.num_steps_wait:
                    obs, reward, done, info = env.step(LIBERO_DUMMY_ACTION)
                    steps += 1
                    t += 1
                    if t == args.num_steps_wait:   # the first observation the policy sees
                        frame_sha1 = el.frame_hashes({k: obs[k] for k in ("agentview_image", "robot0_eye_in_hand_image")})
                    continue

                # Get preprocessed image
                # IMPORTANT: rotate 180 degrees to match train preprocessing
                img, wrist_img = policy_images(obs, args.resize_size)

                if not action_plan:
                    # Finished executing previous action chunk -- compute new chunk
                    q = stats["queries"]
                    if q == 0:
                        first_key = sampling_key(args.task_suite_name, task_id, episode_idx, 0)
                    action_chunk = query(element(img, wrist_img, obs, task_description), task_id, episode_idx, q,
                                         stats)["actions"]
                    assert (
                        len(action_chunk) >= args.replan_steps
                    ), f"We want to replan every {args.replan_steps} steps, but policy only predicts {len(action_chunk)} steps."
                    action_plan.extend(action_chunk[: args.replan_steps])

                action = action_plan.popleft()

                # Execute action in environment
                obs, reward, done, info = env.step(action.tolist())
                steps += 1
                if done:
                    task_successes += 1
                    total_successes += 1
                    break
                t += 1

            task_episodes += 1
            total_episodes += 1
            record = {
                "suite": args.task_suite_name, "task_id": task_id, "task_description": task_description,
                "episode_idx": episode_idx, "initial_state": episode_idx,
                "init_state_sha1": el.state_hash(initial_states[episode_idx]), "success": bool(done),
                "env_steps": steps, "wall_time_s": round(time.time() - t0, 2), "global_episode": total_episodes,
                "env_seed": args.seed, "fixtures": fixtures, "frame_sha1": frame_sha1,
                "queries": stats["queries"], "sampling_key_first": first_key,
                "key_mismatch": stats["key_mismatch"], "image_mismatch": stats["image_mismatch"],
            }
            if NOISE:
                record.update(noise_calls=stats["noise_calls"], noise_not_one_level=stats["noise_not_one_level"],
                              noise_first_mad=stats["noise_first_mad"],
                              noise_key_first=ip.noise_key(task_id, episode_idx, 0, args.task_suite_name))
            episodes.write(json.dumps(record) + "\n")
            episodes.flush()

            # Log current results (the log of the original script)
            print(f"Success: {done}", flush=True)
            print(f"# episodes completed so far: {total_episodes}", flush=True)
            print(f"# successes: {total_successes} ({total_successes / total_episodes * 100:.1f}%)", flush=True)

        # Log final results
        print(f"Current task success rate: {float(task_successes) / float(task_episodes)}", flush=True)
        print(f"Current total success rate: {float(total_successes) / float(total_episodes)}", flush=True)

    episodes.close()
    print(f"Total success rate: {float(total_successes) / float(total_episodes)}", flush=True)
    print(f"Total episodes: {total_episodes}", flush=True)
    meta_path = os.path.join(out_dir, "run_meta.json")
    meta = json.load(open(meta_path))
    meta.update(end_time=time.strftime("%Y-%m-%d %H:%M:%S"), episodes=total_episodes)
    with open(meta_path, "w") as f:
        json.dump(meta, f, indent=2)


# ------------------------------------------------------------------ checks of section 3.5 (no success recorded)
def first_observations(suite_name, pairs, resize_size, num_steps_wait, seed):
    """The first policy input (after the settle steps) of each (task, initial state), as the run would send it."""
    from libero.libero import benchmark

    suite = benchmark.get_benchmark_dict()[suite_name]()
    out = []
    for task_id, state in pairs:
        env, desc = _get_libero_env(suite.get_task(task_id), LIBERO_ENV_RESOLUTION, seed)
        env.reset()
        obs = env.set_init_state(suite.get_task_init_states(task_id)[state])
        for _ in range(num_steps_wait):
            obs, _, _, _ = env.step(LIBERO_DUMMY_ACTION)
        img, wrist = policy_images(obs, resize_size)
        out.append(element(img, wrist, obs, desc))
        env.close()
    return out


def save_observations(path, pairs, elems):
    np.savez(path, pairs=np.asarray(pairs, dtype=np.int64),
             image=np.stack([e["observation/image"] for e in elems]),
             wrist_image=np.stack([e["observation/wrist_image"] for e in elems]),
             state=np.stack([e["observation/state"] for e in elems]),
             prompt=np.asarray([e["prompt"] for e in elems]))


def load_observations(path):
    d = np.load(path)
    elems = [{"observation/image": d["image"][i], "observation/wrist_image": d["wrist_image"][i],
              "observation/state": d["state"][i], "prompt": str(d["prompt"][i])} for i in range(len(d["pairs"]))]
    return [tuple(int(x) for x in p) for p in d["pairs"]], elems


def query_stored(args):
    """Sends the stored observations `repeat` times in one connection; saves the answers of the first pass, and reports
    whether every later pass returned bit-identical actions."""
    pairs, elems = load_observations(args.obs)
    client = connect(args.host, args.port)
    query = Query(client, args.task_suite_name, args.noise_seed)
    stats = new_stats()
    passes = []
    for _ in range(args.repeat):
        answers = []
        for (task_id, state), e in zip(pairs, elems):
            answers.append(query(e, task_id, state, 0, stats))
        passes.append(answers)
    first = passes[0]
    actions = [np.asarray(o["actions"]) for o in first]
    repeat_identical = all(np.asarray(o["actions"]).dtype == a.dtype and np.asarray(o["actions"]).tobytes() == a.tobytes()
                           for later in passes[1:] for o, a in zip(later, actions))
    np.savez(args.out, actions=np.stack(actions), keys=np.asarray([o.get("sampling_key") for o in first]),
             noise_sha1=np.asarray([o.get("noise_sha1") for o in first]),
             received_sha1=np.asarray([[o["received_sha1"][k] for k in IMAGE_KEYS] for o in first]),
             clean_sha1=np.asarray([[sha1(e[k]) for k in IMAGE_KEYS] for e in elems]), pairs=np.asarray(pairs))
    summary = {"answers": len(first), "passes": args.repeat, "repeat_identical": bool(repeat_identical),
               "queries": stats["queries"], "noise_calls": stats["noise_calls"],
               "noise_not_one_level": stats["noise_not_one_level"], "key_mismatch": stats["key_mismatch"],
               "image_mismatch": stats["image_mismatch"], "dtype": str(actions[0].dtype),
               "shape": list(actions[0].shape), "server": client.get_server_metadata().get("draws_server")}
    print("QUERY_SUMMARY " + json.dumps(summary), flush=True)
    return summary


def compare(a_path, b_path):
    """Bit-for-bit comparison of the actions (and keys) of two query files."""
    a, b = np.load(a_path), np.load(b_path)
    same = (a["actions"].dtype == b["actions"].dtype and a["actions"].shape == b["actions"].shape
            and a["actions"].tobytes() == b["actions"].tobytes() and list(a["keys"]) == list(b["keys"]))
    print(f"COMPARE {'IDENTICAL' if same else 'DIFFERENT'} {len(a['actions'])} and {len(b['actions'])} answers",
          flush=True)
    return same


def timing(args):
    """t: seconds per policy step (simulation, image steps and queries); o: seconds per episode start (reset, initial
    state, settle steps, plus a fiftieth of making the task's environment)."""
    from libero.libero import benchmark

    suite = benchmark.get_benchmark_dict()[args.task_suite_name]()
    client = connect(args.host, args.port)
    query = Query(client, args.task_suite_name, None)
    starts, makes, step_time, n_steps = [], [], 0.0, 0
    warm = False
    for task_id in range(suite.n_tasks):
        t0 = time.time()
        env, desc = _get_libero_env(suite.get_task(task_id), LIBERO_ENV_RESOLUTION, args.seed)
        makes.append(time.time() - t0)
        t0 = time.time()
        env.reset()
        obs = env.set_init_state(suite.get_task_init_states(task_id)[0])
        for _ in range(args.num_steps_wait):
            obs, _, _, _ = env.step(LIBERO_DUMMY_ACTION)
        starts.append(time.time() - t0)
        if not warm:   # the first query of the server process compiles: sent once, not timed
            img, wrist = policy_images(obs, args.resize_size)
            query(element(img, wrist, obs, desc), task_id, 0, 0, new_stats())
            warm = True
        plan = collections.deque()
        stats = new_stats()
        t0 = time.time()
        for _ in range(args.steps):
            img, wrist = policy_images(obs, args.resize_size)
            if not plan:
                plan.extend(query(element(img, wrist, obs, desc), task_id, 0, stats["queries"], stats)["actions"]
                            [: args.replan_steps])
            obs, _, _, _ = env.step(plan.popleft().tolist())   # done is ignored and not recorded
        step_time += time.time() - t0
        n_steps += args.steps
        env.close()
    t = step_time / n_steps
    o = float(np.mean(starts)) + float(np.mean(makes)) / args.num_trials_per_task
    out = {"t_seconds_per_policy_step": t, "o_seconds_per_episode_start": o, "policy_steps": n_steps,
           "tasks": suite.n_tasks}
    with open(args.out, "w") as f:
        json.dump(out, f, indent=2)
    print("TIMING " + json.dumps(out), flush=True)
    return out


def parser():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)

    def common(p):
        p.add_argument("--host", default="127.0.0.1")
        p.add_argument("--port", type=int, default=8000)
        p.add_argument("--resize_size", type=int, default=224)
        p.add_argument("--replan_steps", type=int, default=5)
        p.add_argument("--task_suite_name", default="libero_10")
        p.add_argument("--num_steps_wait", type=int, default=10)
        p.add_argument("--num_trials_per_task", type=int, default=50)
        p.add_argument("--seed", type=int, default=7)

    p = sub.add_parser("run")
    common(p)
    p.add_argument("--tasks", type=int, nargs="+", help="tests only: run these tasks")
    p = sub.add_parser("record")
    common(p)
    p.add_argument("--out", required=True)
    p.add_argument("--pairs", nargs="+", required=True, help="task:state")
    p = sub.add_parser("query")
    common(p)
    p.add_argument("--obs", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--noise-seed", type=int)
    p.add_argument("--repeat", type=int, default=1)
    p = sub.add_parser("timing")
    common(p)
    p.add_argument("--steps", type=int, default=100)
    p.add_argument("--out", required=True)
    p = sub.add_parser("compare")
    p.add_argument("a")
    p.add_argument("b")
    return ap


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    a = parser().parse_args(argv)
    if a.mode == "run":
        run(a, argv[1:])
    elif a.mode == "record":
        pairs = [tuple(int(x) for x in p.split(":")) for p in a.pairs]
        save_observations(a.out, pairs, first_observations(a.task_suite_name, pairs, a.resize_size, a.num_steps_wait,
                                                           a.seed))
        print(f"RECORDED {len(pairs)} observations", flush=True)
    elif a.mode == "query":
        query_stored(a)
    elif a.mode == "timing":
        timing(a)
    elif a.mode == "compare":
        sys.exit(0 if compare(a.a, a.b) else 1)


if __name__ == "__main__":
    main()
