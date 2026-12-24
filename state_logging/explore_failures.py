"""Exploratory, written after the planned analysis was read: which failures come back as successes, and how late ones end.

The planned analysis showed that the reference failures rescued by noise draw 2 were lost later in the episode than the
ones that failed again. Part 1 checks this on changes that played no part in that observation: the outcomes of the
earlier cells (noise draws 1 and 3, JPEG quality 94), and the same with the roles of the two new cells swapped. Part 2
describes how the runs that lifted the target and still failed ended.

Usage: python state_logging/explore_failures.py <reference cell> <changed cell> <folder with stages.jsonl>
Writes exploratory.json next to stages.jsonl.
"""
import collections
import json
import os
import sys

import numpy as np

from analyze_states import DRAWS, LIFT, SETTLE, Episode, quartiles

RESULTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
OTHERS = ("controls/openvla7b_spatial_sham_noise_seed1", "draws_and_second_family/openvla7b_spatial_sham_noise_seed3",
          "controls/openvla7b_spatial_sham_jpeg_q94")
GROUPS = {"before the lift": ("reach", "grasp", "wrong object"), "after the lift": ("transport and place",)}
NEAR = 0.05                 # m, horizontal distance of target and plate centres


def outcomes(cell):
    with open(os.path.join(RESULTS, cell, "episodes.jsonl")) as f:
        return {(e["task_id"], e["episode_idx"]): bool(e["success"]) for e in map(json.loads, f)}


def rate(rows, rng):
    """Mean over episodes of the share of runs that succeed, with a 95% bootstrap interval over episodes."""
    if not rows:
        return {"episodes": 0}
    v = np.array([np.mean(r) for r in rows])
    draws = v[rng.integers(0, len(v), (DRAWS, len(v)))].mean(1)
    return {"episodes": len(v), "successes": int(sum(map(sum, rows))), "runs": int(sum(map(len, rows))),
            "share": round(float(v.mean()), 3), "ci95": [round(float(q), 3) for q in np.percentile(draws, [2.5, 97.5])]}


def difference(a, b, rng):
    """Difference of the two mean shares with a 95% bootstrap interval, groups resampled separately."""
    x, y = (np.array([np.mean(r) for r in g]) for g in (a, b))
    d = x[rng.integers(0, len(x), (DRAWS, len(x)))].mean(1) - y[rng.integers(0, len(y), (DRAWS, len(y)))].mean(1)
    return {"difference": round(float(x.mean() - y.mean()), 3),
            "ci95": [round(float(q), 3) for q in np.percentile(d, [2.5, 97.5])]}


def within_tasks(rows):
    """Mantel-Haenszel weighted difference (after minus before the lift) over the tasks that have both kinds."""
    top = bottom = 0.0
    for t in {r[0] for r in rows}:
        a, b = ([np.mean(r[2]) for r in rows if r[0] == t and r[1] == late] for late in (True, False))
        if a and b:
            w = len(a) * len(b) / (len(a) + len(b))
            top, bottom = top + w * (np.mean(a) - np.mean(b)), bottom + w
    return round(float(top / bottom), 3) if bottom else None


def part1(pairs, others):
    rng, out = np.random.default_rng(0), {}
    for run in ("reference", "changed"):
        failed = [p for p in pairs if not p[run]["success"]]
        by = collections.defaultdict(list)
        for p in failed:
            k = (p["task_id"], p["episode_idx"])
            by[p[run]["lost"][str(LIFT)]].append([o[k] for o in others])
        groups = {g: [r for s in names for r in by[s]] for g, names in GROUPS.items()}
        out[f"failures of the {run} run, success in the other changes"] = {
            **{s: rate(v, rng) for s, v in sorted(by.items())}, **{g: rate(v, rng) for g, v in groups.items()},
            "after minus before": difference(groups["after the lift"], groups["before the lift"], rng)
            if all(groups.values()) else None,
            "after minus before, within tasks": within_tasks([
                (p["task_id"], p[run]["lost"][str(LIFT)] == "transport and place",
                 [o[(p["task_id"], p["episode_idx"])] for o in others]) for p in failed])}
    tasks = collections.defaultdict(collections.Counter)
    for p in pairs:
        if not p["reference"]["success"]:
            tasks[p["task_id"]][p["reference"]["lost"][str(LIFT)]] += 1
    out["reference failures by task"] = {str(t): dict(c) for t, c in sorted(tasks.items())}
    return out


