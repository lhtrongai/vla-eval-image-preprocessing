# How to run the LIBERO-Object cells

For whoever runs the cells of `second_suite/PLAN.md`. Read the plan first. Do not change the plan, `cells.json` or any script: the launch scripts refuse to start from another commit, with local changes, or with code that differs from `second_suite/code_sha256.txt`.

## Rules

1. **Run commit.** Everything runs from the last commit that changed `second_suite/code_sha256.txt`: `git log -1 --format=%H -- second_suite/code_sha256.txt` on a full clone. That is the plan commit, or the last correction listed under "Changes after the plan commit" in `second_suite/PLAN.md`, all made before any cell started. `run_pod.sh` refuses any other commit (it compares with `origin/main`).
2. **Hardware.** Every run pod: host CPU `AMD EPYC 7663 56-Core Processor`, one `NVIDIA RTX PRO 4500 Blackwell` (32 GB), and the GPU driver of the batch. The CPU cannot be chosen when a pod is created; `run_pod.sh` checks it right after the API check and removes a pod with any other CPU, GPU or driver by itself. The first pod that passes these checks records its driver in `/workspace/runs/second_suite/driver.txt`; never edit or delete that file during the batch.
3. **One evaluation process per GPU.** Two processes on one GPU silently changed outcomes before.
4. **Blind until the end.** Do not read successes or flips before every cell is valid: notifications carry only exit codes and episode counts; follow progress with `wc -l` on `episodes.jsonl`; do not open `run.log` or the `EVAL-*.txt` logs during the runs; check validity with `analysis.py --validity-only`, which prints no outcome.
5. **No commit from a pod or from the network volume.** Pull the logs, check them, commit from a local clone.
6. **Budget.** At most 70 GPU-hours in total, counted as billed pod time. This is a hard cap: create a pod (also a replacement or a rerun) only if the hours billed so far, plus the hours left to the deadlines of the pods still running, plus the deadline of the new pod and the hour of `pull-logs` stay within 70. Keep `results/second_suite/pods.md` (one line per pod: label, pod ID, CPU, start, end, billed hours, outcome of the run as exit code and episode count, or the reason the pod removed itself).
7. **No idle pods.** Each pod removes itself through the RunPod API (section 9 of the plan). Check anyway from your own computer: keep `second_suite/check_pods.ps1 -WatchMinutes 30` running for the whole batch, and terminate by hand any pod it flags as over its deadline.
8. **API keys stay in environment variables.** Never put a key in the repository, a file, a command line or a message. On the pods the scripts use the pod-scoped `RUNPOD_API_KEY` that RunPod sets, or `SELF_DELETE_API_KEY` if you give one (step 1 below); on your computer `check_pods.ps1` reads `RUNPOD_API_KEY` from the PowerShell window.

## Before the batch, once

1. **Removal test.** Create one pod named `api-selftest` with the template of the runs (below; any GPU type, no volume needed). In its terminal:
   ```bash
   git clone https://github.com/lhtrongai/vla-eval-image-preprocessing /root/repo && cd /root/repo
   git checkout "$(git log -1 --format=%H -- second_suite/code_sha256.txt)"
   bash second_suite/pod_api.sh selftest /root/api-selftest
   ```
   It must print `API_OK` and then remove the pod: check that the pod has disappeared from the console within two minutes.
   - `API_FAILED: ...`: the pod cannot see itself; terminate it by hand and solve that first (the reason is printed).
   - The pod is still listed after two minutes: the pod-scoped key cannot remove pods. Terminate the pod by hand; create a RunPod API key with read and write access to pods, store it as a RunPod secret (for example `self_delete_key`), add the environment variable `SELF_DELETE_API_KEY` = `{{ RUNPOD_SECRET_self_delete_key }}` to the template of the runs, and repeat this test until the pod removes itself. Delete that key after the batch.
2. **The check from your computer.** In a PowerShell window, set the key for that window only and run the check once (a key that can read pods is enough):
   ```powershell
   $k = Read-Host "RunPod API key" -AsSecureString
   $env:RUNPOD_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($k))
   powershell -ExecutionPolicy Bypass -File second_suite\check_pods.ps1
   ```
   It lists every pod that is not terminated; before the batch it should list none.

## Pods

RunPod Secure Cloud, in the data center of the project's network volume; template `runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404`; the network volume mounted at `/workspace` (it holds `/workspace/venvs`, `/workspace/hf_cache`, `/workspace/LIBERO`, `/workspace/openvla`, `/workspace/openvla-oft`, `/workspace/libero-vla-eval`, `/workspace/setup_pod.sh` and `/workspace/notify.sh`, as for the LIBERO-Spatial cells). **Name each pod by its label**: the check on your computer matches pods by name.

