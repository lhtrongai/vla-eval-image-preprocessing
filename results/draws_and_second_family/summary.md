# Four runs per pipeline and a second policy family: validity and pre-registered reading

Produced by `python draws_and_second_family/analysis.py` (pre-registered in `draws_and_second_family/PLAN.md`).

## Validity of every new cell (batch GPU driver 595.112.07; experiment 2: π0.5)

- `openvla7b_spatial_sham_noise_seed3`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `openvla7b_spatial_jpeg_off_noise_seed4`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `openvla7b_spatial_jpeg_off_noise_seed5`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `openvla7b_spatial_jpeg_off_noise_seed6`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `pi05_libero10_reference`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `pi05_libero10_rerun`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `pi05_libero10_noise_seed1`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `pi05_libero10_noise_seed2`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `pi05_libero10_noise_seed3`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)

Reference check (PLAN.md section 3.7): π0.5 reference inside its band, 437 to 487 of 500.

## Experiment 1: four runs per pipeline (PLAN.md section 2)

Runs per pipeline: 4 (JPEG on: reference, noise1, noise2, openvla7b_spatial_sham_noise_seed3; JPEG off: October run, openvla7b_spatial_jpeg_off_noise_seed4, openvla7b_spatial_jpeg_off_noise_seed5, openvla7b_spatial_jpeg_off_noise_seed6). D = -0.70 points, 95% interval -2.55 to 1.15, U = 2.25, L = -0.85: **ruled out**.

- pairing JPEG-on run 0 with JPEG-off run 0: change -0.8 points, one-sided upper bound on the loss 3.6
- pairing JPEG-on run 0 with JPEG-off run 1: change -1.8 points, one-sided upper bound on the loss 4.8
- pairing JPEG-on run 0 with JPEG-off run 2: change -0.4 points, one-sided upper bound on the loss 3.2
- pairing JPEG-on run 0 with JPEG-off run 3: change -0.6 points, one-sided upper bound on the loss 3.6
- pairing JPEG-on run 1 with JPEG-off run 0: change -1.4 points, one-sided upper bound on the loss 4.2
- pairing JPEG-on run 1 with JPEG-off run 1: change -2.4 points, one-sided upper bound on the loss 5.4
- pairing JPEG-on run 1 with JPEG-off run 2: change -1.0 points, one-sided upper bound on the loss 3.8
- pairing JPEG-on run 1 with JPEG-off run 3: change -1.2 points, one-sided upper bound on the loss 4.4
- pairing JPEG-on run 2 with JPEG-off run 0: change +0.2 points, one-sided upper bound on the loss 2.8 (rules out on its own)
- pairing JPEG-on run 2 with JPEG-off run 1: change -0.8 points, one-sided upper bound on the loss 4.0
- pairing JPEG-on run 2 with JPEG-off run 2: change +0.6 points, one-sided upper bound on the loss 2.4 (rules out on its own)
- pairing JPEG-on run 2 with JPEG-off run 3: change +0.4 points, one-sided upper bound on the loss 2.6 (rules out on its own)
- pairing JPEG-on run 3 with JPEG-off run 0: change -0.4 points, one-sided upper bound on the loss 3.4
- pairing JPEG-on run 3 with JPEG-off run 1: change -1.4 points, one-sided upper bound on the loss 4.4
- pairing JPEG-on run 3 with JPEG-off run 2: change +0.0 points, one-sided upper bound on the loss 3.0
- pairing JPEG-on run 3 with JPEG-off run 3: change -0.2 points, one-sided upper bound on the loss 3.2
- December only (noise draw 3 against draws 4 to 6): D = -0.53, U = 2.93, ruled out
- with JPEG quality 94 as a fifth JPEG-on run: D = -0.58, U = 2.10, ruled out
- each task left out: task 0: ruled out (U = 2.44); task 1: ruled out (U = 2.44); task 2: ruled out (U = 2.44); task 3: ruled out (U = 2.50); task 4: ruled out (U = 2.56); task 5: ruled out (U = 2.28); task 6: ruled out (U = 2.17); task 7: ruled out (U = 1.94); task 8: ruled out (U = 2.33); task 9: ruled out (U = 2.44)
- change per task, points: +0.0, +0.0, -0.5, +0.5, +1.5, -1.5, -2.5, -4.5, -1.0, +1.0

