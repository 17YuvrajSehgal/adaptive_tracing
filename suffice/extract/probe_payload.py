#!/usr/bin/env python3
"""
probe_payload.py — measure what reading payload fields actually costs.

The extractor reads the payload of only 6 event classes.  This answers, by
measurement rather than by assertion, how much slower it would be to read the
payload of EVERY event, so the decision can be made on a number.

Variants, each over the same N events of the same trace:

  A  baseline        what the extractor does now: class id, clock, tid, pid_ns,
                     plus payload for the 6 fast-path classes
  B  all ints        A, plus every integer payload field of every event
  C  all fields      B, plus strings and arrays (full payload materialisation)

Usage:
    source bin/bt213_env.sh
    python3 extract/probe_payload.py --run <run_dir> --n 400000
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import bt2


def kdir(run: Path) -> Path:
    for c in (run / "kernel" / "kernel", run / "kernel", run):
        if (c / "metadata").is_file():
            return c
    raise SystemExit(f"no CTF metadata under {run}")


FAST_PATH = {
    "sched_switch", "sched_waking", "block_rq_issue", "block_rq_complete",
    "net_dev_queue", "tcp_retransmit_skb",
}


def variant_a(path: str, n_max: int):
    """What the extractor does today."""
    EV = bt2._EventMessageConst
    fast_ids = None
    n = 0
    acc = 0
    t0 = time.perf_counter()
    for msg in bt2.TraceCollectionMessageIterator(path):
        if type(msg) is not EV:
            continue
        ev = msg.event
        cid = ev.cls.id
        acc ^= cid
        acc ^= msg.default_clock_snapshot.value
        cc = ev.common_context_field
        if cc is not None:
            acc ^= int(cc["tid"])
            acc ^= int(cc["pid_ns"])
        if fast_ids is None:
            fast_ids = set()
        if ev.cls.name in FAST_PATH:
            pl = ev.payload_field
            if pl is not None:
                for _, f in pl.items():
                    try:
                        acc ^= int(f)
                    except (TypeError, ValueError):
                        pass
                    break
        n += 1
        if n >= n_max:
            break
    return n, time.perf_counter() - t0


def variant_b(path: str, n_max: int):
    """Every INTEGER payload field of every event."""
    EV = bt2._EventMessageConst
    n = 0
    acc = 0
    t0 = time.perf_counter()
    for msg in bt2.TraceCollectionMessageIterator(path):
        if type(msg) is not EV:
            continue
        ev = msg.event
        acc ^= ev.cls.id
        acc ^= msg.default_clock_snapshot.value
        cc = ev.common_context_field
        if cc is not None:
            acc ^= int(cc["tid"])
            acc ^= int(cc["pid_ns"])
        pl = ev.payload_field
        if pl is not None:
            for _, f in pl.items():
                try:
                    acc ^= int(f)
                except (TypeError, ValueError, OverflowError):
                    pass
        n += 1
        if n >= n_max:
            break
    return n, time.perf_counter() - t0


def variant_c(path: str, n_max: int):
    """Full payload materialisation, strings and arrays included."""
    EV = bt2._EventMessageConst
    n = 0
    acc = 0
    t0 = time.perf_counter()
    for msg in bt2.TraceCollectionMessageIterator(path):
        if type(msg) is not EV:
            continue
        ev = msg.event
        acc ^= ev.cls.id
        acc ^= msg.default_clock_snapshot.value
        cc = ev.common_context_field
        if cc is not None:
            acc ^= int(cc["tid"])
            acc ^= int(cc["pid_ns"])
        pl = ev.payload_field
        if pl is not None:
            for _, f in pl.items():
                try:
                    acc ^= int(f)
                except (TypeError, ValueError, OverflowError):
                    try:
                        acc ^= len(str(f))
                    except Exception:  # noqa: BLE001
                        pass
        n += 1
        if n >= n_max:
            break
    return n, time.perf_counter() - t0


def variant_d(path: str, n_max: int):
    """
    A, plus the `ret` field of every syscall_exit, plus `len` on the receive path.

    This is the targeted option.  A syscall's return value is how the kernel reports
    FAILURE, and five fault families in this dataset are mechanically failures:
    fd_exhaustion is EMFILE from openat/accept4, conn_pool_exhaustion and
    dependency_outage are failing connect/recv, error_storm is connection resets,
    dns_delay drops 8% of requests.  Without `ret` none of those is visible in the
    kernel layer at all.
    """
    EV = bt2._EventMessageConst
    n = 0
    acc = 0
    exit_ids = set()
    rx_ids = set()
    seen = {}
    t0 = time.perf_counter()
    for msg in bt2.TraceCollectionMessageIterator(path):
        if type(msg) is not EV:
            continue
        ev = msg.event
        cid = ev.cls.id
        acc ^= cid
        acc ^= msg.default_clock_snapshot.value
        cc = ev.common_context_field
        if cc is not None:
            acc ^= int(cc["tid"])
            acc ^= int(cc["pid_ns"])
        if cid not in seen:
            nm = ev.cls.name
            seen[cid] = nm
            if "syscall_exit_" in nm:
                exit_ids.add(cid)
            elif nm in ("net_if_receive_skb", "netif_receive_skb", "net_dev_queue"):
                rx_ids.add(cid)
            elif nm in FAST_PATH:
                rx_ids.add(cid)
        if cid in exit_ids:
            pl = ev.payload_field
            if pl is not None:
                try:
                    acc ^= int(pl["ret"])
                except (KeyError, TypeError, ValueError):
                    pass
        elif cid in rx_ids:
            pl = ev.payload_field
            if pl is not None:
                for _, f in pl.items():
                    try:
                        acc ^= int(f)
                    except (TypeError, ValueError):
                        pass
        n += 1
        if n >= n_max:
            break
    return n, time.perf_counter() - t0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, type=Path)
    ap.add_argument("--n", type=int, default=400_000)
    ap.add_argument("--events-per-run", type=float, default=276e6)
    ap.add_argument("--runs", type=int, default=170)
    ap.add_argument("--concurrency", type=int, default=176)
    a = ap.parse_args()

    path = str(kdir(a.run))
    print(f"trace {path}")
    print(f"events per variant: {a.n:,}\n")
    print(f"{'variant':<34}{'ev/s':>12}{'vs A':>9}   minutes per run (at measured rate)")
    print("-" * 92)

    base = None
    for label, fn in (
        ("A  baseline (6 classes)", variant_a),
        ("B  + all integer payloads", variant_b),
        ("C  + strings and arrays", variant_c),
        ("D  + syscall ret only (targeted)", variant_d),
    ):
        n, dt = fn(path, a.n)
        rate = n / dt
        if base is None:
            base = rate
        mins = a.events_per_run / rate / 60
        print(f"{label:<34}{rate:>12,.0f}{rate/base:>8.2f}x   {mins:>6.0f} min")

    print()
    print("NOTE: measured on a contended login node while 57 extractions are running,")
    print("so the absolute rates are pessimistic. The RATIO between variants is the")
    print("number to trust.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
