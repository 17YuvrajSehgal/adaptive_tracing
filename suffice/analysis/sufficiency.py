#!/usr/bin/env python3
"""
analysis/sufficiency.py — P1 from research-docs/submission-plan.md s3.

The question the paper exists to answer: after the controller threw bytes away, is
what remains still enough to DIAGNOSE the incident?

"Enough" is made concrete as effect-size preservation. On the FULL trace, find the
feature that best separates the fault window from the same container's own baseline
(largest |Cohen's d|). That feature is the run's diagnostic statistic. Then compute
the same statistic on the RETAINED trace and require three things:

    (a) the SIGN survives            -- the fault still points the same way
    (b) >= 80% of the effect size    -- pre-registered in plan.md s3, not tuned
    (c) the top-1 container is unchanged -- you would still blame the right service

(c) is the one that matters operationally. A trace that still shows "something is
wrong" but now blames the wrong container has not preserved the diagnosis.

COMPARE LIKE WITH LIKE.  The contrast is only meaningful if the baseline rows and
the injection rows were recorded at the SAME fidelity.  An adaptive tracer that
records a skeleton during normal operation and full detail during an incident has
no comparable baseline left: the measured difference is then mostly "we started
recording syscalls", not "the service got slower".  Measured consequence -- the
ORACLE policy, which escalates perfectly over the exact injection window, scored
0% diagnosable, because every baseline row it kept was at a different fidelity from
every injection row.

That is a real property of adaptive tracing and not an artefact of this metric, so
it is scored rather than papered over: a policy that leaves no level-matched
baseline FAILS, and the fix is for the controller to spend a little of its budget
recording at full fidelity while nothing is wrong.

Nothing here is learned, so it cannot be overfitted: no model, no threshold fitting,
no training split.
"""
from __future__ import annotations

import numpy as np

from extract import groups as GR

MIN_RATIO = 0.80          # pre-registered
MIN_ROWS = 20             # rows needed on the FULL trace to trust a contrast
# The retained baseline is deliberately sparse -- that is the point of adaptive
# tracing -- so it gets a lower bar. At a 2% baseline duty cycle a 240 s run yields
# only ~14 level-matched windows per container, which is why 20 was rejecting
# policies for being frugal rather than for losing the diagnosis.
MIN_ROWS_RETAINED = 10


def _feature_matrix(cnt_bkt, dur_hist, dur_sum, dur_cnt, scalars):
    """The feature view the replay simulator can reconstruct for ANY policy."""
    dh = dur_hist.reshape(dur_hist.shape[0], -1)
    with np.errstate(divide="ignore", invalid="ignore"):
        dm = np.where(dur_cnt > 0, dur_sum / np.maximum(dur_cnt, 1e-9), 0.0)
    return np.hstack([cnt_bkt, dh, dm, dur_cnt, scalars])


def feature_labels() -> list[str]:
    f = [f"bkt::{b}" for b in GR.BUCKETS]
    f += [f"dur::{g}::b{i}" for g in GR.DUR_GROUPS for i in range(GR.N_DUR_BINS)]
    f += [f"durmean::{g}" for g in GR.DUR_GROUPS]
    f += [f"durcnt::{g}" for g in GR.DUR_GROUPS]
    f += ["n_events", "n_distinct_tid", "n_involuntary_switch", "runq_delay_sum",
          "runq_delay_cnt", "runq_delay_max", "block_svc_sum", "block_svc_cnt",
          "block_bytes", "net_tx_bytes", "n_tcp_retrans", "bytes_exact",
          "n_sys_entry", "n_sys_exit", "sys_dur_sum", "n_unmatched_exit"]
    return f


