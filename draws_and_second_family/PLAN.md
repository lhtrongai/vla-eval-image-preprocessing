# Four runs per pipeline and a second policy family: plan fixed before the runs

## Summary

This plan adds the last two experiments of the paper. Both test its central observation: on LIBERO, an identical rerun repeats almost every episode outcome, while a meaningless change of one intensity level redraws much of which episodes fail, so only per-task success rates and averages over several such draws can be compared, and a single run cannot rank two policies a few points apart. Nothing else is run.

**Experiment 1: four runs per pipeline settle a question that one run left open.** Before its full cells ran, the paper fixed one primary question in writing: does turning the JPEG round trip off cost OpenVLA-7B on LIBERO-Spatial 3 points or more? One run per pipeline gave a change of -0.8 points with a one-sided 95% upper bound of 3.6 points on the loss, so the question stayed open. Here each pipeline is measured four times: once without noise (the run it already has) and three times with independent noise of one intensity level. With the JPEG round trip on, two of these noise runs exist and one is new; with it off, all three are new. The change is the difference of the two pipelines' four-run averages, with a paired bootstrap over episodes within tasks. A 3-point loss is ruled out if the one-sided 95% upper bound on the loss is below 3 points, shown if the one-sided 95% lower bound is at least 3 points, and still open otherwise. Four runs halve the margin of a single run (about 1.4 instead of 2.8 points). New: four OpenVLA-7B cells.

**Experiment 2: a second policy family.** π0.5, a flow-matching policy outside the OpenVLA family, runs through openpi with its released LIBERO checkpoint and its own image handling; no OpenVLA image step is applied to it. It runs on LIBERO-10, the only suite with room for failures (published: 98.8% LIBERO-Spatial, 98.2% LIBERO-Object, 98.0% LIBERO-Goal, 92.4% LIBERO-10). Five cells: reference, identical rerun, and three draws of one-level noise on both camera images. π0.5 builds each action chunk from Gaussian noise; that noise is fixed per task, initial state and query, and every π0.5 server runs with XLA's deterministic settings, so the rerun is a true rerun and a noise cell differs from the reference only in its images. Every π0.5 pod shows this before its cell by reproducing stored actions bit for bit. Each cell's flips are compared with the flips of two independent runs at the same per-task success rates (the redraw share): an identical rerun repeats almost every outcome if its share is at most 0.1, and a meaningless change redraws most outcomes if its share is at least one half. Before any π0.5 cell runs, checks on the pod must show that openpi runs on the GPU of every other cell, returns identical actions for identical inputs, and fits the time budget. If these checks fail on two pods, or if the π0.5 reference does not reproduce its published success rate, OpenVLA-OFT on LIBERO-10 runs the same five cells instead; if two machines give different actions for the same input, the five π0.5 cells run one after another on a single pod instead.

**For every cell, old and new,** one script computes the redraw share, the number of episodes that fail in every run, and how much per-task failure counts move between runs. For the cells already run these numbers are descriptive, computed after their results were known; for the new cells they are registered here.

**Budget:** about 37 GPU-hours (about 26 USD), at most 45 GPU-hours (about 32 USD), at 0.72 USD per GPU-hour.

**Wording:** the sentences of sections 2.5 and 3.9 register the numbers, the conclusion and the qualifiers of each outcome, not the words. Every part of the paper, the Results included, may say them in other words, with the same numbers and the same conclusion, and none claims more than these sentences.

## 1. What is fixed before the runs

This plan was committed before any cell below started; the commit time on GitHub is its timestamp. The code that runs and reads the cells, listed in `draws_and_second_family/code_sha256.txt`, is committed before the first cell starts, implements sections 2 to 5 as written, and is checked against them by its tests. Nothing changes after the first cell starts; a correction is a new commit, listed under "Changes after the plan commit" with its reason, and reported with the results.

No outcome of the new cells has been seen: none has run and there is no pilot. The checks of section 3.5 drive the robot for a fixed number of steps and record no success. During the runs, notifications carry exit codes and episode counts only, validity is checked with `--validity-only` (no success count, no flip), and the results are read once, after every cell is valid.

Experiment 1 uses four cells already run and public: the OpenVLA-7B LIBERO-Spatial reference (6 October 2026, `results/openvla7b_spatial_reference/`), JPEG off (28-29 October 2026, `results/openvla7b_spatial_jpeg_off/`), and noise draws 1 and 2 (22-23 November 2026, `results/controls/`). Section 4 also computes its quantities for every cell already run, in `results/`, `results/controls/` and `results/second_suite/`.

Not run (decision of 1 December 2026): other noise intensities, a positive control, a cell with another evaluation seed, the crop and render cells on LIBERO-Object.

## 2. Experiment 1: four runs per pipeline (OpenVLA-7B, LIBERO-Spatial)

### 2.1 Cells

