# Second-suite pods log (LIBERO-Object)

Run commit: `f369fb0bd59a99c98127c3d59e5fce7a2257be93` (last commit of `origin/main` that changed `second_suite/code_sha256.txt`).

All times are UTC. A pod's hours count from its creation (`createdAt` of the Runpod API), as `check_pods.ps1` and the hard caps do. Budget: at most 70 GPU-hours of billed pod time in total (`second_suite/PLAN.md`, section 10).

## Pods

| Label | Pod ID | CPU | Start (UTC) | End (UTC) | Billed Hours | Outcome |
|---|---|---|---|---|---:|---|
| `api-selftest` (named `pi-selftest` by mistake) | not recorded | not checked | 2026-11-29 10:25 UTC | ~2026-11-29 10:27 UTC | 0.0333 | removal test: printed `API_OK` and removed itself (gone from the console by about 10:27 UTC) |
| `oft-object` | `m0vr2b5t5del9s` | `AMD EPYC 7663 56-Core Processor` | 2026-11-29 11:17:35 UTC | 2026-11-29 18:45:35 UTC | 7.4666 | `oft_object_reference` rc=0 episodes=500; `oft_object_sham_noise_seed1` rc=0 episodes=500; `oft_object_jpeg_off` rc=0 episodes=500; `oft_object_sham_jpeg_q94` rc=0 episodes=500; `oft_object_bilinear` rc=0 episodes=500; `oft_object_sham_noise_seed2` rc=0 episodes=500; `oft_object_rerun` rc=0 episodes=500 (chain finished 18:44:01 UTC; logs packed to outbox; removed itself HTTP 204) |
| `openvla7b-object-reference` | `80r6gjvlgj0a8z` | `AMD EPYC 7443 24-Core Processor` | 2026-11-29 11:30:49 UTC | ~2026-11-29 11:33:20 UTC | 0.0420 | removed itself: wrong host CPU (`AMD EPYC 7443 24-Core Processor`); 0 episodes |
| `openvla7b-object-reference` | `dqsg18cb2hl02d` | `AMD EPYC 7443 24-Core Processor` | 2026-11-29 11:35:03 UTC | ~2026-11-29 11:35:27 UTC | 0.0067 | removed itself: wrong host CPU (`AMD EPYC 7443 24-Core Processor`); 0 episodes |
| `openvla7b-object-reference` | `wh0vdlfnmc12i7` | `AMD EPYC 7663 56-Core Processor` | 2026-11-29 11:36:11 UTC | 2026-11-29 17:58:50 UTC | 6.3775 | `openvla7b_object_reference` rc=0 episodes=500 (chain finished 17:56:19 UTC; logs packed to outbox; removed itself HTTP 204) |
| `openvla7b-object-noise-seed1` | `f6l1ucns05tbcc` | `AMD EPYC-Milan Processor` | 2026-11-29 11:37:20 UTC | 2026-11-29 11:37:55 UTC | 0.0097 | removed itself: wrong host CPU (`AMD EPYC-Milan Processor`); 0 episodes |
| `openvla7b-object-noise-seed1` | `tsrs48lh5bh1ac` | `AMD EPYC 7663 56-Core Processor` | 2026-11-29 11:38:35 UTC | 2026-11-29 17:46:39 UTC | 6.1345 | `openvla7b_object_sham_noise_seed1` rc=0 episodes=500 (chain finished 17:44:24 UTC; logs packed to outbox; removed itself HTTP 204) |
| `openvla7b-object-jpeg-off` | `w9x3ucys6ejq2d` | `AMD EPYC-Milan Processor` | 2026-11-29 11:39:41 UTC | 2026-11-29 11:40:21 UTC | 0.0111 | removed itself: wrong host CPU (`AMD EPYC-Milan Processor`); 0 episodes |
| `openvla7b-object-jpeg-off` | `6qrcjfflfdb1mj` | `AMD EPYC 7443P 24-Core Processor` | 2026-11-29 11:41:05 UTC | 2026-11-29 11:41:34 UTC | 0.0081 | removed itself: wrong host CPU (`AMD EPYC 7443P 24-Core Processor`); 0 episodes |
| `openvla7b-object-jpeg-off` | `bcbu5rze56somi` | `AMD EPYC 7443 24-Core Processor` | 2026-11-29 11:42:19 UTC | 2026-11-29 11:43:01 UTC | 0.0117 | removed itself: wrong host CPU (`AMD EPYC 7443 24-Core Processor`); 0 episodes |
| `openvla7b-object-jpeg-off` | `74wo1jl8kd0anr` | `AMD EPYC 7443 24-Core Processor` | 2026-11-29 11:43:46 UTC | 2026-11-29 11:44:18 UTC | 0.0089 | removed itself: wrong host CPU (`AMD EPYC 7443 24-Core Processor`); 0 episodes |
| `openvla7b-object-jpeg-off` | `9r0xzfm4wf6i0u` | `AMD EPYC 7663 56-Core Processor` | 2026-11-29 11:46:48 UTC | 2026-11-29 18:01:06 UTC | 6.2384 | `openvla7b_object_jpeg_off` rc=0 episodes=500 (chain finished 17:58:48 UTC; logs packed to outbox; removed itself HTTP 204) |
| `openvla7b-object-bilinear` | `iajeiyk2kc81rr` | `AMD EPYC 7713P 64-Core Processor` | 2026-11-29 11:46:51 UTC | 2026-11-29 11:47:35 UTC | 0.0122 | removed itself: wrong host CPU (`AMD EPYC 7713P 64-Core Processor`); 0 episodes |
| `openvla7b-object-noise-seed2` | `nc6780lh3m7xgz` | `AMD EPYC 7713P 64-Core Processor` | 2026-11-29 11:46:54 UTC | 2026-11-29 11:47:35 UTC | 0.0114 | removed itself: wrong host CPU (`AMD EPYC 7713P 64-Core Processor`); 0 episodes |
| `openvla7b-object-rerun` | `lhrs0jdf85lhtc` | `AMD EPYC 7663 56-Core Processor` | 2026-11-29 11:46:56 UTC | 2026-11-29 17:53:12 UTC | 6.1043 | `openvla7b_object_rerun` rc=0 episodes=500 (chain finished 17:50:22 UTC; logs packed to outbox; removed itself HTTP 204) |
| `openvla7b-object-jpeg-q94` | `iyzy0cjf8k22cm` | `AMD EPYC 7443 24-Core Processor` | 2026-11-29 11:48:46 UTC | 2026-11-29 11:49:11 UTC | 0.0069 | removed itself: wrong host CPU (`AMD EPYC 7443 24-Core Processor`); 0 episodes |
| `openvla7b-object-bilinear` | `5mjziss1agr6fj` | `AMD EPYC 7663 56-Core Processor` | 2026-11-29 11:48:48 UTC | 2026-11-29 18:08:55 UTC | 6.3353 | `openvla7b_object_bilinear` rc=0 episodes=500 (chain finished 18:07:05 UTC; logs packed to outbox; removed itself HTTP 204) |
| `openvla7b-object-noise-seed2` | `bp2ezu17n2ppg9` | `AMD EPYC 7663 56-Core Processor` | 2026-11-29 11:48:50 UTC | 2026-11-29 18:02:33 UTC | 6.2286 | `openvla7b_object_sham_noise_seed2` rc=0 episodes=500 (chain finished 18:00:09 UTC; logs packed to outbox; removed itself HTTP 204) |
| `openvla7b-object-jpeg-q94` | `68s50xg4thkd7j` | `AMD EPYC 7713P 64-Core Processor` | 2026-11-29 11:50:23 UTC | 2026-11-29 11:50:45 UTC | 0.0061 | removed itself: wrong host CPU (`AMD EPYC 7713P 64-Core Processor`); 0 episodes |
| `openvla7b-object-jpeg-q94` | `m19zc0m8cz7wst` | `AMD EPYC 7443P 24-Core Processor` | 2026-11-29 11:51:53 UTC | 2026-11-29 11:52:33 UTC | 0.0111 | removed itself: wrong host CPU (`AMD EPYC 7443P 24-Core Processor`); 0 episodes |
| `openvla7b-object-jpeg-q94` | `cj5mdnivbme241` | `AMD EPYC 7443 24-Core Processor` | 2026-11-29 11:53:37 UTC | 2026-11-29 11:54:21 UTC | 0.0122 | removed itself: wrong host CPU (`AMD EPYC 7443 24-Core Processor`); 0 episodes |
| `openvla7b-object-jpeg-q94` | `6sv7bixxo75nym` | `AMD EPYC 7663 56-Core Processor` | 2026-11-29 11:55:29 UTC | 2026-11-29 18:11:40 UTC | 6.2697 | `openvla7b_object_sham_jpeg_q94` rc=0 episodes=500 (chain finished 18:09:37 UTC; logs packed to outbox; removed itself HTTP 204) |
| `pull-logs` | `q4qj9cjz8gurc5` | `AMD EPYC 7663 56-Core Processor` | 2026-11-29 18:56:01 UTC | 2026-11-29 18:56:45 UTC | 0.0122 | `pull_logs.sh` packed 192 files (`second_suite_logs.tar.gz`), verified all cell files unchanged since pod packing, downloaded and verified md5, removed itself HTTP 204 |

