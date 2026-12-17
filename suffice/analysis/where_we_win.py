#!/usr/bin/env python3
"""
analysis/where_we_win.py — characterise WHICH fault classes the controller aims at
well, and which it does not. This is RQ5 in research-docs/submission-plan.md, and it is the question the
paper can answer honestly even where the headline comparison is a tie.

Compares like with like: every policy is represented by its variant closest to a
common byte budget, so a family is not "won" by outspending.

Groups families by MECHANISM rather than by name, because the pattern is mechanistic:
what the fault does to the kernel determines whether a per-container surprise model
can see it. The grouping is declared here, before looking at the numbers.
"""
from __future__ import annotations

import argparse
import collections
import csv

import numpy as np

# Mechanism groups, declared from the fault catalogue -- NOT fitted to the results.
MECHANISM = {
    # one container's socket/latency behaviour changes
    "net / dependency": ["anomaly_net", "svc_net", "dns_delay", "nagle_delayed_ack",
                         "dependency_outage", "conn_pool_exhaustion", "error_storm",
                         "slow_db", "queue_backlog"],
    # a cgroup limit bites one service
    "per-service limit": ["svc_cpu_cap", "svc_mem_cap"],
    # the whole machine is starved of a resource
    "host resource": ["anomaly_cpu", "anomaly_disk", "anomaly_mem", "noisy_neighbor",
                      "resource_abuse", "data_exfiltration"],
    # threads and processes churn: fork, lock, fd
    "thread / process churn": ["fork_storm", "lock_contention", "deadlock",
                               "priority_inversion", "fd_exhaustion"],
    # application source defects
    "code defect": ["code_event_loop_block", "code_serial_awaits",
                    "code_lock_across_io", "code_n_plus_one",
                    "code_unbounded_cache"],
}
GROUP_OF = {f: g for g, fs in MECHANISM.items() for f in fs}

CANDS = {
    "SUFFICE": "SUFFICE(snap=2s)",
    "LMAT": "LMAT",
    "METRIC": "METRIC_TRIGGER",
    "PERIODIC": "PERIODIC(",
}


def load(paths):
    rows = []
    for i, p in enumerate(paths):
        for r in csv.DictReader(open(p)):
            r["_seed"] = r.get("seed") or str(i)
            for k in ("targeting_efficiency", "byte_fraction",
                      "critical_event_recall", "escalation_recall", "lead_lag_s"):
                try:
                    r[k] = float(r.get(k, "nan"))
                except (TypeError, ValueError):
                    r[k] = float("nan")
            try:
                r["fault_windows"] = float(r.get("fault_windows", 0) or 0)
            except ValueError:
                r["fault_windows"] = 0.0
            rows.append(r)
    return [r for r in rows if r["fault_windows"] > 0]


def mean_over_seeds(rows, metric):
    by = collections.defaultdict(list)
    for r in rows:
        by[r["_seed"]].append(r[metric])
    if not by:
        return float("nan")
    return float(np.mean([np.nanmean(v) for v in by.values()]))


