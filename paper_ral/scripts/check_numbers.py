"""Fail when a hand-typed number appears in the text of the RA-L version.

Same rule as paper/scripts/check_numbers.py: every number comes from a macro of paper/generated/numbers.tex (written by
paper/scripts/make_assets.py) or of generated/numbers_ral.tex (written by scripts/make_ral_assets.py), or from a
generated table. This script scans main.tex, journal.tex and sections/*.tex, removes what may legitimately contain
digits (comments, citation and reference keys, file names, URLs, display equations, names of models and software), and
reports every digit that is left, with file and line. It also checks that every macro used in the text is defined.

Usage: python3 scripts/check_numbers.py [paper_ral_dir]     (exit code 1 on any finding)
"""
import re
import sys
from pathlib import Path

paper = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]).resolve()
files = [paper / "main.tex", paper / "journal.tex"] + sorted((paper / "sections").glob("*.tex"))
number_files = [paper.parent / "paper/generated/numbers.tex", paper / "generated/numbers_ral.tex"]

# Names that contain digits but are not numbers of this study.
NAMES = [r"OpenVLA-7B", r"LIBERO-10", r"Llama~2", r"Llama 2", r"DINOv2", r"RT-1", r"RT-2", r"Lanczos3", r"bfloat16", r"L1",
         r"\\pizero", r"\\pifive", r"A/A", r"SHAKE-256", r"ImageNet-C",
         r"\\\{0, 1\\\}", r"\[-1, 1\]"]  # the last two: notation for a binary outcome and a scaled range
# Commands whose arguments are keys, paths or lengths, not prose.
KEY_CMDS = r"(?:cite[tp]?\*?|ref|eqref|label|input|include|includegraphics|graphicspath|url|href|path|bibliography|" \
           r"bibliographystyle|usepackage|documentclass|setlength|addtolength|hypersetup|newcolumntype|texttt|" \
           r"pdftrailerid|vspace|hspace|markboth)"
DISPLAY_ENVS = ("equation", "equation*", "align", "align*")

defined = set()
for nf in number_files:
    defined |= set(re.findall(r"\\newcommand\{\\([A-Za-z]+)\}", nf.read_text()))
for f in files:
    defined |= set(re.findall(r"\\(?:new|provide|renew)command\{\\([A-Za-z]+)\}", f.read_text()))
    defined |= set(re.findall(r"\\def\\([A-Za-z]+)", f.read_text()))

findings = []
used = set()
for f in files:
    text = f.read_text()
    for env in DISPLAY_ENVS:
        pat = re.compile(r"\\begin\{" + re.escape(env) + r"\}.*?\\end\{" + re.escape(env) + r"\}", re.S)
        text = pat.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    lines = text.splitlines()
    doc_start = next((i + 1 for i, l in enumerate(lines) if l.startswith("\\begin{document}")), 0)
    for no, line in enumerate(lines, 1):
        line = re.sub(r"(?<!\\)%.*", "", line)                       # comments
        if f.name == "main.tex" and no < doc_start and not line.strip().startswith("\\title"):
            continue                                                  # preamble of main.tex: classes and options
        used |= set(re.findall(r"\\([A-Z][A-Za-z]+)", line))
        line = re.sub(r"\\" + KEY_CMDS + r"(\[[^\]]*\])?\{[^}]*\}", " ", line)
        line = re.sub(r"\\(?:begin|end)\{[^}]*\}(\{[^}]*\})?(\[[^\]]*\])?", " ", line)
        for n in NAMES:
            line = re.sub(n, " ", line)
        line = re.sub(r"\\[A-Za-z]+", " ", line)                     # macros (names have no digits)
        for m in re.finditer(r"\d+", line):
            findings.append(f"{f.relative_to(paper)}:{no}: hand-typed number '{m.group(0)}' in: {line.strip()[:120]}")

LATEX_CMDS = {"The", "This", "In", "A", "If", "LARGE", "Large", "IEEEkeywords", "IEEEoverridecommandlockouts", "IEEEpeerreviewmaketitle",
              "JournalBuild"}
missing = sorted(u for u in used - defined if u[0].isupper() and u not in LATEX_CMDS and not u.startswith(("Tex", "LaTeX")))
known_latex = {"Delta", "Var", "Binomial", "IEEEauthorblockN", "IEEEauthorblockA"}
missing = [m for m in missing if m not in known_latex]
for m in missing:
    findings.append(f"undefined number macro \\{m} (not in the generated numbers files)")

for x in findings:
    print(x)
print(f"check_numbers: {len(findings)} finding(s) in {len(files)} files")
sys.exit(1 if findings else 0)