| Pod label | Cells, in order | Start | Expected (from creation) | Hard cap (from creation) |
|---|---|---|---|---|
| `oft-object` | `oft_object_reference`, `oft_object_sham_noise_seed1`, `oft_object_jpeg_off`, `oft_object_sham_jpeg_q94`, `oft_object_bilinear`, `oft_object_sham_noise_seed2`, `oft_object_rerun` | first | about 9.2 h | 11.0 h |
| `openvla7b-object-reference` | `openvla7b_object_reference` | after `PREFETCH_OK` | about 6.7 h | 8.0 h |
| `openvla7b-object-noise-seed1` | `openvla7b_object_sham_noise_seed1` | after `PREFETCH_OK` | about 6.7 h | 8.0 h |
| `openvla7b-object-jpeg-off` | `openvla7b_object_jpeg_off` | after `PREFETCH_OK` | about 6.7 h | 8.0 h |
| `openvla7b-object-jpeg-q94` | `openvla7b_object_sham_jpeg_q94` | after `PREFETCH_OK` | about 6.7 h | 8.0 h |
| `openvla7b-object-bilinear` | `openvla7b_object_bilinear` | after `PREFETCH_OK` | about 6.7 h | 8.0 h |
| `openvla7b-object-noise-seed2` | `openvla7b_object_sham_noise_seed2` | after `PREFETCH_OK` | about 6.7 h | 8.0 h |
| `openvla7b-object-rerun` | `openvla7b_object_rerun` | after `PREFETCH_OK` | about 6.7 h | 8.0 h |

`oft-object` starts first: before its cells it makes the LIBERO copy with the training-look textures and its LIBERO config if the volume does not have them yet, downloads both checkpoints into `/workspace/hf_cache` and checks their revisions, then sends the notification `PREFETCH_OK`. Only then start the seven OpenVLA-7B pods, all at the same time, so that no two pods download into the cache at once (a pod started too early fails its stack check: run `run_pod.sh` again on it after `PREFETCH_OK`). If fewer than eight GPUs can run at once, start the OpenVLA-7B labels in the order of the table as GPUs free up, so that the reference and the rerun are never both at one end of the batch.

## Steps on each pod

1. Open a terminal on the pod and start the session the scripts use:
   ```bash
   tmux new -s second_suite
   ```
2. Get the code at the run commit, on the container disk:
   ```bash
   git clone https://github.com/lhtrongai/vla-eval-image-preprocessing /root/repo
   cd /root/repo
   RUN=$(git log -1 --format=%H -- second_suite/code_sha256.txt)
   git checkout "$RUN"
   ```
3. Set up and start:
   ```bash
   bash second_suite/run_pod.sh <pod label> "$RUN"
   ```
   In this order, `run_pod.sh` checks that the RunPod API shows this pod (`api_check.txt`), refuses to go on if this pod has already started its cells, records the pod's hard cap (`deadline_epoch.<pod id>`, counted from the pod's creation) and starts a guard (tmux window `idle-guard`) that removes the pod if the cells have not started within the setup limit (45 minutes; 75 on `oft-object`); checks the CPU, the GPU and the batch driver (`lscpu.txt`, `nvidia-smi.txt`, `gpu_name.txt`, `driver.txt`); checks the run commit; runs the pod setup of the volume (about 10 to 20 minutes, `setup_pod.log`); copies the libero-vla-eval scripts with this repository's scripts over them to `/root/second_suite_code/scripts` and checks the repository files, their copies and the two libero-vla-eval helpers against `second_suite/code_sha256.txt` and `cells.json` (`code_check.txt`); on `oft-object`, makes the LIBERO copy and its config if needed (`libero_copy.log`) and downloads the checkpoints (`prefetch.log`, prints `PREFETCH_OK`); checks the LIBERO copy, its textures, the checkpoint revisions and the commits of the evaluation code for the pod's models (`stack_check.log`); runs `check_image_variants.py <model> libero_object` (`image_check.log`, must end with `CHECK_OK`); then stops the guard and starts the cells (tmux window `chain`) and the watchdog (window `watchdog`), which removes the pod at the latest at its hard cap. Everything it writes goes to `/workspace/runs/second_suite/pods/<pod label>/` on the volume.
   - It prints `STARTED <pod label>` on success. Detach with `Ctrl-b d`.
   - If the API check fails, it prints `FAILED: ...` and starts nothing: terminate the pod by hand, since nothing on it can remove it.
   - On a wrong host it prints `FAILED: ...` and removes the pod itself (if that removal fails, a guard keeps trying and notifies every 15 minutes): create another one (note it in `pods.md`).
   - On any other failure it prints `FAILED: <reason>` and removes the pod after 30 minutes, unless you fix the cause and run the same command again on that pod; never later than the pod's hard cap, which a new try does not move.
4. Follow progress without reading results:
   ```bash
   wc -l /workspace/runs/second_suite/<cell>/episodes.jsonl
   cat /workspace/runs/second_suite/pods/<pod label>/chain.log      # start and end of each cell, exit codes, episode counts
   ```
