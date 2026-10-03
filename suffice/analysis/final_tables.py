#!/usr/bin/env python3
"""
analysis/final_tables.py — the paper's tables, from the Step D CSVs.

Takes one or more results CSVs (one per seed) and reports mean +/- std ACROSS SEEDS,
never the best seed. Produces four tables:

  1. headline        every policy: bytes, fault-event recall, targeting, diagnosability
  2. sensing tier    RQ4: what the always-on floor costs and what it buys
  3. SNAP(K)         RQ4: what retroactive capture is worth, and when the ring buffer caps it
  4. linger          D5
  5. per family      BUDGET-MATCHED -- each policy interpolated to a common byte budget,
                     because a baseline that spends 1.4x the bytes should not be allowed
                     to "win" a family on that alone

Usage:
    python analysis/final_tables.py results-s0.csv results-s1.csv results-s2.csv
"""
from __future__ import annotations

import argparse
import collections
import csv
import sys

import numpy as np

NUM = ("byte_fraction", "critical_event_recall", "targeting_efficiency",
       "coverage_bytes", "waste_ratio", "escalation_precision", "escalation_recall",
       "lead_lag_s", "snap_windows", "snap_truncated_by_buffer", "escalations",
       "level_transitions", "fault_windows", "n_windows")


def load(paths):
    rows = []
    for i, p in enumerate(paths):
        for r in csv.DictReader(open(p)):
            r["_seed"] = r.get("seed") or str(i)
            for k in NUM:
                try:
                    r[k] = float(r.get(k, "nan"))
                except (TypeError, ValueError):
                    r[k] = float("nan")
            r["_ok"] = str(r.get("sufficiency_ok", "")).lower() in ("true", "1")
            rows.append(r)
    return rows


def per_seed(rows, policy, metric, agg=np.nanmean):
    """Aggregate within each seed first, then report spread ACROSS seeds."""
    by = collections.defaultdict(list)
    for r in rows:
        if r["policy"] == policy:
            by[r["_seed"]].append(r)
    vals = []
    for s, v in by.items():
        if metric == "_ok":
            vals.append(float(np.mean([x["_ok"] for x in v])))
        else:
            vals.append(float(agg([x[metric] for x in v])))
    return (float(np.mean(vals)), float(np.std(vals)), len(vals)) if vals else (
        float("nan"), float("nan"), 0)


def fmt(m, s, scale=100, w=13):
    if m != m:
        return f"{'-':>{w}}"
    return f"{m*scale:>{max(w-6,4)}.1f}+/-{s*scale:<4.1f}"