## Budget checks (before each pod is created)

Sum = hours billed so far + hours left to the hard caps of the pods still running + hard cap of the new pod + 1.0 for `pull-logs`; the pod is created only if the sum is at most 70. The removal test counts as 0.05 hours (rounded up).

| Time (UTC) | New pod | Billed so far | Left to caps of running pods | Cap of new pod | pull-logs | Sum | Created |
|---|---|---:|---:|---:|---:|---:|---|
| 2026-11-29 11:18 | `oft-object` | 0.05 | 0.00 | 11.0 | 1.0 | 12.05 | yes |
| 2026-11-29 11:30 | `openvla7b-object-reference` | 0.26 | 10.79 | 8.0 | 1.0 | 20.05 | yes |
| 2026-11-29 11:34 | `openvla7b-object-reference` (replacement 1) | 0.38 | 10.72 | 8.0 | 1.0 | 20.10 | yes |
| 2026-11-29 11:36 | `openvla7b-object-reference` (replacement 2) | 0.41 | 10.69 | 8.0 | 1.0 | 20.10 | yes |
| 2026-11-29 11:37 | `openvla7b-object-noise-seed1` | 0.43 | 18.67 | 8.0 | 1.0 | 28.10 | yes |
| 2026-11-29 11:38 | `openvla7b-object-noise-seed1` (replacement 1) | 0.48 | 18.63 | 8.0 | 1.0 | 28.11 | yes |
| 2026-11-29 11:39 | `openvla7b-object-jpeg-off` | 0.53 | 26.58 | 8.0 | 1.0 | 36.11 | yes |
| 2026-11-29 11:40 | `openvla7b-object-jpeg-off` (replacement 1) | 0.60 | 26.52 | 8.0 | 1.0 | 36.12 | yes |
| 2026-11-29 11:42 | `openvla7b-object-jpeg-off` (replacement 2) | 0.70 | 26.43 | 8.0 | 1.0 | 36.13 | yes |
| 2026-11-29 11:43 | `openvla7b-object-jpeg-off` (replacement 3) | 0.77 | 26.37 | 8.0 | 1.0 | 36.14 | yes |
| 2026-11-29 11:45 | `openvla7b-object-jpeg-off` (replacement 4) | 0.87 | 26.28 | 8.0 | 1.0 | 36.15 | yes |
| 2026-11-29 11:45 | `openvla7b-object-jpeg-q94` | 0.87 | 34.28 | 8.0 | 1.0 | 44.15 | no (HTTP 400 placement failure) |
| 2026-11-29 11:45 | `openvla7b-object-bilinear` | 0.87 | 34.28 | 8.0 | 1.0 | 44.15 | yes |
| 2026-11-29 11:45 | `openvla7b-object-noise-seed2` | 0.87 | 42.28 | 8.0 | 1.0 | 52.15 | yes |
| 2026-11-29 11:45 | `openvla7b-object-rerun` | 0.87 | 50.28 | 8.0 | 1.0 | 60.15 | yes |
| 2026-11-29 11:48 | `openvla7b-object-jpeg-q94` (retry 1) | 1.09 | 42.09 | 8.0 | 1.0 | 52.18 | yes |
| 2026-11-29 11:48 | `openvla7b-object-bilinear` (replacement 1) | 1.09 | 50.09 | 8.0 | 1.0 | 60.18 | yes |
| 2026-11-29 11:48 | `openvla7b-object-noise-seed2` (replacement 1) | 1.09 | 58.09 | 8.0 | 1.0 | 68.18 | yes |
| 2026-11-29 11:50 | `openvla7b-object-jpeg-q94` (replacement 1) | 1.28 | 57.90 | 8.0 | 1.0 | 68.18 | yes |
| 2026-11-29 11:51 | `openvla7b-object-jpeg-q94` (replacement 2) | 1.43 | 57.76 | 8.0 | 1.0 | 68.19 | yes |
| 2026-11-29 11:53 | `openvla7b-object-jpeg-q94` (replacement 3) | 1.65 | 57.55 | 8.0 | 1.0 | 68.20 | yes |
| 2026-11-29 11:55 | `openvla7b-object-jpeg-q94` (replacement 4) | 1.88 | 57.33 | 8.0 | 1.0 | 68.21 | yes |
| 2026-11-29 18:54 | `pull-logs` | 51.36 | 0.00 | 1.0 | - | 52.36 | yes |

