#!/usr/bin/env python3
"""Summarise the historical-reference experiment.

Reports, for the four policies the comparison turns on, diagnosability under the two
criteria: the healthy half taken from the incident's own run (as in the paper), and
taken from a fold-disjoint historical reference.

Mean within a seed first, then mean across seeds -- the same aggregation as every other
number in the paper, so the two columns are directly comparable.

Usage:
    python analysis/hist_table.py ../artifacts/results/hist-*.csv
"""
from __future__ import annotations

import collections
import csv
import pathlib
import sys

import numpy as np

POLICIES = [
    ("ORACLE", r"\textsc{Oracle}"),
    ("ORACLE+base0.05", r"\textsc{Oracle} ${+}5\%$"),
    ("SUFFICE(snap=2s)+base0.05", r"\textsc{Suffice}, $K{=}2$\,s"),
    ("ALWAYS_L3", "Full fidelity"),
]


def truthy(v) -> bool:
    return str(v).strip().lower() in ("true", "1")


def load(paths):
    rows = []
    for p in paths:
        app = "ss" if "-ss-" in pathlib.Path(p).name else "tt"
        for r in csv.DictReader(open(p)):
            if r.get("family", "").startswith("code_"):
                continue
            r["_app"] = app
            r["_seed"] = r.get("seed") or pathlib.Path(p).stem[-1]
            rows.append(r)
    return rows


def across_seeds(rows, app, policy, field):
    by = collections.defaultdict(list)
    for r in rows:
        if r["_app"] == app and r["policy"] == policy:
            by[r["_seed"]].append(truthy(r.get(field)))
    vals = [100 * float(np.mean(v)) for v in by.values() if v]
    if not vals:
        return float("nan"), float("nan"), 0
    return float(np.mean(vals)), float(np.std(vals)), len(vals)


def main() -> int:
    paths = sys.argv[1:]
    if not paths:
        sys.exit("usage: hist_table.py <hist-*.csv ...>")
    rows = load(paths)
    seeds = sorted({(r["_app"], r["_seed"]) for r in rows})
    print(f"{len(rows)} rows from {len(paths)} files; folds: {seeds}\n")

    # three criteria: the paper's own-run baseline; history asked to REPRODUCE the
    # same-run target; and history choosing its own target and measuring it (the
    # self-consistent question -- full fidelity must score ~100% here or the
    # criterion is mis-posed).
    FIELDS = [("sufficiency_ok", "own"), ("hist_ok", "repro"), ("self_ok", "self")]
    hdr = f"{'policy':<28}" + "".join(
        f"{'SS ' + lab:>9}" for _, lab in FIELDS) + "  " + "".join(
        f"{'TT ' + lab:>9}" for _, lab in FIELDS)
    print(hdr)
    print("-" * len(hdr))
    for pol, label in POLICIES:
        line = f"{pol:<28}"
        for app in ("ss", "tt"):
            for field, _ in FIELDS:
                m, sd, k = across_seeds(rows, app, pol, field)
                line += f"{m:>9.1f}" if m == m else f"{'--':>9}"
            line += "  "
        print(line)

    print()
    for pol, _ in POLICIES:
        sel = [r for r in rows if r["policy"] == pol
               and r.get("self_same_feature") not in ("", None)]
        if sel:
            same = 100 * np.mean([truthy(r["self_same_feature"]) for r in sel])
            print(f"  {pol:<28} history picks the SAME feature as the same-run "
                  f"baseline in {same:.0f}% of runs")

    # how often was the escalation level the one the reference assumes?
    print()
    for pol, _ in POLICIES:
        lv = [int(r["hist_inj_level"]) for r in rows
              if r["policy"] == pol and r.get("hist_inj_level") not in ("", None)]
        if lv:
            c = collections.Counter(lv)
            print(f"  {pol:<30} escalation levels during injection: {dict(sorted(c.items()))}")

    # reasons the historical criterion failed, which is where the story is
    print()
    bad = collections.Counter(r.get("hist_reason", "") for r in rows
                              if r.get("hist_reason"))
    for k, v in bad.most_common(6):
        print(f"  hist_reason: {k:<48} {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
