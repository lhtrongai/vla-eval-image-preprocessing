# Paper source, IEEE Robotics and Automation Letters version

LaTeX source of the RA-L Letter "Outcome Fragility of Three VLA Policies Under Small Evaluation Image Changes on LIBERO". The title is the one `draws_and_second_family/PLAN.md` (section 3.9) registers for a π0.5 reading of "most", which `results/draws_and_second_family/summary.json` reports; before those cells it followed the LIBERO-Object reading of `second_suite/PLAN.md` (section 6). The earlier version of the paper, in the TMLR template, stays unchanged in `../paper/`.

## Build

```bash
cd paper_ral
python3 scripts/make_ral_assets.py .. . --object ../results/second_suite/summary.json \
    --draws ../results/draws_and_second_family/summary.json   # Table I, Figs. 1 and 3, generated/numbers_ral.tex
python3 scripts/check_numbers.py .          # fails if the text holds a number that is not a generated macro
python3 scripts/papercept_abstract.py .     # generated/abstract_papercept.txt: the abstract as plain text, at most 1200 characters
latexmk -pdf main.tex                       # submission build (RAS conference format, anonymous)
latexmk -pdf journal.tex                    # the same text in the IEEEtran journal format of an accepted Letter
```

`make_ral_assets.py` needs Python 3 with numpy and matplotlib and runs in a few seconds on a CPU. The shared numbers, tables and figures of `../paper/generated/` and `../paper/figures/` are already built; rebuild them with `cd ../paper && python3 scripts/make_assets.py .. .` only if the result files change.

## Two formats from one source

- `main.tex`: RA-L asks that a first submission, and any resubmission, be formatted as a RAS conference manuscript: `ieeeconf.cls`, unchanged from the PaperCept LaTeX support page, US letter, 10 pt. Letters are 6 pages, with at most 2 extra pages, references and figures included; the page count is taken on this build.
- `journal.tex`: defines `\JournalBuild` and inputs `main.tex` with `IEEEtran.cls` (V1.8b, unchanged from CTAN), journal and twoside, the format of an accepted Letter.
- `IEEEtran.bst` (version 1.14, unchanged from CTAN) formats the references of both.

## Where every number comes from

`generated/*`, `figures/flips_bars.pdf` and `figures/flips_net.pdf` are written by `scripts/make_ral_assets.py`; do not edit them by hand. Every number in the text is a macro of `../paper/generated/numbers.tex` (written by `../paper/scripts/make_assets.py`) or of `generated/numbers_ral.tex`, and `scripts/check_numbers.py` reports any digit left in the text.

Inputs of `make_ral_assets.py`:

- `../paper/generated/all_numbers.json`: the twelve LIBERO-Spatial cells, written by `make_assets.py` from the result files (the same numbers as `numbers.tex`; the script checks a few of them against it).
- `../results/controls/summary.json`: the LIBERO-Spatial sham cells and their pre-registered reading (`scripts/sham_control_analysis.py`).
- `../second_suite/cells.json` and `../second_suite/sham_sizes.json`: design constants of the LIBERO-Object plan (step budget, published success rates, band of the reference check, sizes of the changes on first frames). No outcome.
- The output of `second_suite/analysis.py --json`, passed with `--object`: `../results/second_suite/summary.json`, the reading committed with the LIBERO-Object results. Without it every LIBERO-Object outcome in the text, Table I and Figs. 1 and 3 is a marked placeholder. With it, the script fills Table I, adds the LIBERO-Object panels of Figs. 1 and 3 and sets the sentences of the writing branch (title, setup, abstract, results, discussion, conclusion, limitations) as the analysis prints them. The one change: the two policy sentences of the abstract are joined into one, with their shared opening "On LIBERO-Object, with every cell run anew," given once, as `second_suite/PLAN.md` section 6 allows; the script checks that nothing else changes. The text no longer uses the abstract and limitations sentences of that plan: the abstract is written for the plan of the last experiments, and the limitations name three suites.
- `../draws_and_second_family/cells.json`: design constants of the plan of the four-run and π0.5 cells (published π0.5 rate, band rule, step budget, the MuJoCo version of openpi's environment). No outcome.
- `../results/draws_and_second_family/summary.json`, passed with `--draws`: the output of `draws_and_second_family/analysis.py`, committed with those results. Without it the four-run and π0.5 results are marked placeholders and the title stays that of the LIBERO-Object reading. With it, the script sets the registered title and the registered sentences of `draws_and_second_family/PLAN.md` (sections 2.5 and 3.9) word for word in Sections IV-D and VI, and the macros of the numbers that the introduction, the abstract and the discussion use, each checked against those sentences. `main.tex` stops the build if a reading the text is written for changes.

`scripts/papercept_abstract.py` writes `generated/abstract_papercept.txt`, the abstract of `sections/abstract.tex` with every macro replaced and π0.5 in Unicode, for the PaperCept abstract field; it fails if any TeX or HTML command is left or if the text has more than 1200 characters. The PDF and the form therefore carry the same abstract.

Fig. 2 is `../paper/figures/pipeline.pdf`, from `make_assets.py`. The open-loop table of the earlier builds (Table II, `../paper/generated/table_openloop.tex`) is no longer in the RA-L text.

## Anonymity

Both builds name no author, link only to the anonymous mirrors of this repository and of the evaluation environment, and write no author, creator, producer, date or trailer identifier into the PDF.

## Multimedia attachment

`supplement/make_supplement.sh OUT.zip` builds the zip for the RA-L multimedia attachment from the committed files: the per-episode outcomes of every cell, `supplement/recount.py` (recounts Table I, Figs. 1 and 3 with Python only) and the paired statistics of `scripts/paired_stats.py`, with `ReadMe.txt` and `Summary.txt`. It holds no text or figures beyond those two files, as RA-L requires, and refuses to write the zip if an identifying string is found.
