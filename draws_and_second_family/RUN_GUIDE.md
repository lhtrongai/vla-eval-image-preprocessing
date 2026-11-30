# How to run the cells of the four-run and second-policy plan

For whoever runs the cells of `draws_and_second_family/PLAN.md`. Read the plan first. Do not change the plan, `cells.json` or any script: the launch scripts refuse to start from another commit, with local changes, or with code that differs from `draws_and_second_family/code_sha256.txt`.

## Rules

1. **Run commit.** Everything runs from the last commit that changed `draws_and_second_family/code_sha256.txt`: `git log -1 --format=%H -- draws_and_second_family/code_sha256.txt` on a full clone. That is the code commit, or the last correction listed under "Changes after the plan commit" in the plan, all made before any cell started. `run_pod.sh` refuses any other commit (it compares with `origin/main`).
2. **Hardware.** Every run pod: host CPU `AMD EPYC 7663 56-Core Processor`, one `NVIDIA RTX PRO 4500 Blackwell` (32 GB), and the GPU driver of the batch. The CPU cannot be chosen when a pod is created; `run_pod.sh` checks it right after the API check and removes a pod with any other CPU, GPU or driver by itself. The first pod that passes these checks records its driver in `/workspace/runs/draws_and_second_family/driver.txt`; never edit or delete that file, or anything under `/workspace/runs/draws_and_second_family/pi05/`, during the batch.
3. **One evaluation process per GPU.** Two processes on one GPU silently changed outcomes before. A π0.5 pod runs one policy server and one LIBERO client, as the plan says, and nothing else.
4. **Blind until the end.** Do not read successes or flips before every cell is valid: notifications carry only exit codes and episode counts, and the band check after a reference prints only `BAND_INSIDE` or `BAND_OUTSIDE`; follow progress with `wc -l` on `episodes.jsonl`; do not open `run.log`, `server.log` or the `EVAL-*.txt` logs during the runs; check validity with `analysis.py --validity-only`, which prints no outcome.
5. **No commit from a pod or from the network volume.** Pull the logs, check them, commit from a local clone.
6. **Budget.** At most 45 GPU-hours in total (about 32 USD at 0.72 USD per GPU-hour), counted as billed pod time, setup, checks, failed pods and idle time included. This is a hard cap: create a pod (also a replacement or a rerun) only if the hours billed so far, plus the hours left to the caps of the pods still running, plus the cap of the new pod and the hour of `pull-logs`, stay within 45. `check_pods.ps1` prints the hours left to the caps of the running pods; the hours billed so far are the spend of the batch on the RunPod billing page divided by 0.72. Keep `results/draws_and_second_family/pods.md` (one line per pod: label, pod ID, CPU, start, end, billed hours, outcome of the run as exit code and episode count, or the reason the pod removed itself).
7. **No idle pods.** Each pod removes itself through the RunPod API (section 6 of the plan). Check anyway from your own computer: keep `draws_and_second_family/check_pods.ps1 -WatchMinutes 30` running for the whole batch, and terminate by hand any pod it flags as over its deadline.
8. **API keys stay in environment variables.** Never put a key in the repository, a file, a command line or a message. Create two new keys for this batch and delete both after it: a read-only key for `check_pods.ps1` on your computer, and, only if the removal test below needs it, a key restricted to pods, given to the pods as a RunPod secret. On the pods the scripts use the pod-scoped `RUNPOD_API_KEY` that RunPod sets, or `SELF_DELETE_API_KEY` if you give one.

## Before the batch, once

