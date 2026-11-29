# LIBERO-Object: validity and pre-registered reading

Produced by `python second_suite/analysis.py` (pre-registered in `second_suite/PLAN.md`).

## Validity of every cell (batch GPU driver 595.112.07)

- `openvla7b_object_reference`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `openvla7b_object_rerun`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `openvla7b_object_jpeg_off`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `openvla7b_object_bilinear`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `openvla7b_object_sham_noise_seed1`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `openvla7b_object_sham_noise_seed2`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `openvla7b_object_sham_jpeg_q94`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `oft_object_reference`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `oft_object_sham_noise_seed1`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `oft_object_jpeg_off`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `oft_object_sham_jpeg_q94`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `oft_object_bilinear`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `oft_object_sham_noise_seed2`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)
- `oft_object_rerun`: valid (first frame differs from the majority in 0 of 500 pairs; GPU driver 595.112.07)

Reference check (PLAN.md section 5): OpenVLA-7B reference inside its band, 417 to 467 of 500 around the published 88.4%; OpenVLA-OFT reference inside its band, 467 to 500 of 500 around the published 98.4%.

## Per model

Flips: pairs whose outcome differs from the model's LIBERO-Object reference cell. F: flips of the identical rerun; C: mean flips of JPEG off and bilinear; S: mean flips of the sham cells; R = (S - F) / (C - F), estimated only when C - F >= 10, read as many flips when R >= 0.5.

### OpenVLA-7B

Reference: 449/500.

| Cell | Success | Lost / gained | Flips | Difference, points (95% CI) | McNemar p | Band, points | Inside band |
|---|---|---|---|---|---|---|---|
| `openvla7b_object_rerun` | 449/500 | 0 / 0 | 0 | +0.0 [+0.0, +0.0] | 1 | ±0.0 | yes |
| `openvla7b_object_jpeg_off` | 435/500 | 53 / 39 | 92 | -2.8 [-6.6, +1.0] | 0.175 | ±3.8 | yes |
| `openvla7b_object_bilinear` | 440/500 | 47 / 38 | 85 | -1.8 [-5.4, +1.8] | 0.386 | ±3.6 | yes |
| `openvla7b_object_sham_noise_seed1` | 453/500 | 33 / 37 | 70 | +0.8 [-2.4, +4.0] | 0.72 | ±3.3 | yes |
| `openvla7b_object_sham_noise_seed2` | 434/500 | 47 / 32 | 79 | -3.0 [-6.4, +0.4] | 0.115 | ±3.5 | yes |
| `openvla7b_object_sham_jpeg_q94` | 445/500 | 43 / 39 | 82 | -0.8 [-4.4, +2.8] | 0.741 | ±3.5 | yes |

F = 0, JPEG off 92, bilinear 85, C = 88.5, C - F = 88.5; sham flips [70, 79, 82] (total 231). R = 0.87 (bootstrap 95% interval 0.76 to 1.00, descriptive; many from a total of 133): **many flips**. With the rerun as the reference: 0.87.

Also reported: fragile pool (reference, JPEG off, bilinear disagree) 133 episodes (27% of the pairs); noise draw 1 against draw 2: 75 flips.
- `openvla7b_object_sham_noise_seed1`: 70 flips against the rerun; 67% of its flips in the fragile pool; same success step as the reference in 7% of the episodes both solve; flips per task [6, 11, 7, 14, 3, 9, 7, 1, 7, 5]; net change inside the band.
- `openvla7b_object_sham_noise_seed2`: 79 flips against the rerun; 62% of its flips in the fragile pool; same success step as the reference in 5% of the episodes both solve; flips per task [7, 9, 6, 14, 6, 12, 11, 2, 7, 5]; net change inside the band.
- `openvla7b_object_sham_jpeg_q94`: 82 flips against the rerun; 71% of its flips in the fragile pool; same success step as the reference in 4% of the episodes both solve; flips per task [10, 11, 7, 15, 8, 9, 8, 1, 8, 5]; net change inside the band.

### OpenVLA-OFT

Reference: 486/500.

| Cell | Success | Lost / gained | Flips | Difference, points (95% CI) | McNemar p | Band, points | Inside band |
|---|---|---|---|---|---|---|---|
| `oft_object_rerun` | 486/500 | 0 / 0 | 0 | +0.0 [+0.0, +0.0] | 1 | ±0.0 | yes |
| `oft_object_jpeg_off` | 486/500 | 9 / 9 | 18 | +0.0 [-1.6, +1.6] | 1 | ±1.7 | yes |
| `oft_object_bilinear` | 489/500 | 7 / 10 | 17 | +0.6 [-1.0, +2.2] | 0.629 | ±1.6 | yes |
| `oft_object_sham_noise_seed1` | 491/500 | 3 / 8 | 11 | +1.0 [-0.2, +2.4] | 0.227 | ±1.3 | yes |
| `oft_object_sham_noise_seed2` | 486/500 | 7 / 7 | 14 | +0.0 [-1.4, +1.4] | 1 | ±1.5 | yes |
| `oft_object_sham_jpeg_q94` | 489/500 | 2 / 5 | 7 | +0.6 [-0.4, +1.6] | 0.453 | ±1.0 | yes |

