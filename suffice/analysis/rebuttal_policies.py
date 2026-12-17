#!/usr/bin/env python3
"""Rebuttal (FSE 2027 #3253) policy variants and measures. See research-docs/PLAN.md v1.

    container_targeting   E2 / C-D2: Eq. 2 made container-aware
    widen_scope           E2: the SAME escalations, recorded host-wide instead of scoped
    suppress_false_alarms E3: drop a fraction of false escalation episodes, nothing else
    contrast_stability    E6: is the selected contrast stable on held-out time blocks?
    rca_tables            E5: per-container, per-second feature tables for RCA methods

Every function leaves the original decision untouched and returns a new one, so the
unmodified policy is always replayed in the same pass for comparison.
"""
from __future__ import annotations

import numpy as np

from analysis import sufficiency as S
from replay.core import L1, L2, Decision, WINDOWS_PER_S


def _copy(d: Decision, name: str, **extra) -> Decision:
    return Decision(level=d.level.copy(), scope=d.scope.copy(),
                    snap_k_windows=d.snap_k_windows, tier=d.tier, name=name,
                    extra={**d.extra, **extra})


# ------------------------------------------------------------------------- E2
def container_targeting(pack, retained) -> dict:
    """Share of bytes above the sensing floor that land in the TARGET container
    during the fault window. NaN for host-scope faults (no single target)."""
    tgt = set(getattr(pack, "target_slots", []) or [])
    host = pack.target_service in (None, "host", "n/a")
    if host or not tgt or not (pack.window_phase == 1).any():
        return {"container_targeting": float("nan")}
    row_b = retained.bytes_bkt.sum(1)
    floor = pack.bytes_tier[retained.decision.tier].sum(1)
    extra = np.maximum(row_b - floor, 0.0)
    hit = (pack.window_phase[pack.row_window] == 1) & np.isin(pack.row_slot, list(tgt))
    tot = float(extra.sum())
    return {"container_targeting": float(extra[hit].sum()) / tot if tot > 1e-9
            else float("nan")}


def widen_scope(d: Decision) -> Decision:
    """Same windows, same levels, same lookback and baseline samples; every escalated
    window records ALL containers. Isolates what choosing containers contributes."""
    w = _copy(d, d.name.replace("SUFFICE", "SUFFICE-HOST", 1))
    w.scope[w.level >= L2] = True
    return w


# ------------------------------------------------------------------------- E3
def _episodes(on: np.ndarray) -> list[tuple[int, int]]:
    idx = np.flatnonzero(np.diff(np.concatenate(([0], on.astype(np.int8), [0]))))
    return list(zip(idx[0::2], idx[1::2]))


def false_episodes(pack, d: Decision) -> list[tuple[int, int]]:
    """Escalation episodes that miss the fault window INCLUDING their lookback reach,
    so removing them cannot change what was recorded during the fault."""
    on = d.level >= L2
    sched = d.extra.get("scheduled")
    if sched is not None:
        on = on & ~np.asarray(sched, dtype=bool)
    inj = pack.window_phase == 1
    out = []
    for a, b in _episodes(on):
        lo = max(0, a - d.snap_k_windows)
        if not inj[lo:b].any():
            out.append((a, b))
    return out


def suppress_false_alarms(pack, d: Decision, frac: float, seed: int) -> Decision:
    """Remove `frac` of the false escalation episodes (chosen at random with `seed`).
    Must be applied BEFORE add_baseline_sampling so scheduled samples are unaffected."""
    assert d.extra.get("scheduled") is None, "suppress before adding baseline samples"
    eps = false_episodes(pack, d)
    k = int(round(frac * len(eps)))
    pick = np.random.default_rng(seed).choice(len(eps), size=k, replace=False) if k else []
    s = _copy(d, f"{d.name}-FA{int(round(100 * frac))}", fa_total=len(eps),
              fa_removed=k, fa_draw=seed)
    for i in pick:
        a, b = eps[i]
        s.level[a:b] = L1
        s.scope[a:b] = False
    inj = pack.window_phase == 1
    assert (s.level[inj] == d.level[inj]).all() and (s.scope[inj] == d.scope[inj]).all()
    return s