| Pipeline | Run without noise | Runs with one-level noise |
|---|---|---|
| JPEG round trip on (official) | `openvla7b_spatial_reference` | `openvla7b_spatial_sham_noise_seed1`, `openvla7b_spatial_sham_noise_seed2`; new: `openvla7b_spatial_sham_noise_seed3` |
| JPEG round trip off | `openvla7b_spatial_jpeg_off` | new: `openvla7b_spatial_jpeg_off_noise_seed4`, `openvla7b_spatial_jpeg_off_noise_seed5`, `openvla7b_spatial_jpeg_off_noise_seed6` |

The four new cells repeat the registered LIBERO-Spatial cells in everything except the noise draw and, for three of them, the JPEG round trip: checkpoint `openvla/openvla-7b-finetuned-libero-spatial` at `962318cec55ac10993ff0f5f43eda9a270b4c873`, evaluation code `openvla/openvla` at `c8f03f4`, the official command (center crop, 50 trials per task, seed 7, 220 policy steps after 10 settle steps), the LIBERO package with its textures as shipped (as in every registered LIBERO-Spatial cell), torch 2.8.0+cu128, MuJoCo 3.3.7, robosuite 1.4.1, numpy 1.26.4, transformers 4.40.1 and TensorFlow 2.16.2, one cell per pod on a host with an AMD EPYC 7663 56-Core Processor and one NVIDIA RTX PRO 4500 Blackwell. The noise is that of `controls/PLAN.md`: every value of every processor input, after the crop step, moves by exactly one level, with the sign taken from SHAKE-256 of `noise-control|seed=S|task=T|state=I|call=C`. Seeds 3 to 6 are new; no earlier cell used them.

Cells of different dates are averaged on the assumption, supported by two checks, that the batch does not change outcomes: in November, the CPU control repeated an October OpenVLA-7B cell in all 500 outcomes on a newer GPU driver, and the OpenVLA-OFT stack check repeated the October reference in all 500 (`results/controls/summary.md`). The new cells share one GPU driver, which each records, and the December-only comparison of section 2.6 checks that no difference between batches drives the result.

### 2.2 Why four runs per pipeline, and why JPEG quality 94 is not one of them

- **A run is one draw.** A meaningless change redraws which episodes fail: noise draws 1 and 2 differ in 78 episodes, about as many as each differs from the reference (61 and 83). The run without noise is therefore one draw among others, not the true value of its pipeline, and the question is answered by averaging draws.
- **Both pipelines get the same mix.** Each pipeline averages one run without noise and three runs with one-level noise. If noise of one level shifted the success rate by itself, the shift would be the same on both sides and cancel in the difference, provided that the noise and the JPEG step do not interact. The four-run change is thus the effect of the JPEG round trip averaged over runs with and without one-level noise; it equals the effect without noise if the two do not interact, which these runs cannot test with useful precision. This is also why the JPEG-on pipeline gets a third noise draw: with only the two existing ones, a third of its runs would be without noise, against a quarter on the JPEG-off side.
- **JPEG quality 94 is not counted.** It changes the JPEG step itself, so it is neither of the two pipelines compared (the official round trip at quality 95, and no round trip); it has no counterpart on the JPEG-off side, which has no JPEG step to change; and it is one fixed change, not a draw that a new key can repeat. It enters only a sensitivity check (section 2.6).
- **New keys.** No two runs share a noise realization, so no common noise pattern can make the two pipelines look more alike, or more different, than independent draws would.
- **Precision.** With K runs per pipeline and a flip rate f between two draws, the variance of the per-episode difference is about f / K. Among the reference and noise draws 1 and 2, f = 0.148 (74 flips per pair on average), so one run per pipeline gives a standard error of about 1.7 points and four runs about 0.86 points: the one-sided 95% margin falls from about 2.8 to about 1.4 points. Simulated from the per-episode success frequencies of the eight OpenVLA-7B LIBERO-Spatial runs other than the rerun, the rule of section 2.4 rules out a 3-point loss with probability 0.96 if turning JPEG off costs nothing, 0.79 if it costs 0.8 points (the single-run estimate), 0.49 at 1.5 points and 0.05 at exactly 3 points.

### 2.3 Estimate and interval

For episode i (one of the 500 pairs of task and stored initial state, the same in every run), let a_i and b_i be the mean success over the four runs of the JPEG-on and the JPEG-off pipeline, and d_i = b_i - a_i. The change is D = 100 x (mean of d_i over the 500 episodes), in points; the loss is -D. With four runs per pipeline, D and its bounds are multiples of 0.05 points.