1. **Balance.** Top up the RunPod account by 25 USD, so that the balance covers the hard cap of 32 USD with room for the network volume; a pod stops when the balance runs out, and its cell is lost.
2. **Removal test.** Create one pod named `api-selftest` with the template of the runs (below; any GPU type, no volume needed). In its terminal:
   ```bash
   git clone https://github.com/lhtrongai/vla-eval-image-preprocessing /root/repo && cd /root/repo
   git checkout "$(git log -1 --format=%H -- draws_and_second_family/code_sha256.txt)"
   bash draws_and_second_family/pod_api.sh selftest /root/api-selftest
   ```
   It must print `API_OK` and then remove the pod: check that the pod has disappeared from the console within two minutes.
   - `API_FAILED: ...`: the pod cannot see itself; terminate it by hand and solve that first (the reason is printed).
   - The pod is still listed after two minutes: the pod-scoped key cannot remove pods. Terminate the pod by hand; create a RunPod API key restricted to pods (read and write), store it as a RunPod secret (for example `self_delete_key`), add the environment variable `SELF_DELETE_API_KEY` = `{{ RUNPOD_SECRET_self_delete_key }}` to the template of the runs, and repeat this test until the pod removes itself.
3. **The check from your computer.** In a PowerShell window, set the read-only key for that window only and run the check once:
   ```powershell
   $k = Read-Host "RunPod API key" -AsSecureString
   $env:RUNPOD_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($k))
   powershell -ExecutionPolicy Bypass -File draws_and_second_family\check_pods.ps1
   ```
   It lists every pod that is not terminated; before the batch it should list none.

## Pods

RunPod Secure Cloud, in the data center of the project's network volume; template `runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404`; the network volume mounted at `/workspace` (it holds `/workspace/venvs`, `/workspace/hf_cache`, `/workspace/LIBERO`, `/workspace/LIBERO-linear`, `/workspace/openvla`, `/workspace/openvla-oft`, `/workspace/libero-vla-eval`, `/workspace/setup_pod.sh` and `/workspace/notify.sh`, as for the earlier cells). **Name each pod by its label**: the check on your computer matches pods by name. Give every π0.5 pod an 80 GB container disk.

| Pod label | Cells, in order | Start | Expected (from creation) | Hard cap (from creation) | Setup limit |
|---|---|---|---|---|---|
| `openvla7b-spatial-noise-seed3` | `openvla7b_spatial_sham_noise_seed3` | first | about 5.2 h | 6.5 h | 45 min |
| `pi05-reference` | checks 1 to 4, `pi05_libero10_reference`, band check | first | about 3.3 h | 5.5 h | 90 min |
| `openvla7b-spatial-jpeg-off-noise-seed4`, `-seed5`, `-seed6` | one JPEG-off noise cell each | after `PREFETCH_OK` | about 5.2 h | 6.5 h | 45 min |
| `pi05-rerun`, `pi05-noise-seed1`, `pi05-noise-seed2` | check 5, then one π0.5 cell each | after `BAND_INSIDE` | about 2.9 h | 4.5 h | 60 min |
| `pi05-noise-seed3` | check 5, then `pi05_libero10_noise_seed3` | when the four OpenVLA-7B pods have ended | about 2.9 h | 4.5 h | 60 min |
| `pi05-reference` as the single pod | checks 1 to 4, then the five π0.5 cells in the order reference, noise 1, 2, 3, rerun | only if check 5 failed on two pods for one cell | about 13.5 h | 16.0 h | 90 min |
| `oft-libero10` | `oft_libero10_reference`, band check, `oft_libero10_noise_seed1`, `_seed2`, `_seed3`, `oft_libero10_rerun` | only in the fallback (below) | about 10.4 h | 12.5 h | 75 min |
| `pull-logs` | packing | after the last run pod | about 0.5 h | 1.0 h | |

`openvla7b-spatial-noise-seed3` downloads (or confirms) the OpenVLA-7B checkpoint at the revision of the plan and sends `PREFETCH_OK`; only then start the three JPEG-off pods, all at once, so that no two pods download into the cache at once. `pi05-reference` starts at the same time as the first pod: it needs nothing from the cache. With all five running the budget rule gives 4 x 6.5 + 5.5 + 1 = 32.5 of 45 hours.

