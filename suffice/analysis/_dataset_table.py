#!/usr/bin/env python3
"""Replacement body for make_tables.t_dataset.

The old version spent one row per fault family -- 22 rows plus group headers, about
two thirds of a page -- to carry four numbers a reader actually uses: how many
mechanisms, which families, how many incidents on each application. This folds the
family names into their mechanism row and keeps every name.

It also drops the \\emph{Scope} sentence from the caption: the table never had a scope
column, and the scope field in verdicts.csv is per-run, so a per-family scope would
have to be a mode rather than a fact.
"""
import pathlib
import re

BS = chr(92)
p = pathlib.Path(__file__).with_name("make_tables.py")
s = p.read_text(encoding="utf-8")

start = s.index("def t_dataset(out):")
end = s.index('    print("  tab_dataset.tex")') + len('    print("  tab_dataset.tex")\n')

new = '''def t_dataset(out):
    v = [r for r in csv.DictReader(open("../artifacts/results/verdicts.csv"))
         if not r["family"].startswith("code_")]
    cnt = collections.Counter((r["app"], r["family"].split("_mysql")[0]) for r in v)

    def n_for(app, fam):
        return sum(k for (a, f), k in cnt.items()
                   if a == app and f.startswith(fam))

    rows, tot_ss, tot_tt, n_fam = [], 0, 0, 0
    for g, fams in MECHANISM.items():
        present = [(f, n_for("sockshop", f), n_for("trainticket", f)) for f in fams]
        present = [x for x in present if x[1] or x[2]]
        if not present:
            continue
        ss = sum(x[1] for x in present)
        tt = sum(x[2] for x in present)
        tot_ss += ss
        tot_tt += tt
        n_fam += len(present)
        names = ", ".join(r"\\texttt{%s}" % f.replace("_", chr(92) + "_")
                          for f, _, _ in present)
        rows.append((g, names, ss, tt))

    L = [r"\\begin{table}[t]", r"\\centering", r"\\small",
         r"\\caption{\\textbf{Fault families used in the evaluation}, grouped by the",
         rf"mechanism each fault works through. {tot_ss + tot_tt} incidents across",
         rf"{n_fam} families and two applications. The five application-source defect",
         r"families are excluded throughout and are not shown",
         r"(Section~\\ref{sec:dataset}).}",
         r"\\label{tab:dataset}",
         r"\\begin{tabular}{@{}l p{0.50\\linewidth} rr@{}}", r"\\toprule",
         r"\\textbf{Mechanism} & \\textbf{Families} & \\textbf{SS} & \\textbf{TT} \\\\",
         r"\\midrule"]
    for g, names, ss, tt in rows:
        L.append(rf"{g} & {names} & {ss} & {tt} \\\\")
        L.append(r"\\addlinespace[2pt]")
    L += [r"\\midrule",
          rf"\\textbf{{Total}} & \\textbf{{{n_fam} families}} & "
          rf"\\textbf{{{tot_ss}}} & \\textbf{{{tot_tt}}} \\\\",
          r"\\bottomrule", r"\\end{tabular}", r"\\end{table}"]
    (out / "tab_dataset.tex").write_text("\\n".join(L) + "\\n", encoding="utf-8")
    print(f"  tab_dataset.tex  ({n_fam} families, {tot_ss + tot_tt} incidents)")
'''

p.write_text(s[:start] + new + s[end:], encoding="utf-8")
print("t_dataset replaced")
