#!/usr/bin/env python3
"""
analysis/rq2.py — RQ2: does a kernel-level controller aim at faults that a
metrics-triggered one cannot see?

THE SUBSET IS PRE-REGISTERED, NOT CHOSEN BY US. Every fault in this dataset was
verified at collection time against a *metric* target declared in advance, and the
verdict is stored per run in `verification.json`:

    confirmed            the fault moved its pre-registered metric
    no_metric_signature  the fault is present and was MEASURED to leave metrics flat
    borderline           right direction, magnitude below threshold
    unconfirmed          the metric check did not fire

The last three are, by the dataset's own measurement, the runs where a metrics-driven
tracer has nothing to trigger on. Splitting on a label the dataset authors assigned
before we existed is the strongest form of this test available: we cannot have picked
the subset to flatter ourselves.

The claim under test is NOT "we detect more anomalies". It is that the two sensing
substrates fail on *different* runs, so a kernel-level controller keeps aiming where a
metric-level one goes blind.

Usage:
    python analysis/rq2.py --verdicts verdicts.csv --results final-ss-s*.csv
"""
from __future__ import annotations

import argparse
import collections
import csv

import numpy as np

BLIND = ("no_metric_signature", "borderline", "unconfirmed")
OURS = "SUFFICE(snap=2s)+base0.05"
METRIC = "METRIC_TRIGGER(a=0.01)"
LMAT = "LMAT"


def load_results(paths):
    rows = []
    for i, p in enumerate(paths):
        for r in csv.DictReader(open(p)):
            r["_seed"] = r.get("seed") or str(i)
            for k in ("targeting_efficiency", "byte_fraction",
                      "critical_event_recall", "escalation_recall",
                      "lead_lag_s", "fault_windows"):
                try:
                    r[k] = float(r.get(k, "nan"))
                except (TypeError, ValueError):
                    r[k] = float("nan")
            rows.append(r)
    return rows


def group(rows, verdict_of, policy, metric):
    """-> {group: (mean over seeds, std over seeds, n runs)}"""
    per_seed = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        if r["policy"] != policy or not (r["fault_windows"] > 0):
            continue
        v = verdict_of.get(r["run_id"])
        if v is None:
            continue
        g = "metric-blind" if v in BLIND else "metric-visible"
        per_seed[g][r["_seed"]].append(r[metric])
    out = {}
    for g, seeds in per_seed.items():
        means = [float(np.nanmean(v)) for v in seeds.values() if v]
        n = max(len(v) for v in seeds.values())
        out[g] = (float(np.mean(means)), float(np.std(means)), n)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verdicts", required=True)
    ap.add_argument("--results", nargs="+", required=True)
    a = ap.parse_args()

    vr = list(csv.DictReader(open(a.verdicts)))
    verdict_of = {r["run_id"]: r["verdict"] for r in vr if r["verdict"]}
    rows = load_results(a.results)

    seen = {r["run_id"] for r in rows if r["fault_windows"] > 0}
    blind = {k for k, v in verdict_of.items() if v in BLIND and k in seen}
    vis = {k for k, v in verdict_of.items() if v not in BLIND and k in seen}
    print(f"held-out fault runs scored: {len(seen)}")
    print(f"  metric-VISIBLE  (verdict confirmed)        {len(vis)}")
    print(f"  metric-BLIND    (no_metric_signature /     {len(blind)}")
    print(f"                   borderline / unconfirmed)")
    bf = collections.Counter(r["family"] for r in rows
                             if r["run_id"] in blind and r["policy"] == OURS)
    print(f"  blind families: {dict(bf)}")
    if not blind:
        print("\nNo metric-blind runs in this split -- nothing to test.")
        return 0

    for metric, label, hi in (("targeting_efficiency", "targeting %", True),
                              ("escalation_recall", "escalation recall", True),
                              ("critical_event_recall", "fault events kept %", True)):
        print(f"\n=== {label} ===")
        print(f"{'policy':<28}{'metric-VISIBLE':>20}{'metric-BLIND':>20}{'gap':>10}")
        print("-" * 80)
        for pol in (OURS, LMAT, METRIC):
            g = group(rows, verdict_of, pol, metric)
            v = g.get("metric-visible", (float("nan"),) * 3)
            b = g.get("metric-blind", (float("nan"),) * 3)
            gap = b[0] - v[0]
            print(f"{pol:<28}{100*v[0]:>13.1f}+/-{100*v[1]:<4.1f}"
                  f"{100*b[0]:>13.1f}+/-{100*b[1]:<4.1f}{100*gap:>+10.1f}")

    # the headline contrast: ours minus metric-trigger, on each subset
    print("\n=== THE RQ2 CONTRAST: ours minus metric-trigger ===")
    print(f"{'measure':<26}{'on metric-VISIBLE':>20}{'on metric-BLIND':>20}")
    print("-" * 68)
    for metric, label in (("targeting_efficiency", "targeting %"),
                          ("escalation_recall", "escalation recall"),
                          ("critical_event_recall", "fault events kept %")):
        go = group(rows, verdict_of, OURS, metric)
        gm = group(rows, verdict_of, METRIC, metric)
        dv = go.get("metric-visible", (np.nan,))[0] - gm.get("metric-visible", (np.nan,))[0]
        db = go.get("metric-blind", (np.nan,))[0] - gm.get("metric-blind", (np.nan,))[0]
        print(f"{label:<26}{100*dv:>+20.1f}{100*db:>+20.1f}")
    print("\nA larger positive number in the BLIND column is the RQ2 result: the")
    print("kernel-level controller keeps aiming where the metric pipeline has no signal.")

    # cost, for context
    print("\n=== byte cost on each subset (context) ===")
    print(f"{'policy':<28}{'metric-VISIBLE':>18}{'metric-BLIND':>18}")
    print("-" * 66)
    for pol in (OURS, LMAT, METRIC):
        g = group(rows, verdict_of, pol, "byte_fraction")
        print(f"{pol:<28}{100*g.get('metric-visible',(np.nan,))[0]:>18.1f}"
              f"{100*g.get('metric-blind',(np.nan,))[0]:>18.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
