"""How many failed episodes succeed when nothing but a one-level change of the image is applied?

A fix that is tried only on episodes that failed before is credited with every episode that would have succeeded under
any small change. This script measures that share in the logged cells: the failures of the reference that succeed in an
identical rerun, in each sham change (one-level noise draws, JPEG quality 94), and after a second screening run.
Exploratory: chosen after the cells had been run.

Usage: python scripts/failure_rescue.py      (writes results/failure_rescue/summary.json)
"""
import itertools
import json
import os

import numpy as np

RESULTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
C, D, S = "controls/", "draws_and_second_family/", "second_suite/"
CELLS = {
    "OpenVLA-7B, LIBERO-Spatial": ("openvla7b_spatial_reference", "openvla7b_spatial_rerun", [
        C + "openvla7b_spatial_sham_noise_seed1", C + "openvla7b_spatial_sham_noise_seed2",
        D + "openvla7b_spatial_sham_noise_seed3", C + "openvla7b_spatial_sham_jpeg_q94"]),
    "OpenVLA-7B, LIBERO-Object": (S + "openvla7b_object_reference", S + "openvla7b_object_rerun", [
        S + "openvla7b_object_sham_noise_seed1", S + "openvla7b_object_sham_noise_seed2",
        S + "openvla7b_object_sham_jpeg_q94"]),
    "pi0.5, LIBERO-10": (D + "pi05_libero10_reference", D + "pi05_libero10_rerun", [
        D + f"pi05_libero10_noise_seed{i}" for i in (1, 2, 3)]),
}
DRAWS = 10000


def outcomes(cell):
    with open(os.path.join(RESULTS, cell, "episodes.jsonl")) as f:
        rows = [json.loads(line) for line in f]
    return {(e["task_id"], e.get("initial_state", e["episode_idx"])): bool(e["success"]) for e in rows}


def main():
    rng, out = np.random.default_rng(0), {}
    for name, (reference, rerun, changes) in CELLS.items():
        ref = outcomes(reference)
        keys = sorted(ref)
        table = np.array([[outcomes(c)[k] for k in keys] for c in (reference, rerun, *changes)])
        ref_ok, rerun_ok, sham = table[0], table[1], table[2:]
        failed = ~ref_ok
        rescued = sham[:, failed]
        draws = rescued[:, rng.integers(0, failed.sum(), (DRAWS, failed.sum()))].mean((0, 2))
        runs = np.vstack([ref_ok[None], sham])
        twice = [(int(f.sum()), int(runs[k][f].sum())) for i, j in itertools.combinations(range(len(runs)), 2)
                 for f in [~runs[i] & ~runs[j]] for k in range(len(runs)) if k not in (i, j)]
        out[name] = {
            "episodes": len(keys), "reference successes": int(ref_ok.sum()), "reference failures": int(failed.sum()),
            "failures that succeed in an identical rerun": int(rerun_ok[failed].sum()),
            "failures that succeed under a sham change": {
                os.path.basename(c): int(r.sum()) for c, r in zip(changes, rescued)},
            "mean share": round(float(rescued.mean()), 3),
            "ci95 over failed episodes": [round(float(q), 3) for q in np.percentile(draws, [2.5, 97.5])],
            "success rate": {"reference": round(float(ref_ok.mean()), 3),
                             "sham change on all episodes": round(float(sham.mean()), 3),
                             "sham change tried only on the failures":
                                 round(float(ref_ok.mean() + failed.mean() * rescued.mean()), 3)},
            "share after two failed runs (any two runs, scored in a third)":
                round(sum(b for _, b in twice) / sum(a for a, _ in twice), 3),
            "failures of the reference that fail under every sham change": int((~rescued).all(0).sum()),
        }
    path = os.path.join(RESULTS, "failure_rescue", "summary.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
