"""Build the assets of the RA-L version (paper_ral/) that the TMLR version (paper/) does not have.

Usage:
    python3 scripts/make_ral_assets.py <results_repo> <paper_ral_dir> [--object ANALYSIS_JSON] [--draws DRAWS_JSON]

Reads (nothing here is typed by hand):
  <results_repo>/paper/generated/all_numbers.json   the main cells, written by paper/scripts/make_assets.py from the
                                                    result files; the same numbers as paper/generated/numbers.tex
  <results_repo>/results/controls/summary.json      the sham cells and their reading (scripts/sham_control_analysis.py)
  <results_repo>/second_suite/cells.json            design constants of the LIBERO-Object plan (step budget, published
  <results_repo>/second_suite/sham_sizes.json       rates, band of the reference check, sizes of the changes)
  <results_repo>/draws_and_second_family/cells.json design constants of the plan of the four-run and π0.5 cells
                                                    (published π0.5 rate, band rule, step budget, π0.5 environment)
  ANALYSIS_JSON (optional)                          output of `second_suite/analysis.py --json`: the LIBERO-Object
                                                    cells and the sentences of the writing branch of the plan.
  DRAWS_JSON (optional)                             results/draws_and_second_family/summary.json, written by
                                                    draws_and_second_family/analysis.py: the four-run comparison, the
                                                    π0.5 cells, their registered sentences and the registered title.
Without ANALYSIS_JSON every LIBERO-Object outcome is a placeholder; pass it only once the reading is final.
The sentences are used as printed, except that the two policy sentences of the abstract are joined into one with
their shared opening given once, which second_suite/PLAN.md section 6 allows. Without DRAWS_JSON the four-run and
π0.5 results are placeholders and the title stays that of the LIBERO-Object reading. With it, the registered sentences
of draws_and_second_family/PLAN.md (sections 2.5 and 3.9) are set word for word as analysis.py printed them.

Writes generated/numbers_ral.tex (macros used by the RA-L text in addition to paper/generated/numbers.tex),
generated/table_main.tex (Table I), figures/flips_bars.pdf (Fig. 1, the flips of every cell, on page 1)
and figures/flips_net.pdf (Fig. 3, net change against flips).
"""
import argparse
import fractions
import glob
import json
import math
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("repo", type=Path)
ap.add_argument("paper", type=Path)
ap.add_argument("--object", type=Path, default=None)
ap.add_argument("--draws", type=Path, default=None)
a = ap.parse_args()
repo, paper = a.repo, a.paper
(paper / "generated").mkdir(exist_ok=True)
(paper / "figures").mkdir(exist_ok=True)

ALL = json.load(open(repo / "paper/generated/all_numbers.json"))
STAT, NUM = ALL["stat"], ALL["numbers"]
CTRL = json.load(open(repo / "results/controls/summary.json"))
PLAN_CELLS = json.load(open(repo / "second_suite/cells.json"))
PLAN_SIZES = json.load(open(repo / "second_suite/sham_sizes.json"))
DRAWS_CELLS = json.load(open(repo / "draws_and_second_family/cells.json"))
OBJ = json.load(open(a.object)) if a.object else None
DRAWS = json.load(open(a.draws)) if a.draws else None

MODELS = (("openvla7b", "OpenVLA-7B", "Sev"), ("oft", "OpenVLA-OFT", "Oft"))
STEPS = ["jpeg_off", "bilinear", "crop_off", "render224"]
SHAMS = ["sham_noise_seed1", "sham_noise_seed2", "sham_jpeg_q94"]
ROWNAME = {"reference": "Reference", "rerun": "Identical rerun", "jpeg_off": "JPEG off", "bilinear": "Bilinear resize",
           "crop_off": "Crop step off", "render224": "Render at 224", "sham_noise_seed1": "Noise of one level, draw 1",
           "sham_noise_seed2": "Noise of one level, draw 2", "sham_jpeg_q94": "JPEG quality 94"}
KIND = {"reference": "", "rerun": "floor", "jpeg_off": "step", "bilinear": "step", "crop_off": "step",
        "render224": "step", "sham_noise_seed1": "sham", "sham_noise_seed2": "sham", "sham_jpeg_q94": "sham"}
OBJ_NOT_RUN = {"crop_off", "render224"}           # second_suite/PLAN.md section 1: not run on LIBERO-Object
Z = 1.959963984540054


def sg(x, nd=1):  # signed number as in paper/scripts/make_assets.py
    s = f"{abs(x):.{nd}f}"
    if float(s) == 0:
        return "0" if nd == 0 else "0." + "0" * nd
    return ("+" if x > 0 else "$-$") + s


