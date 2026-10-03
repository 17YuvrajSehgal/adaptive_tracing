#!/usr/bin/env python3
"""
replay/policies.py — the tracing controllers we compare.

All eight produce the same object (a `Decision`) and are replayed by the same
simulator on the same recorded incidents, so the comparison is like-for-like.

    ALWAYS_L3        record everything        upper bound on cost AND on sufficiency
    ALWAYS_L1        skeleton only            lower bound
    PERIODIC(d)      L3 on a duty cycle       matched byte budget
    RANDOM(d)        L3 on random windows     matched byte budget
    METRIC_TRIGGER   3-sigma on any Prometheus series -> escalate.
                     This is what real deployments actually do, and the dataset
                     contains 35 runs measured to have NO metric signature at all,
                     so this baseline is expected to be structurally blind on them.
                     Its 5 s metric step is a genuine handicap and is reported.
    LMAT             our own prior work: one global score, global on/off, threshold
                     tuned on validation to maximise F1, plus a linger window.
    ORACLE           knows injection_start_utc and target_service
    SUFFICE          ours: per-container conformal p-value -> CUSUM -> scoped L2,
                     with SNAP(K) and linger.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from extract import groups as GR
from replay.core import Decision, TracePack, L0, L1, L2, L3, WINDOWS_PER_S


# ------------------------------------------------------------------ primitives
def _scope_all(pack: TracePack) -> np.ndarray:
    return np.ones((pack.n_windows, max(pack.n_slots, 1)), dtype=bool)


def _scope_none(pack: TracePack) -> np.ndarray:
    return np.zeros((pack.n_windows, max(pack.n_slots, 1)), dtype=bool)


def _apply_linger(on: np.ndarray, linger_windows: int) -> np.ndarray:
    """Keep recording for `linger_windows` after the signal drops."""
    if linger_windows <= 0:
        return on
    out = on.copy()
    hold = 0
    for i, v in enumerate(on):
        if v:
            hold = linger_windows
        elif hold > 0:
            out[i] = True
            hold -= 1
    return out


# --------------------------------------------------------------------- trivial
def always_l3(pack: TracePack, tier: int = 1) -> Decision:
    return Decision(
        level=np.full(pack.n_windows, L3, dtype=np.int8),
        scope=_scope_all(pack),
        tier=tier,
        name="ALWAYS_L3",
    )


def always_l1(pack: TracePack, tier: int = 1) -> Decision:
    return Decision(
        level=np.full(pack.n_windows, L1, dtype=np.int8),
        scope=_scope_none(pack),
        tier=tier,
        name=f"ALWAYS_{GR.SENSING_TIERS[tier]}",
    )


def periodic(pack: TracePack, duty: float, tier: int = 1) -> Decision:
    """L3 for `duty` of the time, evenly spaced. The honest 'just downsample' baseline."""
    n = pack.n_windows
    lvl = np.full(n, L1, dtype=np.int8)
    if duty > 0:
        # Bresenham, not `[::round(1/duty)]`. An integer stride cannot express a duty
        # between 0.5 and 1.0 at all: round(1/0.4) and round(1/0.6) are both 2, so
        # PERIODIC(0.4) and PERIODIC(0.6) silently produced the SAME 50% schedule and
        # PERIODIC(0.8) produced 100%. This hits the exact duty for any value.
        i = np.arange(n)
        lvl[np.floor(i * duty).astype(int) > np.floor((i - 1) * duty).astype(int)] = L3
    return Decision(level=lvl, scope=_scope_all(pack), tier=tier,
                    name=f"PERIODIC({duty:g})")


def random_sample(pack: TracePack, duty: float, seed: int = 0, tier: int = 1) -> Decision:
    rng = np.random.default_rng(seed)
    n = pack.n_windows
    lvl = np.full(n, L1, dtype=np.int8)
    lvl[rng.random(n) < duty] = L3
    return Decision(level=lvl, scope=_scope_all(pack), tier=tier,
                    name=f"RANDOM({duty:g})")


def oracle(pack: TracePack, pre_windows: int = 0, linger_windows: int = 0,
           tier: int = 1) -> Decision:
    """
    Upper bound on triggering: escalate exactly over the injection window, scoped to
    the target container. Nothing can beat this at equal fidelity, so the gap between
    SUFFICE and ORACLE is the honest measure of how much the detector costs us.
    """
    n = pack.n_windows
    on = pack.window_phase == 1
    if pre_windows:
        idx = np.flatnonzero(on)
        if idx.size:
            on[max(0, idx[0] - pre_windows) : idx[0]] = True
    on = _apply_linger(on, linger_windows)
    lvl = np.where(on, L2, L1).astype(np.int8)
    scope = _scope_none(pack)
    scope[:, pack.target_slots] = True
    return Decision(level=lvl, scope=scope, tier=tier, name="ORACLE")


# ------------------------------------------------------------- score-driven
def cusum_escalate(
    score: np.ndarray,
    threshold: float,
    drift: float = 0.0,
    reset: bool = True,
) -> np.ndarray:
    """
    One-sided CUSUM over a per-window score (for us: -log of a conformal p-value).

    A sequential test rather than a per-window threshold because a single surprising
    100 ms window is not evidence of an incident -- LMAT's own paper reaches for a
    rolling proportion for the same reason. CUSUM is the standard version of that
    and it comes with a controllable false-alarm rate.
    """
    s = 0.0
    out = np.zeros(score.shape[0], dtype=bool)
    for i, x in enumerate(score):
        s = max(0.0, s + x - drift)
        if s > threshold:
            out[i] = True
            if reset:
                s = 0.0
    return out


def lmat(
    pack: TracePack,
    global_score: np.ndarray,
    threshold: float,
    linger_windows: int = 20,
    tier: int = 1,
) -> Decision:
    """
    Faithful reimplementation of the prior work's control loop: ONE score for the
    whole host, a threshold tuned on validation, a rolling window, a linger period,
    and no container scope. Escalation is global L3 because LMAT cannot say where.
    """
    on = _apply_linger(global_score > threshold, linger_windows)
    lvl = np.where(on, L3, L1).astype(np.int8)
    return Decision(level=lvl, scope=_scope_all(pack), tier=tier, name="LMAT")


def add_baseline_sampling(d: Decision, duty: float = 0.02,
                          level: int | None = None) -> Decision:
    """
    Record at full fidelity on a fixed schedule even when nothing is wrong.

    WHY A CONTROLLER NEEDS THIS.  An adaptive tracer that only escalates during
    incidents destroys its own point of comparison: every detailed sample it owns
    comes from a period when something was wrong, so "is this abnormal?" has nothing
    to be abnormal AGAINST.  Measured: the ORACLE policy, which escalates perfectly
    over the exact injection window, preserved the diagnosis in 0% of runs for
    exactly this reason.

    Spending `duty` of the time on scheduled baseline samples fixes it, and the cost
    is small because full fidelity for 2% of windows is 2% of the full-trace bytes.
    The schedule is fixed rather than random so the samples are evenly spread and an
    operator can reason about the retention period.
    """
    if duty <= 0:
        return d
    lvl = d.level.copy()
    # Record the baseline at the SAME fidelity the policy uses when it escalates.
    # Sampling at L3 while the controller escalates to L2 produces a baseline that
    # still does not match, which is the whole problem this is meant to solve.
    if level is None:
        esc = lvl[lvl > L1]
        level = int(np.bincount(esc.astype(int)).argmax()) if esc.size else L3
    period = max(1, int(round(1.0 / duty)))
    sched = np.zeros(len(lvl), dtype=bool)
    sched[::period] = True
    take = sched & (lvl <= L1)
    lvl[take] = level
    scope = d.scope.copy()
    scope[take] = True
    return Decision(
        level=lvl, scope=scope, snap_k_windows=d.snap_k_windows, tier=d.tier,
        name=f"{d.name}+base{duty:g}",
        extra={**d.extra, "baseline_samples": int(take.sum()),
               # scheduled windows are NOT detections; without this the
               # time-to-detect metric reads ~0 s for every policy that samples,
               # because a scheduled sample always lands near the fault onset
               "scheduled": take},
    )


def system_statistic(pvalue: np.ndarray) -> np.ndarray:
    """
    One number per window describing how unusual the SYSTEM looks, as opposed to how
    unusual its most unusual container looks.

    Why this is needed: a shared-resource fault -- CPU contention, disk saturation,
    memory pressure -- does not make one container very strange. It makes every
    container slightly strange at the same moment. Measured on `anomaly_cpu` with the
    fault injector blinded, no single application container's CUSUM crossed its bound,
    while the mean surprise across all of them rose clearly. A per-container test
    cannot see that by construction, so the controller gets a second, collective one.

    Defined as the mean surprise over the containers that were alive in the window.
    A mean rather than a max because the max is already what the per-container test
    looks at, and a mean is what moves when many containers move a little.
    """
    srp = -np.log(np.clip(pvalue, 1e-12, 1.0))
    live = pvalue < 1.0
    n_live = live.sum(axis=1)
    tot = (srp * live).sum(axis=1)
    return np.where(n_live > 0, tot / np.maximum(n_live, 1), 0.0)


def calibrate_cusum(
    pvalue_baseline: np.ndarray,
    alpha: float = 0.01,
    drift: float | None = None,
    drift_sigma: float = 1.5,
    lo: float = 0.5,
    hi: float = 200.0,
    iters: int = 24,
) -> tuple[float, float]:
    """
    Set BOTH CUSUM parameters from fault-free data. Returns (threshold, drift).

    The drift (CUSUM's reference value) must sit between the in-control and
    out-of-control means, or the statistic random-walks upward even when nothing is
    wrong.  Measured here: baseline surprise averages ~3.3 and fault surprise ~6.6,
    so a hand-picked drift of 2.0 left +1.3 of upward push per NORMAL window.  The
    calibration then had to compensate with a very high bound, and the controller
    took 46 s to react to a fault that was visible within 1 s.  Surprise itself was
    never the problem -- it rises at onset and stays up for the whole injection.

    So drift is now mean + drift_sigma * std of the fault-free surprise, which holds
    the statistic at zero during normal operation, and only then is the bound
    searched for a false-escalation rate of alpha.

    `pvalue_baseline` is [n_windows, n_slots] over windows known to be fault-free.
    """
    n, k = pvalue_baseline.shape
    if n == 0:
        return 12.0, 2.0
    surprise = -np.log(np.clip(pvalue_baseline, 1e-12, 1.0))
    if drift is None:
        live = surprise[surprise > 0]
        mu = float(live.mean()) if live.size else 2.0
        sd = float(live.std()) if live.size else 1.0
        drift = mu + drift_sigma * sd

    def rate(thr: float) -> float:
        fired = np.zeros(n, dtype=bool)
        for s_ in range(k):
            fired |= cusum_escalate(surprise[:, s_], thr, drift)
        return float(fired.mean())

    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        if rate(mid) > alpha:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi), float(drift)


def suffice(
    pack: TracePack,
    pvalue: np.ndarray,              # [n_windows, n_slots] conformal p-values
    cusum_threshold: float,
    drift: float = 2.0,
    linger_windows: int = 20,
    snap_k_s: float = 2.0,
    top_k_slots: int = 6,
    hostwide_frac: float = 0.4,
    tier: int = 1,
    sys_threshold: float | None = None,
    sys_drift: float | None = None,
) -> Decision:
    """
    Ours. Per-container conformal p-value -> per-container CUSUM -> escalate only the
    containers that fired (L2), with a retroactive flush of the preceding snap_k_s
    seconds and a linger tail.

    Escalating a SUBSET is the point: it is what turns detection into localisation,
    and it is the dimension the prior work does not have.

    HOST-WIDE RULE.  Capping the scope at a fixed top-k is wrong when the fault is the
    machine rather than a service.  Measured on host-scope families (anomaly_cpu/
    disk/mem/net), a top-2 cap recorded 2 of ~20 live containers and kept only 49% of
    the events inside the injection window -- the controller was right about WHEN and
    wrong about WHERE, for a reason that is a property of the policy and not of the
    detector.  So when more than `hostwide_frac` of live containers fire together,
    the diagnosis is "the box", and the level goes to L3 (everything) instead.
    """
    n, k = pvalue.shape
    surprise = -np.log(np.clip(pvalue, 1e-12, 1.0))

    fired = np.zeros((n, k), dtype=bool)
    for s in range(k):
        fired[:, s] = cusum_escalate(surprise[:, s], cusum_threshold, drift)

    live = (pvalue < 1.0).sum(axis=1).clip(min=1)      # containers present per window
    hostwide = fired.sum(axis=1) >= np.maximum(2, hostwide_frac * live)

    # Collective test: many containers mildly unusual at once is a shared-resource
    # fault, and no single per-container CUSUM will cross on it.
    sys_fired = np.zeros(n, dtype=bool)
    if sys_threshold is not None and sys_drift is not None:
        sys_fired = cusum_escalate(system_statistic(pvalue), sys_threshold, sys_drift)
        hostwide = hostwide | sys_fired

    on = fired.any(axis=1) | sys_fired
    on = _apply_linger(on, linger_windows)
    hostwide = _apply_linger(hostwide, linger_windows)

    # scope: the containers that fired, held through the linger, capped at top_k
    scope = np.zeros((n, k), dtype=bool)
    held = np.zeros(k, dtype=int)
    for i in range(n):
        f = np.flatnonzero(fired[i])
        if f.size > top_k_slots:
            f = f[np.argsort(-surprise[i, f])[:top_k_slots]]
        held[f] = linger_windows + 1
        scope[i] = held > 0
        held = np.maximum(held - 1, 0)
    scope &= on[:, None]
    scope[hostwide] = True

    lvl = np.where(hostwide, L3, np.where(on, L2, L1)).astype(np.int8)
    return Decision(
        level=lvl,
        scope=scope,
        snap_k_windows=int(round(snap_k_s * WINDOWS_PER_S)),
        tier=tier,
        name=f"SUFFICE(snap={snap_k_s:g}s)",
        extra={"hostwide_windows": int(hostwide.sum()),
               "system_fired_windows": int(sys_fired.sum())},
    )


# ------------------------------------------------------------- metric trigger
#: Series a real operator would actually alert on. Deliberately generous to the
#: baseline: it gets ALL of them and fires if ANY deviates, which maximises its
#: sensitivity and therefore makes the blind spots we report genuine.
METRIC_SERIES = [
    "node_cpu_seconds_total",
    "node_memory_MemAvailable_bytes",
    "node_disk_io_time_seconds_total",
    "node_network_receive_bytes_total",
    "node_network_transmit_bytes_total",
    "container_cpu_usage_seconds_total",
    "container_memory_working_set_bytes",
    "container_network_receive_bytes_total",
    "container_network_transmit_bytes_total",
    "container_fs_writes_bytes_total",
    "container_fs_reads_bytes_total",
    "container_file_descriptors",
    "container_threads",
]


def load_metric_matrix(metrics_dir: Path, series: list[str] | None = None):
    """
    Read the per-run Prometheus export (one query_range JSON per metric name, 5 s
    step) into (timestamps_s, matrix[n_series, n_t], names).
    """
    series = series or METRIC_SERIES
    cols: list[np.ndarray] = []
    names: list[str] = []
    ts_ref: np.ndarray | None = None
    for name in series:
        f = metrics_dir / f"{name}.json"
        if not f.is_file():
            continue
        try:
            obj = json.loads(f.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        for res in obj.get("data", {}).get("result", []):
            vals = res.get("values") or []
            if len(vals) < 4:
                continue
            t = np.array([v[0] for v in vals], dtype=np.float64)
            y = np.array([float(v[1]) for v in vals], dtype=np.float64)
            if ts_ref is None:
                ts_ref = t
            if t.shape != ts_ref.shape:
                y = np.interp(ts_ref, t, y)
            cols.append(y)
            lbl = res.get("metric", {})
            tag = lbl.get("name") or lbl.get("container_label_com_docker_compose_service") \
                or lbl.get("instance") or ""
            names.append(f"{name}|{tag}")
    if ts_ref is None or not cols:
        return None, None, []
    return ts_ref, np.vstack(cols), names


def metric_trigger(
    pack: TracePack,
    metrics_dir: Path,
    alpha: float = 0.01,
    linger_windows: int = 20,
    baseline_s: float = 60.0,
    tier: int = 1,
) -> Decision:
    """
    The baseline every real deployment actually runs: escalate when the metrics
    pipeline says something is wrong.

    CALIBRATED, NOT A STRAW MAN.  A naive "any of the 508 exported series exceeds
    3 sigma" fires on essentially every window -- with 508 series the probability
    that none exceeds 3 sigma is about 0.25% -- which would make the baseline look
    absurd for the wrong reason.  Instead we reduce the series to one score per
    sample (max |z| across series) and set the threshold at the (1-alpha) quantile
    of that score over the run's own 60 s fault-free baseline.  That is exactly the
    calibration protocol SUFFICE gets, so the two are compared at a matched nominal
    false-alarm rate and any blindness we report is a property of the metrics, not
    of a threshold we chose badly.

    The 5 s metric step is kept: decisions are held across the 100 ms windows they
    cover, because that is the real resolution of a Prometheus pipeline.
    """
    n = pack.n_windows
    ts, mat, names = load_metric_matrix(Path(metrics_dir))
    if mat is None:
        return Decision(
            level=np.full(n, L1, dtype=np.int8),
            scope=_scope_none(pack),
            tier=tier,
            name="METRIC_TRIGGER(no-metrics)",
            extra={"available": False},
        )

    # most cAdvisor/node series are monotone counters -> difference them
    d = np.diff(mat, axis=1, prepend=mat[:, :1])
    is_counter = (d >= -1e-9).all(axis=1, keepdims=True)
    use = np.where(is_counter, d, mat)

    t0 = pack.window_utc_ns[0] / 1e9
    rel = ts - t0
    base = rel < baseline_s
    if base.sum() < 4:
        base = np.zeros_like(ts, dtype=bool)
        base[: max(4, len(ts) // 4)] = True

    mu = use[:, base].mean(axis=1, keepdims=True)
    sd = use[:, base].std(axis=1, keepdims=True)
    sd = np.where(sd < 1e-12, np.inf, sd)          # a flat series can never fire
    z = np.abs(use - mu) / sd
    score = np.nanmax(z, axis=0)                   # one score per 5 s sample

    thr = float(np.quantile(score[base], 1.0 - alpha)) if base.sum() >= 4 else np.inf
    if not np.isfinite(thr):
        thr = float(np.nanmax(score[base])) if base.any() else np.inf
    fired_t = score > thr

    # hold each 5 s decision across the 100 ms windows it covers
    on = np.zeros(n, dtype=bool)
    widx = np.clip((rel * WINDOWS_PER_S).astype(int), 0, n - 1)
    for i, w in enumerate(widx):
        if fired_t[i]:
            nxt = widx[i + 1] if i + 1 < len(widx) else n
            on[w:nxt] = True

    on = _apply_linger(on, linger_windows)
    lvl = np.where(on, L3, L1).astype(np.int8)
    return Decision(
        level=lvl,
        scope=_scope_all(pack),
        tier=tier,
        name=f"METRIC_TRIGGER(a={alpha:g})",
        extra={
            "available": True,
            "n_series": int(mat.shape[0]),
            "threshold_z": thr,
            "baseline_samples": int(base.sum()),
            "fired_samples": int(fired_t.sum()),
        },
    )
