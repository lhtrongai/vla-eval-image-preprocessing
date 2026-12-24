"""Save the last simulator state of every failed run (to look at how it ended) and print the pose of the bowls that
ended resting on the plate, released: tilt from upright and height above the plate, next to the same numbers of the
successful runs.

Usage: python state_logging/export_final_states.py <reference cell> <changed cell> <folder with rescored.json>
Writes final_states.npz: run (N, 3) = task_id, episode_idx, 0 reference or 1 changed; state (N, 1+nq+nv).
"""
import json
import os
import sys

import numpy as np

from analyze_states import load_cell


def pose(state, model):
    """Tilt (degrees) of the target's vertical axis and its height above the plate (mm)."""
    adr = {j["name"]: 1 + j["qposadr"] for j in model["joints"]}
    bowl, plate = (adr[model["object_joints"][o][0]] for o in model["goal"][0][1:3])
    w, x, y, z = state[bowl + 3:bowl + 7]
    up = 1 - 2 * (x * x + y * y)      # z component of the rotated z axis
    return float(np.degrees(np.arccos(np.clip(up, -1, 1)))), 1000 * float(state[bowl + 2] - state[plate + 2])


def main(ref_cell, new_cell, folder):
    with open(os.path.join(folder, "rescored.json")) as f:
        rows = {(r["task_id"], r["episode_idx"]): r for r in json.load(f)["runs"]}
    keys, states, resting, good, models = [], [], [], [], {}
    for i, cell in enumerate((ref_cell, new_cell)):
        for (task, ep), rec in sorted(load_cell(cell).items()):
            if task not in models:
                with open(os.path.join(cell, "states", f"task{task:02d}_model.json")) as f:
                    models[task] = json.load(f)
            with np.load(os.path.join(cell, "states", f"task{task:02d}_ep{ep:02d}.npz")) as z:
                last = z["sim_state"][-1]
            p = pose(last, models[task])
            if rec["success"]:
                good.append(p)
                continue
            keys.append((task, ep, i))
            states.append(last)
            r = rows[(task, ep)]["changed" if i else "reference"]
            if r["on_at_end"] and not r["held_at_end"]:
                resting.append((task, ep, "changed" if i else "reference", r["final_gap_mm"], *(round(v, 1) for v in p)))
    np.savez_compressed(os.path.join(folder, "final_states.npz"), run=np.array(keys, dtype=np.int16), state=np.stack(states))
    print(json.dumps({"failed runs saved": len(keys),
                      "resting on the plate [task, episode, run, centre distance mm, tilt deg, height mm]": resting,
                      "successful runs, 5th/50th/95th percentile": {
                          "tilt deg": [round(float(q), 1) for q in np.percentile([g[0] for g in good], [5, 50, 95])],
                          "height mm": [round(float(q), 1) for q in np.percentile([g[1] for g in good], [5, 50, 95])]}}))


if __name__ == "__main__":
    main(*sys.argv[1:4])
