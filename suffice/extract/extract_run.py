#!/usr/bin/env python3
"""
extract_run.py — the ONE pass over a run's CTF trace.

There is time for exactly one pass over 8 TB (research-docs/submission-plan.md s8), so this emits
everything the model, the replay simulator and the byte ledger need, together.

Unit of output: one row per (100 ms window, container) that saw any event.

    row_window   int32    window index, anchored to the UTC 100 ms grid
    row_slot     int16    index into `ns_values` / `slot_container`
    counts       CSR over the CTF event-class id space (exact, full vocabulary)
    dur_hist     int32 [R, 6, 16]   syscall duration, per group, log bins
    dur_sum/cnt  float64[R, 6]      so means survive the binning
    scalars      float64[R, 16]     things not derivable from counts
    tokens       int16  ragged, first 64 class ids in the cell (ordering ablation)

Why counts are stored over the FULL class vocabulary rather than bucketed: the
replay simulator must be able to price an arbitrary event-class mask, and a
bucket average would turn the byte ledger from a measurement into an estimate.
Sparse CSR makes that affordable (~50 nonzeros per cell).

Container attribution goes through `pid_ns`, which Docker always makes private
per container, joined to names via meta/top_*.  The ns-inode table that
collect_trace.sh intends to write does NOT exist in the data -- see
research-docs/microservice-trace-dataset.md s5.

Usage:
    source bin/bt213_env.sh
    python3 extract/extract_run.py --run <run_dir> --out <out_dir> [--max-events N]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import bt2  # noqa: E402

from extract.ctf_meta import CtfMeta  # noqa: E402
from extract import groups as GR  # noqa: E402

WINDOW_NS = 100_000_000          # 100 ms
MAX_SLOTS = 96                   # pid_ns namespaces per run; SS sees 21, TT ~50
MAX_TOKENS = 64                  # per cell, for the ordering ablation only
MAX_PIDS_PER_SLOT = 2000         # pid sample used to name the namespace
ID_BUDGET_PER_SLOT = 20_000      # events per slot for which we also read pid+procname

# ---------------------------------------------------------------- new in v3
# Errnos worth their own column. Chosen from the fault catalogue, not from a
# generic list: each one IS the mechanism of a family in this dataset.
ERRNO_COLS = [
    (-11,  "EAGAIN"),        # would block: conn_pool, queue_backlog
    (-24,  "EMFILE"),        # per-process fd limit: fd_exhaustion
    (-23,  "ENFILE"),        # system-wide fd limit: fd_exhaustion
    (-104, "ECONNRESET"),    # peer reset: error_storm
    (-110, "ETIMEDOUT"),     # dependency_outage, slow_db
    (-111, "ECONNREFUSED"),  # dependency_outage
    (-32,  "EPIPE"),         # error_storm
    (-2,   "ENOENT"),
    (-4,   "EINTR"),
    (-115, "EINPROGRESS"),
    (-98,  "EADDRINUSE"),
    (-12,  "ENOMEM"),        # anomaly_mem, svc_mem_cap
    (-28,  "ENOSPC"),        # anomaly_disk
]
ERRNO_INDEX = {e: i for i, (e, _) in enumerate(ERRNO_COLS)}

# retstat: what the kernel said about SUCCESS and VOLUME.
# A syscall return value is the only place failure is reported, and five fault
# families here are mechanically failures. Measured cost of reading it: +6%
# extraction time (probe_payload.py variant D).
RS = {}
for _i, _g in enumerate(GR.DUR_GROUPS):
    RS["fail_" + _g] = _i                       # 0..5  failures per syscall group
for _i, (_e, _n) in enumerate(ERRNO_COLS):
    RS["errno_" + _n] = 6 + _i                  # 6..18 named errnos
RS["errno_other"] = 6 + len(ERRNO_COLS)         # 19
RS["n_fail"] = RS["errno_other"] + 1            # 20
RS["bytes_file"] = RS["n_fail"] + 1             # 21  sum of positive ret, file
RS["bytes_net"] = RS["n_fail"] + 2              # 22  sum of positive ret, net
RS["n_ok"] = RS["n_fail"] + 3                   # 23  successful calls
N_RETSTAT = RS["n_ok"] + 1

# sched_detail: prev_state tells apart "preempted" from "blocked on I/O", and the
# priority fields ARE the mechanism of priority_inversion. Both live in
# sched_switch, whose payload we already open, so these two cost nothing.
PREV_STATE_BUCKETS = [0, 1, 2, 4, 8, 16, 32, 64, 128]      # +1 for other
N_PREV_STATE = len(PREV_STATE_BUCKETS) + 1
PRIO_EDGES = [0, 10, 20, 21, 40, 100, 140]                 # next_prio buckets
N_PRIO = len(PRIO_EDGES) + 1
N_SCHED_DETAIL = N_PREV_STATE + N_PRIO + 1                 # +1 prio-change count

# scalars, frozen column order
SC = {
    "n_events": 0,
    "n_distinct_tid": 1,
    "n_involuntary_switch": 2,
    "runq_delay_sum_ns": 3,
    "runq_delay_cnt": 4,
    "runq_delay_max_ns": 5,
    "block_svc_sum_ns": 6,
    "block_svc_cnt": 7,
    "block_bytes": 8,
    "net_tx_bytes": 9,
    "n_tcp_retrans": 10,
    "bytes_exact": 11,
    "n_sys_entry": 12,
    "n_sys_exit": 13,
    "sys_dur_sum_ns": 14,
    "n_unmatched_exit": 15,
}
N_SCALARS = len(SC)


# ---------------------------------------------------------------- run identity
RUN_RE = re.compile(
    r"^(?P<prefix>tt_)?(?P<family>.+?)_(?P<intensity>aggressive|subtle|none)"
    r"_(?P<workload>steady|burst)_r(?P<repeat>\d+)$"
)


def parse_run_id(run_id: str) -> dict:
    m = RUN_RE.match(run_id)
    if not m:
        return {"family": run_id, "intensity": "?", "workload": "?", "repeat": -1}
    d = m.groupdict()
    return {
        "family": d["family"],
        "intensity": d["intensity"],
        "workload": d["workload"],
        "repeat": int(d["repeat"]),
    }


def kernel_dir(run: Path) -> Path:
    for cand in (run / "kernel" / "kernel", run / "kernel", run):
        if (cand / "metadata").is_file():
            return cand
    raise SystemExit(f"no CTF metadata under {run}")


# ------------------------------------------------------------ container tables
def container_pids(meta_dir: Path) -> dict[str, set[int]]:
    """
    Union, over all 21 snapshots, of the host PIDs `docker top` attributed to each
    container.

    PIDs, not TIDs: `docker top <c> -eo pid,tid,...` runs ps WITHOUT -L, so it lists
    only the container's processes.  A Java service shows two rows (java.sh and java)
    even though it runs hundreds of threads.  Every one of those threads carries the
    same `pid` in the kernel event's common context, so matching on pid resolves the
    whole container; matching on tid resolves almost nothing.  Measured: tid-matching
    named 6 of 21 namespaces, pid-matching names all the app containers.

    Infra containers (prometheus, grafana, cadvisor, otel-collector, toxiproxy,
    alertmanager) are deliberately absent -- collect_trace.sh filters container_list
    by CONTAINER_REGEX -- so they fall through to the procname heuristic, which is
    fine because they are never a fault target.
    """
    out: dict[str, set[int]] = defaultdict(set)
    for f in meta_dir.glob("top_*.txt"):
        name = f.name[len("top_"):]
        for tag in ("_start.txt", "_end.txt"):
            if name.endswith(tag):
                name = name[: -len(tag)]
                break
        else:
            name = re.sub(r"_tick_\d{8}T\d{6}Z\.txt$", "", name)
        try:
            lines = f.read_text(errors="replace").splitlines()
        except OSError:
            continue
        for ln in lines[1:]:                       # skip header
            parts = ln.split()
            if len(parts) < 1:
                continue
            try:
                out[name].add(int(parts[0]))       # PID column
            except ValueError:
                continue
    return dict(out)


def resolve_slots(
    slot_pids: dict[int, set[int]],
    slot_procs: dict[int, dict[str, int]],
    cpids: dict[str, set[int]],
    host_slot: int | None,
) -> tuple[dict[int, str], dict[int, int]]:
    """slot -> container name, and slot -> number of matching pids (the evidence)."""
    names: dict[int, str] = {}
    evidence: dict[int, int] = {}
    for slot, pids in slot_pids.items():
        best, best_n = None, 0
        for cname, cp in cpids.items():
            k = len(pids & cp)
            if k > best_n:
                best, best_n = cname, k
        evidence[slot] = best_n
        if best is not None and best_n > 0:
            names[slot] = best
        else:
            top = max(slot_procs.get(slot, {}).items(), key=lambda kv: kv[1], default=None)
            names[slot] = f"__unresolved__{top[0]}" if top else "__unresolved__"
    if host_slot is not None:
        names[host_slot] = "__host__"
        evidence[host_slot] = -1
    return names, evidence


# --------------------------------------------------------------------- extract
def extract(run: Path, out_dir: Path, max_events: int | None = None,
            progress_every: int = 20_000_000) -> dict:
    t_start = time.perf_counter()
    kdir = kernel_dir(run)
    meta = CtfMeta(kdir / "metadata")
    class_names = meta.name_list()
    n_classes = len(class_names)
    size_of = meta.size_array().astype(np.float64)
    tab = GR.build_tables(class_names)

    sysphase = tab["sysphase"]
    durgroup = tab["durgroup"]
    is_switch = tab["is_sched_switch"]
    is_waking = tab["is_sched_waking"]
    is_blk_i = tab["is_block_issue"]
    is_blk_c = tab["is_block_complete"]
    is_netq = tab["is_net_queue"]
    is_retr = tab["is_tcp_retrans"]
    ret_bytes = tab["ret_is_bytes"]

    bin_edges = GR.DUR_BIN_EDGES_NS
    n_bins = GR.N_DUR_BINS
    n_dgroups = GR.N_DUR_GROUPS

    # ---- ground truth / phase labels ------------------------------------
    gt = None
    gt_path = run / "ground_truth.json"
    if gt_path.is_file():
        gt = json.loads(gt_path.read_text())

    def utc_to_ns(s: str) -> int:
        import datetime as dt

        return int(
            dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")
            .replace(tzinfo=dt.timezone.utc)
            .timestamp()
            * 1e9
        )

    inj_start_ns = utc_to_ns(gt["fault"]["injection_start_utc"]) if gt else -1
    inj_end_ns = utc_to_ns(gt["fault"]["injection_end_utc"]) if gt else -1

    # ---- per-window accumulators (streaming: the muxed iterator is ordered)
    w_counts = np.zeros((MAX_SLOTS, n_classes), dtype=np.int32)
    w_dur = np.zeros((MAX_SLOTS, n_dgroups, n_bins), dtype=np.int32)
    w_dsum = np.zeros((MAX_SLOTS, n_dgroups), dtype=np.float64)
    w_dcnt = np.zeros((MAX_SLOTS, n_dgroups), dtype=np.float64)
    w_scal = np.zeros((MAX_SLOTS, N_SCALARS), dtype=np.float64)
    w_ret = np.zeros((MAX_SLOTS, N_RETSTAT), dtype=np.float64)
    w_sd = np.zeros((MAX_SLOTS, N_SCHED_DETAIL), dtype=np.float64)
    w_tids: dict[int, set] = defaultdict(set)
    w_toks: dict[int, list] = defaultdict(list)
    touched: set[int] = set()

    # ---- output accumulators --------------------------------------------
    o_win: list[int] = []
    o_slot: list[int] = []
    o_idx: list[np.ndarray] = []
    o_val: list[np.ndarray] = []
    o_nnz: list[int] = []
    o_dur: list[np.ndarray] = []
    o_dsum: list[np.ndarray] = []
    o_dcnt: list[np.ndarray] = []
    o_scal: list[np.ndarray] = []
    o_ret: list[np.ndarray] = []
    o_sd: list[np.ndarray] = []
    o_tok: list[np.ndarray] = []
    o_toklen: list[int] = []

    def flush(widx: int):
        for s in touched:
            row = w_counts[s]
            nz = np.flatnonzero(row)
            if nz.size == 0 and w_scal[s, 0] == 0:
                continue
            o_win.append(widx)
            o_slot.append(s)
            o_idx.append(nz.astype(np.int32))
            o_val.append(row[nz].copy())
            o_nnz.append(int(nz.size))
            o_dur.append(w_dur[s].copy())
            o_dsum.append(w_dsum[s].copy())
            o_dcnt.append(w_dcnt[s].copy())
            sc = w_scal[s].copy()
            sc[SC["n_distinct_tid"]] = len(w_tids[s])
            sc[SC["bytes_exact"]] = float(size_of[nz] @ row[nz])
            o_scal.append(sc)
            o_ret.append(w_ret[s].copy())
            o_sd.append(w_sd[s].copy())
            tk = np.asarray(w_toks[s][:MAX_TOKENS], dtype=np.int16)
            o_tok.append(tk)
            o_toklen.append(int(tk.size))
            # reset just this slot
            row[nz] = 0
            w_dur[s].fill(0)
            w_dsum[s].fill(0)
            w_dcnt[s].fill(0)
            w_scal[s].fill(0)
            w_ret[s].fill(0)
            w_sd[s].fill(0)
            w_tids[s].clear()
            w_toks[s].clear()
        touched.clear()

    # ---- cross-window pending state -------------------------------------
    sys_pending: dict[int, tuple[int, int]] = {}   # tid -> (durgroup, entry_ts)
    wake_ts: dict[int, int] = {}                   # tid -> waking ts
    blk_pending: dict[tuple, tuple[int, int]] = {}  # (dev,sector) -> (ts,bytes)
    tid_ns: dict[int, int] = {}                    # tid -> slot

    ns_to_slot: dict[int, int] = {}
    ns_values: list[int] = []
    slot_pids_all: dict[int, set[int]] = defaultdict(set)
    slot_procs: dict[int, dict[str, int]] = defaultdict(dict)
    slot_proc_budget: dict[int, int] = defaultdict(int)

    # ---- the pass --------------------------------------------------------
    EV = bt2._EventMessageConst
    it = bt2.TraceCollectionMessageIterator(str(kdir))

    n = 0
    cur_w = -1
    raw0 = None
    utc0 = None
    win0_utc_ns = None
    last_raw = 0
    overflow_slots = 0

    for msg in it:
        if type(msg) is not EV:
            continue
        snap = msg.default_clock_snapshot
        raw = snap.value
        ev = msg.event
        cid = ev.cls.id

        if raw0 is None:
            raw0 = raw
            utc0 = snap.ns_from_origin
            win0_utc_ns = (utc0 // WINDOW_NS) * WINDOW_NS
        last_raw = raw

        widx = (raw + (utc0 - raw0) - win0_utc_ns) // WINDOW_NS
        if widx != cur_w:
            if cur_w >= 0 and widx > cur_w:
                flush(cur_w)
            cur_w = widx

        cc = ev.common_context_field
        if cc is None:
            continue
        tid = int(cc["tid"])
        ns = int(cc["pid_ns"])

        slot = ns_to_slot.get(ns)
        if slot is None:
            if len(ns_values) >= MAX_SLOTS:
                overflow_slots += 1
                continue
            slot = len(ns_values)
            ns_to_slot[ns] = slot
            ns_values.append(ns)

        tid_ns[tid] = slot
        touched.add(slot)
        w_counts[slot, cid] += 1
        w_scal[slot, 0] += 1.0
        ts = w_tids[slot]
        if len(ts) < 4000:
            ts.add(tid)
        tk = w_toks[slot]
        if len(tk) < MAX_TOKENS:
            tk.append(cid)
        # pid + procname are only needed to NAME the namespace, so they are read
        # under a per-slot budget: the cost stops once a slot is identified.
        b = slot_proc_budget[slot]
        if b < ID_BUDGET_PER_SLOT:
            slot_proc_budget[slot] = b + 1
            sp = slot_pids_all[slot]
            if len(sp) < MAX_PIDS_PER_SLOT:
                sp.add(int(cc["pid"]))
            p = str(cc["procname"])
            slot_procs[slot][p] = slot_procs[slot].get(p, 0) + 1

        # ---- syscall duration -------------------------------------------
        ph = sysphase[cid]
        if ph:
            if ph == 1:
                sys_pending[tid] = (durgroup[cid], raw)
                w_scal[slot, 12] += 1.0
            else:
                w_scal[slot, 13] += 1.0
                g0 = int(durgroup[cid])
                # THE RETURN VALUE. Negative means the call failed, and failure is
                # what fd_exhaustion, conn_pool_exhaustion, dependency_outage and
                # error_storm actually ARE. Positive means bytes moved, for the
                # read/write/send/recv family.
                try:
                    rv = int(ev.payload_field["ret"])
                except (KeyError, TypeError, ValueError):
                    rv = None
                if rv is not None:
                    if rv < 0:
                        w_ret[slot, RS["n_fail"]] += 1.0
                        if g0 >= 0:
                            w_ret[slot, g0] += 1.0
                        ei = ERRNO_INDEX.get(rv)
                        w_ret[slot, (6 + ei) if ei is not None
                              else RS["errno_other"]] += 1.0
                    else:
                        w_ret[slot, RS["n_ok"]] += 1.0
                        # Only count it as BYTES when the syscall actually returns
                        # a byte count. mmap returns an address, openat a file
                        # descriptor, lseek an offset.
                        if ret_bytes[cid]:
                            if g0 == 0:
                                w_ret[slot, RS["bytes_file"]] += rv
                            elif g0 == 1:
                                w_ret[slot, RS["bytes_net"]] += rv
                p = sys_pending.pop(tid, None)
                if p is None:
                    w_scal[slot, 15] += 1.0
                else:
                    g = g0
                    if g < 0:
                        g = int(p[0])
                    d = raw - p[1]
                    if d >= 0:
                        b = int(np.searchsorted(bin_edges, d, side="right")) - 1
                        if b < 0:
                            b = 0
                        elif b >= n_bins:
                            b = n_bins - 1
                        w_dur[slot, g, b] += 1
                        w_dsum[slot, g] += d
                        w_dcnt[slot, g] += 1.0
                        w_scal[slot, 14] += d
            n += 1
            if max_events and n >= max_events:
                break
            if progress_every and n % progress_every == 0:
                el = time.perf_counter() - t_start
                print(f"    {n/1e6:7.1f}M ev  {n/el/1e3:6.1f}k ev/s  w={cur_w}",
                      flush=True)
            continue

        # ---- payload fast paths -----------------------------------------
        if is_switch[cid]:
            pl = ev.payload_field
            try:
                ps = int(pl["prev_state"])
                if ps == 0:
                    w_scal[slot, 2] += 1.0
                # The FULL state, not just "was it 0". State 2 is uninterruptible
                # sleep, i.e. blocked on I/O, which is a different diagnosis from
                # state 1, ordinary sleeping. Collapsing them loses that.
                try:
                    bi = PREV_STATE_BUCKETS.index(ps)
                except ValueError:
                    bi = N_PREV_STATE - 1
                w_sd[slot, bi] += 1.0
                # Priority. This IS the mechanism of priority_inversion, and we were
                # discarding it from an event whose payload we already open.
                npr = int(pl["next_prio"])
                ppr = int(pl["prev_prio"])
                k = 0
                while k < len(PRIO_EDGES) and npr >= PRIO_EDGES[k]:
                    k += 1
                w_sd[slot, N_PREV_STATE + k] += 1.0
                if npr != ppr:
                    w_sd[slot, N_SCHED_DETAIL - 1] += 1.0
                nxt = int(pl["next_tid"])
            except (KeyError, TypeError, ValueError):
                nxt = -1
            if nxt >= 0:
                wt = wake_ts.pop(nxt, None)
                if wt is not None:
                    d = raw - wt
                    if d >= 0:
                        tslot = tid_ns.get(nxt, slot)
                        touched.add(tslot)
                        w_scal[tslot, 3] += d
                        w_scal[tslot, 4] += 1.0
                        if d > w_scal[tslot, 5]:
                            w_scal[tslot, 5] = d
        elif is_waking[cid]:
            try:
                wake_ts[int(ev.payload_field["tid"])] = raw
            except (KeyError, TypeError):
                pass
        elif is_blk_i[cid]:
            pl = ev.payload_field
            try:
                key = (int(pl["dev"]), int(pl["sector"]))
                nb = int(pl["bytes"])
            except (KeyError, TypeError):
                key, nb = None, 0
            if key is not None:
                blk_pending[key] = (raw, nb)
                w_scal[slot, 8] += nb
        elif is_blk_c[cid]:
            pl = ev.payload_field
            try:
                key = (int(pl["dev"]), int(pl["sector"]))
            except (KeyError, TypeError):
                key = None
            if key is not None:
                p = blk_pending.pop(key, None)
                if p is not None and raw >= p[0]:
                    w_scal[slot, 6] += raw - p[0]
                    w_scal[slot, 7] += 1.0
        elif is_netq[cid]:
            try:
                w_scal[slot, 9] += int(ev.payload_field["len"])
            except (KeyError, TypeError):
                pass
        elif is_retr[cid]:
            w_scal[slot, 10] += 1.0

        n += 1
        if max_events and n >= max_events:
            break
        if progress_every and n % progress_every == 0:
            el = time.perf_counter() - t_start
            print(f"    {n/1e6:7.1f}M ev  {n/el/1e3:6.1f}k ev/s  w={cur_w}", flush=True)

    if cur_w >= 0:
        flush(cur_w)

    # ---- assemble --------------------------------------------------------
    R = len(o_win)
    if R == 0:
        raise SystemExit(f"{run.name}: no rows produced")

    indptr = np.zeros(R + 1, dtype=np.int64)
    np.cumsum(np.asarray(o_nnz, dtype=np.int64), out=indptr[1:])
    tokptr = np.zeros(R + 1, dtype=np.int64)
    np.cumsum(np.asarray(o_toklen, dtype=np.int64), out=tokptr[1:])

    n_windows = int(max(o_win)) + 1
    win_utc = win0_utc_ns + np.arange(n_windows, dtype=np.int64) * WINDOW_NS

    phase = np.zeros(n_windows, dtype=np.int8)       # 0 baseline, 1 injection, 2 recovery
    if inj_start_ns > 0:
        phase[(win_utc >= inj_start_ns) & (win_utc < inj_end_ns)] = 1
        phase[win_utc >= inj_end_ns] = 2

    cpids = container_pids(run / "meta")
    host_ns_val = _host_ns(slot_procs, ns_values)
    host_slot = ns_to_slot.get(host_ns_val) if host_ns_val is not None else None
    slot_names, slot_evidence = resolve_slots(
        dict(slot_pids_all), dict(slot_procs), cpids, host_slot
    )

    ident = parse_run_id(run.name)
    info = {
        "run_id": run.name,
        "app": "trainticket" if run.name.startswith("tt_") else "sockshop",
        "recipe": run.parent.name,
        **ident,
        "n_events": int(n),
        "n_rows": int(R),
        "n_windows": int(n_windows),
        "window_ns": WINDOW_NS,
        "win0_utc_ns": int(win0_utc_ns),
        "utc0_ns": int(utc0),
        "raw0": int(raw0),
        "raw_last": int(last_raw),
        "injection_start_ns": int(inj_start_ns),
        "injection_end_ns": int(inj_end_ns),
        "target_service": (gt or {}).get("fault", {}).get("target_service"),
        "fault_scope": (gt or {}).get("fault", {}).get("scope"),
        "expected_modality": (gt or {}).get("fault", {}).get("expected_winning_modality"),
        "slot_container": {str(k): v for k, v in slot_names.items()},
        "slot_pid_evidence": {str(k): int(v) for k, v in slot_evidence.items()},
        "n_slots_resolved": sum(
            1 for v in slot_names.values() if not v.startswith("__unresolved__")
        ),
        "ns_values": ns_values,
        "overflow_slot_events": int(overflow_slots),
        "unmatched_sys_pending": len(sys_pending),
        "schema_version": 3,
        "retstat_cols": dict(RS),
        "errno_cols": [n for _, n in ERRNO_COLS] + ["other"],
        "prev_state_buckets": [str(x) for x in PREV_STATE_BUCKETS] + ["other"],
        "prio_edges": PRIO_EDGES,
        "ctf_fixed_overhead_bytes": meta.fixed_overhead_bytes,
        "ctf_n_classes": n_classes,
        "ctf_n_inexact": int((~meta.exact_array()).sum()),
        "disk_bytes": int(sum(p.stat().st_size for p in kdir.glob("channel*"))),
        "extract_seconds": round(time.perf_counter() - t_start, 2),
        "extract_rate_ev_s": round(n / max(1e-9, time.perf_counter() - t_start), 1),
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    np.savez(
        out_dir / f"{run.name}.npz",
        row_window=np.asarray(o_win, dtype=np.int32),
        row_slot=np.asarray(o_slot, dtype=np.int16),
        counts_indptr=indptr,
        counts_idx=np.concatenate(o_idx) if R else np.zeros(0, np.int32),
        counts_val=np.concatenate(o_val) if R else np.zeros(0, np.int32),
        dur_hist=np.stack(o_dur).astype(np.int32),
        dur_sum=np.stack(o_dsum).astype(np.float64),
        dur_cnt=np.stack(o_dcnt).astype(np.float64),
        scalars=np.stack(o_scal).astype(np.float64),
        retstat=np.stack(o_ret).astype(np.float32),
        sched_detail=np.stack(o_sd).astype(np.float32),
        tokens=np.concatenate(o_tok) if R else np.zeros(0, np.int16),
        tokens_indptr=tokptr,
        window_utc_ns=win_utc,
        window_phase=phase,
        class_names=np.asarray(class_names, dtype=object),
        class_size=meta.size_array(),
        class_exact=meta.exact_array(),
        class_bucket=GR.build_tables(class_names)["bucket"],
        info=json.dumps(info),
    )
    return info


def _host_ns(slot_procs, ns_values):
    """The host namespace is the one running swapper/kworker."""
    for slot, procs in slot_procs.items():
        if any(p.startswith("swapper") or p.startswith("kworker") for p in procs):
            return ns_values[slot]
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--max-events", type=int, default=None)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    dest = a.out / f"{a.run.name}.npz"
    if dest.exists() and not a.force:
        print(f"skip (exists): {dest}")
        return 0

    info = extract(a.run, a.out, a.max_events)
    print(json.dumps({k: v for k, v in info.items()
                      if k not in ("slot_container", "ns_values")}, indent=1))
    print("slot -> container:")
    for k, v in sorted(info["slot_container"].items(), key=lambda kv: int(kv[0])):
        print(f"  {k:>3} {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