**Registered sentences (section 2.5):** Averaged over four runs per pipeline, one without noise and three with independent noise of one intensity level, turning the JPEG round trip off changes OpenVLA-7B on LIBERO-Spatial by -0.70 points (95% interval -2.55 to 1.15, paired bootstrap over episodes within tasks). The one-sided 95% upper bound on the loss is 2.25 points, below the 3 points fixed beforehand, so a loss of 3 points is ruled out. This is the second look at that question; over both looks, the chance of wrongly ruling out a 3-point loss is at most 10%. The 16 pairings of one run per pipeline give changes from -2.4 to 0.6 points, and 3 of them would rule out a 3-point loss on their own.

## Experiment 2: π0.5 on LIBERO-10 (PLAN.md section 3)

Status: **most**.
Reference 456/500 (band 437 to 487); rerun flips 2, floor share 0.030; noise flips [36, 31, 39], E [66.0, 65.3, 61.4], pooled share 0.550 (interval 0.450 to 0.666).

**Registered sentences (section 3.9):** π0.5 as released draws its sampling noise at random, so its outcomes vary from run to run by design; here that noise is fixed per query so that the rerun is identical. On LIBERO-10, π0.5 succeeds in 456 of 500 reference episodes. An identical rerun flips 2 episodes, 3.0% of what two independent runs at the same per-task success rates would flip; three draws of one-level noise on both camera images flip 36, 31 and 39, 55.0% of that level (bootstrap 95% interval 45.0% to 66.6%), against 62.1% and 82.7% for OpenVLA-7B on LIBERO-Spatial and LIBERO-Object. For π0.5 too, an identical rerun repeats almost every outcome, while a meaningless change redraws most of them. The interval contains one half, so this reading is close to the cutoff. 17 of 500 episodes fail in all four runs without and with noise, against 41.5 failures per run on average and 1.6 if the runs were independent at the same per-task rates; per-task failure counts move between these runs 0.35 times as much as binomial sampling at fixed per-task rates would, by at most 4 in one task. A change with no systematic effect therefore moves a 500-episode π0.5 score within about plus or minus 2.3 points (95%).

**Title:** Outcome Fragility of Three VLA Policies Under Small Evaluation Image Changes on LIBERO

## Section 4: every set of cells (cells run before this plan: descriptive)

### OpenVLA-7B, LIBERO-Spatial, JPEG round trip on

- pooled redraw share of the noise draws: 0.621
- against the reference: reference 0 flips, E 116.4, share 0.000; rerun 3 flips, E 117.0, share 0.026; jpeg_off 74 flips, E 120.4, share 0.615; crop_off 81 flips, E 119.2, share 0.680; bilinear 83 flips, E 125.6, share 0.661; render224 92 flips, E 117.7, share 0.782; noise1 61 flips, E 114.3, share 0.534; noise2 83 flips, E 121.3, share 0.684; jpeg_q94 78 flips, E 121.6, share 0.641; render224_cpu_control 92 flips, E 117.7, share 0.782; noise3 78 flips, E 121.8, share 0.640; jpeg_off_noise4 87 flips, E 122.9, share 0.708; jpeg_off_noise5 74 flips, E 119.8, share 0.618; jpeg_off_noise6 87 flips, E 123.2, share 0.706
- between noise draws: noise1 vs noise2: 78 flips, share 0.656; noise1 vs noise3: 77 flips, share 0.643; noise2 vs noise3: 77 flips, share 0.609
- reference and noise draws (4 runs): 22 episodes fail in every run, 76.0 failures per run, 1.2 expected if independent; Dv 0.55, per-task ranges [4, 5, 2, 5, 4, 4, 5, 2, 4, 3]
- every cell but identical reruns (12 runs): 7 fail in every run, 0.0 expected if independent

### OpenVLA-7B, LIBERO-Spatial, JPEG round trip off

- pooled redraw share of the noise draws: 0.646
- against the reference: openvla7b_spatial_jpeg_off_noise_seed4 81 flips, E 126.4, share 0.641; openvla7b_spatial_jpeg_off_noise_seed5 82 flips, E 124.3, share 0.660; openvla7b_spatial_jpeg_off_noise_seed6 81 flips, E 126.9, share 0.638
- between noise draws: openvla7b_spatial_jpeg_off_noise_seed4 vs openvla7b_spatial_jpeg_off_noise_seed5: 87 flips, share 0.691; openvla7b_spatial_jpeg_off_noise_seed4 vs openvla7b_spatial_jpeg_off_noise_seed6: 88 flips, share 0.678; openvla7b_spatial_jpeg_off_noise_seed5 vs openvla7b_spatial_jpeg_off_noise_seed6: 81 flips, share 0.646
- reference and noise draws (4 runs): 22 episodes fail in every run, 79.5 failures per run, 1.1 expected if independent; Dv 0.74, per-task ranges [1, 6, 5, 3, 3, 5, 2, 4, 7, 7]
- every cell but identical reruns (12 runs): 7 fail in every run, 0.0 expected if independent

