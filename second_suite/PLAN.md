# LIBERO-Object as a second suite: plan fixed before the runs

This file, `second_suite/cells.json`, `second_suite/code_sha256.txt` and every file that `code_sha256.txt` lists (the shared image code and runners in `scripts/`, the launch scripts, the analysis script `second_suite/analysis.py` and its tests) were committed before any cell below started. The commit time on GitHub is the timestamp of the plan. Nothing in them changes after the first cell starts; a correction would be a new commit, listed under "Changes after the plan commit" at the end of this file with its reason, and reported with the results.

No outcome of these cells has been seen: none of them has run, there is no pilot, and the notifications during the runs carry only exit codes and episode counts. One earlier run has the configuration of the OpenVLA-7B reference cell below: the LIBERO-Object run of libero-vla-eval of 11 October 2026 (449 of 500 successes, as stated in the README of that repository). Its total episode time was read to check the pod deadlines (section 10); two of its episode records were displayed while its metadata format was being checked; nothing else of it was used, and no rule below depends on it.

## 1. Question

On LIBERO-Spatial (`controls/PLAN.md`, read in `results/controls/summary.md`), a meaningless change of the size of the two mildest image steps flips about as many OpenVLA-7B episodes as those steps: R = 0.94 (bootstrap 95% interval 0.81 to 1.10) with an identical rerun flipping 3 of 500 episodes. For OpenVLA-OFT, near full success, R = 0.63 (0.30 to 1.04), read as many flips but close to the cutoff, with a rerun floor of 0.

**Does this finding repeat on LIBERO-Object?** For each policy, with the reference, the identical rerun, the two mild steps and the three shams all run anew on LIBERO-Object: does a meaningless change of the same size flip at least half as many episodes above the rerun floor as the steps do (many flips, as on LIBERO-Spatial), or fewer (few flips)?

LIBERO-Object differs from LIBERO-Spatial in what the policy sees and does (grocery items on the floor, one of which is picked and placed in a basket, against black bowls on a table, one of which is placed on a plate), both policies have a released per-suite checkpoint for it, and its episode budget (280 policy steps against 220) keeps the batch within the budget of section 10.

Not run (decision of 28 November 2026): the crop step off and render at 224. Their pixel sizes are measured below for reference only.

## 2. Cells

Fourteen cells of 500 episodes (the 10 tasks of LIBERO-Object x the 50 stored initial states), seven per policy, all on hosts with an AMD EPYC 7663 56-Core Processor and one NVIDIA RTX PRO 4500 Blackwell, with the software versions of the LIBERO-Spatial cells (torch 2.8.0+cu128, MuJoCo 3.3.7, robosuite 1.4.1, numpy 1.26.4, transformers 4.40.1, TensorFlow 2.16.2) and one GPU driver for the whole batch (the first pod records it, every other pod must match). The exact environment and command of each cell is in `second_suite/cells.json`; how to run them is in `second_suite/RUN_GUIDE.md`.

| Cell (OpenVLA-7B: `openvla7b_object_...`, OpenVLA-OFT: `oft_object_...`) | What changes against the official pipeline |
|---|---|
| `reference` | nothing: the official pipeline (JPEG round trip at quality 95, Lanczos3 resize, crop step) |
| `rerun` | nothing: the reference again, the floor of flips |
| `jpeg_off` | image step: the JPEG round trip before the resize is skipped |
| `bilinear` | image step: the resize uses bilinear instead of Lanczos3 |
| `sham_noise_seed1` | sham: noise of one intensity level on every policy input, draw 1 |
| `sham_noise_seed2` | sham: the same noise, draw 2 |
| `sham_jpeg_q94` | sham: JPEG round trip at quality 94 instead of 95 |

OpenVLA-7B runs one cell per pod, the seven pods at the same time. OpenVLA-OFT runs its seven cells on one pod, in the order reference, sham noise 1, JPEG off, sham JPEG 94, bilinear, sham noise 2, rerun: the reference and the rerun bracket the other five, whose positions put the two steps and the three shams at the same mean place in the sequence. The reference and the rerun of each policy run in the same batch as its other cells, so every flip of this plan compares runs of one batch, one stack and one driver.

**Checkpoints and evaluation settings, checked on 28 November 2026** in the Hugging Face repositories and in the evaluation code at the commits that ran the LIBERO-Spatial cells (`openvla/openvla` at `c8f03f4`, `moojink/openvla-oft` at `e4287e9`):

