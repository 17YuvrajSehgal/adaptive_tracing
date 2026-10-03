#!/usr/bin/env python3
"""Audit every cell of every table and figure label against recomputed data.

The tables are generated, so in principle they cannot drift -- but "generated" only
means they match whatever the generator computed, which is the thing being checked.
This re-derives each cell independently of make_tables.py and compares.
"""
import csv
import glob
import json
import pathlib
import re
import sys

import numpy as np

ROOT = pathlib.Path(r"C:/workplace/adaptive_tracing")
sys.path.insert(0, str(ROOT / "suffice"))
from analysis.final_tables import load, per_seed  # noqa: E402

HERE = pathlib.Path(__file__).parent
RES = ROOT / "artifacts" / "results"
bad = 0


def rows(app):
    r = load([str(RES / f"final-{app}-s{s}.csv") for s in (0, 1, 2)])
    return [x for x in r if not x["family"].startswith("code_")]


def chk(label, claimed, got):
    global bad
    ok = abs(claimed - got) <= 0.051
    if not ok:
        bad += 1
    print(f"  {'OK ' if ok else '>>>'} {label:<44} table {claimed:6.1f}   recomputed {got:6.1f}")


# ---------------------------------------------------------------- headline
print("=" * 78)
print("tab_headline.tex -- every cell, both applications")
print("=" * 78)
ROW2POL = {
    "Sensing tier only": "ALWAYS_S1_sched_full",
    "Periodic sampling": "PERIODIC(0.25)",
    "Random sampling": "RANDOM(0.1)",
    "$K{=}0$": "SUFFICE(snap=0s)",
    "$K{=}2$": "SUFFICE(snap=2s)+base0.05",
    "Prior model-based": "LMAT",
    "Metric-triggered": "METRIC_TRIGGER(a=0.01)",
    "Full fidelity": "ALWAYS_L3",
    "base": "ORACLE+base0.05",
    "(bound)": "ORACLE",
}
METS = ["byte_fraction", "critical_event_recall", "targeting_efficiency", "_ok"]
data = {a: rows(a) for a in ("ss", "tt")}

for line in (HERE / "tables" / "tab_headline.tex").read_text(encoding="utf-8").splitlines():
    if "tiny$\\pm$" not in line:
        continue
    label = line.split("&")[0].strip().replace("\\addlinespace ", "")
    pol = next((p for k, p in ROW2POL.items() if k in label), None)
    if pol is None:
        print(f"  ??? unmatched row: {label}")
        bad += 1
        continue
    cells = [c.strip() for c in line.split("&")[1:]]
    vals = []
    for c in cells:
        m = re.search(r"(\d+\.\d+)", c.replace("\\textbf{", ""))
        vals.append(float(m.group(1)) if m else None)
    for i, v in enumerate(vals):
        app = "ss" if i < 4 else "tt"
        met = METS[i % 4]
        got = per_seed(data[app], pol, met)[0] * 100
        if v is None:
            if got == got:
                print(f"  >>> {label} {app} {met}: table '--' but value exists {got:.1f}")
                bad += 1
            continue
        chk(f"{label[:22]:<22} {app} {met[:12]}", v, got)

# ---------------------------------------------------------------- dataset
print()
print("=" * 78)
print("tab_dataset.tex -- family counts")
print("=" * 78)
v = [r for r in csv.DictReader(open(RES / "verdicts.csv"))
     if not r["family"].startswith("code_")]
cnt = {}
for r in v:
    cnt[(r["app"], r["family"].split("_mysql")[0])] = cnt.get(
        (r["app"], r["family"].split("_mysql")[0]), 0) + 1
txt = (HERE / "tables" / "tab_dataset.tex").read_text(encoding="utf-8")
tot_ss = tot_tt = 0
for line in txt.splitlines():
    if "&" not in line or "textbf{Mechanism}" in line:
        continue
    parts = [p.strip() for p in line.split("&")]
    if len(parts) == 4 and parts[2].rstrip("\\ ").isdigit():
        ss_, tt_ = int(parts[2]), int(parts[3].rstrip("\\ "))
        if "Total" not in parts[0]:
            tot_ss += ss_
            tot_tt += tt_
print(f"  group rows sum to  SS={tot_ss}  TT={tot_tt}")
real_ss = sum(n for (a, _), n in cnt.items() if a == "sockshop")
real_tt = sum(n for (a, _), n in cnt.items() if a == "trainticket")
chk("dataset total SS", tot_ss, real_ss)
chk("dataset total TT", tot_tt, real_tt)
m = re.search(r"(\d+) incidents across", txt)
if m:
    chk("caption incident total", int(m.group(1)), real_ss + real_tt)

# ---------------------------------------------------------------- contrast
print()
print("=" * 78)
print("tab_contrast.tex -- front end during a CPU fault")
print("=" * 78)
sys.path.insert(0, str(ROOT / "suffice" / "analysis"))
from representation import _run_stats  # noqa: E402
acc = {"base": [], "fault": []}
for f in sorted(glob.glob(str(ROOT / "artifacts/extracted/v3-sockshop/anomaly_cpu_aggressive*.npz"))):
    r = _run_stats(f, "front-end")
    if r:
        acc["base"].append(r["base"])
        acc["fault"].append(r["fault"])
print(f"  runs averaged: {len(acc['base'])}")
tc = (HERE / "tables" / "tab_contrast.tex").read_text(encoding="utf-8")
for key, pat in (("events", r"events recorded & (\d+) & (\d+)"),
                 ("sys", r"system calls made & (\d+) & (\d+)"),
                 ("wait_us", r"waiting for a CPU.*?& (\d+) & (\d+)"),
                 ("invol", r"pushed off a CPU & (\d+) & (\d+)")):
    m = re.search(pat, tc)
    if not m:
        print(f"  ??? could not parse row {key}")
        bad += 1
        continue
    b = float(np.mean([x[key] for x in acc["base"]]))
    f_ = float(np.mean([x[key] for x in acc["fault"]]))
    chk(f"contrast {key} baseline", float(m.group(1)), round(b))
    chk(f"contrast {key} fault", float(m.group(2)), round(f_))

# ---------------------------------------------------------------- figure 4
print()
print("=" * 78)
print("fig4_timeline -- the two byte labels")
print("=" * 78)
for run, claimed in (("slow_db_aggressive_steady_r2", 56),
                     ("fork_storm_aggressive_steady_r5", 31)):
    p = HERE / "figures" / "timeline" / f"{run}__SUFFICE(snap=2s).csv"
    rs = list(csv.DictReader(open(p)))
    got = 100 * sum(float(r["bytes_mb"]) for r in rs) / sum(
        float(r["bytes_full_mb"]) for r in rs)
    chk(f"{run[:28]} % of full", claimed, round(got))

print()
print("=" * 78)
print(f"{'ALL TABLE AND FIGURE VALUES VERIFIED' if not bad else str(bad) + ' MISMATCH(ES)'}")
print("=" * 78)
sys.exit(1 if bad else 0)
