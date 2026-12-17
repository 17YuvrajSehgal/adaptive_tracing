#!/usr/bin/env python3
"""E1 (A-Q2, C-Q1; correction C3): metric-triggered baselines, calibrated as the paper
states, and a per-container metric baseline that scopes kernel tracing.

    METRIC_TRIGGER(cal)   global: max |z| over every exported series; z and the
                          (1 - alpha) threshold come from the fault-free samples of the
                          fold's disjoint CALIBRATION runs (the runs SUFFICE calibrates
                          on). Fires -> whole host at L3 for the 5 s sample, + linger.
                          This is the protocol paper 6.3 describes; the submitted code
                          used each run's own first 60 s instead (F3, C3).
    METRIC_LOCAL(cal)     per container: max |z| over that container's own cAdvisor
                          series (z per series and container NAME from the same
                          calibration samples); one threshold for all containers, set so
                          that ANY container fires on alpha of fault-free samples. Firing containers -> L2 scoped to them
                          (top-k by z, k = 6 as SUFFICE); node series firing, or more than
                          HOSTWIDE_FRAC of live containers firing -> host-wide L3 (the
                          same rule as SUFFICE). + linger. Optional +5% baseline sampling.

Model-free: results do not depend on the machine. Needs the per-run Prometheus exports
(`<metrics_root>/<recipe>/<run_id>_metrics/<series>.json`, 5 s step).
"""
from __future__ import annotations

import numpy as np

from replay import policies as P
from replay.core import L1, L2, L3, Decision, WINDOWS_PER_S

TOP_K = 6
HOSTWIDE_FRAC = 0.4
NODE_PREFIX = "node_"


def _norm(name: str) -> str:
    """cAdvisor labels a container by docker name or compose service; reduce both to
    the compose service so it matches the pack's container names."""
    n = name.split("/")[-1]
    for pre in ("docker-compose_", "trainticket_", "train-ticket_"):
        if n.startswith(pre):
            n = n[len(pre):]
    if n.endswith("_1") or n.endswith("-1"):
        n = n[:-2]
    return n


def series_table(metrics_dir):
    """-> (t_rel_s, use[n_series, n_t], names, owner[n_series]) with counters
    differenced exactly as the submitted METRIC_TRIGGER does; owner = normalised
    container name, or '__node__' for node series, or None if unlabelled."""
    ts, mat, names = P.load_metric_matrix(metrics_dir)
    if mat is None:
        return None
    d = np.diff(mat, axis=1, prepend=mat[:, :1])
    is_counter = (d >= -1e-9).all(axis=1, keepdims=True)
    use = np.where(is_counter, d, mat)
    owner = []
    for nm in names:
        series, tag = nm.split("|", 1)
        if series.startswith(NODE_PREFIX):
            owner.append("__node__")
        elif tag:
            owner.append(_norm(tag))
        else:
            owner.append(None)
    return ts, use, names, owner


class MetricCalibration:
    """Per (series, owner) mean and sd from calibration fault-free samples, then the
    (1-alpha) threshold of the global score and of each owner's score."""

    def __init__(self, tables: list, alpha: float):
        # tables: list of (ts_rel, use, names, owner) restricted to fault-free samples
        acc: dict[str, list] = {}
        for _, use, names, _ in tables:
            for i, nm in enumerate(names):
                acc.setdefault(nm.split("|", 1)[0] + "|" + str(_owner_of(nm)), []).append(use[i])
        self.mu, self.sd = {}, {}
        for k, parts in acc.items():
            v = np.concatenate(parts)
            self.mu[k] = float(v.mean())
            s = float(v.std())
            self.sd[k] = s if s > 1e-12 else np.inf      # a flat series can never fire
        g_scores = [np.nanmax(self.z(use, names), axis=0) for _, use, names, _ in tables]
        self.alpha = alpha
        self.thr_global = float(np.quantile(np.concatenate(g_scores), 1 - alpha))
        # ONE threshold for every container (and the node), set so that the chance that
        # ANY of them fires on a fault-free sample is alpha -- the same family-wise
        # calibration SUFFICE's CUSUM bound gets (calibrate_cusum: fired |= over slots).
        # A per-container alpha would fire ~15x as often with ~15 containers.
        per_run_max = []
        for _, use, names, owner in tables:
            z = self.z(use, names)
            os_ = sorted(set(o for o in owner if o))
            per_run_max.append(np.nanmax(np.vstack(
                [np.nanmax(z[np.array([x == o for x in owner])], axis=0) for o in os_]), axis=0))
        self.thr_local = float(np.quantile(np.concatenate(per_run_max), 1 - alpha))
        self.n_samples = int(sum(len(s) for s in g_scores))

    def z(self, use, names):
        mu = np.array([self.mu.get(_key(nm), np.nan) for nm in names])[:, None]
        sd = np.array([self.sd.get(_key(nm), np.inf) for nm in names])[:, None]
        return np.abs(use - mu) / sd


