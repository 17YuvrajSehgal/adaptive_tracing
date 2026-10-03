#!/usr/bin/env python3
"""
analysis/control.py — did the controller spend its bytes where the fault was?

This is the paper's actual claim, and it is NOT an anomaly-detection claim.  The
question is whether a tracer can decide, on its own and in real time, to record more
when something is happening and less when nothing is.  Detection quality matters only
insofar as it drives that decision.

So the measures here are about TARGETING, not about classification:

    targeting_efficiency   of every byte you spent above the always-on floor, what
                           fraction landed inside the fault window?  A tracer that
                           records everything spends in proportion to time, so its
                           ceiling is just the fault's share of the run (~50% here).
                           Anything above that is the controller earning its keep.

    coverage               what fraction of the fault window did you record at raised
                           fidelity?  The other half of the trade.

    waste_ratio            bytes spent outside the fault window, per byte spent
                           inside.  The number an operator feels.

    escalation_precision   of the windows you escalated, what fraction were faulty
    escalation_recall      of the faulty windows, what fraction did you escalate

    lead_lag               when did the escalation start, relative to the fault?
                           Negative means the retroactive snapshot reached back
                           BEFORE the fault began, which is the point of SNAP(K).

`level_timeline` returns the per-window fidelity and byte series so the behaviour can
be drawn rather than only tabulated -- the figure that shows the controller following
the incident is worth more than any single number.
"""
from __future__ import annotations

import numpy as np

from replay.core import L1, L2, WINDOWS_PER_S


def control_metrics(pack, retained) -> dict:
    ph = pack.window_phase
    inj = ph == 1
    n = len(ph)
    if not inj.any():
        # a fault-free `normal` run: nothing to target, but the columns must still
        # exist or every downstream groupby breaks on a missing key
        return {
            "targeting_efficiency": float("nan"), "coverage_bytes": float("nan"),
            "waste_ratio": float("nan"), "escalation_precision": float("nan"),
            "escalation_recall": float("nan"), "escalated_windows": 0,
            "fault_windows": 0, "lead_lag_s": float("nan"),
            "snap_windows_in_fault": 0, "bytes_above_floor_mb": 0.0,
            "floor_bytes_mb": 0.0,
        }

    # bytes per window under this policy
    bw = np.bincount(pack.row_window, weights=retained.bytes_bkt.sum(1),
                     minlength=n)
    # the always-on floor: what this policy would have cost with no escalation at all
    floor = np.bincount(pack.row_window,
                        weights=pack.bytes_tier[retained.decision.tier].sum(1),
                        minlength=n)
    extra = np.maximum(bw - floor, 0.0)

    extra_in = float(extra[inj].sum())
    extra_tot = float(extra.sum())
    targeting = extra_in / extra_tot if extra_tot > 1e-9 else float("nan")

    full_in = float(pack.bytes_per_window[inj].sum())
    coverage_bytes = extra_in / full_in if full_in > 1e-9 else float("nan")

    esc = retained.level >= L2
    sched = retained.decision.extra.get("scheduled")
    if sched is not None:
        esc = esc & ~np.asarray(sched, dtype=bool)
    # A policy that is escalated essentially all the time is not deciding anything,
    # so "when did it react" has no meaning for it.
    always_on = float(esc[~inj].mean()) > 0.9 if (~inj).any() else False

    tp = int((esc & inj).sum())
    fp = int((esc & ~inj).sum())
    fn = int((~esc & inj).sum())
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)

    first_inj = int(np.flatnonzero(inj)[0])
    if always_on:
        lead_lag = float("nan")
    else:
        cand = np.flatnonzero(esc)
        cand = cand[cand >= first_inj - 100]        # ignore unrelated earlier firing
        lead_lag = ((int(cand[0]) - first_inj) / WINDOWS_PER_S
                    if cand.size else float("inf"))

    # how much of the raised-fidelity time was reached retroactively
    snap = retained.snap_windows
    snap_in = int((snap & inj).sum())

    return {
        "targeting_efficiency": targeting,
        "coverage_bytes": coverage_bytes,
        # undefined, not astronomical, when the controller spent nothing on the fault
        "waste_ratio": ((extra_tot - extra_in) / extra_in
                        if extra_in > 1e-6 * max(extra_tot, 1.0) else float("nan")),
        "escalation_precision": prec,
        "escalation_recall": rec,
        "escalated_windows": int(esc.sum()),
        "fault_windows": int(inj.sum()),
        "lead_lag_s": lead_lag,
        "snap_windows_in_fault": snap_in,
        "bytes_above_floor_mb": extra_tot / 1e6,
        "floor_bytes_mb": float(floor.sum()) / 1e6,
    }


def level_timeline(pack, retained) -> dict:
    """Per-window series for the behaviour figure."""
    n = pack.n_windows
    bw = np.bincount(pack.row_window, weights=retained.bytes_bkt.sum(1), minlength=n)
    full = pack.bytes_per_window
    return {
        "t_s": np.arange(n) / WINDOWS_PER_S,
        "level": retained.level,
        "phase": pack.window_phase,
        "bytes_mb": bw / 1e6,
        "bytes_full_mb": full / 1e6,
        "snap": retained.snap_windows,
        "n_scoped": retained.decision.scope.sum(axis=1) if retained.decision.scope.ndim == 2
        else np.zeros(n),
    }