| | OpenVLA-7B | OpenVLA-OFT |
|---|---|---|
| Checkpoint | `openvla/openvla-7b-finetuned-libero-object` | `moojink/openvla-7b-oft-finetuned-libero-object` |
| Revision on the Hub | `287d6cfdf12d07b1449505f66d9bf3550257e9b3` (9 October 2024) | `4c89574e1c538b6c102f43f0526d60a9d3650148` (17 June 2025) |
| Action un-normalization key | `libero_object`: the only key of `norm_stats` in the checkpoint's `config.json` and `dataset_statistics.json`; `run_libero_eval.py` sets `cfg.unnorm_key = cfg.task_suite_name` | `libero_object_no_noops`: the only key of the checkpoint's `dataset_statistics.json`, which the OFT code loads from the Hub; `check_unnorm_key` takes the suite name and falls back to `<suite>_no_noops` |
| Policy steps per episode | 280 ("longest training demo has 254 steps"), chosen in `eval_libero` from `cfg.task_suite_name` | 280, `TASK_MAX_STEPS[libero_object]`, read in `run_episode` from `cfg.task_suite_name` |
| Settle steps before the first query | 10 | 10 |
| Command | the official LIBERO-Object command of the repository (`--center_crop True`, 50 trials per task, seed 7) | the official LIBERO-Object command (`--center_crop True`, 50 trials per task, `--env_img_res 256`) |

Both runners pass `--task_suite_name libero_object` to the original evaluation scripts, which choose the step budget and the un-normalization key from it; the wrappers change neither. The LIBERO-Spatial checkpoints are still at the revisions their runs recorded (`962318c` and `6d0231a`). The runs check the revision: `run_meta.json` records the snapshot of the checkpoint, which must be the revision above.

**Textures.** MuJoCo 3.3.3 and later read the sRGB tag of PNG textures, and four LIBERO textures carry one, the floor of every scene among them. Why LIBERO-Object needs the training look: there the robot and the objects stand on the floor, the scene renders about 26% darker than the images the training data was rendered from, and OpenVLA-7B falls from the published 88.4% (OpenVLA, Kim et al., 2024) to about 69% (README of libero-vla-eval, MuJoCo 3.3.7). Why LIBERO-Spatial does not: there the tag changes under 0.3% of the pixels, and the registered LIBERO-Spatial reference cells, run with the textures as shipped, reproduce the published rates: OpenVLA-7B 425 of 500 (85.0%) against 84.7%, OpenVLA-OFT 495 of 500 (99.0%) against 97.6% (OpenVLA-OFT, Kim et al., 2025). No LIBERO-Object cell runs with the textures as shipped (decision of 29 November 2026). All fourteen cells therefore render with the training look: the LIBERO copy `/workspace/LIBERO-linear`, a hard-link copy of `/workspace/LIBERO` whose four tagged PNGs have the tag removed (`env/make_linear_texture_assets.py` of libero-vla-eval; MuJoCo version and physics unchanged), first on `PYTHONPATH`, with a LIBERO config (`LIBERO_CONFIG_PATH=/workspace/.libero-linear`) whose paths all point into the copy, so that code, assets, task files and initial states all come from it. LIBERO loads scene and object assets from its own package folder, so the package in use decides the look; every run records it, the stack check of each pod refuses any other package, texture or path before the first cell, and a cell is valid only with the training-look files (section 5). These two variables are the only difference from the environment of the LIBERO-Spatial cells.

**OpenVLA-OFT in one segment.** The LIBERO-Spatial OFT cells ran initial states 0-19 and 20-49 as two segments to reproduce the fixture placement of the October cells, which depends on how many resets an environment has done. LIBERO-Object has no fixtures and no earlier cells to match, so each OFT cell runs the 50 initial states in one process, as the official command does.

**The two sham changes**, defined as for LIBERO-Spatial:

- *Noise.* Every value of every image the policy receives (the processor input, after the crop step; for OpenVLA-OFT the third-person and the wrist image) moves by exactly one intensity level, up or down. The sign of each value comes from the bits of SHAKE-256 of the key `noise-control|suite=libero_object|seed=S|task=T|state=I|call=C` (suite, seed, task, initial state, processor call in the episode), so the noise is new at every query, identical on every machine and for every rerun of the cell, and differs from every LIBERO-Spatial draw; values at 0 move up and values at 255 move down. Two draws, seeds 1 and 2. Code: `scripts/image_pipeline.py` (`noise_key`, `add_noise`, `NoisyProcessor`).
- *JPEG quality 94.* The JPEG round trip encodes at quality 94; the official step uses 95, the default of `tf.image.encode_jpeg`.