def pfmt(p):
    return f"{p:.3f}" if p < 0.1 else f"{p:.2f}"


def tex_text(s):
    """A sentence printed by second_suite/analysis.py or draws_and_second_family/analysis.py, as LaTeX (the words
    do not change): code in typewriter, the multiplication sign, percent signs, a minus sign for negative numbers
    and the policy name π0.5 typeset as in the rest of the text."""
    s = re.sub(r"`([^`]+)`", lambda m: r"\texttt{" + m.group(1).replace("_", r"\_") + "}", s)
    s = re.sub(r"(?<=\w) x (?=\d)", r" $\\times$ ", s)
    s = re.sub(r"(?<![\w.])-(?=\d)", r"$-$", s)
    s = s.replace("π0.5", r"\pifive{}")
    return s.replace("%", r"\%").replace("±", r"$\pm$")


# ---------------------------------------------------------------- the LIBERO-Spatial cells, one record per row
def spatial_cell(model, kind):
    if kind == "reference":
        return {"k": int(NUM[f"{dict((m, p) for m, _, p in MODELS)[model]}RefK"])}
    if kind in SHAMS:
        c = CTRL["cells"][f"{model}_spatial_{kind}"]
        assert c["valid"], c
        return {k: c[k] for k in ("k", "lost", "gained", "flips", "diff", "lo", "hi", "p")}
    s = STAT[f"{model}_spatial_{kind}"]
    return {k: s[k] for k in ("k", "lost", "gained", "flips", "diff", "lo", "hi", "p")}


SP = {m: {k: spatial_cell(m, k) for k in ["reference", "rerun"] + STEPS + SHAMS} for m, _, _ in MODELS}
for m, _, p in MODELS:                              # the same numbers as paper/generated/numbers.tex
    assert str(SP[m]["rerun"]["flips"]) == NUM[f"{p}RerunFlips"]
    assert str(SP[m]["jpeg_off"]["flips"]) == NUM[f"{p}JpegFlips"]
    assert sorted(SP[m][s]["flips"] for s in SHAMS) == sorted(
        int(x) for x in re.findall(r"\d+", NUM[f"Sham{p}FlipsList"]))


# ---------------------------------------------------------------- the LIBERO-Object cells (only with ANALYSIS_JSON)
def object_cell(model, kind):
    if OBJ is None or kind in OBJ_NOT_RUN:
        return None
    name = f"{model}_object_{kind}"
    c = OBJ["cells"].get(name, {})
    if kind == "reference":
        r = OBJ["readings"].get(model, {})
        k = r.get("reference_success")
        return {"k": k} if k is not None else None
    if not c.get("valid") or "flips" not in c:
        return None
    return {k: c[k] for k in ("k", "lost", "gained", "flips", "diff", "lo", "hi", "p")}


OB = {m: {k: object_cell(m, k) for k in ["reference", "rerun"] + STEPS + SHAMS} for m, _, _ in MODELS}

# ---------------------------------------------------------------- macros
M = {}
for m, _, p in MODELS:
    r = CTRL["readings"][m]
    M[f"{p}MildMean"] = f"{r['steps_mean']:.1f}"     # C: mean flips of JPEG off and bilinear
    M[f"{p}ShamMean"] = f"{r['sham_mean']:.1f}"      # S: mean flips of the three sham cells
    assert r["floor"] == SP[m]["rerun"]["flips"]

# design constants of the LIBERO-Object plan, fixed before any of its cells ran (not outcomes)
pub = PLAN_CELLS["published_object_success"]
band = PLAN_CELLS["reference_band_points"]
M["ObjMaxSteps"] = str(PLAN_CELLS["max_steps"])
M["ObjSettleSteps"] = str(PLAN_CELLS["num_steps_wait"])
M["ObjNCells"] = str(len(PLAN_CELLS["cells"]))
M["ObjBandPts"] = str(band)
for m, _, p in MODELS:                              # as reference_band() of second_suite/analysis.py
    rate = pub[m]["rate"]
    centre, half = round(rate * 500), band * 500 // 100
    M[f"ObjPub{p}"] = f"{100 * rate:.1f}"
    M[f"ObjBand{p}Lo"] = str(max(0, centre - half))
    M[f"ObjBand{p}Hi"] = str(min(500, centre + half))