`pi05-reference` installs π0.5 (openpi at the commit of the plan, its two environments, the 16 checkpoint files and the tokenizer at their pinned generations) on its container disk, or on the volume when the volume shows 40 GB free (a RunPod volume that does not show its own quota counts as full); runs checks 1 to 4 of section 3.5, which record no success; prints `PI05_GO`; runs the reference cell; then the band check, which notifies `BAND_INSIDE` or `BAND_OUTSIDE` only. The other π0.5 pods refuse to start before `PI05_GO` and `BAND_INSIDE`; each installs π0.5 the same way, runs check 5 (the stored observations must give the stored actions bit for bit) and then its cell.

### When something fails

- **`PI05_FALLBACK: check 1`, `check 2` or `check 4`** on `pi05-reference`: the pod removes itself. Create one new `pi05-reference` pod (another host). If that one fails check 1, 2 or 4 too, start `oft-libero10` (fallback).
- **`PI05_FALLBACK: check 3`** (followed by `STOP`): a fault of this repository's code. Start no π0.5 pod and no fallback; report it. The fix is a new commit listed in the plan before anything else runs.
- **`BAND_OUTSIDE` after the π0.5 reference**: start `oft-libero10` (fallback); no other π0.5 pod runs.
- **Check 5 fails** on a later π0.5 pod (`PI05_FALLBACK: check 5 (<reason>)`): the pod removes itself; create one new pod with the same label (another host). Only the reason `the actions differ from the stored ones` means that two machines disagree: if it appears on two pods for the same cell, the π0.5 cells move to one pod: create `pi05-reference` again and run `run_pod.sh pi05-reference "$RUN" single` on it, when the budget rule allows its 16-hour cap (in practice after the OpenVLA-7B pods end), and run `check_pods.ps1 -Pi05SinglePod -WatchMinutes 30` while it runs. Any other reason (`openpi did not run on the evaluation GPU`, no chunk returned, a server that did not start) is a bad host: the cell only gets a new pod.
- **`BAND_OUTSIDE` after the OpenVLA-OFT reference**: the fallback pod removes itself without running the other four cells; experiment 2 is not read. Run nothing else for it.
- `run_pod.sh` itself enforces these rules from the records on the volume: a pod started too early removes itself at once (`FAILED (rule)`).

## Steps on each pod

1. Open a terminal on the pod and start the session the scripts use:
   ```bash
   tmux new -s draws
   ```
2. Get the code at the run commit, on the container disk:
   ```bash
   git clone https://github.com/lhtrongai/vla-eval-image-preprocessing /root/repo
   cd /root/repo
   RUN=$(git log -1 --format=%H -- draws_and_second_family/code_sha256.txt)
   git checkout "$RUN"
   ```