**Size of the changes** at the 224 x 224 policy input (mean absolute difference to the official input over all pixels and channels, in intensity levels; first frames of initial state 0 of the 10 tasks, third-person camera, rendered on CPU with the training-look textures; `second_suite/measure_sham_sizes.py`, frames in `second_suite/frames/`, output `second_suite/sham_sizes.json`, which also holds the wrist camera):

| Change | LIBERO-Object: mean change (levels) | Pixels changed | LIBERO-Spatial (controls/PLAN.md) |
|---|---|---|---|
| Bilinear resize (image step) | 0.98 | 60% | 0.64 |
| JPEG off (image step) | 1.40 | 98% | 1.26 |
| Render at 224 (not run) | 2.20 | 90% | 1.76 |
| Crop step off (not run) | 12.08 | 98% | 8.33 |
| JPEG quality 94 (sham) | 0.67 | 72% | 0.54 |
| Noise of one level (sham) | 1.00 | 100% | 1.00 |

As on LIBERO-Spatial, the two shams are of the size of the two mildest steps, bilinear and JPEG off, and far from the crop step. The script checks that the official input it computes equals the image code of the runners pixel for pixel.

## 3. What is compared

Every cell is paired with its policy's LIBERO-Object reference cell by (task, initial state). A flip is a pair whose outcome differs. For each policy:

- **Floor** F: the flips of the identical rerun.
- **Comparator** C = (J + B) / 2: the mean flips of JPEG off (J) and bilinear (B).
- **Sham mean** S = (s1 + s2 + s3) / 3: the mean flips of the three sham cells.
- **Ratio** R = (S - F) / (C - F): the share of the steps' flips above the floor that a meaningless change of the same size also produces. The same definition as for LIBERO-Spatial, computed by the same function (`scripts/sham_control_analysis.py`, imported unchanged).

## 4. Reading rule

The rule is written in formulas because no LIBERO-Object number exists yet. For each policy separately:

1. **Estimability.** R is estimated only if the steps flip at least 10 episodes more than the rerun: C - F >= 10, that is J + B - 2F >= 20. Otherwise R is **not estimable** for that policy: the text reports F, J, B, the sham flips and the successes of the reference only, with no ratio, interval or reading. Why 10: if the sham flip counts are modelled as Poisson, a sham that flips like the steps and one that flips like the rerun are both read correctly with probability above 98.6% when C - F >= 10 and F <= 8 (above 99.6% when F <= 3), while at C - F = 5 and F = 3 a sham that flips like the steps is read as few with probability 5.6%. Below 10 flips above the floor the ratio rests on a handful of episodes, as for a policy near full success. This rule applies to LIBERO-Object only. It is stricter than the LIBERO-Spatial plan, which read OpenVLA-OFT at C - F = 8.5, so under this rule that LIBERO-Spatial reading would count as not estimable. The LIBERO-Spatial results do not change: they keep the reading registered on 22 November 2026 in `controls/PLAN.md` (OpenVLA-OFT R = 0.63, many flips, close to the cutoff), and the paper says this in one sentence (section 6, "spatial rule").
2. **Many or few.** Many flips if R >= 1/2, which in whole flips is 4 (s1 + s2 + s3) >= 3 (2F + J + B); few flips otherwise. With the LIBERO-Spatial numbers of OpenVLA-7B (F = 3, J = 74, B = 83) this gives the registered cutoff of 123 sham flips in total.
3. **Close to the cutoff.** If the 95% bootstrap interval of R (episodes resampled in pairs, 20,000 draws, fixed seed, the function of the LIBERO-Spatial analysis; descriptive only) contains 1/2, the text says that the reading is close to the cutoff.
4. **Floor caveat.** If R is estimated and F > C / 4, that is 8F > J + B, the text adds the floor sentence of section 6; the reading does not change.

**Does the finding repeat?** For a policy whose R is estimable, many flips on LIBERO-Object means that the LIBERO-Spatial finding repeats for that policy, few flips that it does not. The writing branch follows from the policies that have a reading:

- **repeats**: every policy with a reading reads many flips;
- **does not repeat**: every policy with a reading reads few flips;
- **the two policies differ**: one reads many flips, the other few;
- **not answered**: neither policy has a reading (both not estimable, or not read).

A policy that is not estimable, or not read (section 5), joins the text through its own sentence of section 6 and does not change the branch.

`second_suite/analysis.py` implements this rule in whole numbers, names the branch and prints the sentences of section 6 filled with the numbers. `second_suite/test_analysis.py` checks it on made-up cells, including the boundaries of every condition above and the sentences of every branch.

## 5. Validity, and when the results are read

A cell is valid only if all of these hold:

