#!/usr/bin/env python3
"""
Static checks on the LaTeX that catch the errors we have actually hit.

There is no LaTeX toolchain on this machine, so compilation happens on Overleaf and
the feedback loop is slow. These are the checks that would have caught every error in
the last compile, run locally in under a second.

Written as a FILE, not a shell heredoc: every regex here contains backslashes, and
passing them through bash is what produced the bugs this script exists to find.
"""
from __future__ import annotations

import pathlib
import re
import sys

BS = chr(92)


def check_table(path: pathlib.Path) -> list[str]:
    s = path.read_text(encoding="utf-8")
    bad: list[str] = []

    if s.count("{") != s.count("}"):
        bad.append(f"brace mismatch: {s.count('{')} open, {s.count('}')} close")

    # ROW-LEVEL \textbf{...&...} -- wrapping a whole row makes the & part of the
    # argument, which LaTeX reports as "Extra alignment tab has been changed to \cr"
    # followed by a cascade of unrelated-looking errors.
    for m in re.finditer(re.escape(BS + "textbf{") + r"[^{}]*&", s):
        line = s[: m.start()].count("\n") + 1
        bad.append(f"line {line}: textbf wraps an & (bold cells, not rows)")

    # MATH-ONLY COMMANDS OUTSIDE $...$ -- LaTeX answers "Missing $ inserted" once per
    # occurrence and then cascades into "Extra }" on the following rows, so the first
    # reported line is rarely the broken one.
    stripped = re.sub(r"\$[^$]*\$", "", s)          # drop everything already in math
    for cmd in ("times", "mu", "alpha", "beta", "sigma", "leq", "geq", "pm",
                "approx", "cdot", "ell", "sum", "max", "min"):
        for m in re.finditer(re.escape(BS + cmd) + r"(?![A-Za-z])", stripped):
            line = s[: s.index(BS + cmd, max(0, m.start() - 40))].count("\n") + 1
            bad.append(f"line ~{line}: {BS}{cmd} outside math mode (wrap in $...$)")

    # column count per row vs the tabular spec
    # The spec may contain @{} groups, so [^}]* stops too early. Match balanced
    # braces by scanning instead.
    m = re.search(re.escape(BS + "begin{tabular}") + r"\{", s)
    if m:
        depth, k = 1, m.end()
        while k < len(s) and depth:
            depth += (s[k] == "{") - (s[k] == "}")
            k += 1
        spec_raw = s[m.end(): k - 1]
        # Strip braced arguments first: p{0.30\linewidth} would otherwise contribute
        # the 'l' of '\linewidth' as a column.
        spec = re.sub(r"\{[^{}]*\}", "", spec_raw)
        ncol = sum(1 for c in spec if c in "lrcp")

        # Join logical rows on the terminator -- a p-column cell wraps across
        # physical lines, so a per-line count reports continuations as 1-column rows.
        body_start = s.index("\\midrule") if "\\midrule" in s else 0
        region = s[body_start:]
        for raw in region.split(BS + BS):
            t = " ".join(raw.split())
            if not t or t.startswith("%"):
                continue
            if any(k in t for k in ("multicolumn", "cmidrule", "midrule",
                                    "bottomrule", "toprule", "addlinespace",
                                    "end{tabular}")):
                continue
            n = len(re.findall(r"(?<!" + re.escape(BS) + r")&", t)) + 1
            if n != ncol:
                bad.append(f"{n} columns, spec declares {ncol}  |  {t[:56]}")
    return bad


def check_main(path: pathlib.Path) -> list[str]:
    s = path.read_text(encoding="utf-8")
    bad: list[str] = []

    if chr(13) in s:
        bad.append(f"{s.count(chr(13))} stray carriage returns")

    # \ref / \cite / \label that lost their backslash
    for cmd in ("ref", "cite", "label", "input", "textbf", "emph"):
        for m in re.finditer(r"(?<![A-Za-z" + re.escape(BS) + r"])" + cmd + r"\{", s):
            prev = s[max(0, m.start() - 1): m.start()]
            if prev != BS:
                line = s[: m.start()].count("\n") + 1
                bad.append(f"line {line}: '{cmd}{{' with no backslash")

    # section titles containing \\ confuse hyperref's PDF string
    for m in re.finditer(re.escape(BS + "title{") + r"([^}]*)\}", s, re.S):
        # already wrapped for hyperref is fine -- that IS the fix
        if BS + BS in m.group(1) and "texorpdfstring" not in m.group(1):
            bad.append("title contains a line break; wrap it in "
                       + BS + "texorpdfstring{}{} or hyperref will warn")

    # every \input target must exist
    here = path.parent
    for m in re.finditer(re.escape(BS + "input{") + r"([^}]*)\}", s):
        t = m.group(1)
        if not (here / t).exists() and not (here / (t + ".tex")).exists():
            bad.append(f"missing input: {t}")

    # refs with no matching label. Labels live in main.tex and in every file it
    # inputs -- originally only tables/, which broke the moment figures/ appeared.
    labels = set(re.findall(re.escape(BS + "label{") + r"([^}]*)\}", s))
    for m in re.finditer(re.escape(BS + "input{") + r"([^}]*)\}", s):
        t = m.group(1)
        f = here / t if (here / t).exists() else here / (t + ".tex")
        if f.exists():
            labels |= set(re.findall(re.escape(BS + "label{") + r"([^}]*)\}",
                                     f.read_text(encoding="utf-8")))
    for t in re.findall(re.escape(BS + "ref{") + r"([^}]*)\}", s):
        if t not in labels:
            bad.append(f"ref to undefined label: {t}")
    return bad


def main() -> int:
    here = pathlib.Path(__file__).parent
    total = 0
    for f in sorted((here / "tables").glob("*.tex")):
        bad = check_table(f)
        total += len(bad)
        print(f"{f.name:<24} {'OK' if not bad else str(len(bad)) + ' problem(s)'}")
        for b in bad:
            print(f"    {b}")
    main_tex = here / "main.tex"
    bad = check_main(main_tex)
    total += len(bad)
    print(f"{'main.tex':<24} {'OK' if not bad else str(len(bad)) + ' problem(s)'}")
    for b in bad:
        print(f"    {b}")
    print("\nFAIL" if total else "\nALL CLEAN")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