def _owner_of(nm: str):
    series, tag = nm.split("|", 1)
    if series.startswith(NODE_PREFIX):
        return "__node__"
    return _norm(tag) if tag else None


def _key(nm: str) -> str:
    return nm.split("|", 1)[0] + "|" + str(_owner_of(nm))


def _hold(pack, ts_rel, fired_t):
    """Hold each 5 s decision across the 100 ms windows it covers (as submitted)."""
    n = pack.n_windows
    on = np.zeros(n, dtype=bool)
    widx = np.clip((ts_rel * WINDOWS_PER_S).astype(int), 0, n - 1)
    for i, w in enumerate(widx):
        if fired_t[i]:
            nxt = widx[i + 1] if i + 1 < len(widx) else n
            on[w:nxt] = True
    return on, widx


def metric_trigger_cal(pack, table, cal: MetricCalibration, linger: int = 20,
                       tier: int = 1) -> Decision:
    ts, use, names, owner = table
    rel = ts - pack.window_utc_ns[0] / 1e9
    score = np.nanmax(cal.z(use, names), axis=0)
    on, _ = _hold(pack, rel, score > cal.thr_global)
    on = P._apply_linger(on, linger)
    return Decision(level=np.where(on, L3, L1).astype(np.int8), scope=P._scope_all(pack),
                    tier=tier, name="METRIC_TRIGGER(cal)",
                    extra={"fired_samples": int((score > cal.thr_global).sum()),
                           "samples": int(score.size)})


def metric_local(pack, table, cal: MetricCalibration, linger: int = 20,
                 tier: int = 1) -> Decision:
    ts, use, names, owner = table
    rel = ts - pack.window_utc_ns[0] / 1e9
    z = cal.z(use, names)
    n_t = z.shape[1]
    # slot(s) of each container name in this run
    slots_of: dict[str, list[int]] = {}
    for s, c in pack.slot_container.items():
        slots_of.setdefault(_norm(str(c)), []).append(int(s))
    owners = sorted(set(o for o in owner if o and o != "__node__"))
    fired = np.zeros((len(owners), n_t), dtype=bool)
    zmax = np.zeros((len(owners), n_t))
    for k, o in enumerate(owners):
        m = np.array([x == o for x in owner])
        zmax[k] = np.nanmax(z[m], axis=0)
        fired[k] = zmax[k] > cal.thr_local
    nm = np.array([x == "__node__" for x in owner])
    node_fired = (np.nanmax(z[nm], axis=0) > cal.thr_local
                  if nm.any() else np.zeros(n_t, dtype=bool))
    n = pack.n_windows
    level = np.full(n, L1, dtype=np.int8)
    scope = P._scope_none(pack)
    widx = np.clip((rel * WINDOWS_PER_S).astype(int), 0, n - 1)
    n_live = max(1, sum(1 for o in owners if o in slots_of))
    hostwide_t = node_fired | (fired.sum(axis=0) > HOSTWIDE_FRAC * n_live)
    for i, w in enumerate(widx):
        nxt = widx[i + 1] if i + 1 < len(widx) else n
        if hostwide_t[i]:
            level[w:nxt] = L3
            scope[w:nxt] = True
        elif fired[:, i].any():
            ks = np.flatnonzero(fired[:, i])
            ks = ks[np.argsort(-zmax[ks, i])][:TOP_K]
            level[w:nxt] = np.maximum(level[w:nxt], L2)
            for k in ks:
                for s in slots_of.get(owners[k], []):
                    if s < scope.shape[1]:
                        scope[w:nxt, s] = True
    # linger: hold level and scope for `linger` windows after the signal drops
    on = level > L1
    held = P._apply_linger(on, linger)
    last_lvl, last_scope = L1, None
    for w in range(n):
        if on[w]:
            last_lvl, last_scope = level[w], scope[w].copy()
        elif held[w]:
            level[w] = last_lvl
            scope[w] = last_scope
    return Decision(level=level, scope=scope, tier=tier, name="METRIC_LOCAL(cal)",
                    extra={"hostwide_windows": int((level == L3).sum()),
                           "owners_matched": int(sum(1 for o in owners if o in slots_of)),
                           "owners_total": len(owners)})


def faultfree_part(table, pack):
    """Restrict a run's table to samples before the injection starts (phase 0)."""
    ts, use, names, owner = table
    rel = ts - pack.window_utc_ns[0] / 1e9
    inj = np.flatnonzero(pack.window_phase == 1)
    t_inj = inj[0] / WINDOWS_PER_S if inj.size else np.inf
    keep = rel < t_inj
    return ts[keep], use[:, keep], names, owner