1. it holds the 500 (task, initial state) pairs, each once, with the initial-state hash that the runner checked against the LIBERO init file and that every other cell records for the pair;
2. the fixture placement equals that of the majority of its policy's cells in every pair (LIBERO-Object has no fixtures, so it is empty), and the first frame of the cameras the policy uses (OpenVLA-7B: third-person; OpenVLA-OFT: third-person and wrist) equals that of the majority of its policy's cells in all but at most 5 of the 500 pairs; the majority is the value of more than half of the cells, and a pair without one counts as differing. More than 5 would mean that the stack renders differently: then no further cell runs until the stacks are compared and the cause is written under "Changes after the plan commit". The majority, not one cell, is the yardstick, so a single odd cell, the reference included, is the one found invalid;
3. `run_meta.json` records the EPYC 7663 CPU, the RTX PRO 4500 Blackwell GPU, the GPU driver of the batch (the driver of more than half of the cells; if no driver is, no cell is valid and the stacks are compared as in check 2), the versions of section 2, the image settings and the command of `cells.json`, the checkpoint repository and the revision of section 2, the commit of the evaluation code of section 2 (`openvla/openvla` `c8f03f4`, `moojink/openvla-oft` `e4287e9`, `eval_code` in `cells.json`), the LIBERO package `/workspace/LIBERO-linear/libero/libero` with no sRGB-tagged texture and the SHA-1 of the four training-look files of `cells.json`, for OpenVLA-OFT the training look on both of its cameras (`agentview` and `robot0_eye_in_hand`), and the SHA-256 of the image code, the runner, `episode_logging.py` and, for OpenVLA-OFT, `per_camera_textures.py`, as listed in `second_suite/code_sha256.txt` and in `cells.json` (`external_code_sha256`);
4. every episode records its number of environment steps, at most 10 + 280 = 290 (the settle steps and the step budget of section 2), and for OpenVLA-7B the environment seed 0 of the official script;
5. the change was applied: in a noise cell every episode logs a change of exactly 1.0 level on its first processor input (OpenVLA-OFT: on both images), one processor call per query (OpenVLA-7B: one per policy step; OpenVLA-OFT: two per chunk of 8 steps) and the noise key of LIBERO-Object (`noise_key_first` in `run_meta.json`); in a JPEG-94 or bilinear cell every episode logs a nonzero change of its first input (OpenVLA-OFT: both images); in a JPEG-off cell the run records the JPEG round trip off and every episode a nonzero change of its first input when the round trip is removed;
6. the cell has exactly one evaluation log, with 500 finished episodes and no episode that ended with a caught exception (an error in the control code stops the run instead: `image_pipeline.guarded`), the run exited with code 0 and `cell.json` records 500 episodes.

**Reference check, before any outcome.** Once all cells of a policy are valid, its reference cell must succeed within 5 points of the success rate published for its checkpoint on LIBERO-Object: OpenVLA-7B 88.4% (OpenVLA, Kim et al., 2024), so 417 to 467 of 500 episodes; OpenVLA-OFT 98.4% (OpenVLA-OFT, Kim et al., 2025), so 467 to 500 (`published_object_success` and `reference_band_points` in `cells.json`). Why 5 points: one run of 500 episodes has a binomial standard deviation of 1.4 points at 88% and 0.6 at 98%, so a run that reproduces the checkpoint lies within about 3.7 and 1.5 points of its true rate in 99% of runs; the band leaves room on top of that for the uncertainty of the published rate and for small stack differences (the registered LIBERO-Spatial references lie 0.3 and 1.4 points from their published rates, section 2), while the textures as shipped put OpenVLA-7B about 19 points below. The band comes from the published rates and this variation, not from the earlier run of the introduction, whose 449 of 500 lies inside it. A reference outside its band means that the stack does not reproduce the checkpoint: no outcome of either policy is computed, the stacks are compared (training-look files, LIBERO copy, versions, GPU driver, against the LIBERO-Spatial cells), and the cause and its fix go under "Changes after the plan commit" before any further cell runs; no cell runs with the textures as shipped. If the budget is spent first, `--budget-spent` reports that policy as not read for this reason and reads the other one. `--validity-only` prints only whether each reference lies inside its band, not its success count.