sizes = PLAN_SIZES["agentview"]
M["ObjSizeJpeg"] = f"{sizes['jpeg_off']['mean']:.2f}"
M["ObjSizeBil"] = f"{sizes['bilinear']['mean']:.2f}"
M["ObjSizeQ"] = f"{sizes['jpeg_q94']['mean']:.2f}"
M["ObjMinExcess"] = "10"                            # second_suite/PLAN.md section 4, item 1
assert re.search(r"C - F >= 10", (repo / "second_suite/PLAN.md").read_text())

# the sentences of the writing branch (second_suite/PLAN.md section 6), as printed by second_suite/analysis.py
SPATIAL_TITLE = "Outcome Fragility of Two OpenVLA Policies Under Small Evaluation Image Changes in LIBERO-Spatial"
SPATIAL_CONCLUSION = ("A meaningless change of about one intensity level flips at least half as many episodes above "
                      "an identical-rerun floor as the image steps of the evaluator on LIBERO-Spatial.")
LEAD = {"repeats": "We find that", "does not repeat": SPATIAL_CONCLUSION[:-len(" on LIBERO-Spatial.")],
        "the two policies differ": SPATIAL_CONCLUSION[:-len(" on LIBERO-Spatial.")]}


OPENING = "On LIBERO-Object, with every cell run anew, "


def join_policy_sentences(sentences):
    """Join consecutive abstract sentences that both open with OPENING into one sentence that gives the opening
    once, as second_suite/PLAN.md section 6 allows: the period of the first becomes a semicolon and the second
    loses its opening. No other character changes (checked below)."""
    out = []
    for s in sentences:
        if out and s.startswith(OPENING) and out[-1].startswith(OPENING) and out[-1].endswith("."):
            out[-1] = out[-1][:-1] + "; " + s[len(OPENING):]
        else:
            out.append(s)
    assert " ".join(out).replace("; ", ". " + OPENING) == " ".join(sentences), "the join changed more than allowed"
    return out


def pending(slot):
    return r"\textbf{[LIBERO-Object, " + slot + r": sentence of the pre-registered writing branch, pending]}"


if OBJ is None:
    M.update(ObjReady="N", ObjBranch="pending", ObjTitle=SPATIAL_TITLE, ObjMethods=pending("setup"),
             ObjAbstract=pending("abstract"), ObjResults=pending("results"), ObjDiscussion=pending("discussion"),
             ObjConclusionFirst=SPATIAL_CONCLUSION + " " + pending("conclusion"),
             ObjLimitations=pending("limitations"))
else:
    w = OBJ["writing"]
    branch = w["branch"]
    assert w["title"].startswith("Outcome Fragility")
    if w["conclusion"]:
        end = w["conclusion"]
        assert end.startswith("... ")
        first = LEAD[branch] + " " + end[len("... "):]
    else:                                           # not answered: the first sentence stays unchanged
        first = SPATIAL_CONCLUSION
    M.update(ObjReady="Y", ObjBranch=branch, ObjTitle=w["title"], ObjMethods=" ".join(map(tex_text, w["methods"])),
             ObjAbstract=" ".join(map(tex_text, join_policy_sentences(w["abstract"]))),
             ObjResults=" ".join(map(tex_text, w["results"])),
             ObjDiscussion=tex_text(w["discussion"]) if w["discussion"] else "", ObjConclusionFirst=tex_text(first),
             ObjLimitations=tex_text(w["limitations"]))
    # counts of the LIBERO-Object cells used outside the sentences of the plan (opening paragraph of Section I)
    rd = OBJ["readings"]
    M["ObjSevRerunFlips"] = str(rd["openvla7b"]["floor"])
    M["ObjSevShamMin"] = str(min(rd["openvla7b"]["sham_flips"]))
    M["ObjSevShamMax"] = str(max(rd["openvla7b"]["sham_flips"]))
    assert rd["openvla7b"]["floor"] == OB["openvla7b"]["rerun"]["flips"]
    # OpenVLA-OFT on both suites: its reruns, and the range of flips over every sham and image step
    assert SP["oft"]["rerun"]["flips"] == rd["oft"]["floor"] == OB["oft"]["rerun"]["flips"]
    M["OftRerunFlipsBoth"] = str(rd["oft"]["floor"])
    oft_changes = [c["flips"] for d in (SP, OB) for k, c in d["oft"].items()
                   if k in STEPS + SHAMS and c is not None and "flips" in c]
    assert len(oft_changes) == 4 + 3 + 2 + 3     # LIBERO-Spatial: four steps, three shams; LIBERO-Object: two, three
    M["OftChangeFlipsMin"], M["OftChangeFlipsMax"] = str(min(oft_changes)), str(max(oft_changes))

