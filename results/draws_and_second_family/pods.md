# Four-run and second-policy pods log

Run commit: `5b60a66866409b1271b4eb8106498ab96e0ae60f` (last commit of `origin/main` that changed `draws_and_second_family/code_sha256.txt`).

All times are UTC. A pod's hours count from its creation (`createdAt` of the Runpod API), as `check_pods.ps1` and the hard caps do. Budget: at most 45 GPU-hours of billed pod time in total (`draws_and_second_family/PLAN.md`, section 6).

## Pods

| Label | Pod ID | CPU | Start (UTC) | End (UTC) | Billed Hours | Outcome |
|---|---|---|---|---|---:|---|
| `api-selftest` | `jp133de433n53n` | not checked | 2026-11-30 22:13:09 UTC | ~2026-11-30 22:14:06 UTC | 0.05 | removal test: printed `API_OK` at 22:14:06 UTC and removed itself |
| `pi05-reference` | `ot4wyx7i7i0t8c` | `AMD EPYC 7763 64-Core Processor` | 2026-11-30 22:30:35 UTC | 2026-11-30 22:31:39 UTC | 0.0178 | removed itself: wrong host CPU (`AMD EPYC 7763 64-Core Processor`); 0 episodes |
| `pi05-reference` | `cjfkceshn71jk9` | `AMD EPYC 7443P 24-Core Processor` | 2026-11-30 22:32:11 UTC | ~2026-11-30 22:35:27 UTC | 0.0544 | removed itself: wrong host CPU (`AMD EPYC 7443P 24-Core Processor`); 0 episodes |
| `pi05-reference` | `cc8xdw6ksi2m2b` | `AMD EPYC 7663 56-Core Processor` | 2026-11-30 22:36:37 UTC | 2026-12-01 00:47:22 UTC | 2.1792 | `PI05_GO` at 22:43:48 UTC; `pi05_libero10_reference` rc=0 episodes=500; band check `BAND_INSIDE` (chain finished 00:44:38 UTC; logs packed to outbox; removed itself HTTP 204) |
| `openvla7b-spatial-noise-seed3` | `i9z1wd1bjtx2fh` | `AMD EPYC-Milan Processor` | 2026-11-30 22:38:11 UTC | ~2026-11-30 22:39:14 UTC | 0.0175 | removed itself: wrong host CPU (`AMD EPYC-Milan Processor`); 0 episodes |
| `openvla7b-spatial-noise-seed3` | `wt1c1ol93555vq` | `AMD EPYC 7443 24-Core Processor` | 2026-11-30 22:40:02 UTC | ~2026-11-30 22:40:45 UTC | 0.0119 | removed itself: wrong host CPU (`AMD EPYC 7443 24-Core Processor`); 0 episodes |
| `openvla7b-spatial-noise-seed3` | `lxb499au8aq9aw` | `AMD EPYC 7713 64-Core Processor` | 2026-11-30 22:41:20 UTC | ~2026-11-30 22:41:56 UTC | 0.0100 | removed itself: wrong host CPU (`AMD EPYC 7713 64-Core Processor`); 0 episodes |
| `openvla7b-spatial-noise-seed3` | `myoghiaoe027yz` | `AMD EPYC 7443 24-Core Processor` | 2026-11-30 22:42:31 UTC | ~2026-11-30 22:43:02 UTC | 0.0086 | removed itself: wrong host CPU (`AMD EPYC 7443 24-Core Processor`); 0 episodes |
| `openvla7b-spatial-noise-seed3` | `egq2m8vel97kpy` | `AMD EPYC 7443 24-Core Processor` | 2026-11-30 22:43:37 UTC | ~2026-11-30 22:44:17 UTC | 0.0111 | removed itself: wrong host CPU (`AMD EPYC 7443 24-Core Processor`); 0 episodes |
| `openvla7b-spatial-noise-seed3` | `00ie7dubq3u4hz` | `AMD EPYC 7443 24-Core Processor` | 2026-11-30 22:44:53 UTC | ~2026-11-30 22:45:22 UTC | 0.0081 | removed itself: wrong host CPU (`AMD EPYC 7443 24-Core Processor`); 0 episodes |
| `openvla7b-spatial-noise-seed3` | `28bzyxwnc15bme` | `AMD EPYC 7663 56-Core Processor` | 2026-11-30 22:46:01 UTC | 2026-12-01 03:57:17 UTC | 5.1877 | `PREFETCH_OK` at 22:52:48 UTC; `openvla7b_spatial_sham_noise_seed3` rc=0 episodes=500 (chain finished 03:54:29 UTC; logs packed to outbox; removed itself HTTP 204) |
| `openvla7b-spatial-jpeg-off-noise-seed4` | `nxl51nom7tp5j7` | `AMD EPYC 7713P 64-Core Processor` | 2026-11-30 22:53:36 UTC | ~2026-11-30 22:54:13 UTC | 0.0103 | removed itself: wrong host CPU (`AMD EPYC 7713P 64-Core Processor`); 0 episodes |
| `openvla7b-spatial-jpeg-off-noise-seed4` | `hkg79p99atg790` | `AMD EPYC-Milan Processor` | 2026-11-30 22:55:04 UTC | ~2026-11-30 22:55:48 UTC | 0.0122 | removed itself: wrong host CPU (`AMD EPYC-Milan Processor`); 0 episodes |
| `openvla7b-spatial-jpeg-off-noise-seed5` | `5x3b4796d7l43y` | `AMD EPYC 7443P 24-Core Processor` | 2026-11-30 22:55:09 UTC | ~2026-11-30 22:56:00 UTC | 0.0142 | removed itself: wrong host CPU (`AMD EPYC 7443P 24-Core Processor`); 0 episodes |
| `openvla7b-spatial-jpeg-off-noise-seed6` | `yqstrhohipl3r0` | `AMD EPYC 7663 56-Core Processor` | 2026-11-30 22:55:15 UTC | 2026-12-01 03:57:12 UTC | 5.0326 | `openvla7b_spatial_jpeg_off_noise_seed6` rc=0 episodes=500 (chain finished 03:55:24 UTC; logs packed to outbox; removed itself HTTP 204) |
| `openvla7b-spatial-jpeg-off-noise-seed4` | `pyk0hkx458w8ff` | `AMD EPYC 7713 64-Core Processor` | 2026-11-30 22:57:01 UTC | ~2026-11-30 22:57:50 UTC | 0.0136 | removed itself: wrong host CPU (`AMD EPYC 7713 64-Core Processor`); 0 episodes |
| `openvla7b-spatial-jpeg-off-noise-seed5` | `112riwg5c9mqb1` | `AMD EPYC 7713P 64-Core Processor` | 2026-11-30 22:57:07 UTC | ~2026-11-30 22:58:02 UTC | 0.0153 | removed itself: wrong host CPU (`AMD EPYC 7713P 64-Core Processor`); 0 episodes |
| `openvla7b-spatial-jpeg-off-noise-seed4` | `kjz96qkvb1bkbl` | `AMD EPYC 7713P 64-Core Processor` | 2026-11-30 22:58:50 UTC | ~2026-11-30 22:59:37 UTC | 0.0131 | removed itself: wrong host CPU (`AMD EPYC 7713P 64-Core Processor`); 0 episodes |
| `openvla7b-spatial-jpeg-off-noise-seed5` | `pcghd7ouy1dgtx` | `AMD EPYC 7663 56-Core Processor` | 2026-11-30 22:58:56 UTC | 2026-12-01 03:56:52 UTC | 4.9656 | `openvla7b_spatial_jpeg_off_noise_seed5` rc=0 episodes=500 (chain finished 03:54:10 UTC; logs packed to outbox; removed itself HTTP 204) |
| `openvla7b-spatial-jpeg-off-noise-seed4` | `vjagnoqyuy5gkb` | `AMD EPYC 7663 56-Core Processor` | 2026-11-30 23:00:36 UTC | 2026-12-01 04:00:16 UTC | 4.9944 | `openvla7b_spatial_jpeg_off_noise_seed4` rc=0 episodes=500 (chain finished 03:57:33 UTC; logs packed to outbox; removed itself HTTP 204) |
| `pi05-rerun` | `d4ghch9aj10z9a` | `AMD EPYC-Milan Processor` | 2026-12-01 00:48:58 UTC | ~2026-12-01 00:49:42 UTC | 0.0122 | removed itself: wrong host CPU (`AMD EPYC-Milan Processor`); 0 episodes |
| `pi05-noise-seed1` | `6pi4yawxegd2lg` | `AMD EPYC 7663 56-Core Processor` | 2026-12-01 00:49:04 UTC | 2026-12-01 02:57:32 UTC | 2.1412 | `PI05_GO` at 00:53:58 UTC; `pi05_libero10_noise_seed1` rc=0 episodes=500 (chain finished 02:55:48 UTC; logs packed to outbox; removed itself HTTP 204) |
| `pi05-noise-seed2` | `dgqhbqn3vhbtjj` | `AMD EPYC 7443P 24-Core Processor` | 2026-12-01 00:49:09 UTC | ~2026-12-01 00:50:16 UTC | 0.0186 | removed itself: wrong host CPU (`AMD EPYC 7443P 24-Core Processor`); 0 episodes |
| `pi05-rerun` | `jzy6f0uctf62jl` | `AMD EPYC 7443 24-Core Processor` | 2026-12-01 00:51:22 UTC | ~2026-12-01 00:52:06 UTC | 0.0122 | removed itself: wrong host CPU (`AMD EPYC 7443 24-Core Processor`); 0 episodes |
| `pi05-noise-seed2` | `nq684ttceyykdg` | `AMD EPYC 7713P 64-Core Processor` | 2026-12-01 00:51:27 UTC | ~2026-12-01 00:52:19 UTC | 0.0144 | removed itself: wrong host CPU (`AMD EPYC 7713P 64-Core Processor`); 0 episodes |
| `pi05-rerun` | `s6s7gcta8pu4es` | `AMD EPYC 7713P 64-Core Processor` | 2026-12-01 00:53:22 UTC | ~2026-12-01 00:54:04 UTC | 0.0117 | removed itself: wrong host CPU (`AMD EPYC 7713P 64-Core Processor`); 0 episodes |
| `pi05-noise-seed2` | `sdikpxdnqilmwv` | `AMD EPYC 7663 56-Core Processor` | 2026-12-01 00:53:27 UTC | 2026-12-01 02:59:38 UTC | 2.1031 | `PI05_GO` at 00:58:03 UTC; `pi05_libero10_noise_seed2` rc=0 episodes=500 (chain finished 02:56:50 UTC; logs packed to outbox; removed itself HTTP 204) |
| `pi05-rerun` | `3lzpzjn5x6fy6x` | `AMD EPYC 7663 56-Core Processor` | 2026-12-01 00:55:33 UTC | 2026-12-01 03:01:33 UTC | 2.1000 | `PI05_GO` at 00:59:58 UTC; `pi05_libero10_rerun` rc=0 episodes=500 (chain finished 02:59:44 UTC; logs packed to outbox; removed itself HTTP 204) |
| `pi05-noise-seed3` | `k6sscwfexp57nz` | `AMD EPYC 7713P 64-Core Processor` | 2026-12-01 07:43:24 UTC | 2026-12-01 08:03:45 UTC | 0.3391 | removed itself: wrong host CPU (`AMD EPYC 7713P 64-Core Processor`); 0 episodes |
| `pi05-noise-seed3` | `od5w75ow7stnk7` | `AMD EPYC 7663 56-Core Processor` | 2026-12-01 08:10:33 UTC | 2026-12-01 10:16:37 UTC | 2.1010 | `PI05_GO` at 08:15:01 UTC; `pi05_libero10_noise_seed3` rc=0 episodes=500 (chain finished 10:14:49 UTC; logs packed to outbox; removed itself HTTP 204) |
| `pull-logs` | `lo09nrfjz4bjtm` | `AMD EPYC 7663 56-Core Processor` | 2026-12-01 10:24:20 UTC | ~2026-12-01 10:25:12 UTC | 0.0144 | `pull_logs.sh` packed 231 files (`draws_logs.tar.gz`), verified all 9 evaluation pods unchanged since pod packing, downloaded and verified md5, removed itself via `pod_api.sh delete` |

