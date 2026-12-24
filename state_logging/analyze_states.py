"""Stages, separation and grasp offsets of the two state-logged cells, as defined in PLAN.md.

Usage: python state_logging/analyze_states.py <reference cell> <changed cell> <output folder>

A cell is a folder with episodes.jsonl and states/. Writes stages.jsonl (one row per pair of episodes, enough to redo
every number below without the state files) and summary.json, and prints the summary. Needs only numpy.
"""
import json
import os
import sys

import numpy as np

SETTLE = 10                 # settle steps before the policy acts
LIFT = 0.03                 # m
SEPARATION = 0.01           # m
LIFTS = (0.02, 0.03, 0.05)
SEPARATIONS = (0.005, 0.01, 0.02)
CLOSE_RANGE = 0.10          # m, gripper site to target centre
STAGES = ("reach", "grasp", "transport and place", "wrong object")
DRAWS = 10000


def first(mask):
    """Index of the first true value, or None."""
    i = np.flatnonzero(mask)
    return int(i[0]) if len(i) else None


def load_cell(cell):
    records = {}
    with open(os.path.join(cell, "episodes.jsonl")) as f:
        for line in f:
            e = json.loads(line)
            records[(e["task_id"], e["episode_idx"])] = e
    return records


class Episode:
    """The logged arrays of one episode, with the names of its task's model."""

    def __init__(self, cell, task, episode, model):
        with np.load(os.path.join(cell, "states", f"task{task:02d}_ep{episode:02d}.npz")) as z:
            self.state, self.action, self.eef = z["sim_state"], z["action"], z["eef_pos"]
            offset, geom, self.success = z["contact_offset"], z["contact_geom"], bool(z["success"])
        self.steps = len(self.action)
        adr = {j["name"]: j["qposadr"] for j in model["joints"]}
        self.position = {o: self.state[:, 1 + adr[j[0]]:4 + adr[j[0]]] for o, j in model["object_joints"].items()}
        self.target = model["goal"][0][1]
        body = np.array(model["geom_bodyid"])
        target_geoms = [i for i in range(len(body)) if self.in_object(model, body[i], self.target)]
        row = np.repeat(np.arange(self.steps + 1), np.diff(offset))
        self.finger = np.zeros((2, self.steps + 1), dtype=bool)
        for k, side in enumerate(("left_finger", "right_finger")):
            ids = [model["geoms"].index(g) for g in model["gripper_geoms"][side]]
            hit = ((np.isin(geom[:, 0], ids) & np.isin(geom[:, 1], target_geoms))
                   | (np.isin(geom[:, 1], ids) & np.isin(geom[:, 0], target_geoms)))
            self.finger[k, row[hit]] = True
        self.touch = first(self.finger.any(0))
        self.grasp = first(self.finger.all(0))

    @staticmethod
    def in_object(model, body, name):
        root = model["bodies"].index(model["objects"][name])
        return model["body_rootid"][body] == model["body_rootid"][root]

    def lift(self, threshold=LIFT):
        """First step after a touch with the target `threshold` above its height at the end of the settle steps."""
        if self.touch is None:
            return None
        z = self.position[self.target][:, 2]
        up = z - z[SETTLE] >= threshold
        up[:self.touch] = False
        return first(up)

    def other_lifted(self, threshold=LIFT):
        return [o for o, p in self.position.items()
                if o != self.target and (p[SETTLE:, 2] - p[SETTLE, 2] >= threshold).any()]

    def lost(self, threshold=LIFT):
        """Stage where a failed run is lost; None for a success."""
        if self.success:
            return None
        if self.lift(threshold) is not None:
            return "transport and place"
        if self.other_lifted(threshold):
            return "wrong object"
        return "reach" if self.touch is None else "grasp"

    def closing(self):
        """Step and horizontal gripper-target offset (m) of the first closing command within CLOSE_RANGE."""
        d = self.eef[:-1] - self.position[self.target][:-1]
        k = first((self.action[:, 6] > 0) & (np.linalg.norm(d, axis=1) <= CLOSE_RANGE)
                  & (np.arange(self.steps) >= SETTLE))
        return (None, None) if k is None else (k, d[k, :2])

    def summary(self):
        k, offset = self.closing()
        return {"success": self.success, "steps": self.steps, "touch": self.touch, "grasp": self.grasp,
                "lift": {str(t): self.lift(t) for t in LIFTS}, "lost": {str(t): self.lost(t) for t in LIFTS},
                "other_lifted": self.other_lifted(), "close_step": k,
                "close_offset_mm": None if offset is None else [round(1000 * float(v), 2) for v in offset]}


