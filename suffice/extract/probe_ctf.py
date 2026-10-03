#!/usr/bin/env python3
"""
probe_ctf.py — hour-1 reconnaissance on ONE run.

Answers the questions the extractor's design depends on, by measurement and not by
assumption:

  1. Can bt2 (2.1.3) open the CTF 2 trace at all?
  2. What is the sustained events/s for progressively more field access?
     -> this is the gate in plan.md s10: if the full-access rate is < 80k ev/s we must
        change the extraction strategy before launching 170 jobs.
  3. What is the clock semantics (raw value vs ns_from_origin) and does it line up with
     ground_truth.json's injection_start_utc?
  4. What does the event-class vocabulary look like (how many classes, which are hot)?
  5. Is pid_ns actually present and does it partition processes into containers?
  6. Rough bytes-per-event, for the cost model.

Usage:
    source bin/bt213_env.sh
    python3 extract/probe_ctf.py --run <run_dir> [--max-events 2000000]
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys
import time
from pathlib import Path

import bt2


# --------------------------------------------------------------------------- helpers
def human(n: float) -> str:
    for unit in ("", "K", "M", "G", "T"):
        if abs(n) < 1000:
            return f"{n:,.1f}{unit}"
        n /= 1000
    return f"{n:,.1f}P"


def kernel_dir(run: Path) -> Path:
    """Bundle layout is <run>/kernel/kernel/ (channel0_*, metadata, index/)."""
    for cand in (run / "kernel" / "kernel", run / "kernel", run):
        if (cand / "metadata").is_file():
            return cand
    raise SystemExit(f"no CTF metadata found under {run}")


# --------------------------------------------------------------------------- phases
def phase_raw(path: str, limit: int) -> tuple[int, float]:
    """Message loop only. Upper bound on achievable rate."""
    n = 0
    t0 = time.perf_counter()
    for msg in bt2.TraceCollectionMessageIterator(path):
        if type(msg) is bt2._EventMessageConst:
            n += 1
            if n >= limit:
                break
    return n, time.perf_counter() - t0


def phase_cls_ts(path: str, limit: int) -> tuple[int, float]:
    """+ event class id and clock value: the irreducible minimum for binning."""
    n = 0
    acc = 0
    t0 = time.perf_counter()
    for msg in bt2.TraceCollectionMessageIterator(path):
        if type(msg) is bt2._EventMessageConst:
            acc ^= msg.event.cls.id
            acc ^= msg.default_clock_snapshot.value
            n += 1
            if n >= limit:
                break
    return n, time.perf_counter() - t0


def phase_full(path: str, limit: int) -> tuple[int, float]:
    """+ the four common-context fields the extractor actually needs."""
    n = 0
    acc = 0
    t0 = time.perf_counter()
    for msg in bt2.TraceCollectionMessageIterator(path):
        if type(msg) is bt2._EventMessageConst:
            ev = msg.event
            acc ^= ev.cls.id
            acc ^= msg.default_clock_snapshot.value
            cc = ev.common_context_field
            if cc is not None:
                acc ^= int(cc["pid"])
                acc ^= int(cc["tid"])
                acc ^= int(cc["pid_ns"])
            n += 1
            if n >= limit:
                break
    return n, time.perf_counter() - t0


# --------------------------------------------------------------------------- survey
def survey(path: str, limit: int) -> dict:
    """One pass collecting vocabulary, ns partition, clock bounds, field layout."""
    cls_counts: collections.Counter = collections.Counter()
    pidns_counts: collections.Counter = collections.Counter()
    procname_by_pidns: dict[int, collections.Counter] = collections.defaultdict(
        collections.Counter
    )
    cc_fields: list[str] | None = None
    pkt_fields: list[str] | None = None
    first_ts = last_ts = None
    first_ns_origin = None
    payload_example: dict[str, list[str]] = {}

    n = 0
    for msg in bt2.TraceCollectionMessageIterator(path):
        if type(msg) is not bt2._EventMessageConst:
            continue
        ev = msg.event
        snap = msg.default_clock_snapshot
        ts = snap.value
        if first_ts is None:
            first_ts = ts
            try:
                first_ns_origin = snap.ns_from_origin
            except Exception as exc:  # noqa: BLE001
                first_ns_origin = f"unavailable: {exc}"
        last_ts = ts

        name = ev.cls.name
        cls_counts[name] += 1

        cc = ev.common_context_field
        if cc is not None:
            if cc_fields is None:
                cc_fields = sorted(dict(cc).keys())
            pn = int(cc["pid_ns"])
            pidns_counts[pn] += 1
            if len(procname_by_pidns[pn]) < 12:
                procname_by_pidns[pn][str(cc["procname"])] += 1

        if pkt_fields is None and ev.packet is not None:
            pc = ev.packet.context_field
            if pc is not None:
                pkt_fields = sorted(dict(pc).keys())

        if name not in payload_example and ev.payload_field is not None:
            try:
                payload_example[name] = sorted(dict(ev.payload_field).keys())
            except Exception:  # noqa: BLE001
                payload_example[name] = ["<unreadable>"]

        n += 1
        if n >= limit:
            break

    return {
        "n": n,
        "cls_counts": cls_counts,
        "pidns_counts": pidns_counts,
        "procname_by_pidns": procname_by_pidns,
        "cc_fields": cc_fields,
        "pkt_fields": pkt_fields,
        "first_ts": first_ts,
        "last_ts": last_ts,
        "first_ns_origin": first_ns_origin,
        "payload_example": payload_example,
    }


# --------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, type=Path)
    ap.add_argument("--max-events", type=int, default=2_000_000)
    ap.add_argument("--skip-timing", action="store_true")
    args = ap.parse_args()

    run = args.run
    kdir = kernel_dir(run)
    path = str(kdir)

    streams = sorted(p for p in kdir.iterdir() if p.name.startswith("channel"))
    total_bytes = sum(p.stat().st_size for p in streams)

    print("=" * 78)
    print(f"RUN          {run.name}")
    print(f"CTF dir      {kdir}")
    print(f"streams      {len(streams)}  ({human(total_bytes)}B on disk)")
    print("=" * 78)

    gt_path = run / "ground_truth.json"
    gt = json.loads(gt_path.read_text()) if gt_path.is_file() else None
    if gt:
        f = gt["fault"]
        print(f"fault        {f['name']}  scope={f['scope']}  target={f['target_service']}")
        print(f"injection    {f['injection_start_utc']} .. {f['injection_end_utc']}")

    # ---- throughput gate -------------------------------------------------
    if not args.skip_timing:
        print("\n--- THROUGHPUT (the plan.md s10 gate: full >= 80k ev/s) ---")
        lim = args.max_events
        for label, fn in (
            ("raw loop          ", phase_raw),
            ("+ cls.id + clock  ", phase_cls_ts),
            ("+ pid/tid/pid_ns  ", phase_full),
        ):
            n, dt = fn(path, lim)
            rate = n / dt if dt else float("inf")
            print(f"  {label} {n:>10,} ev in {dt:7.2f}s  = {human(rate)}ev/s")
            if fn is phase_full:
                est_events = total_bytes / (total_bytes / n * 1.0) if n else 0  # placeholder
                print(f"  {'':18} -> projected {total_bytes / (total_bytes/n):,.0f} ...")

    # ---- survey ----------------------------------------------------------
    print(f"\n--- SURVEY (first {args.max_events:,} events) ---")
    s = survey(path, args.max_events)
    n = s["n"]

    span_ns = (s["last_ts"] - s["first_ts"]) if s["first_ts"] is not None else 0
    print(f"clock raw value   first={s['first_ts']}  last={s['last_ts']}")
    print(f"                  span over {n:,} events = {span_ns/1e9:.4f} s")
    print(f"ns_from_origin    {s['first_ns_origin']}")
    if isinstance(s["first_ns_origin"], int):
        import datetime as _dt

        utc = _dt.datetime.fromtimestamp(s["first_ns_origin"] / 1e9, _dt.timezone.utc)
        print(f"                  -> {utc.isoformat()}")

    print(f"\ncommon context    {s['cc_fields']}")
    print(f"packet context    {s['pkt_fields']}")

    # event rate / byte estimate
    if span_ns > 0:
        ev_rate = n / (span_ns / 1e9)
        print(f"\nevent rate        {human(ev_rate)}ev/s (wall, over sampled prefix)")
        # the sampled prefix is time-ordered across all streams, so scaling by the
        # 240 s run duration is a fair projection
        print(f"projected run     {human(ev_rate * 240)} events over 240 s")
        print(f"bytes/event       {total_bytes / (ev_rate * 240):.1f} B  (disk / projected)")

    print(f"\n--- EVENT CLASSES ({len(s['cls_counts'])} distinct in prefix) ---")
    for name, c in s["cls_counts"].most_common(25):
        print(f"  {c:>10,}  {100*c/n:5.2f}%  {name}")

    print(f"\n--- pid_ns PARTITION ({len(s['pidns_counts'])} distinct) ---")
    for pn, c in s["pidns_counts"].most_common(20):
        procs = ", ".join(p for p, _ in s["procname_by_pidns"][pn].most_common(5))
        print(f"  ns={pn:<12} {c:>10,} ev  {100*c/n:5.2f}%   procs: {procs}")

    print("\n--- PAYLOAD FIELDS for events we care about ---")
    for name in (
        "sched_switch",
        "sched_waking",
        "sched_wakeup",
        "sched_process_fork",
        "sched_process_exec",
        "sched_process_exit",
        "block_rq_issue",
        "block_rq_complete",
        "net_dev_queue",
        "netif_receive_skb",
        "tcp_retransmit_skb",
        "sock_sendmsg_length",
    ):
        if name in s["payload_example"]:
            print(f"  {name:<24} {s['payload_example'][name]}")

    syscalls = [k for k in s["cls_counts"] if k.startswith("syscall_")]
    print(f"\nsyscall classes in prefix: {len(syscalls)}")
    for k in sorted(syscalls)[:6]:
        print(f"  {k:<36} {s['payload_example'].get(k)}")

    print("\nDONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