def pick_budget_matched(rows, target):
    """For each candidate family of policies, the variant closest to `target` bytes."""
    pols = {r["policy"] for r in rows}
    chosen = {}
    for name, pref in CANDS.items():
        opts = [p for p in pols if p.startswith(pref)]
        if not opts:
            continue
        chosen[name] = min(opts, key=lambda p: abs(
            mean_over_seeds([r for r in rows if r["policy"] == p], "byte_fraction")
            - target))
    return chosen


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", nargs="+", required=True)
    ap.add_argument("--exclude", nargs="*", default=[],
                    help="family name prefixes to drop, e.g. code_")
    ap.add_argument("--metric", default="targeting_efficiency")
    a = ap.parse_args()
    rows = load(a.results)
    if a.exclude:
        before = len({r["run_id"] for r in rows})
        rows = [r for r in rows
                if not any(r["family"].startswith(x) for x in a.exclude)]
        print(f"excluded {a.exclude}: {before} -> "
              f"{len({r['run_id'] for r in rows})} runs\n")

    target = mean_over_seeds([r for r in rows if r["policy"] == "LMAT"], "byte_fraction")
    chosen = pick_budget_matched(rows, target)
    print(f"common budget {100*target:.1f}% of full bytes; policies used:")
    for n, p in chosen.items():
        b = mean_over_seeds([r for r in rows if r["policy"] == p], "byte_fraction")
        print(f"  {n:<10} {p:<30} at {100*b:.1f}%")

    names = list(chosen)
    # which candidates are genuinely within 5 points of the common budget
    budget_ok = set()
    for n, p_ in chosen.items():
        b = mean_over_seeds([r for r in rows if r["policy"] == p_], "byte_fraction")
        if abs(b - target) < 0.05:
            budget_ok.add(n)
    off = [n for n in chosen if n not in budget_ok]
    if off:
        print(f"\nNOT budget-matched (shown but excluded from the verdict): {off}")
    print(f"\n=== BY MECHANISM ({a.metric}) ===")
    print(f"{'mechanism':<24}{'fams':>5}" + "".join(f"{n:>10}" for n in names)
          + "   ours vs best other")
    print("-" * (29 + 10 * len(names) + 22))

    order = []
    for g in MECHANISM:
        fams = {r["family"] for r in rows if GROUP_OF.get(r["family"]) == g}
        if not fams:
            continue
        vals = {}
        for n in names:
            sel = [r for r in rows
                   if r["policy"] == chosen[n] and GROUP_OF.get(r["family"]) == g]
            vals[n] = mean_over_seeds(sel, a.metric)
        # Compare only against policies actually AT the common budget. The metric
        # trigger has no variant below ~77% of bytes -- that is a structural property
        # of a global on/off switch, reported separately rather than folded into a
        # comparison it would win on spend alone.
        matched = [n for n in names if n != "SUFFICE" and n in budget_ok]
        others = [vals[n] for n in matched if vals[n] == vals[n]]
        delta = vals.get("SUFFICE", float("nan")) - (max(others) if others else float("nan"))
        order.append((delta, g, len(fams), vals))

    for delta, g, nf, vals in sorted(order, reverse=True):
        cells = "".join(f"{100*vals[n]:>10.1f}" if vals[n] == vals[n] else f"{'-':>10}"
                        for n in names)
        d_pts = 100 * delta          # percentage points, not a fraction
        verdict = "WIN" if d_pts > 2 else ("tie" if d_pts > -2 else "LOSE")
        print(f"{g:<24}{nf:>5}{cells}   {100*delta:>+8.1f}  {verdict}")

    # per family inside each group, so the claim is checkable
    print(f"\n=== PER FAMILY, grouped ({a.metric}) ===")
    for _, g, _, _ in sorted(order, reverse=True):
        print(f"\n{g}")
        fams = sorted({r["family"] for r in rows if GROUP_OF.get(r["family"]) == g})
        for f in fams:
            vals = {}
            for n in names:
                sel = [r for r in rows if r["policy"] == chosen[n] and r["family"] == f]
                vals[n] = mean_over_seeds(sel, a.metric)
            matched = [n for n in names if n != "SUFFICE" and n in budget_ok]
            others = [vals[n] for n in matched if vals[n] == vals[n]]
            d = 100 * (vals.get("SUFFICE", float("nan"))
                       - (max(others) if others else float("nan")))
            cells = "".join(f"{100*vals[n]:>10.1f}" if vals[n] == vals[n] else f"{'-':>10}"
                            for n in names)
            mark = "  <<" if d > 2 else ("  >>" if d < -2 else "")
            print(f"  {f:<28}{cells}{mark}")

    unmapped = {r["family"] for r in rows if r["family"] not in GROUP_OF}
    if unmapped:
        print(f"\nnot in any mechanism group (check): {sorted(unmapped)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
