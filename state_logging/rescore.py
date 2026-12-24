"""Exploratory: how many flips are decided by the 3 cm radius of LIBERO's success test?

The goal of every LIBERO-Spatial task is On(bowl, plate). LIBERO counts it as reached at the first step at which the bowl
touches the plate, its centre is not below the plate's, and the two centres are less than 3 cm apart horizontally
(libero/envs/object_states/base_object_states.py, check_ontop). An episode ends there or at the step limit, so the
logged states give the outcome of every episode for any radius of 3 cm or more. This script first repeats the
recorded outcomes with 3 cm, then counts the flips for larger radii, and for the bowl resting on the plate, released, at
the end of the episode (or a recorded success).

Usage: python state_logging/rescore.py <reference cell> <changed cell> <output folder>     writes rescored.json
"""
import json
import os
import sys

import numpy as np

from analyze_states import SETTLE, Episode, load_cell

RADII = (0.03, 0.035, 0.04, 0.045, 0.05, 0.06, 0.08)


def bowl_on_plate(cell, task, ep, model):
    """Per step: horizontal centre distance, contact and height condition; plus whether the gripper touches the bowl."""
    e = Episode(cell, task, ep, model)
    goal = model["goal"][0][2]
    root = np.array(model["body_rootid"])[np.array(model["geom_bodyid"])]
    bowl, plate = (model["bodies"].index(model["objects"][o]) for o in (e.target, goal))
    with np.load(os.path.join(cell, "states", f"task{task:02d}_ep{ep:02d}.npz")) as z:
        offset, geom = z["contact_offset"], z["contact_geom"]
    pair = np.sort(root[geom], axis=1)
    hit = (pair == sorted((bowl, plate))).all(1)
    touch = np.zeros(e.steps + 1, dtype=bool)
    touch[np.repeat(np.arange(e.steps + 1), np.diff(offset))[hit]] = True
    d = e.position[e.target] - e.position[goal]
    on = touch & (d[:, 2] >= 0)
    on[:SETTLE + 1] = False
    return e, np.linalg.norm(d[:, :2], axis=1), on, e.finger.any(0)


def score(cell):
    rows, models = {}, {}
    for (task, ep), rec in sorted(load_cell(cell).items()):
        if task not in models:
            with open(os.path.join(cell, "states", f"task{task:02d}_model.json")) as f:
                models[task] = json.load(f)
        e, gap, on, held = bowl_on_plate(cell, task, ep, models[task])
        rows[(task, ep)] = {
            "recorded": e.success, "steps": e.steps,
            **{str(r): bool((on & (gap < r)).any()) for r in RADII},
            "on the plate at the end": bool(e.success or (on[-5:].all() and not held[-5:].any())),
            "final_gap_mm": round(1000 * float(gap[-1]), 1), "on_at_end": bool(on[-1]), "held_at_end": bool(held[-5:].any())}
    return rows


def main(ref_cell, new_cell, folder):
    a, b = score(ref_cell), score(new_cell)
    keys = sorted(a)
    out = {"episodes": len(keys), "recorded outcomes not repeated by the 3 cm test": {
        "reference": sum(a[k]["recorded"] != a[k]["0.03"] for k in keys),
        "changed": sum(b[k]["recorded"] != b[k]["0.03"] for k in keys)}, "by rule": {}}
    for rule in ("recorded", *map(str, RADII), "on the plate at the end"):
        x, y = (np.array([r[k][rule] for k in keys]) for r in (a, b))
        out["by rule"][rule] = {
            "successes, reference": int(x.sum()), "successes, changed": int(y.sum()), "flips": int((x != y).sum()),
            "lost": int((x & ~y).sum()), "gained": int((~x & y).sum()),
            "share of reference failures that succeed under the change": round(float(y[~x].mean()), 3) if (~x).any() else None}
    fails = [r[k] for r in (a, b) for k in keys if not r[k]["recorded"]]
    resting = [f["final_gap_mm"] for f in fails if f["on_at_end"] and not f["held_at_end"]]
    out["failed runs"] = {"all": len(fails), "bowl resting on the plate at the end, released": len(resting),
                          "centre distance of those, mm (deciles)": [round(float(q), 1) for q in
                                                                     np.percentile(resting, range(0, 101, 10))] if resting else None}
    out["runs"] = [{"task_id": t, "episode_idx": e, "reference": a[(t, e)], "changed": b[(t, e)]}
                   for t, e in keys if not (a[(t, e)]["recorded"] and b[(t, e)]["recorded"])]
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "rescored.json"), "w") as f:
        json.dump(out, f, indent=1)
    out["runs"] = len(out["runs"])
    print(json.dumps(out))


if __name__ == "__main__":
    main(*sys.argv[1:4])