# the sRGB tag that the LIBERO-Object methods sentence calls "the tag" (second_suite/PLAN.md section 2)
tag = re.search(r"MuJoCo (\d+\.\d+\.\d+) and later read the sRGB tag of PNG textures",
                (repo / "second_suite/PLAN.md").read_text())
M["MujocoTagVersion"] = tag.group(1)
if OBJ is None:
    M.update(ObjSevRerunFlips="?", ObjSevShamMin="?", ObjSevShamMax="?", OftRerunFlipsBoth="?",
             OftChangeFlipsMin="?", OftChangeFlipsMax="?")
else:
    assert f"MuJoCo {tag.group(1)} and later render" in " ".join(OBJ["writing"]["methods"])


# ---------------------------------------------------------------- the four-run and π0.5 cells (only with DRAWS_JSON)
# design constants of draws_and_second_family/PLAN.md, fixed before any of its cells ran (not outcomes)
pi_cells = DRAWS_CELLS["pi05"]
PI_RATE = fractions.Fraction(DRAWS_CELLS["published"]["pi05"]["rate"])      # a string in cells.json, read exactly
M["PiPubPct"] = f"{float(100 * PI_RATE):.1f}"
M["PiBandRulePts"] = str(DRAWS_CELLS["reference_band_points"])
M["PiMaxSteps"] = str(DRAWS_CELLS["max_policy_steps"]["pi05"])
M["PiMujocoVersion"] = DRAWS_CELLS["versions"]["pi05_client"]["mujoco"]
assert pi_cells["max_policy_steps"] == DRAWS_CELLS["max_policy_steps"]["pi05"]
assert DRAWS_CELLS["num_steps_wait"] == int(NUM["SettleSteps"])
WORDS = {2: "two", 3: "three", 4: "four"}


def pct(x, nd=1):
    return f"{100 * x:.{nd}f}"


if DRAWS is None:
    M.update(PaperTitle=M["ObjTitle"], FourDecision="pending", PiStatus="pending",
             FourSentences=r"\textbf{[four runs per pipeline: registered sentences, pending]}",
             PiSentences=r"\textbf{[second policy family: registered sentences, pending]}")
