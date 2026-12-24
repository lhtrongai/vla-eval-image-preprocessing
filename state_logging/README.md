# Robot-state logs of two LIBERO-Spatial cells

`PLAN.md` says what is run and how it is read. `run_openvla_libero_states.py` is the evaluation runner of the paper plus a log of the simulator state after every control step; its header describes the files. `run_pod.sh` runs everything unattended on one RunPod pod and removes the pod at the end; `run_cells.py` holds the checks and the two cells.

`analyze_states.py <reference cell> <changed cell> <output folder>` computes the numbers of the plan from the two cells and also writes one row per pair of episodes (`stages.jsonl`). It was written and tested on made-up cells with known answers before the pod produced any state log.

`export_traces.py <cell> <file>` reduces the state files of a cell (kept with the run archive, 88 MB) to a small file with the gripper, target and plate positions, finger contacts and actions of every step.