def stage_at(run, step):
    """Stage of a run at a step: before touch, between touch and lift, after lift."""
    lift = run.lift()
    if lift is not None and step >= lift:
        return "after lift"
    return "before touch" if run.touch is None or step < run.touch else "between touch and lift"


def compare(ref, new):
    n = min(ref.steps, new.steps) + 1
    gap = np.linalg.norm(ref.eef[:n] - new.eef[:n], axis=1)
    sep = {str(t): first(gap > t) for t in SEPARATIONS}
    k = sep[str(SEPARATION)]
    at_touch = float(gap[ref.touch]) if ref.touch is not None and ref.touch < n else None
    a, b = ref.closing()[1], new.closing()[1]
    return {"start_gap_mm": 1000 * float(gap[0]), "separation": sep,
            "separation_stage": None if k is None else stage_at(ref, k),
            "gap_at_reference_touch_mm": None if at_touch is None else 1000 * at_touch,
            "first_action_gap": float(np.abs(ref.action[SETTLE] - new.action[SETTLE]).max()),
            "close_offset_gap_mm": None if a is None or b is None else 1000 * float(np.linalg.norm(a - b))}


def share(values, name, rng):
    """Count, share and 95% bootstrap interval (over episodes) of one stage."""
    hit = np.array([v == name for v in values], dtype=float)
    if not len(hit):
        return {"n": 0, "of": 0}
    draws = hit[rng.integers(0, len(hit), (DRAWS, len(hit)))].mean(1)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"n": int(hit.sum()), "of": len(hit), "share": round(float(hit.mean()), 3),
            "ci95": [round(float(lo), 3), round(float(hi), 3)]}


def quartiles(values):
    v = np.array([x for x in values if x is not None], dtype=float)
    if not len(v):
        return {"n": 0}
    return dict(zip(("q25", "median", "q75"), (round(float(q), 2) for q in np.percentile(v, [25, 50, 75]))), n=len(v))