The interval comes from a paired bootstrap over episodes within tasks: a resample draws 50 episodes with replacement within each of the 10 tasks and keeps all eight runs of every drawn episode. It is computed exactly, with no random draws, as `scripts/exact_bootstrap.py` does for one pair of runs: 4 d_i takes the values -4 to 4, so the resampled sum of a task is the 50-fold convolution of that task's distribution of 4 d_i, and the total is the convolution over the tasks. Resampling within tasks keeps 50 episodes per task, as the benchmark does; the ten tasks are the benchmark itself, not a sample of tasks. On the October pair (one run per pipeline), this bootstrap and the registered one, which resamples episodes over all tasks, give the same bounds: -4.2 to 2.6 points, and an upper bound of 3.6 points on the loss.

U is the 95th percentile of the bootstrap loss (the one-sided 95% upper bound on the loss), L its 5th percentile (the one-sided 95% lower bound), and the two-sided 95% interval of D is reported with them.

### 2.4 Decision

- **ruled out** if U < 3.00 points;
- **shown** if L >= 3.00 points;
- **open** otherwise.

The margin (3 points) and the level (one-sided 95%) are those written down before the full October cells ran (`results/summary.md`). This is the second look at the question; over both looks the chance of wrongly ruling out a 3-point loss is at most 10% (5% per look), and the text says so.

If the budget is spent with a new cell missing, both pipelines keep their run without noise and the same number of noise draws, the highest-numbered draws of the longer side are left out, and the text names the missing cells. If either pipeline is left without a valid noise draw, experiment 1 is not read.

### 2.5 Registered sentences (Results, paragraph "Four runs per pipeline")

These sentences fix the numbers, the conclusion and the qualifiers of each outcome; the paper may word them differently, with the same numbers and the same conclusion, and claims no more.

{D}, {lo}, {hi}, {U} and {L} in points with two decimals, so that the comparison with 3 stays exact; {K} the runs per pipeline and {N} the noise draws among them, in words ("four" and "three" unless the budget rule of section 2.4 applies); {Q} = K x K, the pairings of one run per pipeline ("16"); {min} and {max} the smallest and largest change among them; {k} the pairings that rule out a 3-point loss by the registered single-run rule (`scripts/exact_bootstrap.py`, one-sided 95%); {cells} the missing cells.

- Budget rule applied, first: "{cells} did not complete validly within the budget, so each pipeline is averaged over {K} runs."
- Read: "Averaged over {K} runs per pipeline, one without noise and {N} with independent noise of one intensity level, turning the JPEG round trip off changes OpenVLA-7B on LIBERO-Spatial by {D} points (95% interval {lo} to {hi}, paired bootstrap over episodes within tasks)."
- ruled out: "The one-sided 95% upper bound on the loss is {U} points, below the 3 points fixed beforehand, so a loss of 3 points is ruled out. This is the second look at that question; over both looks, the chance of wrongly ruling out a 3-point loss is at most 10%."
- shown: "The one-sided 95% lower bound on the loss is {L} points, so turning the JPEG round trip off costs OpenVLA-7B at least 3 points."
- open: "The one-sided 95% upper bound on the loss is {U} points, at or above the 3 points fixed beforehand, so with {K} runs per pipeline a loss of 3 points is still not ruled out."
- Read, last: "The {Q} pairings of one run per pipeline give changes from {min} to {max} points, and {k} of them would rule out a 3-point loss on their own."
- Not read: "The comparison over several runs per pipeline could not be made: {cells} did not complete validly within the budget, so the single-run result stands."

### 2.6 Also reported, without changing the decision

The single pairings, each with its change and its one-sided upper bound by the single-run rule; the December-only comparison, noise draw 3 against noise draws 4 to 6, which no difference between batches can bias; the estimate with JPEG quality 94 as a fifth run of the JPEG-on pipeline; the decision with each task left out in turn; the change per task.

## 3. Experiment 2: a second policy family (π0.5 on LIBERO-10)

### 3.1 Why π0.5 and LIBERO-10

π0.5 generates action chunks by flow matching with an action expert on a PaliGemma backbone, unlike the token decoding of OpenVLA-7B and the parallel regression of OpenVLA-OFT, and its released LIBERO checkpoint comes with its own evaluation code. Success rates published for that checkpoint (`examples/libero/README.md` of openpi at commit `215abfb`, 25 August 2026):

| LIBERO-Spatial | LIBERO-Object | LIBERO-Goal | LIBERO-10 |
|---|---|---|---|
| 98.8% | 98.2% | 98.0% | 92.4% |

At 98% a cell of 500 episodes fails about 10 times, which leaves too few failures to redraw, as for OpenVLA-OFT near its ceiling. At 92.4% LIBERO-10 fails about 38 times per cell, so it is the suite.

### 3.2 How π0.5 runs

As released, with nothing of the OpenVLA image pipeline (no JPEG round trip, no Lanczos resize, no center crop):