else:
    e1, e2, s4 = DRAWS["experiment1"], DRAWS["experiment2"], DRAWS["section4"]
    # the text of Sections I, IV and VI is written for these readings; main.tex stops the build if they change
    assert e1["status"] == "read" and e1["runs_per_pipeline"] == 4 and not e1["missing_or_invalid"]
    assert e2["policy"] == "pi05" and not e2["missing_or_invalid"] and len(e2["noise_cells"]) == 3
    assert DRAWS["reference_check"]["inside"]
    M["PaperTitle"] = DRAWS["title"]
    M["FourDecision"] = {"ruled out": "R", "shown": "S", "open": "O"}[e1["decision"]]
    M["FourRuns"], M["FourNoise"] = WORDS[e1["runs_per_pipeline"]], WORDS[len(e1["cells_off"])]
    M["FourD"], M["FourLo"], M["FourHi"] = sg(e1["D"], 2), sg(e1["lo"], 2), sg(e1["hi"], 2)
    M["FourU"] = f"{e1['U']:.2f}"
    pairs = e1["also_reported"]["pairings"]
    M["FourPairings"] = str(len(pairs))
    M["FourPairMin"] = sg(min(p["change"] for p in pairs))
    M["FourPairMax"] = sg(max(p["change"] for p in pairs))
    M["FourPairRuleOut"] = str(sum(int(p["rules_out"]) for p in pairs))
    ar = e1["also_reported"]
    assert ar["december_only"]["decision"] == ar["with_jpeg_q94"]["decision"] == "ruled out"
    assert all(v["decision"] == "ruled out" for v in ar["leave_one_task_out"].values())
    M["FourDecU"] = f"{ar['december_only']['U']:.2f}"
    M["FourQnfU"] = f"{ar['with_jpeg_q94']['U']:.2f}"
    M["FourLooMaxU"] = f"{max(v['U'] for v in ar['leave_one_task_out'].values()):.2f}"
    looks = re.search(r"at most (\d+)%", " ".join(e1["sentences"]))
    M["TwoLookErrPct"] = looks.group(1)
    M["FourSentences"] = " ".join(map(tex_text, e1["sentences"]))
    # π0.5 on LIBERO-10
    M["PiStatus"] = {"most": "M", "part": "P", "none": "N", "no floor": "F"}[e2["status"]]
    M["PiCloseHalf"] = "Y" if e2["close_to"] == [0.5] else "N"
    M["PiNetsInBand"] = "Y" if e2["nets_inside_band"] else "N"
    M["PiRefK"] = str(e2["reference_success"])
    M["PiBandLo"], M["PiBandHi"] = str(e2["band"][0]), str(e2["band"][1])
    M["PiRerunFlips"] = str(e2["rerun_flips"])
    M["PiFloorSharePct"] = pct(e2["rho_floor"])
    fl = [str(x) for x in e2["noise_flips"]]
    M["PiNoiseFlipsList"] = ", ".join(fl[:-1]) + " and " + fl[-1]
    M["PiSharePct"], M["PiShareRound"] = pct(e2["rho_change"]), f"{100 * e2['rho_change']:.0f}"
    M["PiShareLo"], M["PiShareHi"] = pct(e2["rho_change_ci"][0]), pct(e2["rho_change_ci"][1])
    M["PiCutoffPct"] = f"{100 * e2['close_to'][0]:.0f}"
    M["PiAlwaysFail"] = str(e2["always_fail"]["always_fail"])
    M["PiMeanFail"] = f"{e2['always_fail']['mean_failures']:.1f}"
    M["PiExpectAlways"] = f"{e2['always_fail']['expected_if_independent']:.1f}"
    M["PiDv"] = f"{e2['stability']['dv']:.2f}"
    M["PiMaxRange"] = str(e2["stability"]["max_range"])
    M["PiBandPts"] = f"{e2['band_points']:.1f}"
    # pooled redraw shares of the OpenVLA-7B noise draws (section 4 of the plan: descriptive for cells run earlier)
    M["SevSpatialSharePct"] = pct(s4["OpenVLA-7B, LIBERO-Spatial, JPEG round trip on"]["pooled_noise_share"])
    M["SevObjectSharePct"] = pct(s4["OpenVLA-7B, LIBERO-Object"]["pooled_noise_share"])
    M["PiSentences"] = " ".join(map(tex_text, e2["sentences"]))
    # every number set above appears in the registered sentences as analysis.py printed them
    reg = " ".join(e1["sentences"] + e2["sentences"])
    for k in ("FourU", "FourPairings", "FourPairRuleOut", "PiRefK", "PiRerunFlips", "PiFloorSharePct", "PiSharePct",
              "PiShareLo", "PiShareHi", "PiAlwaysFail", "PiMeanFail", "PiExpectAlways", "PiDv", "PiMaxRange",
              "PiBandPts", "SevSpatialSharePct", "SevObjectSharePct", "PiNoiseFlipsList"):
        assert re.search(r"(?<![\d.])" + re.escape(M[k]) + r"(?![\d])", reg), (k, M[k])
    for k in ("FourD", "FourLo", "FourHi", "FourPairMin", "FourPairMax"):
        v = M[k].replace("$-$", "-").lstrip("+")
        assert re.search(r"(?<![\d.])" + re.escape(v) + r"(?![\d])", reg), (k, M[k])
    half = fractions.Fraction(DRAWS_CELLS["reference_band_points"], 100)        # as reference_band() of analysis.py
    band = [max(0, math.ceil(500 * (PI_RATE - half))), min(500, math.floor(500 * (PI_RATE + half)))]
    assert band == e2["band"], (band, e2["band"])                                # the band rule of the plan, section 3.7

with open(paper / "generated/numbers_ral.tex", "w") as fh:
    fh.write("% Generated by scripts/make_ral_assets.py. Do not edit by hand.\n")
    for k, v in M.items():
        fh.write(f"\\newcommand{{\\{k}}}{{{v}}}\n")


# ---------------------------------------------------------------- Table I
def cells_of(c, kind, suite):
    if suite == "object" and kind in OBJ_NOT_RUN:
        return r"\multicolumn{4}{c}{not run}"
    if c is None:
        return r"\multicolumn{4}{c}{pending}"
    if kind == "reference":
        return f"{c['k']} & \\multicolumn{{3}}{{c}}{{reference cell}}"
    return f"{c['k']} & {c['lost']} / {c['gained']} & {sg(c['diff'])} [{sg(c['lo'])}, {sg(c['hi'])}] & {pfmt(c['p'])}"


rows = []
for m, name, _ in MODELS:
    for i, kind in enumerate(["reference", "rerun"] + STEPS + SHAMS):
        lead = name if i == 0 else ""
        rows.append(f"{lead} & {ROWNAME[kind]} & {KIND[kind]} & {cells_of(SP[m][kind], kind, 'spatial')} & "
                    f"{cells_of(OB[m][kind], kind, 'object')} \\\\")
    if m == "openvla7b":
        rows.append(r"\midrule")
