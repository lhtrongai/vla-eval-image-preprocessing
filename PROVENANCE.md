# Provenance of the pre-registered cells

Times are commit times in UTC, as recorded by git and the hosting service. The commit identifiers can be given to the editors on request.

## Control cells on LIBERO-Spatial

The control cells of `controls/PLAN.md` (the sham cells, the rerun of the OpenVLA-7B render-at-224 cell on the other host CPU, and the OpenVLA-OFT stack check) were planned and committed before any of them ran. The earlier CPU control of the OpenVLA-OFT crop-off cell (`results/oft_spatial_crop_off_cpu_control/`, run on 21-22 November 2026) was not part of this plan. Times are commit times in UTC, as recorded by git and the hosting service; the logs in `results/controls/pods/*/chain.log` give the start and end of every cell.

| Event | Time (UTC) |
|---|---|
| Plan of the controls committed and pushed (`controls/PLAN.md`, `controls/cells.json`, `controls/code_sha256.txt`, launch scripts, `scripts/sham_control_analysis.py`) | 2026-11-22 14:18 |
| One correction pushed: the GPU check of `controls/run_pod.sh` read a truncated GPU name and refused the right GPU; logged in `controls/PLAN.md` under the changes after the plan commit | 2026-11-22 18:12 |
| First control cell started (`oft-controls`, see its `chain.log`) | 2026-11-22 18:21 |
| Last control cell finished | 2026-11-22 23:59 |
| Logs and the single pre-registered reading (`results/controls/summary.json`) committed | 2026-11-23 10:51 |

The cells, sizes of the changes, reading rule and analysis script did not change after the plan commit apart from the correction above.

## Second suite: LIBERO-Object

The plan of the second suite (`second_suite/PLAN.md`: cells, sizes of the changes, validity checks, reading rule, the sentences of every writing branch, budget) was committed and pushed before any of its cells ran. No file under `second_suite/` changed between the plan commit and the results commit. The pod table, the budget check before every pod and the GPU-hour summary are in `results/second_suite/pods.md`; the logs in `results/second_suite/pods/*/chain.log` give the start and end of every cell.

| Event | Time (UTC) |
|---|---|
| Plan committed and pushed (`second_suite/PLAN.md`, `cells.json`, `code_sha256.txt`, `analysis.py`, launch and watchdog scripts) | 2026-11-29 09:50 |
| Removal test of the watchdog (`api-selftest` pod; no cell) | 2026-11-29 10:25 to 10:27 |
| First evaluation pod created (`oft-object`) | 2026-11-29 11:17 |
| First cell started (`oft_object_reference`) | 2026-11-29 11:27 |
| Last OpenVLA-7B cell finished (`openvla7b_object_sham_jpeg_q94`) | 2026-11-29 18:09 |
| Last cell finished (`oft_object_rerun`) | 2026-11-29 18:44 |
| Logs pulled and checked against the packed cells (`pull-logs` pod) | 2026-11-29 18:56 |
| Logs, validity checks and the single reading (`results/second_suite/summary.json`, `summary.md`) committed | 2026-11-29 18:59 |

Fourteen cells of 500 episodes ran on eight pods with the same host CPU model and GPU driver; thirteen pods on another CPU model removed themselves before any episode (host check of the plan). The batch billed 51.36 GPU-hours of the 70 allowed by the plan.

## Four runs per pipeline and a second policy family

The plan (`draws_and_second_family/PLAN.md`: cells, checks before the π0.5 cells, decision rule, readings, the sentences of every outcome, validity checks, budget) was committed and pushed before any of its cells ran, and its code, analysis script and tests (`draws_and_second_family/code_sha256.txt` and the files it lists) in a later commit, also before any cell; the commit times are in the git history.

| Event | Time (UTC) |
|---|---|
| Plan committed and pushed (`draws_and_second_family/PLAN.md`) | 2026-11-30 19:45 |