# ------------------------------------------------------------------------- E6
BLOCK_W = 10 * WINDOWS_PER_S          # 10 s blocks, fixed before any result was seen


def contrast_stability(pack) -> dict:
    """Select the strongest (container, feature) contrast on half of the time blocks of
    the FULL trace, then test it on the other half: same sign and >= 80% of the size.
    Returns the verdict and the held-out-checked contrast (the strongest contrast on
    the selection half that also passes the check), for sufficiency(force=...)."""
    full = np.log1p(np.maximum(S._feature_matrix(
        pack.cnt_bkt, pack.dur_hist.astype(np.float64), pack.dur_sum, pack.dur_cnt,
        pack.scalars), 0.0))
    ph = pack.window_phase[pack.row_window]
    half = (pack.row_window // BLOCK_W) % 2
    if not ((ph == 1) & (half == 0)).any() or not ((ph == 1) & (half == 1)).any():
        return {"stab_ok": None, "stab_reason": "fault not in both halves"}
    best, cands = None, []
    for s in sorted(set(pack.row_slot.tolist())):
        sel = pack.row_slot == s
        d_ = []
        for h in (0, 1):
            b = np.flatnonzero(sel & (ph == 0) & (half == h))
            i = np.flatnonzero(sel & (ph == 1) & (half == h))
            if len(b) < S.MIN_ROWS // 2 or len(i) < S.MIN_ROWS // 2:
                d_ = None
                break
            d_.append(np.nan_to_num(S._cohens_d(full[b], full[i])))
        if d_ is None:
            continue
        dA, dB = d_
        ok = (np.sign(dA) == np.sign(dB)) & (np.abs(dB) >= S.MIN_RATIO * np.abs(dA)) & (dA != 0)
        j = int(np.argmax(np.abs(dA)))
        cands.append((abs(dA[j]), s, j, bool(ok[j])))
        okj = np.flatnonzero(ok)
        if okj.size:
            jj = int(okj[np.argmax(np.abs(dA[okj]))])
            if best is None or abs(dA[jj]) > best[0]:
                best = (abs(dA[jj]), s, jj)
    if not cands:
        return {"stab_ok": None, "stab_reason": "not enough rows"}
    top = max(cands)
    return {"stab_ok": top[3], "stab_slot": top[1], "stab_feature": top[2],
            "stab_checked": (best[1], best[2]) if best else None}


# ------------------------------------------------------------------------- E5
def rca_table(pack, retained=None, agg_windows: int = WINDOWS_PER_S) -> dict:
    """Per-container feature table at 1 s resolution for RCA methods.
    retained=None gives the full trace. Returns arrays ready for np.savez_compressed."""
    src = pack if retained is None else retained
    X = np.log1p(np.maximum(S._feature_matrix(
        src.cnt_bkt, np.asarray(src.dur_hist, dtype=np.float64), src.dur_sum,
        src.dur_cnt, src.scalars), 0.0)).astype(np.float32)
    sec = pack.row_window // agg_windows
    n_sec = int(sec.max()) + 1
    slots = sorted(set(pack.row_slot.tolist()))
    T = np.zeros((n_sec, len(slots), X.shape[1]), dtype=np.float32)
    C = np.zeros((n_sec, len(slots)), dtype=np.int32)
    for k, s in enumerate(slots):
        m = pack.row_slot == s
        np.add.at(T[:, k, :], sec[m], X[m])
        np.add.at(C[:, k], sec[m], 1)
    T /= np.maximum(C, 1)[..., None]
    phase_sec = np.array([np.bincount(pack.window_phase[w * agg_windows:(w + 1) * agg_windows]
                                      ).argmax() for w in range(n_sec)])
    return {"X": T, "count": C, "phase": phase_sec,
            "containers": np.array([pack.slot_container.get(s, str(s)) for s in slots])}