table = r"""% Generated by scripts/make_ral_assets.py from paper/generated/all_numbers.json, results/controls/summary.json
% and, once the LIBERO-Object reading is final, the output of second_suite/analysis.py.
\begin{table*}[t]
\caption{Paired results, 500 episodes per cell (10 tasks $\times$ 50 stored initial states), each cell paired with the reference cell of its model and suite. Kind: floor, the identical rerun; step, an image step of the evaluator changed; sham, a meaningless change of about one intensity level. Lost / gained: episodes that succeed under the reference and fail under the cell, and the reverse; their sum is the number of flips. Change: cell minus reference, in percentage points, with a 95\% percentile bootstrap interval over the paired episodes, computed exactly. $p$: exact two-sided McNemar test, unadjusted (Section~\ref{sec:stats}).}
\label{tab:main}
\centering
\footnotesize
\setlength{\tabcolsep}{3pt}
\resizebox{\textwidth}{!}{\begin{tabular}{@{}lllrrcrrrcr@{}}
\toprule
 & & & \multicolumn{4}{c}{LIBERO-Spatial} & \multicolumn{4}{c}{LIBERO-Object} \\
\cmidrule(lr){4-7}\cmidrule(l){8-11}
Model & Cell & Kind & Succ. & Lost / gained & Change [95\% interval] & $p$ & Succ. & Lost / gained & Change [95\% interval] & $p$ \\
\midrule
""" + "\n".join(rows) + r"""
\bottomrule
\end{tabular}}
\end{table*}
"""
(paper / "generated/table_main.tex").write_text(table)

# ---------------------------------------------------------------- Fig. 3: net change against flips, every comparison
for f in glob.glob("/usr/share/fonts/truetype/liberation/LiberationSerif-*.ttf"):
    font_manager.fontManager.addfont(f)
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 7.5, "pdf.fonttype": 42,
                     "mathtext.fontset": "custom", "mathtext.rm": "Liberation Serif",
                     "mathtext.it": "Liberation Serif:italic", "axes.linewidth": 0.6, "xtick.major.width": 0.6,
                     "ytick.major.width": 0.6, "axes.spines.top": False, "axes.spines.right": False})
BLUE, ORANGE, VERM, GREY, INK = "#0072B2", "#E69F00", "#D55E00", "#666666", "#222222"
TEXTW = 7.0
MARK = {"jpeg_off": "o", "bilinear": "D", "crop_off": "s", "render224": "^", "sham_noise_seed1": "o",
        "sham_noise_seed2": "o", "sham_jpeg_q94": "D"}
suites = [("spatial", SP, "LIBERO-Spatial")] + ([("object", OB, "LIBERO-Object")] if OBJ is not None else [])
fig, axes = plt.subplots(len(suites), 2, figsize=(TEXTW, 2.05 * len(suites)), squeeze=False,
                         gridspec_kw={"width_ratios": [1.45, 1]})