## Watch log

- **2026-11-29 12:03:35 UTC (`check_pods.ps1`) & 12:04:15 UTC (SSH `tmux list-windows -t second_suite` pre-pause check):**
  - `check_pods.ps1` exit code `0`: 8 running pods (`2.85` running pod hours elapsed so far; `0.1581` hours across 13 wrong-CPU pods that removed themselves + `0.0333` hours for `api-selftest`; total budget committed across all 8 running hard caps + terminated pods + `pull-logs` = `68.21 <= 70.00` GPU-hours).
  - All 8 pods verified over SSH (`tmux capture-pane -p -t second_suite:0` and `tmux list-windows -t second_suite`) with `STARTED <label>` and windows `0: bash*`, `1: chain`, `2: watchdog` active:
    1. `oft-object` (`m0vr2b5t5del9s`, `213.173.108.174:42134`): `STARTED oft-object` at 11:27:50 UTC; `0: bash*`, `1: chain`, `2: watchdog`; running `oft_object_reference` (`285` episodes in `episodes.jsonl`). Expected end ~20:30 UTC, hard cap 22:17:35 UTC.
    2. `openvla7b-object-reference` (`wh0vdlfnmc12i7`, `213.173.109.47:11654`): `STARTED openvla7b-object-reference` at 11:43:06 UTC; `0: bash*`, `1: chain`, `2: watchdog`; running `openvla7b_object_reference` (`23` episodes in `episodes.jsonl`). Expected end ~18:18 UTC, hard cap 19:36:10 UTC.
    3. `openvla7b-object-noise-seed1` (`tsrs48lh5bh1ac`, `213.173.110.44:22361`): `STARTED openvla7b-object-noise-seed1` at 11:44:57 UTC; `0: bash*`, `1: chain`, `2: watchdog`; running `openvla7b_object_sham_noise_seed1` (`24` episodes in `episodes.jsonl`). Expected end ~18:20 UTC, hard cap 19:38:34 UTC.
    4. `openvla7b-object-jpeg-off` (`9r0xzfm4wf6i0u`, `213.173.110.175:12030`): `STARTED openvla7b-object-jpeg-off` at 11:53:24 UTC; `0: bash*`, `1: chain`, `2: watchdog`; running `openvla7b_object_jpeg_off` (`11` episodes in `episodes.jsonl`). Expected end ~18:29 UTC, hard cap 19:46:47 UTC.
    5. `openvla7b-object-rerun` (`lhrs0jdf85lhtc`, `213.173.109.45:34787`): `STARTED openvla7b-object-rerun` at 11:53:30 UTC; `0: bash*`, `1: chain`, `2: watchdog`; running `openvla7b_object_rerun` (`11` episodes in `episodes.jsonl`). Expected end ~18:29 UTC, hard cap 19:46:56 UTC.
    6. `openvla7b-object-noise-seed2` (`bp2ezu17n2ppg9`, `213.173.109.45:43918`): `STARTED openvla7b-object-noise-seed2` at 11:54:51 UTC; `0: bash*`, `1: chain`, `2: watchdog`; running `openvla7b_object_sham_noise_seed2` (`11` episodes in `episodes.jsonl`). Expected end ~18:31 UTC, hard cap 19:48:50 UTC.
    7. `openvla7b-object-bilinear` (`5mjziss1agr6fj`, `213.173.107.8:31862`): `STARTED openvla7b-object-bilinear` at 11:55:13 UTC; `0: bash*`, `1: chain`, `2: watchdog`; running `openvla7b_object_bilinear` (`10` episodes in `episodes.jsonl`). Expected end ~18:31 UTC, hard cap 19:48:47 UTC.
    8. `openvla7b-object-jpeg-q94` (`6sv7bixxo75nym`, `213.173.108.111:21361`): `STARTED openvla7b-object-jpeg-q94` at 12:01:59 UTC; `0: bash*`, `1: chain`, `2: watchdog`; running `openvla7b_object_sham_jpeg_q94` (`0` episodes finished yet, episode 1 running). Expected end ~18:37 UTC, hard cap 19:55:28 UTC.
  - Session paused after steps 1–3 per operator instruction; external `check_pods.ps1 -WatchMinutes 30` window remains active on operator desktop.