## Budget checks (before each pod is created)

Sum = hours billed so far + hours left to the hard caps of the pods still running + hard cap of the new pod + 1.0 for `pull-logs`; the pod is created only if the sum is at most 45. The removal test counts as 0.05 hours.

| Time (UTC) | New pod | Billed so far | Left to caps of running pods | Cap of new pod | pull-logs | Sum | Created |
|---|---|---:|---:|---:|---:|---:|---|
| 2026-11-30 22:29 | `openvla7b-spatial-noise-seed3` | 0.05 | 0.00 | 6.5 | 1.0 | 7.55 | no (HTTP 400: no container disk given) |
| 2026-11-30 22:31 | `pi05-reference` | 0.05 | 0.00 | 5.5 | 1.0 | 6.55 | yes |
| 2026-11-30 22:31 | `openvla7b-spatial-noise-seed3` (retry with an 80 GB container disk) | 0.05 | 5.49 | 6.5 | 1.0 | 13.04 | no (HTTP 400: no instances available) |
| 2026-11-30 22:32 | `pi05-reference` (replacement 1) | 0.07 | 0.00 | 5.5 | 1.0 | 6.57 | yes |
| 2026-11-30 22:36 | `pi05-reference` (replacement 2) | 0.13 | 0.00 | 5.5 | 1.0 | 6.63 | yes |
| 2026-11-30 22:37 | `openvla7b-spatial-noise-seed3` | 0.15 | 5.48 | 6.5 | 1.0 | 13.13 | yes |
| 2026-11-30 22:39 | `openvla7b-spatial-noise-seed3` (replacement 1) | 0.19 | 5.45 | 6.5 | 1.0 | 13.14 | yes |
| 2026-11-30 22:41 | `openvla7b-spatial-noise-seed3` (replacement 2) | 0.22 | 5.43 | 6.5 | 1.0 | 13.15 | yes |
| 2026-11-30 22:42 | `openvla7b-spatial-noise-seed3` (replacement 3) | 0.25 | 5.41 | 6.5 | 1.0 | 13.16 | yes |
| 2026-11-30 22:43 | `openvla7b-spatial-noise-seed3` (replacement 4) | 0.28 | 5.39 | 6.5 | 1.0 | 13.17 | yes |
| 2026-11-30 22:44 | `openvla7b-spatial-noise-seed3` (replacement 5) | 0.31 | 5.37 | 6.5 | 1.0 | 13.18 | yes |
| 2026-11-30 22:45 | `openvla7b-spatial-noise-seed3` (replacement 6) | 0.34 | 5.35 | 6.5 | 1.0 | 13.19 | yes |
| 2026-11-30 22:53 | `openvla7b-spatial-jpeg-off-noise-seed4` | 0.59 | 11.60 | 6.5 | 1.0 | 19.69 | yes |
| 2026-11-30 22:54 | `openvla7b-spatial-jpeg-off-noise-seed4` (replacement 1) | 0.64 | 11.56 | 6.5 | 1.0 | 19.70 | yes |
| 2026-11-30 22:54 | `openvla7b-spatial-jpeg-off-noise-seed5` | 0.64 | 18.06 | 6.5 | 1.0 | 26.20 | yes |
| 2026-11-30 22:54 | `openvla7b-spatial-jpeg-off-noise-seed6` | 0.64 | 24.56 | 6.5 | 1.0 | 32.70 | yes |
| 2026-11-30 22:56 | `openvla7b-spatial-jpeg-off-noise-seed4` (replacement 2) | 0.75 | 17.98 | 6.5 | 1.0 | 26.23 | yes |
| 2026-11-30 22:56 | `openvla7b-spatial-jpeg-off-noise-seed5` (replacement 1) | 0.75 | 24.48 | 6.5 | 1.0 | 32.73 | yes |
| 2026-11-30 22:58 | `openvla7b-spatial-jpeg-off-noise-seed4` (replacement 3) | 0.87 | 17.89 | 6.5 | 1.0 | 26.26 | yes |
| 2026-11-30 22:58 | `openvla7b-spatial-jpeg-off-noise-seed5` (replacement 2) | 0.87 | 24.39 | 6.5 | 1.0 | 32.76 | yes |
| 2026-11-30 23:00 | `openvla7b-spatial-jpeg-off-noise-seed4` (replacement 4) | 0.99 | 24.28 | 6.5 | 1.0 | 32.77 | yes |
| 2026-12-01 00:48 | `pi05-rerun` | 9.97 | 18.48 | 4.5 | 1.0 | 33.95 | yes |
| 2026-12-01 00:48 | `pi05-noise-seed1` | 9.97 | 22.98 | 4.5 | 1.0 | 38.45 | yes |
| 2026-12-01 00:48 | `pi05-noise-seed2` | 9.97 | 27.48 | 4.5 | 1.0 | 42.95 | yes |
| 2026-12-01 00:50 | `pi05-rerun` (replacement 1) | 10.19 | 22.79 | 4.5 | 1.0 | 38.48 | yes |
| 2026-12-01 00:50 | `pi05-noise-seed2` (replacement 1) | 10.19 | 27.29 | 4.5 | 1.0 | 42.98 | yes |
| 2026-12-01 00:52 | `pi05-rerun` (replacement 2) | 10.41 | 22.60 | 4.5 | 1.0 | 38.51 | yes |
| 2026-12-01 00:52 | `pi05-noise-seed2` (replacement 2) | 10.41 | 27.10 | 4.5 | 1.0 | 43.01 | yes |
| 2026-12-01 00:54 | `pi05-rerun` (replacement 3) | 10.63 | 26.89 | 4.5 | 1.0 | 43.02 | yes |
| 2026-12-01 07:41 | `pi05-noise-seed3` | 29.04 | 0.00 | 4.5 | 1.0 | 34.54 | yes |
| 2026-12-01 08:04 | `pi05-noise-seed3` (replacement 1) | 29.38 | 0.00 | 4.5 | 1.0 | 34.88 | yes |
| 2026-12-01 10:23 | `pull-logs` | 31.48 | 0.00 | 1.0 | - | 32.48 | yes |