### OpenVLA-OFT, LIBERO-Spatial

- pooled redraw share of the noise draws: 0.595
- against the reference: reference 0 flips, E 9.7, share 0.000; rerun 0 flips, E 9.7, share 0.000; jpeg_off 10 flips, E 13.5, share 0.740; crop_off 18 flips, E 21.1, share 0.852; bilinear 7 flips, E 8.8, share 0.795; render224 10 flips, E 13.6, share 0.737; crop_off_cpu_control 18 flips, E 21.1, share 0.852; noise1 4 flips, E 7.8, share 0.513; noise2 7 flips, E 10.7, share 0.655; jpeg_q94 5 flips, E 8.8, share 0.568; rerun_stack_check 0 flips, E 9.7, share 0.000
- between noise draws: noise1 vs noise2: 5 flips, share 0.573
- reference and noise draws (3 runs): 2 episodes fail in every run, 4.7 failures per run, 0.0 expected if independent; Dv 0.29, per-task ranges [0, 0, 1, 1, 0, 1, 0, 0, 0, 1]
- every cell but identical reruns (8 runs): 1 fail in every run, 0.0 expected if independent

### OpenVLA-7B, LIBERO-Object

- pooled redraw share of the noise draws: 0.827
- against the reference: reference 0 flips, E 86.7, share 0.000; rerun 0 flips, E 86.7, share 0.000; jpeg_off 92 flips, E 97.3, share 0.945; bilinear 85 flips, E 95.5, share 0.890; noise1 70 flips, E 82.7, share 0.847; noise2 79 flips, E 97.6, share 0.810; jpeg_q94 82 flips, E 90.1, share 0.910
- between noise draws: noise1 vs noise2: 75 flips, share 0.811
- reference and noise draws (3 runs): 7 episodes fail in every run, 54.7 failures per run, 2.2 expected if independent; Dv 0.92, per-task ranges [4, 4, 5, 6, 5, 4, 2, 2, 1, 4]
- every cell but identical reruns (6 runs): 1 fail in every run, 0.1 expected if independent

### OpenVLA-OFT, LIBERO-Object

- pooled redraw share of the noise draws: 0.513
- against the reference: reference 0 flips, E 26.2, share 0.000; rerun 0 flips, E 26.2, share 0.000; jpeg_off 18 flips, E 26.6, share 0.676; bilinear 17 flips, E 24.0, share 0.707; noise1 11 flips, E 21.9, share 0.503; noise2 14 flips, E 26.8, share 0.522; jpeg_q94 7 flips, E 23.5, share 0.298
- between noise draws: noise1 vs noise2: 9 flips, share 0.405
- reference and noise draws (3 runs): 5 episodes fail in every run, 12.3 failures per run, 0.0 expected if independent; Dv 0.40, per-task ranges [0, 1, 1, 1, 0, 1, 1, 1, 3, 1]
- every cell but identical reruns (6 runs): 3 fail in every run, 0.0 expected if independent

### π0.5, LIBERO-10

- pooled redraw share of the noise draws: 0.550
- against the reference: pi05_libero10_rerun 2 flips, E 67.6, share 0.030; pi05_libero10_noise_seed1 36 flips, E 66.0, share 0.546; pi05_libero10_noise_seed2 31 flips, E 65.3, share 0.475; pi05_libero10_noise_seed3 39 flips, E 61.4, share 0.635
- between noise draws: pi05_libero10_noise_seed1 vs pi05_libero10_noise_seed2: 29 flips, share 0.453; pi05_libero10_noise_seed1 vs pi05_libero10_noise_seed3: 35 flips, share 0.586; pi05_libero10_noise_seed2 vs pi05_libero10_noise_seed3: 32 flips, share 0.540
- reference and noise draws (4 runs): 17 episodes fail in every run, 41.5 failures per run, 1.6 expected if independent; Dv 0.35, per-task ranges [4, 2, 2, 2, 1, 0, 3, 1, 3, 2]
- every cell but identical reruns (4 runs): 17 fail in every run, 1.6 expected if independent