- **Policy:** openpi at `215abfb217dbac7d5f1273282331b9b1866c0479`, config `pi05_libero`, checkpoint `gs://openpi-assets/checkpoints/pi05_libero/` (16 files, 12,439,085,481 bytes, written on 8 September 2025; their generation numbers are in `cells.json`; the first π0.5 pod records the SHA-256 of each file and every other π0.5 pod must match it), served by openpi's policy server code with the wrapper and the XLA settings of section 3.4, in the environment of openpi's lock file (JAX 0.5.3).
- **Environment:** the LIBERO client of openpi's `examples/libero`, in the environment its README builds (Python 3.8, MuJoCo 3.2.3, robosuite 1.4.1, numpy 1.22.4; LIBERO at `f78abd6`, openpi's submodule). MuJoCo 3.2.3 predates the reading of the sRGB tag of textures (MuJoCo 3.3.3), so the scenes render as in training, without a texture copy.
- **Settings of openpi's script:** cameras rendered at 256 x 256, both images rotated by 180 degrees and resized to 224 x 224, the 8-dimensional robot state, 10 settle steps, at most 520 policy steps, a new chunk of 10 actions every 5 steps, environment seed 7, the 50 stored initial states of each task.
- **The runner** is openpi's script with four changes: episodes are logged in the format of the other cells, the noise of section 3.3 and the sampling key of section 3.4 are added, no video is written, and an error stops the run instead of counting as a failed episode.
- One server and one client per pod; no second evaluation on the same GPU.

### 3.3 One-level noise on π0.5's input

In a noise cell, every value of the two 224 x 224 images the policy receives at a query (after the rotation and the resize, as sent to the server) moves by exactly one level, with the function and key format of the other cells (`scripts/image_pipeline.py`, `add_noise` and `noise_key`): `noise-control|suite=libero_10|seed=S|task=T|state=I|call=C`, with call 2q for the third-person image and 2q + 1 for the wrist image of query q. Seeds 1, 2 and 3. This is the rule of the OpenVLA-OFT cells: every image the policy receives.

### 3.4 Sampling noise fixed per query, and the same arithmetic on every machine

π0.5 integrates each chunk from a 10 x 32 array of standard normal noise. openpi draws this array with JAX's generator from a key that is split at every query, so the noise of an episode depends on every query before it in the run, and a change that alters one episode's length would change the noise of every later episode. JAX's generator is also listed as non-deterministic on sm_120 GPUs, the class of the RTX PRO 4500 Blackwell (NVIDIA JAX release 25.01, known issues). The noise is therefore passed explicitly, which openpi's `Policy.infer` accepts: the client sends the key `pi05-sampling|suite=libero_10|task=T|state=I|query=Q` with each observation, and a small wrapper around openpi's policy in the server turns it into standard normal values from numpy's PCG64 generator, seeded with SHAKE-256 of the key; a request without a key is refused. All five cells use the same keys. No cell with other sampling noise runs. The paper says so in one sentence: π0.5 as released draws this noise at random, so its outcomes vary from run to run by design; here the noise is fixed so that the rerun is identical.

By default XLA chooses GPU kernels by timing them while it compiles, so two compilations, on one machine or on two, can choose different kernels and compute slightly different numbers. Every π0.5 server therefore runs with `XLA_FLAGS="--xla_gpu_deterministic_ops=true --xla_gpu_autotune_level=0"`, which removes autotuning and non-deterministic kernels (OpenXLA documentation, "Determinism"). With both, the rerun repeats its inputs exactly and a noise cell differs from the reference only in its images; checks 2 and 5 of section 3.5 verify it on every pod.

### 3.5 Checks before the π0.5 cells

The first π0.5 pod (`pi05-reference`, on an EPYC 7663 host with the RTX PRO 4500 Blackwell and the GPU driver of the batch) sets up and runs checks 1 to 4 before its cell; every later π0.5 pod runs check 5 before its cell. None of them records a success.

1. **It runs.** With the settings of section 3.4, the server loads the checkpoint on the GPU and returns a chunk for a recorded observation within the setup limit. If it cannot run with these XLA flags, the checks are repeated once without them, and check 5 then decides whether machines agree.
2. **It repeats on one machine.** Two fresh server processes return bit-identical actions for three recorded observations with their sampling noise. The pod stores the observations, the noise keys and the actions (`check_actions.npz`).
3. **The noise lands on the input.** The images the server receives differ from the same images without noise by exactly one level in every value, on both cameras.
4. **It fits the time.** From initial state 0 of each of the 10 tasks, 100 policy steps with the success signal ignored and not recorded give the mean seconds per policy step t (simulation and queries together, with the XLA settings in use, without the first query of each server process, which compiles) and per episode start o. The projected pod time is P = 500 x (320 t + o) / 3600 + 0.4 hours, with 0.4 hours of setup and 320 policy steps per episode, above the mean expected at 92.4% success even if successful episodes took 300 steps (0.924 x 300 + 0.076 x 520 = 317).
5. **It repeats across machines.** Before its cell, every later π0.5 pod runs the three stored observations and must reproduce the stored actions bit for bit; otherwise it does not start its cell, and the cell gets one new pod on another host.

