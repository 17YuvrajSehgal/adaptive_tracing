#!/usr/bin/env python3
"""
replay/core.py — the trace replay simulator.

Given a run that was recorded at FULL fidelity, compute exactly what any tracing
configuration would have captured, and what it would have cost in bytes.

This is what makes every policy comparable on identical incidents (research-docs/submission-plan.md s6).

WHY IT IS EXACT, NOT A SIMULATION
---------------------------------
The extractor stored, per (100 ms window, container), the count of every CTF
event-record class that fired, plus that class's analytic on-disk size.  A
tracing configuration is a mask over (window, container, event-class).  So

    retained_bytes = sum over retained classes of  count * size

is arithmetic on recorded data, not a model of a tracer.  Nothing is sampled or
assumed.  The only modelled quantity is the per-class byte size, which comes from
the CTF 2 metadata and is exact for 1334 of 1564 classes (the rest contain a
null-terminated string or a dynamic-length array and carry a declared nominal);
`residual_vs_disk` reports the resulting error against the real file size so the
reader can see it rather than take it on trust.

THE ACTION SPACE  (every level maps to a real LTTng operation)
--------------------------------------------------------------
    L0  OFF        nothing written
    L1  SKELETON   sched_{switch,waking,wakeup,process_*} + 13 I/O syscalls,
                   all containers.  The always-on sensing tier.
    L2  TARGETED   full event set, restricted to a container subset
                   (`lttng track --kernel --pid=...`)
    L3  FULL       everything, all containers = what the dataset recorded

    SNAP(K)        ring buffer always at L3; on escalation flush the preceding K
                   seconds (`lttng snapshot record`).  Capped by what the buffer
                   could really have held -- see RingBuffer.
    LINGER(L)      keep recording L seconds after the score falls back.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from extract import groups as GR

WINDOW_NS = 100_000_000
WINDOWS_PER_S = 10

L0, L1, L2, L3 = 0, 1, 2, 3


# --------------------------------------------------------------------- ring buffer
@dataclass
class RingBuffer:
    """
    LTTng's per-CPU ring buffer, which bounds how far back SNAP(K) can actually reach.

    Sock Shop ran 32 sub-buffers of 8 MiB per CPU over 12 CPUs (256 MB/CPU, 3 GiB);
    Train Ticket ran 96 (768 MB/CPU) because one hot CPU exhausted 256 MB and lost
    27M events.  Both are recorded per run in meta/lttng_enabled_kernel.txt.

    Modelled as one global pool rather than per-CPU: that is OPTIMISTIC for the
    tracer (a real per-CPU buffer fills unevenly, which is exactly what bit the
    original Train Ticket collection), so any K we report as achievable is an
    upper bound, and we say so.
    """

    n_cpus: int = 12
    subbuf_bytes: int = 8 * 1024 * 1024
    n_subbuf: int = 32

    @property
    def capacity_bytes(self) -> int:
        return self.n_cpus * self.subbuf_bytes * self.n_subbuf

    def reachable_windows(self, bytes_per_window: np.ndarray, t: int, k: int) -> int:
        """Largest j <= k such that windows [t-j, t) fit in the buffer."""
        cap = self.capacity_bytes
        tot = 0.0
        j = 0
        while j < k and (t - j - 1) >= 0:
            b = bytes_per_window[t - j - 1]
            if tot + b > cap:
                break
            tot += b
            j += 1
        return j


# ------------------------------------------------------------------------- pack
class TracePack:
    """One extracted run, reduced to the ledger tensors the replay needs."""

    def __init__(self, npz_path: Path):
        z = np.load(npz_path, allow_pickle=True)
        self.path = Path(npz_path)
        self.info = json.loads(str(z["info"]))
        self.run_id: str = self.info["run_id"]
        self.family: str = self.info["family"]

        self.row_window = z["row_window"].astype(np.int32)
        self.row_slot = z["row_slot"].astype(np.int32)
        self.window_utc_ns = z["window_utc_ns"]
        self.window_phase = z["window_phase"]
        self.n_windows = int(z["window_utc_ns"].shape[0])

        self.class_names = list(z["class_names"])
        self.class_size = z["class_size"].astype(np.float64)
        self.class_bucket = z["class_bucket"].astype(np.int64)
        tab = GR.build_tables(self.class_names)
        self.class_tier = tab["tier"]              # [N_TIERS, n_classes] bool
        self.class_sysphase = tab["sysphase"]
        self.class_durgroup = tab["durgroup"]

        self.scalars = z["scalars"]
        self.dur_hist = z["dur_hist"]
        self.dur_sum = z["dur_sum"]
        self.dur_cnt = z["dur_cnt"]

        indptr = z["counts_indptr"]
        idx = z["counts_idx"].astype(np.int64)
        val = z["counts_val"].astype(np.float64)
        self.R = len(self.row_window)

        # ---- aggregate to (row, bucket), for full and for the skeleton subset
        nb = GR.N_BUCKETS
        ng = GR.N_DUR_GROUPS
        row_of_nz = np.repeat(np.arange(self.R), np.diff(indptr))

        bkt = self.class_bucket[idx]
        byts = val * self.class_size[idx]

        flat = row_of_nz * nb + bkt
        self.cnt_bkt = np.bincount(flat, weights=val, minlength=self.R * nb).reshape(self.R, nb)
        self.bytes_bkt = np.bincount(flat, weights=byts, minlength=self.R * nb).reshape(self.R, nb)

        # Same aggregation restricted to each candidate always-on sensing tier.
        # The tiers are a swept parameter (plan.md RQ4), so all of them are
        # precomputed here and the policy picks one at replay time -- no second
        # pass over the CTF is ever needed.
        nt = GR.N_TIERS
        self.cnt_tier = np.zeros((nt, self.R, nb))
        self.bytes_tier = np.zeros((nt, self.R, nb))
        for ti in range(nt):
            w = self.class_tier[ti][idx]
            self.cnt_tier[ti] = np.bincount(
                flat, weights=val * w, minlength=self.R * nb
            ).reshape(self.R, nb)
            self.bytes_tier[ti] = np.bincount(
                flat, weights=byts * w, minlength=self.R * nb
            ).reshape(self.R, nb)

        # syscall EXITS per duration group: the denominator for rescaling the
        # duration histograms when only part of a bucket survives
        is_exit = self.class_sysphase[idx] == 2
        dg = self.class_durgroup[idx]
        ok = is_exit & (dg >= 0)
        gflat = row_of_nz[ok] * ng + dg[ok]
        self.exits_g = np.bincount(
            gflat, weights=val[ok], minlength=self.R * ng
        ).reshape(self.R, ng)
        self.exits_g_tier = np.zeros((nt, self.R, ng))
        for ti in range(nt):
            w = self.class_tier[ti][idx][ok]
            self.exits_g_tier[ti] = np.bincount(
                gflat, weights=val[ok] * w, minlength=self.R * ng
            ).reshape(self.R, ng)

        # ---- per-window totals (for the ring buffer and the cost curves)
        self.bytes_per_window = np.bincount(
            self.row_window, weights=self.bytes_bkt.sum(1), minlength=self.n_windows
        )
        self.total_bytes_l3 = float(self.bytes_bkt.sum())

        # ---- slots
        self.slot_container: dict[int, str] = {
            int(k): v for k, v in self.info["slot_container"].items()
        }
        self.n_slots = (max(self.slot_container) + 1) if self.slot_container else 0
        self.target_service: str | None = self.info.get("target_service")
        self.injector_slots = self._injector_slots()
        self.target_slots = self._target_slots()

        # ---- ring buffer, from what the run actually used
        self.ring = RingBuffer(
            n_cpus=int(self.info.get("n_cpus", 12)),
            n_subbuf=96 if self.info["app"] == "trainticket" else 32,
        )
        z.close()

    # ------------------------------------------------------------------ helpers
    def _injector_slots(self) -> set[int]:
        """
        Namespaces belonging to the fault-injection machinery, which the controller
        must not be allowed to see.

        WHY THIS EXISTS.  Most faults here are injected from a purpose-built container.
        Read off ground_truth.json across all 27 families, `fault.parameters.container`
        splits cleanly in two:

            dedicated injectors   anomaly-cpu-stress, anomaly-disk-stress,
                                  anomaly-mem-stress, conn-pool-exhaustion,
                                  data-exfiltration, deadlock, fork-storm,
                                  lock-contention, nagle-delayed-ack, noisy-neighbor,
                                  priority-inversion, resource-abuse
            real app targets      docker-compose_payment_1, docker-compose_carts_1,
                                  docker-compose_queue-master_1

        The first group is not part of the system under test. Measured: on
        `anomaly_cpu` the stress-ng container's surprise hits 6.58, the ceiling, while
        the application services it is actually slowing down sit at 1.5-2.0. A
        controller that watches it "detects the fault" in 0.3 s by noticing a process
        that only exists because of the experiment. That is the setup leaking the
        label, and it would be the first thing a reviewer pulled on.

        The rule: only containers the run could NAME are admissible -- the application
        services (`docker-compose_*`), the host, and the known observability sidecars.
        Anything that stayed `__unresolved__` is injector or transient, and is blinded.
        """
        known_infra = (
            "prometheus", "grafana", "cadvisor", "alertmanager", "otelcol",
            "otel", "node-exporter", "toxiproxy",
        )
        out = set()
        for slot, name in self.slot_container.items():
            n = str(name)
            if not n.startswith("__unresolved__"):
                continue
            proc = n[len("__unresolved__"):].lower()
            if any(k in proc for k in known_infra):
                continue
            out.add(int(slot))
        return out

    def _target_slots(self) -> list[int]:
        """Slots the ground truth says the fault lives in. Host-scope -> all."""
        t = self.target_service
        keep = [s for s in sorted(self.slot_container) if s not in self.injector_slots]
        if not t or t == "host":
            return keep
        out = [s for s in keep
               if t in self.slot_container[s] or self.slot_container[s].endswith(t)]
        return out or keep

    @property
    def injection_windows(self) -> np.ndarray:
        return np.flatnonzero(self.window_phase == 1)

    @property
    def baseline_windows(self) -> np.ndarray:
        return np.flatnonzero(self.window_phase == 0)

    def residual_vs_disk(self) -> dict:
        """
        The honesty check on the cost model: analytic bytes vs what is on disk.
        Reported in the paper rather than hidden; see plan.md s6.
        """
        disk = float(self.info["disk_bytes"])
        return {
            "analytic_bytes": self.total_bytes_l3,
            "disk_bytes": disk,
            "ratio": self.total_bytes_l3 / disk if disk else float("nan"),
            "rel_error": (self.total_bytes_l3 - disk) / disk if disk else float("nan"),
            "n_classes_inexact": int(self.info.get("ctf_n_inexact", -1)),
        }


# ------------------------------------------------------------------- decisions
@dataclass
class Decision:
    """What the controller asked for, per window. Produced by a Policy."""

    level: np.ndarray                      # int8  [n_windows]
    scope: np.ndarray                      # bool  [n_windows, n_slots]  (used at L2)
    snap_k_windows: int = 0                # retroactive flush depth, in windows
    tier: int = 1                          # which always-on sensing tier L1 means
    name: str = "policy"
    extra: dict = field(default_factory=dict)


# ---------------------------------------------------------------------- replay
class Replay:
    """Apply a Decision to a TracePack and return exactly what was retained."""

    def __init__(self, pack: TracePack):
        self.p = pack

    def run(self, d: Decision) -> "Retained":
        p = self.p
        nb = GR.N_BUCKETS

        level = d.level.copy()
        scope = d.scope

        # ---- SNAP(K): retroactively promote the K windows before each 0->on edge
        snap_windows = np.zeros(p.n_windows, dtype=bool)
        snap_truncated = 0
        if d.snap_k_windows > 0:
            on = level >= L2
            # A SCHEDULED baseline sample is not a trigger. Without this, every
            # routine sample fires a retroactive flush of the preceding K seconds,
            # which both inflates the byte cost and makes time-to-detect read ~0 s
            # for a controller that has not detected anything.
            sched_mask = d.extra.get("scheduled")
            if sched_mask is not None:
                on = on & ~np.asarray(sched_mask, dtype=bool)
            edges = np.flatnonzero(on[1:] & ~on[:-1]) + 1
            if on.size and on[0]:
                edges = np.concatenate(([0], edges))
            for t in edges:
                reach = p.ring.reachable_windows(
                    p.bytes_per_window, int(t), d.snap_k_windows
                )
                if reach < d.snap_k_windows:
                    snap_truncated += 1
                if reach:
                    snap_windows[t - reach : t] = True
            level[snap_windows] = L3

        # ---- per-row retention fraction, bucket-wise
        lw = level[p.row_window]                     # level of each row's window
        cnt = np.zeros_like(p.cnt_bkt)
        byts = np.zeros_like(p.bytes_bkt)
        ex = np.zeros_like(p.exits_g)

        ti = d.tier
        cnt_t, bytes_t, exits_t = p.cnt_tier[ti], p.bytes_tier[ti], p.exits_g_tier[ti]

        m1 = lw == L1
        if m1.any():
            cnt[m1] = cnt_t[m1]
            byts[m1] = bytes_t[m1]
            ex[m1] = exits_t[m1]

        m3 = lw == L3
        if m3.any():
            cnt[m3] = p.cnt_bkt[m3]
            byts[m3] = p.bytes_bkt[m3]
            ex[m3] = p.exits_g[m3]

        m2 = lw == L2
        if m2.any():
            in_scope = scope[p.row_window[m2], p.row_slot[m2]]
            idx2 = np.flatnonzero(m2)
            full = idx2[in_scope]
            skel = idx2[~in_scope]            # out of scope still gets the skeleton
            cnt[full] = p.cnt_bkt[full]
            byts[full] = p.bytes_bkt[full]
            ex[full] = p.exits_g[full]
            cnt[skel] = cnt_t[skel]
            byts[skel] = bytes_t[skel]
            ex[skel] = exits_t[skel]

        # L0 rows stay zero.

        # ---- rescale duration histograms by surviving-exit fraction
        with np.errstate(divide="ignore", invalid="ignore"):
            frac = np.where(p.exits_g > 0, ex / p.exits_g, 0.0)
        dur_hist = p.dur_hist * frac[:, :, None]
        dur_sum = p.dur_sum * frac
        dur_cnt = p.dur_cnt * frac

        # ---- scalars survive only if the bucket that produces them survives
        bfrac = np.where(p.cnt_bkt > 0, cnt / np.maximum(p.cnt_bkt, 1e-9), 0.0)
        sc = p.scalars.copy()
        B = GR.B
        gate = {
            1: B["sched"], 2: B["sched"], 3: B["sched"], 4: B["sched"], 5: B["sched"],
            6: B["block"], 7: B["block"], 8: B["block"],
            9: B["net"], 10: B["sock"],
        }
        for col, bkt in gate.items():
            sc[:, col] *= bfrac[:, bkt]
        sc[:, 0] = cnt.sum(1)
        sc[:, 11] = byts.sum(1)

        return Retained(
            pack=p,
            decision=d,
            cnt_bkt=cnt,
            bytes_bkt=byts,
            dur_hist=dur_hist,
            dur_sum=dur_sum,
            dur_cnt=dur_cnt,
            scalars=sc,
            level=level,
            snap_windows=snap_windows,
            snap_truncated=snap_truncated,
        )


@dataclass
class Retained:
    pack: TracePack
    decision: Decision
    cnt_bkt: np.ndarray
    bytes_bkt: np.ndarray
    dur_hist: np.ndarray
    dur_sum: np.ndarray
    dur_cnt: np.ndarray
    scalars: np.ndarray
    level: np.ndarray
    snap_windows: np.ndarray
    snap_truncated: int

    # ---------------------------------------------------------------- measures
    @property
    def bytes_total(self) -> float:
        return float(self.bytes_bkt.sum())

    @property
    def byte_fraction(self) -> float:
        return self.bytes_total / max(self.pack.total_bytes_l3, 1.0)

    def critical_event_recall(self) -> float:
        """
        P3 in plan.md s3: of the events inside the injection window that belong to
        the target container, what fraction survived?  Needs no model at all, which
        is why it is the first number a reviewer will check.
        """
        p = self.pack
        inj = set(p.injection_windows.tolist())
        tgt = set(p.target_slots)
        sel = np.fromiter(
            ((w in inj) and (s in tgt) for w, s in zip(p.row_window, p.row_slot)),
            dtype=bool,
            count=p.R,
        )
        if not sel.any():
            return float("nan")
        kept = self.cnt_bkt[sel].sum()
        total = p.cnt_bkt[sel].sum()
        return float(kept / total) if total else float("nan")

    def escalation_stats(self) -> dict:
        lv = self.level
        on = lv >= L2
        transitions = int(np.sum(lv[1:] != lv[:-1]))
        runs = int(np.sum(on[1:] & ~on[:-1])) + int(bool(on.size and on[0]))
        return {
            "escalations": runs,
            "level_transitions": transitions,
            "windows_on": int(on.sum()),
            "duty_cycle": float(on.mean()) if on.size else 0.0,
            "snap_windows": int(self.snap_windows.sum()),
            "snap_truncated_by_buffer": self.snap_truncated,
        }

    def time_to_detect_s(self) -> float:
        """
        Seconds from injection start to the first window the CONTROLLER escalated.

        Scheduled baseline samples are excluded: they fire on a fixed clock, so one
        always lands soon after the fault starts, and counting them would report a
        near-zero detection time for a controller that had not detected anything.
        """
        p = self.pack
        inj = p.injection_windows
        if inj.size == 0:
            return float("nan")
        esc = self.level >= L2
        sched = self.decision.extra.get("scheduled")
        if sched is not None:
            esc = esc & ~np.asarray(sched, dtype=bool)
        on = np.flatnonzero(esc)
        after = on[on >= inj[0]]
        if after.size == 0:
            return float("inf")
        return float((after[0] - inj[0]) / WINDOWS_PER_S)

    def summary(self) -> dict:
        return {
            "run_id": self.pack.run_id,
            "family": self.pack.family,
            "policy": self.decision.name,
            "bytes_retained": self.bytes_total,
            "bytes_full": self.pack.total_bytes_l3,
            "byte_fraction": self.byte_fraction,
            "critical_event_recall": self.critical_event_recall(),
            "time_to_detect_s": self.time_to_detect_s(),
            **self.escalation_stats(),
        }
