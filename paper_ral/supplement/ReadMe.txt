Supplementary data and code for the submission
"Outcome Fragility of Two OpenVLA Policies Under Small Evaluation Image Changes in LIBERO-Spatial and LIBERO-Object"

1. Contents
   recount.py                 recounts every cell against its reference: successes, lost, gained, flips, net change,
                              exact McNemar p, and the sham ratio R per policy and suite (Table I, Figs. 1 and 3).
   scripts/paired_stats.py    LIBERO-Spatial image steps: Wilson intervals, exact paired bootstrap intervals, Holm
   scripts/exact_bootstrap.py adjustment and one-sided upper bounds (Table I), as in the paper.
   results/                   per-episode outcomes, one JSON line per episode (task_id, episode_idx, init_state_sha1,
                              success, env_steps, ...):
     <policy>_spatial_<cell>/episodes.jsonl      reference, rerun and image steps on LIBERO-Spatial
     oft_spatial_reference/states_*/EVAL-*.txt   OpenVLA-OFT reference, logs of the original evaluation script
     controls/<policy>_spatial_sham_*/           the three meaningless changes on LIBERO-Spatial
     controls/summary.json                       output of the pre-registered reading of those cells
     second_suite/<policy>_object_<cell>/        the 14 LIBERO-Object cells
     second_suite/summary.json                   output of the pre-registered reading of the LIBERO-Object cells

2. Requirements
   Python 3.8 or later. recount.py needs nothing else; scripts/paired_stats.py needs numpy (any version 1.20 or later).
   No simulator, GPU or model weights are needed. The full code (evaluation harness, plans committed before the
   cells ran, analysis and figure scripts) is in the anonymous repository linked in the paper.

3. Usage (from this folder)
   python3 recount.py
   python3 scripts/paired_stats.py results

4. Contact
   During double-anonymous review, questions reach the authors through the RA-L editorial system. Contact details will
   be added to the final version.