3. Set up and start:
   ```bash
   bash draws_and_second_family/run_pod.sh <pod label> "$RUN"
   ```
   In this order, `run_pod.sh` checks that the RunPod API shows this pod (`api_check.txt`), refuses to go on if this pod has already started its cells, records the pod's hard cap (`deadline_epoch.<pod id>`, counted from the pod's creation) and starts a guard (tmux window `idle-guard`) that removes the pod if the cells have not started within the setup limit; checks the rules of the plan for the label (`rule.txt`); checks the CPU, the GPU and the batch driver (`lscpu.txt`, `nvidia-smi.txt`, `gpu_name.txt`, `driver.txt`); checks the run commit; sets up the environment (OpenVLA-7B and OpenVLA-OFT pods: the pod setup of the volume, `setup_pod.log`; π0.5 pods: `pi05_setup.sh`, `pi05_setup.log`, and its check, `pi05_verify.log`); copies the libero-vla-eval scripts with this repository's scripts over them to `/root/draws_code/scripts` and checks them against `code_sha256.txt` and `cells.json` (`code_check.txt`); on the prefetch pod downloads the OpenVLA-7B checkpoint (`prefetch.log`, prints `PREFETCH_OK`), and on `oft-libero10` makes the training-look LIBERO copy if the volume lacks it (`libero_copy.log`) and downloads its checkpoint; then, on OpenVLA-7B and OpenVLA-OFT pods, checks the LIBERO package, its textures, the checkpoint revision and the evaluation code (`stack_check.log`) and runs `check_image_variants.py` (`image_check.log`, must end with `CHECK_OK`), and on π0.5 pods runs the checks of section 3.5 (`pi05_checks.<pod id>.txt` and the folder `checks.<pod id>/`, must print `PI05_GO`); then stops the guard and starts the cells (tmux window `chain`) and the watchdog (window `watchdog`), which removes the pod at the latest at its hard cap. Everything it writes goes to `/workspace/runs/draws_and_second_family/pods/<pod label>/` on the volume; the π0.5 check records go to `/workspace/runs/draws_and_second_family/pi05/`.
   - It prints `STARTED <pod label>` on success. Detach with `Ctrl-b d`.
   - If the API check fails, it prints `FAILED: ...` and starts nothing: terminate the pod by hand, since nothing on it can remove it.
   - On a wrong host, a pod the plan does not allow yet, or a failed π0.5 check, it prints `FAILED: ...` and removes the pod itself (if that removal fails, a guard keeps trying and notifies every 15 minutes); see "When something fails" and note it in `pods.md`.
   - On any other failure it prints `FAILED: <reason>` and removes the pod after 30 minutes, unless you fix the cause and run the same command again on that pod; never later than the pod's hard cap, which a new try does not move.
4. Follow progress without reading results:
   ```bash
   wc -l /workspace/runs/draws_and_second_family/<cell>/episodes.jsonl
   cat /workspace/runs/draws_and_second_family/pods/<pod label>/chain.log    # start and end of each cell, exit codes, episode counts
   ```
5. Keep `check_pods.ps1 -WatchMinutes 30` running on your computer for the whole batch (rule 7); its hours count from each pod's creation, like the hard caps. A pod listed as `OVER DEADLINE` should have removed itself: terminate it in the console at once and note it in `pods.md`. `UNKNOWN AGE` or `STOPPED`: look at the pod in the console. When a pod ends, its watchdog has packed its logs in `/workspace/runs/draws_and_second_family/outbox/` before removing it.
6. **A cell that fails** (exit code other than 0, fewer than 500 episodes, a notification of a hang or of the deadline, or found invalid later): note it in `pods.md`, keep its folder, and run it again on a new pod with the same label and the same steps, with the cell names after the commit (for `oft-libero10`, the cells that did not finish, in the order of the table). Each runs as its next attempt, in `/workspace/runs/draws_and_second_family/<cell>__attempt2/`:
   ```bash
   bash draws_and_second_family/run_pod.sh <pod label> "$RUN" <cell> [<cell> ...]
   ```
   Check the budget first (rule 6). A π0.5 cell run again runs check 5 first on its new pod (on `pi05-reference` too, once its checks have passed); the single pod runs all five cells again (`run_pod.sh pi05-reference "$RUN" single`). The new pod needs the batch driver; `run_pod.sh` removes a pod with another one. A pod that has already started its cells refuses a second `run_pod.sh`.

## Pull the logs (once, after the last run pod has ended)

1. Start one short pod named `pull-logs` in the same data center with the volume attached (the cheapest GPU type; it only reads files; a CPU pod cannot mount the volume) and open a terminal:
   ```bash
   git clone https://github.com/lhtrongai/vla-eval-image-preprocessing /root/repo && cd /root/repo
   git checkout "$(git log -1 --format=%H -- draws_and_second_family/code_sha256.txt)"
   bash draws_and_second_family/pull_logs.sh
   ```
   It checks the API (if that fails, terminate the pod by hand when you are done), starts a guard that removes the pod after one hour, packs every cell and pod log and the π0.5 check records into `/workspace/runs/draws_and_second_family/outbox/draws_logs.tar.gz` (episodes, run metadata, `cell.json`, evaluation and run logs, server logs, check records and stored check actions, pod logs; no rollout videos, no saved input images, no setup log of the OpenVLA pods), with the md5 of every packed file (`draws_logs.md5`, inside the archive), the md5 of the archive (`draws_logs.tar.gz.md5`) and the check that every cell file is unchanged since its pod packed it (`unchanged_since_pods.txt`, inside the archive), and serves the outbox on port 8888 (stop Jupyter first if it uses that port).