- **2026-11-29 18:19:17 UTC (SSH blind check via `oft-object`):**
  - All 7 OpenVLA-7B pods finished with `rc=0 episodes=500`, packed their logs to `/workspace/runs/second_suite/outbox/`, and deleted themselves (`DELETE /pods/{id}: HTTP 204`) between 17:46:39 UTC and 18:11:40 UTC (`43.6883` GPU-hours total across all 7 OpenVLA-7B pods).
  - `oft-object` (`m0vr2b5t5del9s`) finished its first 6 cells with `rc=0 episodes=500` each (`12:30:43`, `13:34:29`, `14:36:07`, `15:38:44`, `16:40:16`, `17:41:49` UTC) and is running its 7th and final cell `oft_object_rerun` (started `17:41:50 UTC`, at `300 / 500` episodes at `18:19:17 UTC`; `tmux list-windows -t second_suite` shows `0: bash*`, `1: chain`, `2: watchdog`). Expected completion of `oft-object`: ~18:44 UTC (~25 minutes remaining).
- **2026-11-29 18:26:01 UTC (`check_pods.ps1` & SSH blind check):**
  - `check_pods.ps1` exit code `0`: 1 running pod (`oft-object` `m0vr2b5t5del9s`, `7.14` hours, `OK`); `oft_object_rerun` at `355 / 500` episodes.