def table(rows, policies, title, note=""):
    print(f"\n=== {title} ===")
    if note:
        print(note)
    print(f"{'policy':<26}{'bytes %':>13}{'fault ev %':>13}"
          f"{'targeting %':>13}{'diagnosable %':>15}")
    print("-" * 82)
    for p in policies:
        b = per_seed(rows, p, "byte_fraction")
        c = per_seed(rows, p, "critical_event_recall")
        t = per_seed(rows, p, "targeting_efficiency")
        d = per_seed(rows, p, "_ok")
        if b[2] == 0:
            continue
        print(f"{p:<26}{fmt(*b[:2])}{fmt(*c[:2])}{fmt(*t[:2])}{fmt(*d[:2], w=15)}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", nargs="+", required=True)
    ap.add_argument("--exclude", nargs="*", default=[],
                    help="family name prefixes to drop, e.g. code_")
    a = ap.parse_args()
    paths = a.results
    rows = load(paths)
    if a.exclude:
        before = len({r["run_id"] for r in rows})
        rows = [r for r in rows
                if not any(r["family"].startswith(x) for x in a.exclude)]
        print(f"excluded {a.exclude}: {before} -> "
              f"{len({r['run_id'] for r in rows})} runs")
    seeds = sorted({r["_seed"] for r in rows})
    pols = sorted({r["policy"] for r in rows})
    print(f"seeds: {len(seeds)} {seeds}   policies: {len(pols)}   rows: {len(rows)}")
    print("All figures are mean +/- std ACROSS SEEDS. Never the best seed.")

    head = [p for p in pols if not p.startswith(("SUFFICE@", "SNAP(", "LINGER(",
                                                 "ALWAYS_S0", "ALWAYS_S2", "ALWAYS_S3"))]
    table(rows, sorted(head, key=lambda p: per_seed(rows, p, "byte_fraction")[0]),
          "1. HEADLINE")

    tiers = [p for p in pols if p.startswith("ALWAYS_S")] + \
            [p for p in pols if p.startswith("SUFFICE@")]
    if tiers:
        table(rows, tiers, "2. SENSING TIER (RQ4)",
              "ALWAYS_Sx = the always-on floor alone. SUFFICE@Sx = our controller on "
              "top of\nthat floor. The gap between a pair is what the controller adds.")

    snaps = sorted([p for p in pols if p.startswith("SNAP(")],
                   key=lambda p: float(p[5:-2]))
    if snaps:
        table(rows, snaps, "3. RETROACTIVE SNAPSHOT K (RQ4)",
              "How much of the fault you recover by flushing the ring buffer backwards.")
        print("\n  ring-buffer truncation (how often K was not actually reachable):")
        for p in snaps:
            tr = per_seed(rows, p, "snap_truncated_by_buffer")
            sw = per_seed(rows, p, "snap_windows")
            print(f"    {p:<14} windows flushed {sw[0]:7.1f}   "
                  f"truncated at {tr[0]:5.2f} escalations/run")

    lings = sorted([p for p in pols if p.startswith("LINGER(")],
                   key=lambda p: float(p[7:-2]))
    if lings:
        table(rows, lings, "4. LINGER (D5)",
              "Keep recording after the score falls back. Suppresses oscillation.")
        print("\n  oscillation:")
        for p in lings:
            lt = per_seed(rows, p, "level_transitions")
            es = per_seed(rows, p, "escalations")
            print(f"    {p:<14} escalations {es[0]:6.1f}   level transitions {lt[0]:7.1f}")

    # ---- per family, budget-matched ------------------------------------
    print("\n=== 5. PER FAMILY, BUDGET-MATCHED ===")
    print("Each policy is represented by its variant closest to the common budget, so a")
    print("baseline cannot 'win' a family merely by spending more.")
    cands = {
        "SUFFICE": [p for p in pols if p.startswith("SUFFICE(snap=2s)")],
        "LMAT": ["LMAT"],
        "METRIC": [p for p in pols if p.startswith("METRIC_TRIGGER")],
        "PERIODIC": [p for p in pols if p.startswith("PERIODIC(")],
    }
    target = per_seed(rows, "LMAT", "byte_fraction")[0]
    chosen = {}
    for name, opts in cands.items():
        opts = [o for o in opts if per_seed(rows, o, "byte_fraction")[2]]
        if not opts:
            continue
        chosen[name] = min(opts, key=lambda o: abs(
            per_seed(rows, o, "byte_fraction")[0] - target))
    print(f"\ncommon budget = {100*target:.1f}% of full bytes (LMAT's cost)")
    for n, p in chosen.items():
        print(f"  {n:<10} -> {p:<30} at {100*per_seed(rows,p,'byte_fraction')[0]:.1f}%")

    fam = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        if r["fault_windows"] > 0:
            fam[r["family"]][r["policy"]].append(r)
    names = list(chosen)
    print(f"\n{'family':<24}{'scope':<9}" + "".join(f"{n:>12}" for n in names) + "   winner")
    print("-" * (33 + 12 * len(names) + 10))
    wins = collections.Counter()
    for f in sorted(fam):
        r0 = next(iter(fam[f].values()))[0]
        scope = "host" if r0.get("fault_scope") == "host" else "service"
        vals = {}
        for n in names:
            v = fam[f].get(chosen[n], [])
            vals[n] = float(np.nanmean([x["targeting_efficiency"] for x in v])) if v else float("nan")
        good = {k: x for k, x in vals.items() if x == x}
        best = max(good, key=good.get) if good else "-"
        wins[best] += 1
        cells = "".join(f"{100*vals[n]:>12.1f}" if vals[n] == vals[n] else f"{'-':>12}"
                        for n in names)
        print(f"{f:<24}{scope:<9}{cells}   {best}")
    print()
    for n, c in wins.most_common():
        print(f"  {n:<12} wins {c} families")
    return 0


if __name__ == "__main__":
    sys.exit(main())