## Watch log

- **2026-11-30 23:06:36 UTC (`check_pods.ps1`) & 23:07:10 UTC (SSH `tmux list-windows -t draws` check):**
  - `check_pods.ps1` exit code `0`: 5 running pods (`1.26` running pod hours elapsed so far, `30.24` hours left to hard caps; `0.2181` hours across 14 wrong-CPU pods that removed themselves + `0.05` hours for `api-selftest`; total budget committed across all 5 running hard caps + terminated pods + `pull-logs` = `32.77 <= 45.00` GPU-hours).
  - All 5 pods verified over SSH (`tmux list-windows -t draws`) with `STARTED` and windows `0: bash*`, `1: chain`, `2: watchdog` active:
    1. `pi05-reference` (`cc8xdw6ksi2m2b`, `213.173.110.111:10807`): printed `PI05_GO` and `STARTED` at 22:43:48 UTC; `0: bash*`, `1: chain`, `2: watchdog`; running `pi05_libero10_reference` (`84 / 500` episodes in `episodes.jsonl`). Expected end ~01:00 UTC, hard cap 04:06:37 UTC.
    2. `openvla7b-spatial-noise-seed3` (`28bzyxwnc15bme`, `213.173.110.109:18596`): printed `PREFETCH_OK` at 22:52:48 UTC and `STARTED` at 22:53:39 UTC; `0: bash*`, `1: chain`, `2: watchdog`; running `openvla7b_spatial_sham_noise_seed3` (`21 / 500` episodes in `episodes.jsonl`). Expected end ~03:58 UTC, hard cap 05:16:01 UTC.
    3. `openvla7b-spatial-jpeg-off-noise-seed6` (`yqstrhohipl3r0`, `213.173.108.108:18827`): printed `STARTED` at 23:01:30 UTC; `0: bash*`, `1: chain`, `2: watchdog`; running `openvla7b_spatial_jpeg_off_noise_seed6` (`8 / 500` episodes in `episodes.jsonl`). Expected end ~04:06 UTC, hard cap 05:25:14 UTC.
    4. `openvla7b-spatial-jpeg-off-noise-seed5` (`pcghd7ouy1dgtx`, `213.173.108.47:26226`): printed `STARTED` at 23:05:13 UTC; `0: bash*`, `1: chain`, `2: watchdog`; running `openvla7b_spatial_jpeg_off_noise_seed5` (`0 / 500` episodes finished yet, episode 1 running). Expected end ~04:10 UTC, hard cap 05:28:55 UTC.
    5. `openvla7b-spatial-jpeg-off-noise-seed4` (`vjagnoqyuy5gkb`, `213.173.109.238:34939`): printed `STARTED` at 23:06:37 UTC; `0: bash*`, `1: chain`, `2: watchdog`; running `openvla7b_spatial_jpeg_off_noise_seed4` (`0 / 500` episodes finished yet, episode 1 running). Expected end ~04:12 UTC, hard cap 05:30:36 UTC.