An invalid cell is run again on a new EPYC 7663 host with the same configuration and the batch driver, as its next attempt, if the budget allows; the failed attempt is kept under `results/second_suite/invalid/` with the reason. Validity is checked without outcomes: `python second_suite/analysis.py --validity-only` prints no success count, flip or reading, and without that flag the script stops before computing any outcome while a cell is missing or invalid or a reference lies outside its band. The results are read once, by running `second_suite/analysis.py` after every cell is valid. If the budget is spent first, the script runs with `--budget-spent`: a policy is read if its reference, rerun and both steps are valid and at least two of its sham cells are (with two cells, many flips if 4 (sum of their flips) >= 2 (2F + J + B)), otherwise it is not read, and the text names the missing cells. No success count or flip is looked at before that: the notifications carry only exit codes and episode counts, progress is followed with `wc -l` on `episodes.jsonl`, and `run.log` and the `EVAL-*.txt` logs are not opened during the runs. Run times, which grow with the number of failed episodes, are seen; no decision of this plan depends on them: a cell is run again only when it is invalid or did not finish, within the budget of section 10.

## 6. Writing branches

`second_suite/analysis.py` prints the sentences below for the branch of section 4, filled with the LIBERO-Object numbers, and the paper uses them as printed. Joining two sentences of one part into one, or dropping the repeated opening "On LIBERO-Object, with every cell run anew," from the second of two such sentences, does not change them; their numbers, readings and qualifiers do not change. In the sentences: {P} is the policy; {F} the flips of its identical rerun; {J} and {B} those of JPEG off and bilinear; {C} their mean; {shams} the flips of its valid sham cells with their names (for example "70 (noise draw 1), 76 (noise draw 2) and 74 (JPEG quality 94)"); {range} their range ("70 to 76"); {n} their number; {R} the ratio and {lo} to {hi} its bootstrap interval, in percent ("91%"), as computed, so {R} can pass 100% or be negative; {Rs} the ratio of the policy on LIBERO-Spatial (94% for OpenVLA-7B, 63% for OpenVLA-OFT, both read as many flips: `results/controls/summary.md`); {ref} the successes of its reference cell; {cells} its missing or invalid cells.

**Title.** It adds LIBERO-Object only if OpenVLA-7B reads many flips there:

- OpenVLA-7B and OpenVLA-OFT read many: "Outcome Fragility of Two OpenVLA Policies Under Small Evaluation Image Changes in LIBERO-Spatial and LIBERO-Object".
- OpenVLA-7B reads many, OpenVLA-OFT does not (few, not estimable or not read): "Outcome Fragility of OpenVLA-7B Under Small Evaluation Image Changes in LIBERO-Spatial and LIBERO-Object".
- Otherwise unchanged: "Outcome Fragility of Two OpenVLA Policies Under Small Evaluation Image Changes in LIBERO-Spatial".

**Methods**, in every branch, where the second suite is described:

- "LIBERO-Object renders with the training-look textures: with the textures as shipped, MuJoCo 3.3.3 and later render its scenes about 26% darker than the images the training data was rendered from, and OpenVLA-7B falls from the published 88.4% to about 69%."
- "LIBERO-Spatial keeps the shipped textures: there the tag changes under 0.3% of the pixels, and the registered reference cells reproduce the published rates (OpenVLA-7B 425 of 500, 85.0%, against 84.7%; OpenVLA-OFT 495 of 500, 99.0%, against 97.6%)."
- "Before any LIBERO-Object outcome was read, the reference cell of each policy had to lie within 5 points of the success rate published for its checkpoint: {checks}.", where {checks} joins, OpenVLA-7B first, "{P} {ref} of 500 against {pub}" for a reference inside its band, "{P} {ref} of 500 against {pub}, outside the band" for one outside it, or "{P} without a valid reference cell" ({pub} is 88.4% or 98.4%).

**Abstract**, after the LIBERO-Spatial sham sentence: one sentence for each policy, OpenVLA-7B first, then the closing sentence of the branch.

- many: "On LIBERO-Object, with every cell run anew, a meaningless change of the same size flips {range} {P} episodes, {R} of the steps' flips above an identical-rerun floor of {F}."
- few: "On LIBERO-Object, with every cell run anew, the same meaningless changes flip {range} {P} episodes, only {R} of the steps' flips above an identical-rerun floor of {F}."
- not estimable: "On LIBERO-Object the image steps flip too few {P} episodes above an identical-rerun floor of {F} to estimate the ratio."
- not read: "On LIBERO-Object {P} could not be read within the budget."; not read because its reference lies outside its band: "On LIBERO-Object the reference cell of {P} lies outside the band around its published success rate, so {P} is not read."
- Closing, repeats: "The finding therefore holds on a second suite." When only one policy has a reading: "The finding therefore holds on a second suite for {P}."
- Closing, does not repeat: "The finding therefore does not carry over to a second suite: there, most of the steps' flips above the floor are specific to the steps." When only one policy has a reading, "for {P}" follows "a second suite".
- Closing, the two policies differ: "The finding therefore holds on a second suite for {the policy reading many} and not for {the policy reading few}."
- Closing, not answered: "The second suite therefore neither supports nor contradicts the LIBERO-Spatial finding; its counts are reported."