def analyse(pairs):
    rng = np.random.default_rng(0)
    groups = {
        "flip": [p for p in pairs if p["reference"]["success"] != p["changed"]["success"]],
        "both succeed": [p for p in pairs if p["reference"]["success"] and p["changed"]["success"]],
        "both fail": [p for p in pairs if not p["reference"]["success"] and not p["changed"]["success"]],
    }
    lost_only = [p for p in groups["flip"] if p["reference"]["success"]]
    rescued = [p for p in groups["flip"] if p["changed"]["success"]]
    failed_run = lambda p: p["changed"] if p["reference"]["success"] else p["reference"]  # noqa: E731
    success_run = lambda p: p["reference"] if p["reference"]["success"] else p["changed"]  # noqa: E731
    stages = lambda runs, t=LIFT: {s: share([r["lost"][str(t)] for r in runs], s, rng) for s in STAGES}  # noqa: E731
    out = {"pairs": len(pairs), "counts": {k: len(v) for k, v in groups.items()},
           "flips lost under the change": len(lost_only), "flips rescued by the change": len(rescued)}
    out["Q1 stage where the failing run of a flip is lost"] = {
        "all flips": stages([failed_run(p) for p in groups["flip"]]),
        "failing run is the reference": stages([p["reference"] for p in rescued]),
        "failing run is the changed one": stages([p["changed"] for p in lost_only]),
        "sensitivity to the lift threshold": {str(t): {s: v["n"] if "n" in v else 0 for s, v in
                                                       stages([failed_run(p) for p in groups["flip"]], t).items()}
                                              for t in LIFTS}}
    named = [s for s, v in out["Q1 stage where the failing run of a flip is lost"]["all flips"].items()
             if v.get("ci95", [0])[0] > 0.5]
    out["Q1 stage named (interval above 50%)"] = named[0] if named else None
    out["Q2 separation"] = {g: {
        "step": {str(t): quartiles([p["pair"]["separation"][str(t)] for p in v]) for t in SEPARATIONS},
        "never separated": {str(t): sum(p["pair"]["separation"][str(t)] is None for p in v) for t in SEPARATIONS},
        "steps before the reference touch": quartiles(
            [p["reference"]["touch"] - p["pair"]["separation"][str(SEPARATION)] for p in v
             if p["reference"]["touch"] is not None and p["pair"]["separation"][str(SEPARATION)] is not None]),
        "stage of the reference": {s: sum(p["pair"]["separation_stage"] == s for p in v)
                                   for s in ("before touch", "between touch and lift", "after lift")},
        "gap at the reference touch, mm": quartiles([p["pair"]["gap_at_reference_touch_mm"] for p in v]),
    } for g, v in groups.items()}
    norm = lambda r: None if r["close_offset_mm"] is None else float(np.hypot(*r["close_offset_mm"]))  # noqa: E731
    out["Q3 grasp offset, mm"] = {
        "flips, failing run": quartiles([norm(failed_run(p)) for p in groups["flip"]]),
        "flips, succeeding run": quartiles([norm(success_run(p)) for p in groups["flip"]]),
        "no closing command near the target, failing run": sum(norm(failed_run(p)) is None for p in groups["flip"]),
        "no closing command near the target, succeeding run": sum(norm(success_run(p)) is None for p in groups["flip"]),
        "distance between the two offsets of a pair": {
            g: quartiles([p["pair"]["close_offset_gap_mm"] for p in v]) for g, v in groups.items()}}
    out["Q4 reference failures"] = {"succeed under the change": stages([p["reference"] for p in rescued]),
                                    "fail again": stages([p["reference"] for p in groups["both fail"]])}
    out["successes without a lift"] = sum(r["success"] and r["lift"][str(LIFT)] is None
                                          for p in pairs for r in (p["reference"], p["changed"]))
    return out


def main(ref_cell, new_cell, out_dir):
    ref_rec, new_rec = load_cell(ref_cell), load_cell(new_cell)
    assert ref_rec.keys() == new_rec.keys(), "the two cells hold different episodes"
    models, pairs = {}, []
    for (task, ep) in sorted(ref_rec):
        a, b = ref_rec[(task, ep)], new_rec[(task, ep)]
        for field in ("init_state_sha1", "fixtures"):
            assert a[field] == b[field], f"task {task} episode {ep}: {field} differs between the cells"
        if task not in models:
            found = []
            for cell in (ref_cell, new_cell):
                with open(os.path.join(cell, "states", f"task{task:02d}_model.json")) as f:
                    found.append(json.load(f))
            assert found[0] == found[1], f"task {task}: the two cells have different models"
            models[task] = found[0]
        x, y = (Episode(c, task, ep, models[task]) for c in (ref_cell, new_cell))
        for run, rec in ((x, a), (y, b)):
            assert run.success == rec["success"] and run.steps == rec["env_steps"], f"task {task} episode {ep}"
        pairs.append({"task_id": task, "episode_idx": ep, "reference": x.summary(), "changed": y.summary(),
                      "pair": compare(x, y)})
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "stages.jsonl"), "w") as f:
        f.writelines(json.dumps(p) + "\n" for p in pairs)
    result = analyse(pairs)
    with open(os.path.join(out_dir, "summary.json"), "w") as f:
        json.dump(result, f, indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
