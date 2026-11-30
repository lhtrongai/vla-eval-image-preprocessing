# Paper source, IEEE Robotics and Automation Letters version

LaTeX source of the RA-L Letter "Outcome Fragility of Two OpenVLA Policies Under Small Evaluation Image Changes in LIBERO-Spatial and LIBERO-Object". The title follows the LIBERO-Object reading as `second_suite/PLAN.md` (section 6) fixes it: both policies read many flips there, so it names both suites. The earlier version of the paper, in the TMLR template, stays unchanged in `../paper/`.

## Build

```bash
cd paper_ral
python3 scripts/make_ral_assets.py .. .     # Table I, Figs. 1 and 3 and generated/numbers_ral.tex from the result files
python3 scripts/check_numbers.py .          # fails if the text holds a number that is not a generated macro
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
- The output of `second_suite/analysis.py --json`, passed with `--object`: `../results/second_suite/summary.json`, the reading committed with the LIBERO-Object results. Without it every LIBERO-Object outcome in the text, Table I and Figs. 1 and 3 is a marked placeholder. With it, the script fills Table I, adds the LIBERO-Object panels of Figs. 1 and 3 and sets the sentences of the writing branch (title, setup, abstract, results, discussion, conclusion, limitations) as the analysis prints them. The one change: the two policy sentences of the abstract are joined into one, with their shared opening "On LIBERO-Object, with every cell run anew," given once, as `second_suite/PLAN.md` section 6 allows; the script checks that nothing else changes.

```bash
cd paper_ral && python3 scripts/make_ral_assets.py .. . --object ../results/second_suite/summary.json
```

Fig. 2 is `../paper/figures/pipeline.pdf` and Table II is `../paper/generated/table_openloop.tex`, both from `make_assets.py`.

## Anonymity

Both builds name no author, link only to the anonymous mirrors of this repository and of the evaluation environment, and write no author, creator, producer, date or trailer identifier into the PDF.

## Multimedia attachment

`supplement/make_supplement.sh OUT.zip` builds the zip for the RA-L multimedia attachment from the committed files: the per-episode outcomes of every cell, `supplement/recount.py` (recounts Table I, Figs. 1 and 3 with Python only) and the paired statistics of `scripts/paired_stats.py`, with `ReadMe.txt` and `Summary.txt`. It holds no text or figures beyond those two files, as RA-L requires, and refuses to write the zip if an identifying string is found.