- **2026-11-30 23:33:27 UTC (`check_pods.ps1` & SSH blind check):**
  - `check_pods.ps1` exit code `0`: 5 running pods (`3.51` running pod hours elapsed so far, `28.00` hours left to hard caps, all `OK`).
  - All 5 pods verified over SSH (`tmux list-windows -t draws` shows `0: bash*`, `1: chain`, `2: watchdog` on every pod):
    - `pi05_libero10_reference` (`cc8xdw6ksi2m2b`): `211 / 500` episodes.
    - `openvla7b_spatial_sham_noise_seed3` (`28bzyxwnc15bme`): `74 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed6` (`yqstrhohipl3r0`): `60 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed5` (`pcghd7ouy1dgtx`): `57 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed4` (`vjagnoqyuy5gkb`): `54 / 500` episodes.
- **2026-11-30 23:59:23 UTC (`check_pods.ps1` & SSH blind check):**
  - `check_pods.ps1` exit code `0`: 5 running pods (`5.66` running pod hours elapsed so far, `25.84` hours left to hard caps, all `OK`).
  - All 5 pods verified over SSH (`tmux list-windows -t draws` shows `0: bash*`, `1: chain`, `2: watchdog` on every pod):
    - `pi05_libero10_reference` (`cc8xdw6ksi2m2b`): `335 / 500` episodes (expected completion ~00:34 UTC).
    - `openvla7b_spatial_sham_noise_seed3` (`28bzyxwnc15bme`): `118 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed6` (`yqstrhohipl3r0`): `105 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed5` (`pcghd7ouy1dgtx`): `104 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed4` (`vjagnoqyuy5gkb`): `100 / 500` episodes.