The pod writes the results to `checks.json` and prints `PI05_GO`, or `PI05_FALLBACK:` with the failed check. π0.5 runs if checks 1 to 4 hold and P <= 3.6 hours (the hard cap of a π0.5 pod is 4.5 hours). A failed check 1, 2 or 4 is repeated once on a new pod on another host before the fallback starts, so that one bad host or download cannot decide it. A failed check 3 is a fault of this repository's code, not of π0.5: nothing runs, the fault is fixed in a new commit listed under "Changes after the plan commit" (no outcome has been seen), and the checks run again. If check 5 fails on two pods for the same cell, π0.5 runs cannot be compared across machines; π0.5 is then not dropped: its five cells run one after another on a single pod labelled `pi05-reference` (a new pod if the first one has ended), in the order reference, noise 1, noise 2, noise 3, rerun, so that every cell comes from one machine. That pod runs checks 1 to 4 again, stores its own actions, and repeats the reference, which replaces the earlier one; its band check runs after its reference as in section 3.7. Its hard cap is 16 hours, and it is created under the budget rule of section 6. A π0.5 cell that fails after its checks passed runs again like any cell, within the budget (section 5).

Evidence before the run, 1 December 2026: the RTX PRO 4500 Blackwell has compute capability 12.0 (sm_120; NVIDIA's compute capability table). openpi's uv-locked JAX environment ran π0.5 on an RTX PRO 6000 Blackwell, another compute capability 12.0 GPU, at 53.9 ms per forward pass (76.1 ms on an RTX 4090; batch size 1), while only a B300 needed a newer toolchain (Yotta Labs, "What GPU Does Your Robot Brain Need? VLA Benchmarks", 10 August 2026). The OpenVLA-OFT cells of this repository spend 0.036 to 0.046 s per policy step, simulation and their own queries included. With up to 0.12 s per π0.5 query on this smaller GPU, one query every 5 steps, t is about 0.05 to 0.06 s and P about 2.7 to 3.1 hours; the rule P <= 3.6 hours allows t up to about 0.07 s.

### 3.6 Fallback: OpenVLA-OFT on LIBERO-10

OpenVLA-OFT on LIBERO-10 runs the same five cells instead of π0.5 only if (a) check 1, 2 or 4 of section 3.5 fails on two pods, or (b) the π0.5 reference lies outside its band (section 3.7), which is checked before the other four π0.5 cells start. It does not add a policy family; it gives OpenVLA-OFT a suite with room for failures (published 94.5%: OpenVLA-OFT, Kim et al., 2025, 500 trials per suite). Checkpoint `moojink/openvla-7b-oft-finetuned-libero-10` at `95220f9a3421a7ff12d4218e73d09ade830fa9a3`, evaluation code `moojink/openvla-oft` at `e4287e9` (520 policy steps for LIBERO-10), the official command with `--center_crop True` and `--env_img_res 256`, the noise of the OpenVLA-OFT cells (both images, key with `suite=libero_10`, seeds 1 to 3), and the training-look LIBERO copy of `second_suite/PLAN.md`: the published rate comes from the rendering of the training data, and LIBERO-10, like LIBERO-Object, has scenes with the objects on the floor, whose texture MuJoCo 3.3.7 renders darker. The five cells run on one pod in the order reference, noise 1, noise 2, noise 3, rerun; the band check runs right after the reference, and if the reference lies outside its band the pod packs its logs and removes itself without running the other four cells.

### 3.7 Reference band, before any outcome

The reference cell must lie within 5 points of the published success rate, the rule of `second_suite/PLAN.md`: π0.5 92.4%, so 437 to 487 of 500; OpenVLA-OFT on LIBERO-10 94.5%, so 448 to 497. The check runs on the pod right after the reference cell (for π0.5 on `pi05-reference`) and prints only `BAND_INSIDE` or `BAND_OUTSIDE`, no count. A π0.5 reference outside the band starts the fallback; an OpenVLA-OFT reference outside it leaves experiment 2 not read.

### 3.8 Reading

For two cells A and B paired by episode, f(A, B) is the number of flips and E(A, B) the number that two independent runs at the same per-task success rates would give: E = sum over tasks of 50 [p_A (1 - p_B) + p_B (1 - p_A)], with p a cell's success rate on the task. The redraw share is ρ(A, B) = f / E. If a change repeats the outcomes of a share 1 - s of the episodes and redraws the rest independently at the same per-task rates, ρ = s in expectation: ρ is the share of outcomes that the change redraws.

For the policy of experiment 2 (π0.5, or OpenVLA-OFT in the fallback):

1. **Estimable** if the mean E of the valid noise draws against the reference is at least 20; at 20, the pooled share over three draws has a standard error of about 0.09 near one half, enough to tell 0.1 from 0.5. Otherwise the text gives the counts only.
2. **Floor:** ρF = ρ(reference, rerun).
3. **Change:** ρS = the sum of the flips of the valid noise draws divided by the sum of their E, with a bootstrap 95% interval (episodes resampled within tasks with all cells kept, 20,000 resamples, fixed seed; descriptive).
4. **Branch:**
   - **most** if ρF <= 0.1 and ρS >= 0.5;
   - **part** if ρF <= 0.1 and 0.1 < ρS < 0.5;
   - **none** if ρF <= 0.1 and ρS <= 0.1;
   - **no floor** if ρF > 0.1.
5. **Close to the cutoff** if the interval of ρS contains a cutoff next to the reading (0.5 for most and part, 0.1 for part and none).

Why these cutoffs. One half: the paper's sentence says that a meaningless change redraws most outcomes, and ρ is the share redrawn. 0.1 for "an identical rerun repeats almost every outcome": every identical rerun measured so far has ρ at most 0.026 (OpenVLA-7B on LIBERO-Spatial: 3 flips against E = 117.0), every change of about one level at least 0.30 (OpenVLA-OFT, JPEG quality 94 on LIBERO-Object: 7 against 23.5), and 0.1 is close to their geometric midpoint (0.087). These values come from cells already read. The ratio R of the earlier plans is not used here, because it divides by the flips of image steps that π0.5 does not run.

If the budget is spent first, the policy is read if its reference, its rerun and at least two noise draws are valid.

### 3.9 Registered sentences (Results, paragraph "A second policy family"; in the fallback, "OpenVLA-OFT with room for failures")

As in section 2.5, these sentences fix the numbers, the conclusion and the qualifiers, not the words.

{P} the policy; {ref} its reference successes of 500; {F} the rerun flips; {rF}, {rS}, {lo}, {hi} shares in percent; {nd} the valid noise draws and {nr} = nd + 1 the runs without and with noise, in words ("three" and "four" unless the budget rule applies); {s} the noise flips (for example "31, 36 and 29"); {r7s} and {r7o} the pooled shares of the noise draws of OpenVLA-7B against its reference on LIBERO-Spatial (draws 1 to 3) and LIBERO-Object (draws 1 and 2), from section 4; {a} the episodes that fail in all {nr} runs of the reference and the noise draws; {ea} the number expected if those runs were independent at their per-task rates; {m} the mean failures per run; {Dv} and {rg} the dispersion and the largest per-task range of section 4; {band} = 100 x 1.96 x sqrt(mean noise flips) / 500, in points; {nets} the net changes of the noise cells against the reference, in points.

- π0.5 only, first: "π0.5 as released draws its sampling noise at random, so its outcomes vary from run to run by design; here that noise is fixed per query so that the rerun is identical." If its cells ran on one pod (section 3.5): "Because π0.5 computed slightly different actions on different machines, its five cells ran one after another on one machine."
- Fallback only, first: "π0.5 could not be run as planned ({reason}), so OpenVLA-OFT on LIBERO-10 was run in its place, as fixed before the runs." {reason} is one of "openpi did not run on the evaluation GPU", "its actions were not identical for identical inputs", "its projected run time exceeded the budget", "its reference cell lay outside the band around its published success rate".
- Budget rule applied, first among the sentences of {P}: "Only {nd} of the three noise cells of {P} are valid within the budget, and the reading uses them."
- Estimable, every branch: "On LIBERO-10, {P} succeeds in {ref} of 500 reference episodes. An identical rerun flips {F} episodes, {rF} of what two independent runs at the same per-task success rates would flip; {nd} draws of one-level noise on both camera images flip {s}, {rS} of that level (bootstrap 95% interval {lo} to {hi}), against {r7s} and {r7o} for OpenVLA-7B on LIBERO-Spatial and LIBERO-Object."
- most: "For {P} too, an identical rerun repeats almost every outcome, while a meaningless change redraws most of them."
- part: "For {P}, an identical rerun repeats almost every outcome, and a meaningless change redraws some outcomes, but fewer than half."
- none: "For {P}, a meaningless change repeats outcomes almost as an identical rerun does, so the finding does not extend to it."
- no floor: "For {P}, not even an identical rerun repeats the outcomes on this stack, so a meaningless change cannot be told apart from a rerun."
- Close to one cutoff: "The interval contains {cut}, so this reading is close to the cutoff." ({cut} is "one half" or "0.1".) Close to both: "The interval contains both 0.1 and one half, so this reading is close to both cutoffs."
- Estimable, every branch: "{a} of 500 episodes fail in all {nr} runs without and with noise, against {m} failures per run on average and {ea} if the runs were independent at the same per-task rates; per-task failure counts move between these runs {Dv} times as much as binomial sampling at fixed per-task rates would, by at most {rg} in one task."
- Estimable, last, if the net change of every noise cell lies within plus or minus 1.96 sqrt(its flips) / 500: "A change with no systematic effect therefore moves a 500-episode {P} score within about plus or minus {band} points (95%)." Otherwise: "The noise cells change the {P} score by {nets} points."
- Not estimable: "{P} fails too few LIBERO-10 episodes for the share to be estimated ({ref} of 500 reference episodes succeed); an identical rerun flips {F} episodes and {nd} noise draws flip {s}."
- Not read within the budget: "{P} could not be read: {cells} did not complete validly within the budget."
- OpenVLA-OFT reference outside its band: "The OpenVLA-OFT reference succeeds in {ref} of 500 LIBERO-10 episodes, outside the band of 5 points around the published 94.5%, so the second-policy experiment is not read."

**Title:** if π0.5 reads most, "Outcome Fragility of Three VLA Policies Under Small Evaluation Image Changes on LIBERO"; otherwise the title stays as it is.

## 4. Quantities for every cell, old and new

`draws_and_second_family/analysis.py` computes, for each policy and suite, from the per-episode files:

- **Redraw share** ρ(reference, X) for every cell X, and between every two noise draws, with f and E as in section 3.8.
- **Episodes that fail in every run** of the reference and its noise draws, with the number of runs, the mean failures per run, and the number expected if the runs were independent at their per-task rates (sum over tasks of 50 times the product over runs of 1 - p). The script also prints the same count over every cell of the policy and suite except identical reruns.
- **Per-task stability** over the reference and its noise draws: for each task, the range of failure counts over the runs; and the dispersion Dv = [sum over tasks and runs of (k - k̄)^2] / [(C - 1) x sum over tasks of 50 q (1 - q)], with k a run's failures on the task, k̄ their mean over the C runs, and q = k̄ / 50. Dv = 1 means that per-task failure counts move between runs as much as independent binomial draws at a fixed per-task rate would; below 1, less.

The sets: each policy on each suite (for OpenVLA-7B on LIBERO-Spatial, the reference with noise draws 1 to 3, and separately the JPEG-off run with draws 4 to 6), and the policy of experiment 2. For the cells already run (OpenVLA-7B and OpenVLA-OFT on LIBERO-Spatial and LIBERO-Object) these numbers are computed after their results were known and are labelled descriptive. An earlier count of 1 December 2026 used each cell's success rate over the whole suite; the per-task rates are used here because the claim is about which episodes fail within each task. For the new cells, these quantities are registered by this plan.

## 5. Validity, and when the results are read

A new cell is valid only if:

1. it holds the 500 (task, initial state) pairs once each, with the initial-state hash that every other cell of its policy and suite records for the pair (for experiment 1, the registered LIBERO-Spatial cells);
2. the first frame of each camera the policy uses equals that of the majority of its policy's cells (experiment 1: the registered LIBERO-Spatial cells and the new ones) in all but at most 5 pairs, and the fixture placement equals it in every pair;
3. `run_meta.json` records the EPYC 7663 CPU, the RTX PRO 4500 Blackwell GPU, the GPU driver of this batch (that of more than half of its pods), the software versions, checkpoint and evaluation-code commit of sections 2.1, 3.2 or 3.6, the image settings and command of `cells.json`, and the SHA-256 of the code listed in `code_sha256.txt`; for π0.5 also the SHA-256 of the 16 checkpoint files, the openpi and LIBERO commits, the XLA settings of section 3.4 and the pod's check results (checks 1 to 4 on `pi05-reference`, check 5 on the others);
4. every episode records its number of environment steps, at most 10 + 220 (experiment 1) or 10 + 520 (experiment 2);
5. the change was applied: in a noise cell every query logs a change of exactly one level on every image the policy receives and the noise key of its seed; in a JPEG-off cell the run records the round trip off; in a π0.5 cell every query carries its sampling key;
6. the run ended with exit code 0 after 500 finished episodes, with no episode ended by a caught exception.

An invalid cell runs again on a new host of the same kind with the same configuration, as its next attempt, if the budget allows; failed attempts are kept under `results/draws_and_second_family/invalid/` with the reason. `draws_and_second_family/analysis.py --validity-only` prints validity and the band checks without any success count or flip, and without that flag the script computes no outcome while a cell is missing or invalid. The results are read once, after every cell is valid, or with `--budget-spent` under the rules of sections 2.4 and 3.8.

## 6. Budget and pods

At most **45 GPU-hours** in total, counted as billed pod time (setup, checks, failed pods and idle time included), at 0.72 USD per GPU-hour (RTX PRO 4500 Blackwell, RunPod Secure Cloud, 1 December 2026): about 32 USD. The estimates come from the registered cells (OpenVLA-7B LIBERO-Spatial pods 4.9 to 5.1 hours from creation in November) and from section 3.5 for π0.5.

| Pod (label) | Runs | Estimate (GPU-hours) | About (USD) | Hard cap (hours from creation) | Setup limit |
|---|---|---|---|---|---|
| `api-selftest` | removal test | 0.05 | 0.04 | 0.25 | |
| `openvla7b-spatial-noise-seed3` | `openvla7b_spatial_sham_noise_seed3` | 5.2 | 3.74 | 6.5 | 45 min |
| `openvla7b-spatial-jpeg-off-noise-seed4`, `-seed5`, `-seed6` | one JPEG-off noise cell each | 5.2 each | 3.74 each | 6.5 each | 45 min |
| `pi05-reference` | π0.5 setup, checks 1 to 4, `pi05_libero10_reference`, band check | 3.3 (1.0 if a check fails) | 2.38 | 5.5 | 90 min |
| `pi05-rerun`, `pi05-noise-seed1`, `-seed2`, `-seed3` | check 5, then one π0.5 cell each | 2.9 each | 2.09 each | 4.5 each | 60 min |
| `pi05-reference` as a single pod (only if check 5 fails on two pods) | checks 1 to 4, then the five π0.5 cells in the order of section 3.5 | 13.5 | 9.72 | 16.0 | 90 min |
| `oft-libero10` (fallback only) | the five OpenVLA-OFT cells, in the order of section 3.6 | 10.4 | 7.49 | 12.5 | 75 min |
| hosts with another CPU, GPU or driver | none: they remove themselves | 0.5 | 0.36 | | |
| `pull-logs` | packing | 0.5 | 0.36 | 1.0 | |

Totals: 36.8 GPU-hours (about 26 USD) if π0.5 runs; 34.3 if the fallback starts after checks failed on two pods; 35.6 if it starts after the π0.5 band check; about 40 if the π0.5 cells move to a single pod after check 5 failed twice (then created only when the budget rule allows its 16-hour cap, in practice after the OpenVLA-7B pods end). A pod is created, a rerun or a replacement included, only if the hours billed so far, plus the hours left to the caps of the pods still running, plus the cap of the new pod and the hour of `pull-logs`, stay within 45. With the caps above, the four OpenVLA-7B pods and `pi05-reference` start together (32.6 of 45); after the reference, three π0.5 pods start at once and the fourth when the OpenVLA-7B pods end. Expected wall time: about 8 to 9 hours if π0.5 runs, about 14 if the fallback starts after the band check, about 20 if the π0.5 cells move to a single pod.

The pods follow section 9 of `second_suite/PLAN.md`, with its scripts copied into this folder and given the labels and caps above: the RunPod API is checked first and nothing starts if the pod cannot see itself; the pod id and key come from environment variables only and the key is never written or printed; each pod has a hard cap counted from its creation, a setup guard, and removes itself after packing its logs (chain finished, chain ended, no progress for 30 minutes, or its cap); a throwaway `api-selftest` pod tests the removal before the batch; `check_pods.ps1` runs on the operator's computer for the whole batch and flags pods past their expected time or cap. The batch uses new RunPod keys with the least rights: a read-only key for `check_pods.ps1` and a key restricted to pods for creating them, both deleted after the batch. Nothing is committed from a pod or from the network volume.

π0.5 pods get an 80 GB container disk. `pi05-reference` installs openpi, its LIBERO client environment and the checkpoint on the network volume if it has 40 GB free, for the other π0.5 pods to reuse; otherwise every π0.5 pod installs them on its own container disk, within its setup limit.

## 7. Changes to shared code

`scripts/image_pipeline.py` changes in one line: the assertion that keeps one image change at a time lets the noise run with the JPEG round trip off, since the noise acts on the processor input after every image step. A test runs the committed and the new version for every earlier setting and checks identical images, keys and settings, and that the two versions differ in that line only. The π0.5 runner imports `noise_key` and `add_noise` unchanged. Nothing in `controls/`, `second_suite/` or the earlier folders of `results/` changes; the new cells go to `results/draws_and_second_family/`.

## Changes after the plan commit

1. 1 December 2026, with the code, before any cell started: what check 1 and check 5 count as running on the GPU (section 3.5), found when the code was checked against this plan. JAX that cannot load its CUDA backend can answer from the CPU without an error, so an answer alone does not show that openpi runs on the evaluation GPU. Check 1 therefore also requires that the JAX of the policy server sees exactly one device, of the plan's GPU type (NVIDIA RTX PRO 4500 Blackwell), and the server starts with `JAX_PLATFORMS=cuda,cpu`, so that a failed CUDA start stops it. The same requirement holds for the server of check 5 and, as an item of validity (section 5), for the server of every π0.5 cell. A later π0.5 pod whose server does not run on that GPU, or gives no answer, is a bad host: its cell gets a new pod, and the pod does not count toward the two check-5 failures that move the π0.5 cells to one pod; only a pod whose server ran on the GPU and returned other actions than the stored ones counts.