- **2026-11-29 18:54:07 UTC (`check_pods.ps1`):**
  - `check_pods.ps1` exit code `0`: `No pod.` (`oft-object` `m0vr2b5t5del9s` finished `oft_object_rerun` with `rc=0 episodes=500` at 18:44:01 UTC, packed logs to outbox at 18:45:32 UTC, and removed itself with HTTP 204 at 18:45:35 UTC; `7.4666` billed GPU-hours).
- **2026-11-29 18:56:01–18:56:50 UTC (`pull-logs` & final `check_pods.ps1`):**
  - Created `pull-logs` (`q4qj9cjz8gurc5`), ran `bash second_suite/pull_logs.sh` (192 files packed into `second_suite_logs.tar.gz`, all 8 evaluation pods verified `every cell file unchanged since the pod packed it`), downloaded and verified `second_suite_logs.tar.gz` and `second_suite_logs.tar.gz.md5`, and deleted `pull-logs` via `pod_api.sh delete` at 18:56:45 UTC (`0.0122` billed GPU-hours).
  - Final `check_pods.ps1` at 18:56:50 UTC: `No pod.` (exit code `0`).

## GPU-hour summary

- **Removal test (`api-selftest`, 1 pod):** `0.0333` GPU-hours (`2.00` minutes)
- **Wrong-CPU pods that removed themselves after host check (13 pods):** `0.1581` GPU-hours (`9.49` minutes)
- **Evaluation pods (8 pods: 1 `oft-object` at `7.4666` h + 7 OpenVLA-7B pods at `43.6883` h):** `51.1549` GPU-hours (`3069.29` minutes)
- **Log-pulling pod (`pull-logs`, 1 pod):** `0.0122` GPU-hours (`0.73` minutes)
- **Total billed GPU-hours (23 pods created):** **`51.3585` GPU-hours** (`3081.51` minutes; within the `70.00` GPU-hour budget cap; `~$36.98` USD pod compute at `$0.72/hr`).