- **2026-12-01 00:22:24 UTC (`check_pods.ps1` & SSH blind check):**
  - `check_pods.ps1` exit code `0`: 5 running pods (`7.57` running pod hours elapsed so far, `23.92` hours left to hard caps, all `OK`).
  - All 5 pods verified over SSH (`tmux list-windows -t draws` shows `0: bash*`, `1: chain`, `2: watchdog` on every pod):
    - `pi05_libero10_reference` (`cc8xdw6ksi2m2b`): `422 / 500` episodes (expected completion ~00:44 UTC).
    - `openvla7b_spatial_sham_noise_seed3` (`28bzyxwnc15bme`): `161 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed6` (`yqstrhohipl3r0`): `146 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed5` (`pcghd7ouy1dgtx`): `146 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed4` (`vjagnoqyuy5gkb`): `143 / 500` episodes.
- **2026-12-01 00:44:38–01:01:58 UTC (`pi05-reference` completion, `BAND_INSIDE`, creation of `pi05-rerun`, `pi05-noise-seed1`, `pi05-noise-seed2` & `check_pods.ps1`):**
  - `pi05-reference` (`cc8xdw6ksi2m2b`) finished `pi05_libero10_reference` (`rc=0 episodes=500`) at 00:44:37 UTC, passed the band check (`band check pi05_libero10_reference: inside`, `BAND_INSIDE`) at 00:44:38 UTC, packed logs to outbox at 00:47:20 UTC, and removed itself (`DELETE /pods/cc8xdw6ksi2m2b: HTTP 204`) at 00:47:22 UTC (`2.1792` billed GPU-hours).
  - Created `pi05-rerun`, `pi05-noise-seed1`, and `pi05-noise-seed2` on `AMD EPYC 7663 56-Core Processor` hosts (`3lzpzjn5x6fy6x`, `6pi4yawxegd2lg`, `sdikpxdnqilmwv`; 5 wrong-CPU pods removed themselves totaling `0.0691` GPU-hours). All three passed check 5 (`PI05_GO` and `STARTED` at `00:53:58`, `00:58:03`, and `00:59:58` UTC).
  - `check_pods.ps1` at 01:01:58 UTC exit code `0`: 7 running pods (`8.92` running pod hours elapsed so far, `30.58` hours left to hard caps, all `OK`).
  - All 7 running pods verified over SSH (`tmux list-windows -t draws` shows `0: bash*`, `1: chain`, `2: watchdog` on every pod):
    - `openvla7b_spatial_sham_noise_seed3` (`28bzyxwnc15bme`): `225 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed5` (`pcghd7ouy1dgtx`): `221 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed6` (`yqstrhohipl3r0`): `220 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed4` (`vjagnoqyuy5gkb`): `217 / 500` episodes.
    - `pi05_libero10_noise_seed1` (`6pi4yawxegd2lg`): `29 / 500` episodes (expected completion ~02:55 UTC).
    - `pi05_libero10_noise_seed2` (`sdikpxdnqilmwv`): `14 / 500` episodes (expected completion ~03:00 UTC).
    - `pi05_libero10_rerun` (`3lzpzjn5x6fy6x`): `6 / 500` episodes (expected completion ~03:02 UTC).
