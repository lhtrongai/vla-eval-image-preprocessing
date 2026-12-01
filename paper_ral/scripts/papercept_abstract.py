"""Write the abstract of the RA-L version as plain text for the PaperCept abstract field.

The PDF and the submission form carry the same abstract: this script takes it from sections/abstract.tex, replaces
every number macro by its value from paper/generated/numbers.tex and generated/numbers_ral.tex, writes the policy name
pi_{0.5} as the Unicode text "π0.5", and checks that no TeX or HTML command is left and that the text fits the field
(at most 1200 characters, spaces included). It writes generated/abstract_papercept.txt and prints the counts.

Usage: python3 scripts/papercept_abstract.py [paper_ral_dir]     (exit code 1 if the text does not fit or is not plain)
"""
import re
import sys
from pathlib import Path

LIMIT = 1200                                          # PaperCept abstract field, characters including spaces

paper = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]).resolve()
macros = {}
for nf in (paper.parent / "paper/generated/numbers.tex", paper / "generated/numbers_ral.tex"):
    for name, value in re.findall(r"\\newcommand\{\\([A-Za-z]+)\}\{(.*)\}\s*$", nf.read_text(), re.M):
        macros[name] = value

tex = (paper / "sections/abstract.tex").read_text()
body = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex, re.S).group(1)
body = "\n".join(re.sub(r"(?<!\\)%.*", "", line) for line in body.splitlines())    # comments


def expand(s):
    s = s.replace(r"\pifive{}", "π0.5").replace(r"\pifive", "π0.5")
    for _ in range(3):                                # macro values may hold other macros or $-$
        s = re.sub(r"\\([A-Za-z]+)(\{\})?", lambda m: macros.get(m.group(1), m.group(0)), s)
    s = s.replace("$-$", "−").replace(r"$\pm$", "±").replace(r"\%", "%").replace("~", " ")
    s = s.replace("--", "–")
    return re.sub(r"\s+", " ", s).strip()


text = expand(body)
problems = [p for p in (r"\\", r"\$", r"[{}]", r"<[^>]+>", r"&[a-z]+;") if re.search(p, text)]
words = len(text.split())
chars = len(text)
(paper / "generated/abstract_papercept.txt").write_text(text + "\n")
print(text)
print(f"\nabstract: {words} words, {chars} characters including spaces (limit {LIMIT})")
for p in problems:
    print(f"not plain text: pattern {p} found")
if chars > LIMIT:
    print(f"too long by {chars - LIMIT} characters")
sys.exit(1 if problems or chars > LIMIT else 0)
