"""Run scripts/run_openvla_libero_logged.py unchanged and also save the simulator state after every control step.

The per-episode record (episodes.jsonl, run_meta.json) is the one of the logged runner. This file only reads the
simulator: it subclasses the runner's environment proxy, copies the MuJoCo state, the executed action and the contacts
after each step, and writes them when the episode ends. Any error in this code stops the run (image_pipeline.guarded)
instead of counting as a failed episode.

OUT_DIR/states/taskTT_epEE.npz holds, for an episode of K control steps (10 settle steps included):
    sim_state      float64 (K+1, 1+nq+nv)  time, qpos and qvel; row 0 is the stored initial state, row k is after step k
    action         float64 (K, 7)          action passed to env.step (gripper: -1 open, +1 close)
    eef_pos        float64 (K+1, 3)        position of the gripper site
    contact_offset int32   (K+2,)          contacts of row k are contact_*[contact_offset[k]:contact_offset[k+1]]
    contact_geom   int16   (N, 2)          MuJoCo geom ids of each contact
    contact_dist   float32 (N,)            penetration distance of each contact (negative: overlap)
    success        bool ()
OUT_DIR/states/taskTT_model.json holds the names needed to read these arrays (bodies, geoms, joints and their addresses,
gripper geoms, objects of interest) and OUT_DIR/states/taskTT_model.xml the MuJoCo model of the task's first episode.
Fixture placement changes with every reset; it is in the "fixtures" field of episodes.jsonl.

Usage: OUT_DIR=/path/to/output python run_openvla_libero_states.py <run_libero_eval.py arguments>
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.environ.get("LOGGED_RUNNER_DIR", os.path.dirname(os.path.abspath(__file__))))
import image_pipeline as ip  # noqa: E402
import run_openvla_libero_logged as base  # noqa: E402

STATES_DIR = os.path.join(base.OUT_DIR, "states")


def model_names(env):
    """Names and addresses of the compiled model, plus the gripper geoms and the task's objects of interest."""
    problem = env.env                      # the LIBERO problem env inside OffScreenRenderEnv
    m = problem.sim.model._model           # mujoco.MjModel
    robot = problem.robots[0]
    return {
        "bodies": [m.body(i).name for i in range(m.nbody)],
        "geoms": [m.geom(i).name for i in range(m.ngeom)],
        "geom_bodyid": [int(v) for v in m.geom_bodyid],
        "body_rootid": [int(v) for v in m.body_rootid],
        "joints": [{"name": m.joint(i).name, "type": int(m.jnt_type[i]), "qposadr": int(m.jnt_qposadr[i]),
                    "dofadr": int(m.jnt_dofadr[i])} for i in range(m.njnt)],
        "nq": int(m.nq), "nv": int(m.nv),
        "gripper_geoms": {k: list(v) for k, v in robot.gripper.important_geoms.items()},
        "objects": {k: v.root_body for k, v in problem.objects_dict.items()},
        "object_joints": {k: list(v.joints) for k, v in problem.objects_dict.items()},
        "obj_of_interest": list(problem.obj_of_interest),
        "goal": problem.parsed_problem["goal_state"],
        "control_freq": problem.control_freq,
    }


class StateLog:
    """Rows of the running episode."""

    def begin(self, env):
        self.rows, self.actions, self.eef, self.offset, self.geoms, self.dist = [], [], [], [0], [], []
        if base.T.episode_idx == 0:
            os.makedirs(STATES_DIR, exist_ok=True)
            head = os.path.join(STATES_DIR, f"task{base.T.task_id:02d}_model")
            with open(head + ".json", "w") as f:
                json.dump(model_names(env), f)
            with open(head + ".xml", "w") as f:
                f.write(env.env.sim.model.get_xml())
        self.row(env)

    def row(self, env):
        sim = env.env.sim
        data = sim.data._data              # mujoco.MjData
        self.rows.append(np.array(sim.get_state().flatten(), dtype=np.float64))
        self.eef.append(np.array(data.site_xpos[env.env.robots[0].eef_site_id], dtype=np.float64))
        n = int(data.ncon)
        self.geoms.append(np.array(data.contact.geom[:n], dtype=np.int16).reshape(n, 2))
        self.dist.append(np.array(data.contact.dist[:n], dtype=np.float32).reshape(n))
        self.offset.append(self.offset[-1] + n)

    def add(self, env, action):
        self.actions.append(np.array(action, dtype=np.float64))
        self.row(env)

    def write(self, success):
        assert len(self.actions) == base.T.steps == len(self.rows) - 1, "a control step is missing from the state log"
        name = f"task{base.T.task_id:02d}_ep{base.T.episode_idx:02d}.npz"
        np.savez_compressed(
            os.path.join(STATES_DIR, name), sim_state=np.stack(self.rows), action=np.stack(self.actions),
            eef_pos=np.stack(self.eef), contact_offset=np.array(self.offset, dtype=np.int32),
            contact_geom=np.concatenate(self.geoms), contact_dist=np.concatenate(self.dist), success=np.bool_(success))


LOG = StateLog()


class StateRecorder(base.EnvRecorder):
    """The logged runner's proxy, plus one state row after set_init_state and after every step."""

    def set_init_state(self, state):
        obs = super().set_init_state(state)
        ip.guarded(LOG.begin, self._env)
        return obs

    def step(self, action):
        out = super().step(action)
        ip.guarded(LOG.add, self._env, action)
        return out


def save_rollout_video(rollout_images, idx, success, task_description, log_file=None):
    ip.guarded(LOG.write, success)
    return base.save_rollout_video(rollout_images, idx, success, task_description, log_file=log_file)


def main():
    """The main block of the logged runner, with the two names above in place of its own."""
    rle = base.rle
    os.makedirs(base.OUT_DIR, exist_ok=True)
    episodes_path = os.path.join(base.OUT_DIR, "episodes.jsonl")
    assert not os.path.exists(episodes_path), f"{episodes_path} already exists; use a new OUT_DIR"
    os.chdir(base.OUT_DIR)
    meta = base.run_metadata()
    meta["state_logging"] = {"runner_sha256": ip.file_sha256([os.path.abspath(__file__)]), "states_dir": "states"}
    with open("run_meta.json", "w") as f:
        json.dump(meta, f, indent=2)
    base.EPISODES = open(episodes_path, "a")
    base.EnvRecorder = StateRecorder       # get_libero_env of the logged runner looks the name up at call time
    rle.get_libero_env = base.get_libero_env
    rle.save_rollout_video = save_rollout_video
    rle.get_libero_image = base.get_libero_image
    if ip.IMAGE_VARIANT == "noise":
        rle.get_processor = base.get_processor
    rle.eval_libero()
    base.EPISODES.close()


if __name__ == "__main__":
    main()