letters = iter("abcdefgh")
for row, (suite, data, sname) in enumerate(suites):
    for col, (m, name, _) in enumerate(MODELS):
        ax = axes[row][col]
        col_m = BLUE if m == "openvla7b" else ORANGE
        pts = [c for c in data[m].values() if c is not None and "flips" in c]
        xmax = max(100 if m == "openvla7b" else 22, 1.1 * max([c["flips"] for c in pts] or [0]))
        ymax = max(26 if m == "openvla7b" else 14, 1.15 * max([abs(c["gained"] - c["lost"]) for c in pts] or [0]))
        f = np.linspace(0, xmax, 300)
        ax.fill_between(f, -Z * np.sqrt(f), Z * np.sqrt(f), color="#ececec", lw=0)
        ax.plot(f, Z * np.sqrt(f), color=GREY, lw=0.6)
        ax.plot(f, -Z * np.sqrt(f), color=GREY, lw=0.6)
        ax.axhline(0, color=INK, lw=0.5)
        if m == "openvla7b" and suite == "spatial":  # the smallest loss that matters, fixed for LIBERO-Spatial
            thr = -int(NUM["ThresholdEp"])
            ax.axhline(thr, color=VERM, lw=0.7, ls=(0, (3, 2)))
            ax.text(xmax * 0.015, thr - 0.8, f"net loss of {NUM['ThresholdPts']} points ({NUM['ThresholdEp']} episodes)",
                    fontsize=6, color=INK, va="top", ha="left")
        ref = data[m]["reference"]
        if ref is not None and 500 - ref["k"] < 50:    # near full success: G <= failures caps the net change
            fails = 500 - ref["k"]
            fc = np.linspace(0, xmax, 50)
            ax.plot(fc, 2 * fails - fc, color=col_m, lw=0.8, ls=(0, (3, 1.5)))
            ax.text(xmax * 0.42, -ymax * 0.82, f"ceiling: $G - L \\leq {2 * fails} - f$",
                    fontsize=6, ha="right", va="center", color=INK)
        rr = data[m]["rerun"]
        if rr is not None:
            ax.axvline(rr["flips"], color=INK, lw=0.6, ls=(0, (1, 1.5)))
            ax.text(rr["flips"] + xmax * 0.012, ymax * 0.9, "rerun floor", fontsize=6, ha="left", va="top", color=INK)
            ax.scatter(rr["flips"], rr["gained"] - rr["lost"], marker="x", s=24, color=INK, lw=1.0, zorder=4)
        for kind in STEPS:
            c = data[m][kind]
            if c is not None:
                ax.scatter(c["flips"], c["gained"] - c["lost"], marker=MARK[kind], s=24, color=col_m,
                           edgecolor="white", lw=0.5, zorder=3)
        for kind in SHAMS:
            c = data[m][kind]
            if c is not None:
                ax.scatter(c["flips"], c["gained"] - c["lost"], marker=MARK[kind], s=24, facecolor="white",
                           edgecolor=col_m, lw=0.9, zorder=3)
        ax.set_xlim(0, xmax)
        ax.set_ylim(-ymax, ymax)
        ax.set_title(f"({next(letters)}) {name}, {sname}", fontsize=7.5, pad=3)
        ax.tick_params(labelsize=6.5, length=2, pad=1)
        if row == len(suites) - 1:
            ax.set_xlabel("Episodes that change outcome, $f$ (of 500)", labelpad=1)
        if col == 0:
            ax.set_ylabel("Gained $-$ lost (episodes)", labelpad=1)
hand = [Line2D([], [], marker="x", ls="", color=INK, ms=4, label="identical rerun (floor)"),
        Line2D([], [], marker="o", ls="", color=GREY, ms=4, label="JPEG off"),
        Line2D([], [], marker="D", ls="", color=GREY, ms=3.5, label="bilinear resize"),
        Line2D([], [], marker="s", ls="", color=GREY, ms=4, label="crop step off"),
        Line2D([], [], marker="^", ls="", color=GREY, ms=4, label="render at 224"),
        Line2D([], [], marker="o", ls="", markerfacecolor="white", markeredgecolor=GREY, ms=4,
               label="sham: noise of one level (two draws)"),
        Line2D([], [], marker="D", ls="", markerfacecolor="white", markeredgecolor=GREY, ms=3.5,
               label="sham: JPEG quality 94"),
        Line2D([], [], color="#bbbbbb", lw=4, label="95% band, ±1.96√f")]
fig.legend(handles=hand, fontsize=6.3, frameon=False, loc="lower center", ncol=4, handletextpad=0.3,
           columnspacing=1.0, bbox_to_anchor=(0.5, 0.0))
fig.tight_layout(pad=0.3, rect=(0, 0.13 / len(suites), 1, 1))
fig.savefig(paper / "figures/flips_net.pdf", metadata={"CreationDate": None})
plt.close(fig)

# ---------------------------------------------------------------- Fig. 1 (page 1): flips of every cell, lost and gained
# One bar per cell, three groups: the identical rerun, the three shams, the image steps. The darker part of a bar is
# lost, the lighter part gained. Shams are hatched, so they differ from the steps in black and white as well.
COLW = 245.71811 / 72.27                             # \columnwidth of ieeeconf (letter, 10 pt), inches
GROUP = {"rerun": "rerun", **{k: "sham" for k in SHAMS}, **{k: "step" for k in STEPS}}
BAR = {"rerun": "rerun", "sham_noise_seed1": "noise 1", "sham_noise_seed2": "noise 2", "sham_jpeg_q94": "JPEG 94",
       "jpeg_off": "JPEG off", "bilinear": "bilinear", "crop_off": "crop off", "render224": "render 224"}
FILL = {"rerun": ("#8c8c8c", "#d2d2d2"), "sham": ("#4f8a83", "#b6d5d0"), "step": ("#a98361", "#e4d0b8")}
HATCH_COL = ("#ffffff", "#4f8a83")                   # hatch lines on the darker and on the lighter part of a sham bar
GAP = 0.65                                           # extra space between groups, in bar widths
plt.rcParams["hatch.linewidth"] = 0.6