F = 0, JPEG off 18, bilinear 17, C = 17.5, C - F = 17.5; sham flips [11, 14, 7] (total 32). R = 0.61 (bootstrap 95% interval 0.40 to 0.85, descriptive; many from a total of 27): **many flips** (close to the cutoff: the interval contains it). With the rerun as the reference: 0.61.

Also reported: fragile pool (reference, JPEG off, bilinear disagree) 26 episodes (5% of the pairs); noise draw 1 against draw 2: 9 flips.
- `oft_object_sham_noise_seed1`: 11 flips against the rerun; 91% of its flips in the fragile pool; same success step as the reference in 33% of the episodes both solve; flips per task [0, 1, 1, 2, 0, 0, 0, 3, 4, 0]; net change inside the band.
- `oft_object_sham_noise_seed2`: 14 flips against the rerun; 71% of its flips in the fragile pool; same success step as the reference in 34% of the episodes both solve; flips per task [0, 0, 1, 5, 0, 1, 1, 2, 3, 1]; net change inside the band.
- `oft_object_sham_jpeg_q94`: 7 flips against the rerun; 100% of its flips in the fragile pool; same success step as the reference in 31% of the episodes both solve; flips per task [0, 0, 1, 1, 0, 0, 0, 3, 2, 0]; net change inside the band.

## Writing branch: repeats (PLAN.md section 6)

LIBERO-Spatial, as registered: OpenVLA-7B R = 0.94 [0.81, 1.10], many flips; OpenVLA-OFT R = 0.63 [0.30, 1.04], many flips.

- **Title:** Outcome Fragility of Two OpenVLA Policies Under Small Evaluation Image Changes in LIBERO-Spatial and LIBERO-Object
- **Methods:** LIBERO-Object renders with the training-look textures: with the textures as shipped, MuJoCo 3.3.3 and later render its scenes about 26% darker than the images the training data was rendered from, and OpenVLA-7B falls from the published 88.4% to about 69%. LIBERO-Spatial keeps the shipped textures: there the tag changes under 0.3% of the pixels, and the registered reference cells reproduce the published rates (OpenVLA-7B 425 of 500, 85.0%, against 84.7%; OpenVLA-OFT 495 of 500, 99.0%, against 97.6%). Before any LIBERO-Object outcome was read, the reference cell of each policy had to lie within 5 points of the success rate published for its checkpoint: OpenVLA-7B 449 of 500 against 88.4% and OpenVLA-OFT 486 of 500 against 98.4%.
- **Abstract**, after the LIBERO-Spatial sham sentence: On LIBERO-Object, with every cell run anew, a meaningless change of the same size flips 70 to 82 OpenVLA-7B episodes, 87% of the steps' flips above an identical-rerun floor of 0. On LIBERO-Object, with every cell run anew, a meaningless change of the same size flips 7 to 14 OpenVLA-OFT episodes, 61% of the steps' flips above an identical-rerun floor of 0. The finding therefore holds on a second suite.
- **Results**, paragraph "Second suite": On LIBERO-Object (10 tasks x 50 stored initial states, the per-suite checkpoints of both policies, the same hardware and software as on LIBERO-Spatial, every cell run anew in one batch): For OpenVLA-7B, the identical rerun flips 0 of 500 episodes, JPEG off and bilinear flip 92 and 85, and the sham cells flip 70 (noise draw 1), 79 (noise draw 2) and 82 (JPEG quality 94). The shams flip 87% of the steps' flips above the rerun floor (bootstrap 95% interval 76% to 100%), against 94% on LIBERO-Spatial: at least half, as on LIBERO-Spatial. For OpenVLA-OFT, the identical rerun flips 0 of 500 episodes, JPEG off and bilinear flip 18 and 17, and the sham cells flip 11 (noise draw 1), 14 (noise draw 2) and 7 (JPEG quality 94). The shams flip 61% of the steps' flips above the rerun floor (bootstrap 95% interval 40% to 85%), against 63% on LIBERO-Spatial: at least half, as on LIBERO-Spatial. The interval contains one half, so this reading is close to the cutoff. Under the estimability rule of the LIBERO-Object plan, the LIBERO-Spatial ratio of OpenVLA-OFT, whose steps flip 8.5 episodes on average against 0 for its rerun, would count as not estimable; its registered reading (R = 0.63, many flips, close to the cutoff) is kept.
- **Discussion:** The same reading on two suites with different scenes and tasks makes it unlikely that the fragility belongs to one set of scenes.
- **Conclusion:** ... on two LIBERO suites, a meaningless change of about one intensity level flips at least half as many OpenVLA-7B and OpenVLA-OFT episodes above an identical-rerun floor as the image steps of the evaluator.
- **Limitations:** Two suites of one benchmark, with one fine-tuned checkpoint per suite and policy.
