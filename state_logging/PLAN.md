# Where do two runs of the same episode part ways? Robot-state logs of two LIBERO-Spatial cells

Written before the cells run. The study is exploratory: the outcomes of both cells are already known from earlier cells with the same configuration, and the question was chosen after seeing them. What is fixed here, before any robot state has been recorded, is what is logged, how the stages of an episode are defined, and how the comparison is read.

## Question

A change of one intensity level flips the outcome of 83 of 500 OpenVLA-7B episodes on LIBERO-Spatial, in both directions, while an identical rerun flips 3. The earlier logs hold only the outcome and the number of steps, so they do not say what the robot did differently.

1. At which stage of the manipulation is the failing run of a flipped episode lost: reach, grasp, lift, or transport and place?
2. When do the two runs separate, and is the separation different in the episodes that flip and in those that do not?
3. How far off is the gripper at the grasp when it fails?
4. Among the failures of the reference, do the ones that succeed under noise fail at another stage than the ones that fail again?

## Cells

OpenVLA-7B, LIBERO-Spatial, 10 tasks x 50 stored initial states, both cells on the same pod, one after the other.

| Cell | Input | Earlier cell with the same configuration |
|---|---|---|
| `openvla7b_spatial_reference_states` | official pipeline | `results/openvla7b_spatial_rerun` |
| `openvla7b_spatial_sham_noise_seed2_states` | every processor input value moves by one level, draw 2 | `results/controls/openvla7b_spatial_sham_noise_seed2` |

Draw 2 was chosen because it flips the most episodes of the three draws (61, 83 and 78 against the October reference), so there are more events to describe. The number of flips is therefore not a new estimate.

The runner is `run_openvla_libero_states.py`: the runner of the earlier cells, unchanged, plus a copy of the MuJoCo state, the executed action, the gripper position and all contacts after every control step.

**Checks.** (a) Before the cells, 10 episodes run with and without the state log; every logged field (outcome, steps, first frames, fixture placement) must be equal, or nothing else runs. (b) After the cells, each is compared with its earlier cell. On the same type of host (AMD EPYC 7663) the outcomes and step counts should repeat; the number of episodes that differ is reported. On another host the comparison is only reported, and the pairing of the two new cells is unaffected.

**Budget.** About 10 hours of one RTX PRO 4500 (about 7 USD); the pod removes itself after 12.5 hours at the latest (9 USD).

## Definitions

All from the logged states; step k is the state after the k-th control step (20 Hz), and the first 10 steps are the settle steps. The target is the bowl named in the goal, the goal object is the plate.

- **Touch:** first step with a contact between a finger of the gripper and the target.
- **Grasp:** first step with contacts of both fingers with the target.
- **Lift:** first step with the target at least 3 cm above its height at step 10, after a touch.
- **Stage where a failed run is lost:** *reach* if it never touches the target; *grasp* if it touches but never lifts it; *transport and place* if it lifts it. A failed run that lifts another object at least 3 cm is counted as *wrong object* if it never lifts the target.
- **Separation:** first step at which the gripper positions of the two runs, compared at the same step, are more than 1 cm apart. Its stage is the stage of the reference run at that step: before touch, between touch and lift, after lift.
- **Grasp offset:** horizontal position of the gripper relative to the target at the first closing command within 10 cm of the target, and the distance between the offsets of the two runs of a pair.

## Reading

- Question 1: the share of flips lost at each stage, with a 95% bootstrap interval over episodes. One stage is named as the place where flips are decided only if its interval lies above 50%; otherwise the distribution is reported.
- Question 2: separation step, and the gripper distance at the reference's first touch, for flipped pairs against pairs that succeed in both runs.
- Question 3: grasp offsets of failed and successful runs of the same initial state (flipped pairs), in millimetres.
- Question 4: stage counts of the reference failures that succeed under noise against those that fail again.
- Sensitivity: 0.5 and 2 cm for the separation, 2 and 5 cm for the lift.

One policy, one suite and one draw of the noise: the result describes this policy in this suite. No claim about other policies or about real robots follows from it.

## Changes after this plan

None.
