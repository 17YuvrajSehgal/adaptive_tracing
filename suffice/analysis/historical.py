#!/usr/bin/env python3
"""Diagnostic sufficiency against a HISTORICAL healthy reference.

Finding 1 says an adaptive tracer destroys its own point of comparison: it keeps no
fault-free data at the fidelity it escalated to, so there is nothing to contrast the
incident against. That is true *within a run*. An operator, though, usually has healthy
traces from earlier executions of the same system, and those are already at full
fidelity because nothing had triggered an escalation.

So this recomputes the identical criterion -- same statistic, same 80% threshold, same
ground-truth attribution test -- with the healthy half taken from the training and
calibration runs of the same fold rather than from the incident's own run. The
reference is therefore disjoint from the incident being scored, which is what makes it
a fair stand-in for "traces we already had".

Two details decide whether the comparison is honest:

  match by SERVICE, not by slot   Slot indices are per-run; container 3 in one run is
                                  not container 3 in another. Everything is keyed on
                                  the resolved service name.
  fidelity still has to match     A full-fidelity historical reference is only
                                  comparable to injection rows that are themselves at
                                  full fidelity. ORACLE escalates to L2 (scoped), not
                                  L3, which looks like a mismatch and is not: verified
                                  on slow_db_r2, the rows for the container inside the
                                  scope are byte-identical to the full trace, while
                                  other containers are reduced. Scope restricts WHICH
                                  containers are recorded, not what is recorded for
                                  them, so the container carrying the diagnosis is at
                                  full detail either way. The escalation level is
                                  recorded per run so the assumption stays visible.

Memory: Cohen's d needs only n, mean and variance, so the reference is accumulated as
sufficient statistics (count, sum, sum of squares) per service. Holding the matrices
would be ~6 GB per fold; this is a few hundred kilobytes.
"""
from __future__ import annotations

import numpy as np

from analysis.sufficiency import (MIN_RATIO, MIN_ROWS, MIN_ROWS_RETAINED,
                                  _feature_matrix, feature_labels)
from replay.core import TracePack


class HistoricalReference:
    """Per-service sufficient statistics over full-fidelity fault-free rows."""

    def __init__(self) -> None:
        self.n: dict[str, int] = {}
        self.s1: dict[str, np.ndarray] = {}
        self.s2: dict[str, np.ndarray] = {}
        self.runs = 0

    def add_run(self, npz_path) -> None:
        tp = TracePack(npz_path)
        X = _feature_matrix(tp.cnt_bkt, tp.dur_hist.astype(np.float64),
                            tp.dur_sum, tp.dur_cnt, tp.scalars)
        X = np.log1p(np.maximum(X, 0.0))
        ph = tp.window_phase[tp.row_window]
        healthy = ph == 0
        for slot, name in tp.slot_container.items():
            sel = healthy & (tp.row_slot == slot)
            k = int(sel.sum())
            if k == 0:
                continue
            blk = X[sel]
            if name not in self.n:
                self.n[name] = 0
                self.s1[name] = np.zeros(blk.shape[1])
                self.s2[name] = np.zeros(blk.shape[1])
            self.n[name] += k
            self.s1[name] += blk.sum(0)
            self.s2[name] += (blk ** 2).sum(0)
        self.runs += 1

    def stats(self, service: str):
        """(n, mean, unbiased variance) or None if the service was never seen."""
        n = self.n.get(service, 0)
        if n < 2:
            return None
        mean = self.s1[service] / n
        var = np.maximum((self.s2[service] - n * mean ** 2) / (n - 1), 0.0)
        return n, mean, var


def _d_from_stats(n_a: int, mean_a, var_a, b: np.ndarray):
    """Cohen's d with the reference side supplied as sufficient statistics."""
    n_b = len(b)
    if n_a < 2 or n_b < 2:
        return np.zeros(len(mean_a))
    sp = np.sqrt(((n_a - 1) * var_a + (n_b - 1) * b.var(0, ddof=1))
                 / max(n_a + n_b - 2, 1))
    sp = np.where(sp < 1e-12, np.inf, sp)
    return (b.mean(0) - mean_a) / sp