**Results**, new paragraph "Second suite": "On LIBERO-Object (10 tasks x 50 stored initial states, the per-suite checkpoints of both policies, the same hardware and software as on LIBERO-Spatial, every cell run anew in one batch):", then for each policy, OpenVLA-7B first:

- a policy that is read (many, few or not estimable): "For {P}, the identical rerun flips {F} of 500 episodes, JPEG off and bilinear flip {J} and {B}, and the sham cells flip {shams}.", then by its reading:
  - many: "The shams flip {R} of the steps' flips above the rerun floor (bootstrap 95% interval {lo} to {hi}), against {Rs} on LIBERO-Spatial: at least half, as on LIBERO-Spatial."
  - few: "The shams flip {R} of the steps' flips above the rerun floor (bootstrap 95% interval {lo} to {hi}), against {Rs} on LIBERO-Spatial: less than half, so on LIBERO-Object most of the steps' flips above the floor are specific to the steps."
  - not estimable: "Its image steps flip {C} episodes on average against {F} for the rerun, fewer than 10 above the floor, so its ratio is not estimated ({P} succeeds in {ref} of 500 reference episodes)."
  - then, where they apply: close to the cutoff, "The interval contains one half, so this reading is close to the cutoff."; the floor caveat (an estimated ratio only), "An identical rerun already flips {F} of 500 {P} episodes, more than a quarter of the steps' mean of {C}; the ratio is computed above this floor."; two sham cells after the budget, "Only {n} of the three sham cells of {P} are valid within the budget, and the reading uses them."
- a policy that is not read: "The cells {cells} of {P} on LIBERO-Object did not complete validly within the budget, so {P} is not read on that suite."; not read because its reference lies outside its band: "The reference cell of {P} succeeds in {ref} of 500 LIBERO-Object episodes, outside the band of 5 points around the {pub} published for its checkpoint, so {P} is not read on that suite."
- last, in every branch ("spatial rule"): "Under the estimability rule of the LIBERO-Object plan, the LIBERO-Spatial ratio of OpenVLA-OFT, whose steps flip 8.5 episodes on average against 0 for its rerun, would count as not estimable; its registered reading (R = 0.63, many flips, close to the cutoff) is kept."

**Discussion**, by branch:

- repeats: "The same reading on two suites with different scenes and tasks makes it unlikely that the fragility belongs to one set of scenes." When only one policy has a reading, "of {P}" follows "fragility".
- does not repeat: "Whether a meaningless change flips as many episodes as a real step depends on the suite. The recommendation to measure the floor with a meaningless change of the size of the change being compared stands, but the size of that floor cannot be carried from one suite to another."
- the two policies differ: "Whether a meaningless change flips as many episodes as a real step depends on the policy as well as the suite: on LIBERO-Object it does for {the policy reading many} and not for {the policy reading few}. The recommendation to measure the floor with a meaningless change of the size of the change being compared stands for both."
- not answered: no sentence.

**Conclusion**, the end of its first sentence, by branch ({policies} are the policies with a reading, joined by "and"):

- repeats: "... on two LIBERO suites, a meaningless change of about one intensity level flips at least half as many {policies} episodes above an identical-rerun floor as the image steps of the evaluator."
- does not repeat: "... on LIBERO-Spatial; on LIBERO-Object a meaningless change of the same size flips less than half as many {policies} episodes above the floor as the steps, so most of their flips there are specific to the steps."
- the two policies differ: "... on both suites for {the policy reading many}, and on LIBERO-Spatial only for {the policy reading few}."
- not answered: unchanged.

**In every branch:** the LIBERO-Object cells are reported in the main table next to the LIBERO-Spatial cells, with success, lost and gained episodes, net change with its exact paired bootstrap interval and McNemar p (outside the Holm family of the paper); **Limitations:** "Two suites of one benchmark, with one fine-tuned checkpoint per suite and policy."

## 7. Also reported, without changing any reading

For each sham cell: its flips with the rerun as the reference; the share of its flips inside the LIBERO-Object fragile pool (episodes whose outcome differs among the reference, JPEG off and bilinear), next to the pool's share of the 500 pairs; among the episodes that it and the reference both solve, the share solved at the same step; its flips per task; whether its net change lies inside the band of plus or minus 1.96 sqrt(f) / n. For each policy with an estimated ratio: the ratio computed with the rerun as the reference; and the flips between the two noise draws. For every pod: whether every cell file it packed when it ended is unchanged in the final archive (`second_suite/pack_logs.sh all`).