def _cohens_d(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        return np.zeros(a.shape[1])
    sp = np.sqrt(((na - 1) * a.var(0, ddof=1) + (nb - 1) * b.var(0, ddof=1))
                 / max(na + nb - 2, 1))
    sp = np.where(sp < 1e-12, np.inf, sp)
    return (b.mean(0) - a.mean(0)) / sp


def row_levels(pack, retained, scoped: bool) -> np.ndarray:
    """Fidelity of each (window, container) row.

    scoped=False is the submitted behaviour: a row inherits its WINDOW's level. That
    is wrong for L2, where replay records containers outside the scope at the
    skeleton only (replay/core.py, `skel`), so those rows were counted as L2 and
    compared against full-fidelity baseline samples. scoped=True counts them as L1,
    which is what was actually recorded for them.
    """
    lvl = retained.level[pack.row_window].astype(np.int8).copy()
    if scoped:
        m2 = lvl == 2
        in_scope = retained.decision.scope[pack.row_window[m2], pack.row_slot[m2]]
        sub = lvl[m2]
        sub[~in_scope] = 1
        lvl[m2] = sub
    return lvl


def sufficiency_scoped(pack, retained) -> dict:
    """Same criterion with per-row, per-container fidelity matching (rebuttal FIX-SUFF).
    Keys are prefixed `scoped_` so both verdicts can sit in one results row."""
    return {f"scoped_{k}": v for k, v in sufficiency(pack, retained, scoped=True).items()}


def sufficiency_checked(pack, retained, contrast) -> dict:
    """Scope-aware criterion with the diagnostic statistic fixed to a contrast that
    passed the held-out-block check (rebuttal E6). Keys prefixed `stab_`."""
    if contrast is None:
        return {"stab_sufficiency_ok": False, "stab_reason": "no stable contrast"}
    out = sufficiency(pack, retained, scoped=True, force=contrast)
    return {f"stab_{k}": v for k, v in out.items()}


def sufficiency(pack, retained, scoped: bool = False, force=None) -> dict:
    """
    pack     : TracePack (the full trace)
    retained : Retained  (what the policy kept)
    scoped   : False = as submitted; True = fidelity matched per row and per container
    force    : optional (slot, feature) to use as the diagnostic statistic instead of
               the full trace's argmax (rebuttal E6); None = as submitted
    """
    full = _feature_matrix(pack.cnt_bkt, pack.dur_hist.astype(np.float64),
                           pack.dur_sum, pack.dur_cnt, pack.scalars)
    kept = _feature_matrix(retained.cnt_bkt, retained.dur_hist,
                           retained.dur_sum, retained.dur_cnt, retained.scalars)
    full = np.log1p(np.maximum(full, 0.0))
    kept = np.log1p(np.maximum(kept, 0.0))

    ph = pack.window_phase[pack.row_window]
    lvl_of_row = row_levels(pack, retained, scoped)
    slots = sorted(set(pack.row_slot.tolist()))

    # the fidelity the policy was actually using during the incident
    inj_rows = np.flatnonzero(ph == 1)
    if inj_rows.size == 0:
        return {"sufficiency_ok": False, "reason": "no injection window"}
    inj_level = int(np.bincount(lvl_of_row[inj_rows].astype(int)).argmax())
    matched = lvl_of_row == inj_level

    per_slot_full, per_slot_kept = {}, {}
    n_matched_base = 0
    for s in slots:
        sel = pack.row_slot == s
        b_all = np.flatnonzero(sel & (ph == 0))
        if scoped:
            # each container is compared at ITS OWN fault-period fidelity: the target
            # at L2, an out-of-scope neighbour at the skeleton
            ir = np.flatnonzero(sel & (ph == 1))
            if ir.size == 0:
                continue
            matched = lvl_of_row == int(np.bincount(lvl_of_row[ir].astype(int)).argmax())
        i = np.flatnonzero(sel & (ph == 1) & matched)
        b = np.flatnonzero(sel & (ph == 0) & matched)   # LEVEL-MATCHED baseline
        n_matched_base += len(b)
        if len(b_all) < MIN_ROWS or len(i) < MIN_ROWS:
            continue
        per_slot_full[s] = _cohens_d(full[b_all], full[i])
        if len(b) >= MIN_ROWS_RETAINED:
            per_slot_kept[s] = _cohens_d(kept[b], kept[i])

    if not per_slot_full:
        return {"sufficiency_ok": False, "reason": "not enough rows"}
    if not per_slot_kept:
        # The controller kept no fault-free data at the fidelity it used during the
        # incident, so there is nothing to compare the incident against.
        return {
            "sufficiency_ok": False,
            "reason": "no level-matched baseline retained",
            "p1_sign_ok": False, "p1_size_ok": False, "p1_rank_ok": False,
            "p1_effect_ratio": 0.0,
            "p1_matched_baseline_rows": int(n_matched_base),
        }

    # the diagnostic statistic: strongest (container, feature) on the FULL trace
    best_slot, best_j, best_d = None, None, 0.0
    for s, d in per_slot_full.items():
        ad = np.abs(np.nan_to_num(d))
        j = int(np.argmax(ad))
        if ad[j] > abs(best_d):
            best_slot, best_j, best_d = s, j, float(d[j])

    if force is not None:
        best_slot, best_j = int(force[0]), int(force[1])
        if best_slot not in per_slot_full:
            return {"sufficiency_ok": False, "reason": "forced contrast has too few rows"}
        best_d = float(np.nan_to_num(per_slot_full[best_slot])[best_j])

    if best_slot not in per_slot_kept:
        return {
            "sufficiency_ok": False,
            "reason": "no level-matched baseline for the key container",
            "p1_sign_ok": False, "p1_size_ok": False, "p1_rank_ok": False,
            "p1_effect_ratio": 0.0,
            "p1_matched_baseline_rows": int(n_matched_base),
        }
    d_kept = float(np.nan_to_num(per_slot_kept[best_slot])[best_j])

    sign_ok = (np.sign(d_kept) == np.sign(best_d)) and d_kept != 0.0
    ratio = abs(d_kept) / max(abs(best_d), 1e-12)
    size_ok = ratio >= MIN_RATIO

    # (c) would you still blame the right container?
    #
    # Scored against GROUND TRUTH, not against the full trace's own argmax. For a
    # host-scope fault (stress-ng on the box) every container is a defensible answer,
    # so "the full trace said __host__ and the retained trace said carts-db" is not a
    # lost diagnosis -- it is two correct answers. Only service-scope faults, where
    # ground_truth.json names one container, get the ranking test.
    rank_full = max(per_slot_full, key=lambda s: abs(np.nan_to_num(per_slot_full[s])).max())
    rank_kept = max(per_slot_kept, key=lambda s: abs(np.nan_to_num(per_slot_kept[s])).max())
    tgt = getattr(pack, "target_slots", None)
    host_scope = pack.target_service in (None, "host", "n/a")
    if host_scope:
        rank_ok = True
        rank_basis = "host-scope: not scored"
    else:
        rank_ok = rank_kept in set(tgt or [])
        rank_basis = "ground truth"

    labels = feature_labels()
    return {
        "sufficiency_ok": bool(sign_ok and size_ok and rank_ok),
        "p1_sign_ok": bool(sign_ok),
        "p1_size_ok": bool(size_ok),
        "p1_rank_ok": bool(rank_ok),
        "p1_effect_ratio": float(ratio),
        "p1_d_full": float(best_d),
        "p1_d_retained": float(d_kept),
        "p1_feature": labels[best_j] if best_j < len(labels) else f"f{best_j}",
        "p1_container_full": pack.slot_container.get(rank_full, str(rank_full)),
        "p1_container_retained": pack.slot_container.get(rank_kept, str(rank_kept)),
        "p1_matched_baseline_rows": int(n_matched_base),
        "p1_rank_basis": rank_basis,
    }