def bar_layout(suite):
    kinds = ["rerun"] + SHAMS + [k for k in STEPS if not (suite == "object" and k in OBJ_NOT_RUN)]
    pos, x = [], 0.0
    for i, k in enumerate(kinds):
        if i and GROUP[k] != GROUP[kinds[i - 1]]:
            x += GAP
        pos.append(x)
        x += 1.0
    return kinds, pos


lay = {s: bar_layout(s) for s in ("spatial", "object")}
span = {s: lay[s][1][-1] + 1.0 for s in lay}          # x from -0.5 to last + 0.5
fig, axes = plt.subplots(2, 2, figsize=(COLW, 2.85), sharey="row", squeeze=False,
                         gridspec_kw={"width_ratios": [span["spatial"], span["object"]], "wspace": 0.08,
                                      "hspace": 0.12})
for row, (m, name, _) in enumerate(MODELS):
    top = max(c["flips"] for d in (SP, OB) for c in d[m].values() if c is not None and "flips" in c)
    for col, (suite, data, sname) in enumerate((("spatial", SP, "LIBERO-Spatial"), ("object", OB, "LIBERO-Object"))):
        ax = axes[row][col]
        kinds, pos = lay[suite]
        for k, x in zip(kinds, pos):
            c = data[m][k]
            if c is None:
                continue
            g = GROUP[k]
            for part, (val, base) in enumerate(((c["lost"], 0), (c["gained"], c["lost"]))):
                kw = dict(hatch="////", hatchcolor=HATCH_COL[part]) if g == "sham" else {}
                ax.bar(x, val, bottom=base, width=0.8, color=FILL[g][part], edgecolor="white", linewidth=0.4,
                       zorder=2, **kw)
            ax.text(x, c["flips"] + 0.015 * top, str(c["flips"]), ha="center", va="bottom", fontsize=6.2,
                    color=INK, zorder=4)
        if all(data[m][k] is None for k in kinds):
            ax.text(0.5, 0.5, "pending", transform=ax.transAxes, ha="center", va="center", fontsize=6.5, color=GREY)
        rr = data[m]["rerun"]
        if rr is not None:                            # the floor: the flips of the identical rerun
            ax.axhline(rr["flips"], color=INK, lw=0.8, ls=(0, (3, 1.6)), zorder=3, clip_on=False)
        ax.set_xlim(-0.5, span[suite] - 0.5)
        ax.set_ylim(0, 1.16 * top)
        ax.set_xticks(pos)
        ax.set_xticklabels([BAR[k] for k in kinds], rotation=90, fontsize=6.6)
        ax.tick_params(axis="x", length=0, pad=2, labelbottom=(row == 1))
        ax.tick_params(axis="y", labelsize=6.4, length=2, pad=1)
        ax.spines["bottom"].set_color("#9a9a9a")
        if row == 0:
            ax.set_title(sname, fontsize=7.5, pad=2)
        if col == 0:
            ax.set_ylabel(f"{name}\nflips (of {NUM['NPairs']})", fontsize=7, labelpad=2)
hand = [plt.Rectangle((0, 0), 1, 1, facecolor=FILL["sham"][0], edgecolor="white", hatch="////",
                      hatchcolor=HATCH_COL[0], label="sham (meaningless change)"),
        plt.Rectangle((0, 0), 1, 1, facecolor=FILL["step"][0], edgecolor="white", label="image step"),
        plt.Rectangle((0, 0), 1, 1, facecolor="#6f6f6f", edgecolor="white", label="darker: lost"),
        plt.Rectangle((0, 0), 1, 1, facecolor="#d2d2d2", edgecolor="white", label="lighter: gained"),
        Line2D([], [], color=INK, lw=0.8, ls=(0, (3, 1.6)), label="identical rerun")]
fig.legend(handles=hand, fontsize=6.4, frameon=False, loc="upper center", ncol=3, handlelength=1.4,
           handleheight=0.9, handletextpad=0.4, columnspacing=0.9, borderaxespad=0.1, bbox_to_anchor=(0.54, 1.0))
fig.subplots_adjust(left=0.14, right=0.995, top=0.845, bottom=0.154)
fig.savefig(paper / "figures/flips_bars.pdf", metadata={"CreationDate": None})
plt.close(fig)

for k, v in M.items():
    print(f"{k} = {v}")