2. Download `https://<pod ID>-8888.proxy.runpod.net/draws_logs.tar.gz` and `.../draws_logs.tar.gz.md5`, press `Ctrl-c`, and remove the pod at once:
   ```bash
   bash draws_and_second_family/pod_api.sh delete /workspace/runs/draws_and_second_family/pods/pull-logs
   ```
3. Run `check_pods.ps1` once more: no pod of the batch may be left. Delete the two API keys of the batch.

## Check, validate, read and commit (on a local clone, never on a pod)

1. Check the archive and its content:
   ```bash
   md5sum -c draws_logs.tar.gz.md5
   mkdir /tmp/draws_logs && tar -xzf draws_logs.tar.gz -C /tmp/draws_logs
   (cd /tmp/draws_logs && md5sum -c outbox/draws_logs.md5)
   cat /tmp/draws_logs/outbox/unchanged_since_pods.txt     # every line must say unchanged
   ```
2. Put the files in place: each cell's last attempt folder becomes `results/draws_and_second_family/<cell>/` (an attempt folder `<cell>__attempt2` is renamed `<cell>`), earlier failed attempts go to `results/draws_and_second_family/invalid/<cell>__attempt<k>/` with a line in `pods.md` saying why, `pods/` goes to `results/draws_and_second_family/pods/` and `pi05/` to `results/draws_and_second_family/pi05/`. Do not put any of these cells directly under `results/`: the paper scripts read every cell folder there.
3. Check validity, without any outcome:
   ```bash
   python draws_and_second_family/analysis.py --validity-only
   ```
   Exit code 1 lists the invalid or missing cells, or a reference outside its band (no success count shown): run invalid cells again (step 6 above) if the budget allows.
4. Once every cell is valid, read the results, once, with the script of the plan:
   ```bash
   python draws_and_second_family/analysis.py --json results/draws_and_second_family/summary.json > results/draws_and_second_family/summary.md
   ```
   Without `--budget-spent` the script computes no outcome while any cell is missing or invalid. Only when the budget is spent and a cell is still missing or invalid, read with `--budget-spent` instead. Exit code 2 means that a file listed in `draws_and_second_family/code_sha256.txt` differs from the committed one: stop and report.
5. Before committing, check that nothing private came with the logs, for example `grep -rIlE "hf_[A-Za-z0-9]{30,}|rpa_[A-Za-z0-9]{20,}|api[_-]?key|BEGIN [A-Z ]*PRIVATE KEY" results/draws_and_second_family`, which must print nothing.
6. Commit under the repository author's name with a plain message and nothing else in it, add the `.log` files with `git add -f` (the repository ignores `*.log`), and push to `main`.
7. The registered sentences of sections 2.5 and 3.9, filled with the numbers, and the title are in `summary.md` (and under `experiment1`, `experiment2` and `title` in `summary.json`); the paper may say them in other words, with the same numbers and the same conclusion, and claims no more.

## Tests of the code (no pod)

```bash
python draws_and_second_family/test_shared_code.py    # the one-line change of scripts/image_pipeline.py
python draws_and_second_family/test_analysis.py       # validity, decisions, readings and sentences on made-up cells
python draws_and_second_family/test_pod_scripts.py    # pod scripts against a local stand-in for the RunPod API
python draws_and_second_family/test_pi05.py           # π0.5 sampling noise, server wrapper and client; parts B and C
                                                      # need the two π0.5 environments (see its header)
```