## 8. Changes to shared code, and why the LIBERO-Spatial results do not change

Nothing in `controls/` changes, and `scripts/sham_control_analysis.py` is unchanged: run again on 28 November 2026, it writes `results/controls/summary.md` and `results/controls/summary.json` exactly as committed. Four shared scripts gain the suite. `second_suite/test_shared_code.py` checks against the LIBERO-Spatial run commit `e6ec1c2` that each of them differs in exactly the lines below and in no other line, and runs both versions of `scripts/image_pipeline.py` for every image setting:

- `scripts/image_pipeline.py`: `noise_key` takes the suite (and, for the size measurement and the checks, an explicit seed). For LIBERO-Spatial it returns the registered key, which has no suite field, so a LIBERO-Spatial cell run from this version draws exactly the registered noise (checked on 27 keys per seed, with the noisy images, and on the fixed digest of `check_image_variants.py`); every other suite has its name in the key. `settings` records, for a noise run, the key of the first processor call (`noise_key_first`); the other fields are as registered (checked for every image setting). No other function changes.
- `scripts/run_openvla_libero_logged.py` and `scripts/run_oft_libero_logged.py`: pass `--task_suite_name` to `noise_key` and `settings`. Nothing else changes.
- `scripts/check_image_variants.py`: takes the suite as an optional second argument (default LIBERO-Spatial, the registered check) and checks the key of the suite against a fixed digest.

A LIBERO-Spatial control run from `controls/RUN_GUIDE.md` still runs from the registered run commit, whose files `controls/code_sha256.txt` lists. `second_suite/code_sha256.txt` lists the files of this plan, including `scripts/exact_bootstrap.py`, which the analysis imports.

## 9. Launch scripts, and the watchdog failure of 23 November 2026

What failed then: when a chain ended, the watchdog called `runpodctl remove pod "$RUNPOD_POD_ID"`, which failed with "API key not found"; the variable `RUNPOD_POD_ID` was missing too (`pod_id` is null in every `cell.json`), because the shell opened on the pod did not carry the container's environment. Nothing else removed the pods, and the five of them ran idle for 19.0 GPU-hours until the balance ran out.

What this plan does instead (`second_suite/pod_api.sh`, `run_pod.sh`, `watchdog.sh`, `pack_logs.sh`, `check_pods.ps1`), with the RunPod REST API v2 (`https://api.runpod.io/v2`; the v1 API was retired on 15 November 2026; endpoints and fields as documented at `docs.runpod.io/api-reference-v2` on 29 November 2026):

1. **The API first.** Before anything else, `run_pod.sh` asks the API for this pod (`GET /v2/pods/{id}`); it must answer with this pod's id and status RUNNING. If not, nothing is set up or started, and the pod has to be terminated by hand.
2. **Pod id and key from environment variables only:** `RUNPOD_POD_ID`, and `SELF_DELETE_API_KEY` if it is set (an account key with pod read and write access, given to the pod through a RunPod secret), else `RUNPOD_API_KEY` (the pod-scoped key RunPod sets in every pod). A variable missing from the shell is read from the environment the container started with (`/proc/1/environ`). The key is never printed or written to a file or log, is passed to curl on its standard input, not on the command line, and is removed from the environment of the evaluation processes.
3. **Removal without runpodctl:** `DELETE /v2/pods/{id}`, five tries one minute apart (a 404 counts as removed only if a `GET` of the pod also answers 404 or TERMINATED), then the terminate and the stop actions (`POST /v2/pods/{id}/action`); if all fail, a notification every 15 minutes, with a new try each time, until the pod is gone.
4. **A hard cap for every pod.** Its deadline (section 10) counts from the pod's creation as the API reports it (`createdAt`), so it covers the setup, a new try on the same pod does not move it, and it is the time the check from outside uses. From the API check until the cells start, a guard removes the pod if they have not started within the setup limit of `cells.json` (45 minutes; 75 on `oft-object`, which also makes the LIBERO copy and downloads the checkpoints), so a hung setup cannot keep a pod running. A setup that fails on the host (CPU, GPU, driver) removes the pod at once, and if that removal fails the guard keeps trying; any other failed setup removes it after 30 minutes unless `run_pod.sh` is run again, never later than the cap.
5. **The pod removes itself** after packing its logs on the network volume: when its chain has finished, when the chain process ended without finishing, when no episode or log line has been written for 30 minutes, or at its cap. A cell run again runs on a new pod with the same label and the same log folder: the start and finish lines of `chain.log` name the pod, each watchdog reads only its own, and a pod whose cells have started refuses a second `run_pod.sh`.
6. **Before the batch**, a throwaway pod named `api-selftest`, from the template of the runs, runs `pod_api.sh selftest`, which checks the API and then removes the pod with the same key and call as the watchdog; the batch starts only once that pod has disappeared from the console. If the pod-scoped key cannot remove the pod, the batch uses `SELF_DELETE_API_KEY`.
7. **From outside:** `check_pods.ps1`, kept running on the operator's computer for the whole batch (`-WatchMinutes 30`), lists every pod of the account and flags pods past their expected time or past their deadline plus 15 minutes (both counted from creation), pods not in the plan, stopped pods and pods of unknown age. It is the guard against what the pod cannot see itself, such as a container restart that ends the pod's tmux session and its watchdog while the pod stays RUNNING.