- **2026-12-01 01:28:27 UTC (`check_pods.ps1` & SSH blind check):**
  - `check_pods.ps1` exit code `0`: 7 running pods (`12.00` running pod hours elapsed so far, `27.49` hours left to hard caps, all `OK`).
  - All 7 pods verified over SSH (`tmux list-windows -t draws` shows `0: bash*`, `1: chain`, `2: watchdog` on every pod):
    - `openvla7b_spatial_sham_noise_seed3` (`28bzyxwnc15bme`): `264 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed5` (`pcghd7ouy1dgtx`): `261 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed6` (`yqstrhohipl3r0`): `260 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed4` (`vjagnoqyuy5gkb`): `257 / 500` episodes.
    - `pi05_libero10_noise_seed1` (`6pi4yawxegd2lg`): `141 / 500` episodes.
    - `pi05_libero10_noise_seed2` (`sdikpxdnqilmwv`): `125 / 500` episodes.
    - `pi05_libero10_rerun` (`3lzpzjn5x6fy6x`): `111 / 500` episodes.
- **2026-12-01 01:54:33 UTC (`check_pods.ps1` & SSH blind check):**
  - `check_pods.ps1` exit code `0`: 7 running pods (`15.05` running pod hours elapsed so far, `24.45` hours left to hard caps, all `OK`).
  - All 7 pods verified over SSH (`tmux list-windows -t draws` shows `0: bash*`, `1: chain`, `2: watchdog` on every pod):
    - `openvla7b_spatial_sham_noise_seed3` (`28bzyxwnc15bme`): `311 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed5` (`pcghd7ouy1dgtx`): `311 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed4` (`vjagnoqyuy5gkb`): `308 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed6` (`yqstrhohipl3r0`): `307 / 500` episodes.
    - `pi05_libero10_noise_seed1` (`6pi4yawxegd2lg`): `261 / 500` episodes.
    - `pi05_libero10_noise_seed2` (`sdikpxdnqilmwv`): `248 / 500` episodes.
    - `pi05_libero10_rerun` (`3lzpzjn5x6fy6x`): `234 / 500` episodes.
