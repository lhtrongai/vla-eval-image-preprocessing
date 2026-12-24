"""Reduce the state files of a cell to one small file of per-step traces (positions in 0.1 mm steps).

Usage: python state_logging/export_traces.py <cell> <output .npz>

    key      (E, 2)   task_id, episode_idx of each episode
    offset   (E+1,)   rows of episode i are offset[i]:offset[i+1]; row 0 is the initial state, row k is after step k
    eef      (R, 3)   gripper position, target (R, 3) and goal (R, 3): positions of the target bowl and the plate,
                      all int16 in units of 0.1 mm, relative to `origin`
    fingers  (R, 2)   left and right finger touch the target
    action   (R, 7)   float32; the action executed from this row (zeros in the last row of an episode)
"""
import json
import os
import sys

import numpy as np

from analyze_states import Episode, load_cell

UNIT = 1e-4


def main(cell, path):
    keys, models = sorted(load_cell(cell)), {}
    parts = {k: [] for k in ("eef", "target", "goal", "fingers", "action")}
    for task, ep in keys:
        if task not in models:
            with open(os.path.join(cell, "states", f"task{task:02d}_model.json")) as f:
                models[task] = json.load(f)
        e, goal = Episode(cell, task, ep, models[task]), models[task]["goal"][0][2]
        parts["eef"].append(e.eef)
        parts["target"].append(e.position[e.target])
        parts["goal"].append(e.position[goal])
        parts["fingers"].append(e.finger.T)
        parts["action"].append(np.vstack([e.action, np.zeros(7)]).astype(np.float32))
    offset = np.concatenate([[0], np.cumsum([len(x) for x in parts["eef"]])])
    out = {k: np.concatenate(v) for k, v in parts.items()}
    origin = np.array([0.0, 0.0, 0.9])
    for k in ("eef", "target", "goal"):
        scaled = np.round((out[k] - origin) / UNIT)
        assert np.abs(scaled).max() < 32767, f"{k} leaves the range of int16"
        out[k] = scaled.astype(np.int16)
    np.savez_compressed(path, key=np.array(keys, dtype=np.int16), offset=offset.astype(np.int32), origin=origin, **out)
    print(path, len(keys), "episodes", int(offset[-1]), "rows", os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main(*sys.argv[1:3])