def sufficiency_historical(pack, retained, ref: HistoricalReference,
                           scoped: bool = False) -> dict:
    """The criterion of analysis/sufficiency.sufficiency, with the healthy half taken
    from `ref` instead of from this run."""
    full = _feature_matrix(pack.cnt_bkt, pack.dur_hist.astype(np.float64),
                           pack.dur_sum, pack.dur_cnt, pack.scalars)
    kept = _feature_matrix(retained.cnt_bkt, retained.dur_hist,
                           retained.dur_sum, retained.dur_cnt, retained.scalars)
    full = np.log1p(np.maximum(full, 0.0))
    kept = np.log1p(np.maximum(kept, 0.0))

    ph = pack.window_phase[pack.row_window]
    # scoped=True applies the FIX-SUFF correction (out-of-scope L2 rows are L1);
    # False reproduces the submitted numbers
    from analysis.sufficiency import row_levels
    lvl_of_row = row_levels(pack, retained, scoped)
    slots = sorted(set(pack.row_slot.tolist()))

    inj_rows = np.flatnonzero(ph == 1)
    if inj_rows.size == 0:
        return {"hist_ok": False, "hist_reason": "no injection window"}
    inj_level = int(np.bincount(lvl_of_row[inj_rows].astype(int)).argmax())
    matched = lvl_of_row == inj_level

    per_slot_full, per_slot_hist, per_slot_selffull = {}, {}, {}
    for s in slots:
        sel = pack.row_slot == s
        b_all = np.flatnonzero(sel & (ph == 0))
        if scoped:
            # each container at ITS OWN fault-period fidelity (as sufficiency(scoped))
            ir = np.flatnonzero(sel & (ph == 1))
            if ir.size == 0:
                continue
            matched = lvl_of_row == int(np.bincount(lvl_of_row[ir].astype(int)).argmax())
        i = np.flatnonzero(sel & (ph == 1) & matched)
        if len(b_all) < MIN_ROWS or len(i) < MIN_ROWS:
            continue
        from analysis.sufficiency import _cohens_d
        # the same-run baseline's view, which defines the REPRODUCTION target
        per_slot_full[s] = _cohens_d(full[b_all], full[i])
        st = ref.stats(str(pack.slot_container.get(s, "")))
        if st is not None and len(i) >= MIN_ROWS_RETAINED:
            n_a, mean_a, var_a = st
            per_slot_hist[s] = _d_from_stats(n_a, mean_a, var_a, kept[i])
            # the history's OWN view of the full trace: this is what lets the
            # historical reference select its own diagnostic feature
            per_slot_selffull[s] = _d_from_stats(n_a, mean_a, var_a, full[i])

    if not per_slot_full:
        return {"hist_ok": False, "hist_reason": "not enough rows"}
    if not per_slot_hist:
        return {"hist_ok": False, "hist_reason": "no historical reference for any service",
                "hist_inj_level": inj_level}

    best_slot, best_j, best_d = None, None, 0.0
    for s, d in per_slot_full.items():
        ad = np.abs(np.nan_to_num(d))
        j = int(np.argmax(ad))
        if ad[j] > abs(best_d):
            best_slot, best_j, best_d = s, j, float(d[j])

    if best_slot not in per_slot_hist:
        return {"hist_ok": False,
                "hist_reason": "no historical reference for the key container",
                "hist_inj_level": inj_level}

    d_hist = float(np.nan_to_num(per_slot_hist[best_slot])[best_j])
    sign_ok = (np.sign(d_hist) == np.sign(best_d)) and d_hist != 0.0
    ratio = abs(d_hist) / max(abs(best_d), 1e-12)
    size_ok = ratio >= MIN_RATIO

    host_scope = pack.target_service in (None, "host", "n/a")
    rank_hist = max(per_slot_hist,
                    key=lambda s: abs(np.nan_to_num(per_slot_hist[s])).max())
    rank_ok = True if host_scope else rank_hist in set(
        getattr(pack, "target_slots", None) or [])

    # ---- self-consistent: history chooses the statistic AND measures it ----
    self_out = {}
    if per_slot_selffull:
        sb, sj, sd = None, None, 0.0
        for s_, d_ in per_slot_selffull.items():
            ad = np.abs(np.nan_to_num(d_))
            j_ = int(np.argmax(ad))
            if ad[j_] > abs(sd):
                sb, sj, sd = s_, j_, float(d_[j_])
        if sb is not None and sb in per_slot_hist:
            d_self = float(np.nan_to_num(per_slot_hist[sb])[sj])
            s_sign = (np.sign(d_self) == np.sign(sd)) and d_self != 0.0
            s_ratio = abs(d_self) / max(abs(sd), 1e-12)
            s_rank_slot = max(per_slot_selffull,
                              key=lambda x: abs(np.nan_to_num(per_slot_selffull[x])).max())
            s_rank = True if host_scope else s_rank_slot in set(
                getattr(pack, "target_slots", None) or [])
            self_out = {
                "self_ok": bool(s_sign and s_ratio >= MIN_RATIO and s_rank),
                "self_sign_ok": bool(s_sign),
                "self_size_ok": bool(s_ratio >= MIN_RATIO),
                "self_rank_ok": bool(s_rank),
                "self_effect_ratio": float(s_ratio),
                "self_d_full": float(sd),
                "self_feature": feature_labels()[sj],
                "self_same_feature": bool(sj == best_j and sb == best_slot),
            }

    return {
        **self_out,
        "hist_ok": bool(sign_ok and size_ok and rank_ok),
        "hist_sign_ok": bool(sign_ok),
        "hist_size_ok": bool(size_ok),
        "hist_rank_ok": bool(rank_ok),
        "hist_effect_ratio": float(ratio),
        "hist_d_full": float(best_d),
        "hist_d_ref": float(d_hist),
        "hist_feature": feature_labels()[best_j],
        "hist_inj_level": inj_level,
        "hist_ref_runs": ref.runs,
        "hist_ref_rows": int(ref.n.get(str(pack.slot_container.get(best_slot, "")), 0)),
    }