- **2026-12-01 02:20:36 UTC (`check_pods.ps1` & SSH blind check):**
  - `check_pods.ps1` exit code `0`: 7 running pods (`18.09` running pod hours elapsed so far, `21.41` hours left to hard caps, all `OK`).
  - All 7 pods verified over SSH (`tmux list-windows -t draws` shows `0: bash*`, `1: chain`, `2: watchdog` on every pod):
    - `pi05_libero10_noise_seed1` (`6pi4yawxegd2lg`): `383 / 500` episodes (expected completion ~02:45 UTC).
    - `pi05_libero10_noise_seed2` (`sdikpxdnqilmwv`): `377 / 500` episodes (expected completion ~02:47 UTC).
    - `pi05_libero10_rerun` (`3lzpzjn5x6fy6x`): `363 / 500` episodes (expected completion ~02:50 UTC).
    - `openvla7b_spatial_sham_noise_seed3` (`28bzyxwnc15bme`): `354 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed4` (`vjagnoqyuy5gkb`): `354 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed5` (`pcghd7ouy1dgtx`): `354 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed6` (`yqstrhohipl3r0`): `351 / 500` episodes.
- **2026-12-01 02:46:50 UTC (`check_pods.ps1` & SSH blind check):**
  - `check_pods.ps1` exit code `0`: 7 running pods (`21.14` running pod hours elapsed so far, `18.35` hours left to hard caps, all `OK`).
  - All 7 pods verified over SSH (`tmux list-windows -t draws` shows `0: bash*`, `1: chain`, `2: watchdog` on every pod):
    - `pi05_libero10_noise_seed1` (`6pi4yawxegd2lg`): `465 / 500` episodes (expected completion ~02:58 UTC).
    - `pi05_libero10_noise_seed2` (`sdikpxdnqilmwv`): `461 / 500` episodes (expected completion ~03:00 UTC).
    - `pi05_libero10_rerun` (`3lzpzjn5x6fy6x`): `449 / 500` episodes (expected completion ~03:03 UTC).
    - `openvla7b_spatial_sham_noise_seed3` (`28bzyxwnc15bme`): `394 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed4` (`vjagnoqyuy5gkb`): `393 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed5` (`pcghd7ouy1dgtx`): `393 / 500` episodes.
    - `openvla7b_spatial_jpeg_off_noise_seed6` (`yqstrhohipl3r0`): `391 / 500` episodes.
- **2026-12-01 07:33:29–08:03:44 UTC (`check_pods.ps1` & SSH blind check of completed pods):**
  - `check_pods.ps1` at 07:33:29 UTC and 07:41:09 UTC exit code `0`: `No pod.`
  - Verified from `chain.log`, `api.log`, and `wc -l` on `episodes.jsonl` that all 7 remaining pods of the overnight wave finished with `rc=0 episodes=500`, packed their logs to `/workspace/runs/draws_and_second_family/outbox/`, and removed themselves (`HTTP 204`):
    - `pi05-noise-seed1` (`6pi4yawxegd2lg`): ended `02:55:47 UTC`, deleted `02:57:32 UTC` (`2.1412` h).
    - `pi05-noise-seed2` (`sdikpxdnqilmwv`): ended `02:56:50 UTC`, deleted `02:59:38 UTC` (`2.1031` h).
    - `pi05-rerun` (`3lzpzjn5x6fy6x`): ended `02:59:43 UTC`, deleted `03:01:33 UTC` (`2.1000` h).
    - `openvla7b-spatial-jpeg-off-noise-seed5` (`pcghd7ouy1dgtx`): ended `03:54:09 UTC`, deleted `03:56:52 UTC` (`4.9656` h).
    - `openvla7b-spatial-jpeg-off-noise-seed6` (`yqstrhohipl3r0`): ended `03:55:24 UTC`, deleted `03:57:12 UTC` (`5.0326` h).
    - `openvla7b-spatial-noise-seed3` (`28bzyxwnc15bme`): ended `03:54:29 UTC`, deleted `03:57:17 UTC` (`5.1877` h).
    - `openvla7b-spatial-jpeg-off-noise-seed4` (`vjagnoqyuy5gkb`): ended `03:57:32 UTC`, deleted `04:00:16 UTC` (`4.9944` h).
  - Total billed GPU-hours across all 8 completed cells + `api-selftest` + 19 earlier wrong-CPU pods = `29.0410` h (`29.3801` h after wrong-CPU pod `k6sscwfexp57nz`).