5. Keep `check_pods.ps1 -WatchMinutes 30` running on your computer for the whole batch (rule 7); its hours count from each pod's creation, like the hard caps. A pod listed as `OVER DEADLINE` should have removed itself: terminate it in the console at once and note it in `pods.md`. `UNKNOWN AGE` or `STOPPED`: look at the pod in the console. When a pod ends, its watchdog has packed its logs in `/workspace/runs/second_suite/outbox/` before removing it.
6. **A cell that fails** (exit code other than 0, fewer than 500 episodes, a notification of a hang or of the deadline, or found invalid later): note it in `pods.md`, keep its folder, and run it again on a new pod with the same label and the same steps, with the cell names after the commit (for `oft-object`, the cells that did not finish, in the order of the table). Each runs as its next attempt, in `/workspace/runs/second_suite/<cell>__attempt2/`:
   ```bash
   bash second_suite/run_pod.sh <pod label> "$RUN" <cell> [<cell> ...]
   ```
   Check the budget first (section 10 of the plan): run it only if the hours billed so far (`pods.md`), plus the hours left to the deadlines of the pods still running, plus the deadline of the new pod (8.0 hours for an OpenVLA-7B pod; 11.0 for `oft-object`) and the hour of `pull-logs` stay within 70. The new pod needs the batch driver; `run_pod.sh` removes a pod with another one. A pod that has already started its cells refuses a second `run_pod.sh`.

## Pull the logs (once, after the last run pod has ended)

1. Start one short pod named `pull-logs` in the same data center with the volume attached (the cheapest GPU type; it only reads files; a CPU pod cannot mount the volume) and open a terminal:
   ```bash
   git clone https://github.com/lhtrongai/vla-eval-image-preprocessing /root/repo && cd /root/repo
   git checkout "$(git log -1 --format=%H -- second_suite/code_sha256.txt)"
   bash second_suite/pull_logs.sh
   ```
   It checks the API (if that fails, terminate the pod by hand when you are done), starts a guard that removes the pod after one hour, packs every cell and pod log into `/workspace/runs/second_suite/outbox/second_suite_logs.tar.gz` (episodes, run metadata, `cell.json`, evaluation logs, run logs and pod logs; no rollout videos, no saved input images, no setup log), with the md5 of every packed file (`second_suite_logs.md5`, inside the archive), the md5 of the archive (`second_suite_logs.tar.gz.md5`) and the check that every cell file is unchanged since its pod packed it (`unchanged_since_pods.txt`, inside the archive), and serves the outbox on port 8888 (stop Jupyter first if it uses that port).
2. Download `https://<pod ID>-8888.proxy.runpod.net/second_suite_logs.tar.gz` and `.../second_suite_logs.tar.gz.md5`, press `Ctrl-c`, and remove the pod at once:
   ```bash
   bash second_suite/pod_api.sh delete /workspace/runs/second_suite/pods/pull-logs
   ```
3. Run `check_pods.ps1` once more: no pod of the batch may be left.

## Check, validate, read and commit (on a local clone, never on a pod)

1. Check the archive and its content:
   ```bash
   md5sum -c second_suite_logs.tar.gz.md5
   mkdir /tmp/second_suite_logs && tar -xzf second_suite_logs.tar.gz -C /tmp/second_suite_logs
   (cd /tmp/second_suite_logs && md5sum -c outbox/second_suite_logs.md5)
   cat /tmp/second_suite_logs/outbox/unchanged_since_pods.txt     # every line must say unchanged
   ```
2. Put the files in place: each cell's last attempt folder becomes `results/second_suite/<cell>/` (an attempt folder `<cell>__attempt2` is renamed `<cell>`), earlier failed attempts go to `results/second_suite/invalid/<cell>__attempt<k>/` with a line in `pods.md` saying why, and `pods/` goes to `results/second_suite/pods/`. Do not put any of these cells directly under `results/`: the paper scripts read every cell folder there.
3. Check validity, without any outcome:
   ```bash
   python second_suite/analysis.py --validity-only
   ```
   Exit code 1 lists the invalid or missing cells, or a reference outside its band (the band around the published success rate of its checkpoint; PLAN.md section 5, no success count shown): run invalid cells again (step 6 above) if the budget allows; for a reference outside its band, stop and compare the stacks before anything else runs, and run no cell with the textures as shipped.
4. Once every cell is valid, read the results, once, with the script of the plan:
   ```bash
   python second_suite/analysis.py --json results/second_suite/summary.json > results/second_suite/summary.md
   ```
   Without `--budget-spent` the script computes no outcome while any cell is missing or invalid, or a reference lies outside its band. Only when the budget is spent and a cell is still missing or invalid, read with `--budget-spent` instead. Exit code 2 means that a file listed in `second_suite/code_sha256.txt` (the plan, the script or its code) differs from the committed plan: stop and report.
5. Before committing, check that nothing private came with the logs, for example `grep -rIlE "hf_[A-Za-z0-9]{30,}|rpa_[A-Za-z0-9]{20,}|api[_-]?key|BEGIN [A-Z ]*PRIVATE KEY" results/second_suite`, which must print nothing.
6. Commit under the repository author's name with a plain message and nothing else in it, add the `.log` files with `git add -f` (the repository ignores `*.log`), and push to `main`.
7. The writing branch and its sentences, filled with the numbers, are at the end of `summary.md` (and under `writing` in `summary.json`); use them as section 6 of `PLAN.md` says.