def ending(e, goal):
    """How a run that lifted the target and failed ended."""
    bowl, plate = e.position[e.target], e.position[goal]
    up = bowl[:, 2] - bowl[SETTLE, 2] >= LIFT
    lift, held = e.lift(), bool(e.finger[:, -5:].any())
    gap = np.linalg.norm(bowl[:, :2] - plate[:, :2], axis=1)
    if held and up[-1]:
        end = "still holding the target at the step limit"
    elif gap[-1] <= NEAR:
        end = "target at the plate, not counted as success"
    elif held:
        end = "still at the target on the table"
    else:
        end = "target left away from the plate"
    lifts = int(np.sum(up[1:] & ~up[:-1]))
    return {"end": end, "lift_step": lift, "steps_after_lift": e.steps - lift, "lifts": lifts,
            "final_gap_mm": round(1000 * float(gap[-1]), 1), "closest_gap_mm": round(1000 * float(gap[lift:].min()), 1)}


def part2(pairs, cells):
    models, rows = {}, []
    for p in pairs:
        for run, cell in cells.items():
            if p[run]["lost"][str(LIFT)] != "transport and place":
                continue
            t = p["task_id"]
            if t not in models:
                with open(os.path.join(cell, "states", f"task{t:02d}_model.json")) as f:
                    models[t] = json.load(f)
            other = "changed" if run == "reference" else "reference"
            rows.append({"task_id": t, "episode_idx": p["episode_idx"], "run": run, "flip": p[other]["success"],
                         **ending(Episode(cell, t, p["episode_idx"], models[t]), models[t]["goal"][0][2])})
    good = [p[r]["steps"] - p[r]["lift"][str(LIFT)] for p in pairs for r in cells
            if p[r]["success"] and p[r]["lift"][str(LIFT)] is not None]
    group = lambda flip: [r for r in rows if r["flip"] == flip]  # noqa: E731
    return {"counts": {name: dict(collections.Counter(r["end"] for r in v))
                       for name, v in (("flipped", group(True)), ("failed in both runs", group(False)))},
            "lift step, failed": quartiles([r["lift_step"] for r in rows]),
            "lift step, succeeded": quartiles([p[r]["lift"][str(LIFT)] for p in pairs for r in cells if p[r]["success"]]),
            "steps after the lift, failed": quartiles([r["steps_after_lift"] for r in rows]),
            "steps after the lift, succeeded": quartiles(good),
            "number of lifts, failed": dict(collections.Counter(str(r["lifts"]) for r in rows)),
            "closest distance to the plate, mm": quartiles([r["closest_gap_mm"] for r in rows]),
            "final distance to the plate, mm": quartiles([r["final_gap_mm"] for r in rows]), "runs": rows}


def main(ref_cell, new_cell, folder):
    with open(os.path.join(folder, "stages.jsonl")) as f:
        pairs = [json.loads(line) for line in f]
    out = {"part 1": part1(pairs, [outcomes(c) for c in OTHERS]),
           "part 2": part2(pairs, {"reference": ref_cell, "changed": new_cell})}
    with open(os.path.join(folder, "exploratory.json"), "w") as f:
        json.dump(out, f, indent=1)
    out["part 2"]["runs"] = len(out["part 2"]["runs"])
    print(json.dumps(out))


if __name__ == "__main__":
    main(*sys.argv[1:4])