- **2026-12-01 08:17:51 UTC (`check_pods.ps1` & SSH blind check):**
  - `check_pods.ps1` exit code `0`: 1 running pod (`pi05-noise-seed3` `od5w75ow7stnk7`, `0.12` hours elapsed, `4.38` hours left to cap, `OK`).
  - Verified over SSH (`213.173.107.38:22727`): passed check 5 (`PI05_GO` at `08:15:01 UTC`), `STARTED` at `08:15:02 UTC`, `tmux list-windows -t draws` shows `0: bash*`, `1: chain`, `2: watchdog`, and `pi05_libero10_noise_seed3` is at `10 / 500` episodes (expected completion ~10:15 UTC).
- **2026-12-01 08:45:08 UTC (`check_pods.ps1` & SSH blind check):**
  - `check_pods.ps1` exit code `0`: 1 running pod (`pi05-noise-seed3` `od5w75ow7stnk7`, `0.58` hours elapsed, `3.92` hours left to cap, `OK`).
  - Verified over SSH: `0: bash*`, `1: chain`, `2: watchdog` active; `pi05_libero10_noise_seed3` at `121 / 500` episodes (expected completion ~10:18 UTC).
- **2026-12-01 09:11:34 UTC (`check_pods.ps1` & SSH blind check):**
  - `check_pods.ps1` exit code `0`: 1 running pod (`pi05-noise-seed3` `od5w75ow7stnk7`, `1.02` hours elapsed, `3.48` hours left to cap, `OK`).
  - Verified over SSH: `0: bash*`, `1: chain`, `2: watchdog` active; `pi05_libero10_noise_seed3` at `244 / 500` episodes (expected completion ~10:15 UTC).
- **2026-12-01 09:38:01 UTC (`check_pods.ps1` & SSH blind check):**
  - `check_pods.ps1` exit code `0`: 1 running pod (`pi05-noise-seed3` `od5w75ow7stnk7`, `1.46` hours elapsed, `3.04` hours left to cap, `OK`).
  - Verified over SSH: `0: bash*`, `1: chain`, `2: watchdog` active; `pi05_libero10_noise_seed3` at `374 / 500` episodes (expected completion ~10:06 UTC).
- **2026-12-01 10:04:10 UTC (`check_pods.ps1` & SSH blind check):**
  - `check_pods.ps1` exit code `0`: 1 running pod (`pi05-noise-seed3` `od5w75ow7stnk7`, `1.89` hours elapsed, `2.61` hours left to cap, `OK`).
  - Verified over SSH: `0: bash*`, `1: chain`, `2: watchdog` active; `pi05_libero10_noise_seed3` at `457 / 500` episodes (expected completion ~10:20 UTC).
- **2026-12-01 10:22:37 UTC (`check_pods.ps1`):**
  - `check_pods.ps1` exit code `0`: `No pod.` (`pi05-noise-seed3` `od5w75ow7stnk7` finished `pi05_libero10_noise_seed3` with `rc=0 episodes=500` at 10:14:49 UTC, packed logs to outbox at 10:16:34 UTC, and removed itself with HTTP 204 at 10:16:37 UTC; `2.1010` billed GPU-hours).
- **2026-12-01 10:24:20–10:25:17 UTC (`pull-logs` & final `check_pods.ps1`):**
  - Created `pull-logs` (`lo09nrfjz4bjtm`), ran `bash draws_and_second_family/pull_logs.sh` (231 files packed into `draws_logs.tar.gz`, all 9 evaluation pods verified `every cell file unchanged since the pod packed it`), downloaded and verified `draws_logs.tar.gz` and `draws_logs.tar.gz.md5`, and deleted `pull-logs` via `pod_api.sh delete` (`0.0144` billed GPU-hours).
  - Final `check_pods.ps1` at 10:25:17 UTC: `No pod.` (exit code `0`).

## GPU-hour summary

- **Removal test (`api-selftest`, 1 pod):** `0.0500` GPU-hours (counted as `0.05` h; ran `57` seconds)
- **Wrong-CPU pods that removed themselves after host check (20 pods):** `0.6263` GPU-hours (`37.58` minutes)
- **Evaluation pods (9 pods: 4 OpenVLA-7B pods at `20.1803` h + 5 π0.5 pods at `10.6245` h):** `30.8048` GPU-hours (`1848.29` minutes)
- **Log-pulling pod (`pull-logs`, 1 pod):** `0.0144` GPU-hours (`0.86` minutes)
- **Total billed GPU-hours (31 pods created):** **`31.4955` GPU-hours** (`1889.73` minutes; within the `45.00` GPU-hour budget cap; `~$22.68` USD pod compute at `$0.72/hr`).