`second_suite/test_pod_scripts.py` runs these scripts against a local stand-in for the API built on the documented endpoints and fields: id and key found only in the container environment, a wrong key, another pod, a stopped pod, the creation time, removal refused five times, refused everywhere, a 404 that the pod contradicts, packing before removal, the setup guard, the cap, a finish line of an earlier pod of the same label, a second run on a running pod, the failed removal of a wrong host, and the key absent from every file and output. The LIBERO copy is made with hard links; the texture script writes the four changed PNGs as new files, so the hard links to `/workspace/LIBERO` break there and the LIBERO-Spatial environment keeps its files.

## 10. Budget

At most **70 GPU-hours** in total, counted as billed pod time (setup, checks, model loading, failed pods and idle time included). This is the author's hard cap: it is never passed, for a rerun or for anything else. Estimate from the LIBERO-Spatial cells of 22 November 2026 (OpenVLA-7B: 4.81 to 4.99 hours per cell, of which 4.53 to 4.72 hours of episodes; OpenVLA-OFT: 0.97 hours per cell) times the ratio of the step budgets, 280 / 220 = 1.27: OpenVLA-7B 6.1 to 6.4 hours per cell (5.8 to 6.0 hours of episodes), OpenVLA-OFT 1.24 hours per cell. Check: the earlier OpenVLA-7B LIBERO-Object run took 6.09 hours of episodes, slightly above that range, so the estimate below uses the upper end, 6.4 hours per cell, plus 0.3 hours from the pod's creation to its cell (start, clone and the pod setup of the volume, which takes 10 to 20 minutes): 6.7 hours per OpenVLA-7B pod, against a deadline of 8.0 hours. On `oft-object`: 7 x 1.24 = 8.7 hours of cells and 0.5 hours of start, setup, LIBERO copy and checkpoint download, 9.2 hours, against a deadline of 11.0 hours.

| Pod | Cells | Estimate (GPU-hours) | Deadline (hours from creation, hard cap) |
|---|---|---|---|
| `api-selftest` | none: the removal test | 0.1 | 0.25 |
| `oft-object` (started first: LIBERO copy, checkpoint download) | the seven OpenVLA-OFT cells | 9.2 | 11.0 |
| `openvla7b-object-reference`, `-rerun`, `-jpeg-off`, `-bilinear`, `-noise-seed1`, `-noise-seed2`, `-jpeg-q94` | one OpenVLA-7B cell each | 6.7 each, 46.9 together | 8.0 each |
| pods on another host (CPU, GPU or driver), removing themselves after the host check | none | 1.5 | |
| `pull-logs` | none: packing and download | 0.5 | 1.0 |
| **Total** | | **58.2** | |

If every pod ran to its deadline, the batch would bill 0.25 + 11.0 + 7 x 8.0 + 1.5 + 1.0 = 69.75 GPU-hours, within the cap (the deadline of `api-selftest` is held by hand: it removes itself at once or is terminated in the console). A pod is created, for a cell run again or to replace a pod on a wrong host, only if the hours billed so far, plus the hours left to the deadlines of the pods still running, plus the deadline of the new pod and the hour of `pull-logs` stay within 70; with the estimate this leaves room for one OpenVLA-7B cell run again. When no more cells fit, the reading uses `--budget-spent`. Cost at 0.72 USD per GPU-hour (RTX PRO 4500 Blackwell, RunPod Secure Cloud, on 28 November 2026; the LIBERO-Spatial batch was billed at that rate): about 42 USD estimated, at most about 50 USD, plus the network volume.

## Changes after the plan commit

None yet.
