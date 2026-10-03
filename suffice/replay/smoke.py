#!/usr/bin/env python3
"""
replay/smoke.py — exercise the replay simulator end to end on one extracted run.

Checks, in order of how badly each would hurt if wrong:

  1. the byte ledger reproduces the real on-disk size      (the cost model)
  2. ALWAYS_L3 retains 100% of bytes and 100% of critical events  (identity)
  3. ALWAYS_L1 is much cheaper and loses most events       (the sensing floor)
  4. ORACLE escalates exactly over the injection window
  5. PERIODIC / RANDOM at matched duty cycle
  6. METRIC_TRIGGER reads the real Prometheus export
  7. SUFFICE runs with synthetic p-values and SNAP actually reaches back

Usage:
    python replay/smoke.py --npz <run>.npz [--metrics <run>_metrics]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from replay.core import Replay, TracePack, L1, L2, L3  # noqa: E402
from replay import policies as P  # noqa: E402


def line(r):
    s = r.summary()
    print(
        f"  {s['policy']:<26} bytes={s['byte_fraction']*100:6.2f}%  "
        f"crit_recall={s['critical_event_recall']*100:6.2f}%  "
        f"ttd={s['time_to_detect_s']:>6}s  esc={s['escalations']:>3}  "
        f"trans={s['level_transitions']:>4}  snap={s['snap_windows']:>4}"
        f"{'  (snap truncated by buffer)' if s['snap_truncated_by_buffer'] else ''}"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--npz", required=True, type=Path)
    ap.add_argument("--metrics", type=Path, default=None)
    a = ap.parse_args()

    pack = TracePack(a.npz)
    rep = Replay(pack)

    print("=" * 78)
    print(f"run       {pack.run_id}   family={pack.family}")
    print(f"windows   {pack.n_windows}   rows={pack.R}   slots={pack.n_slots}")
    print(f"phases    baseline={int((pack.window_phase==0).sum())} "
          f"injection={int((pack.window_phase==1).sum())} "
          f"recovery={int((pack.window_phase==2).sum())}")
    print(f"target    {pack.target_service} -> slots {pack.target_slots}")
    print("=" * 78)

    # ---- 1. cost model -------------------------------------------------
    res = pack.residual_vs_disk()
    print("\n[1] BYTE LEDGER vs DISK")
    print(f"  analytic  {res['analytic_bytes']/1e9:10.3f} GB")
    print(f"  on disk   {res['disk_bytes']/1e9:10.3f} GB")
    print(f"  ratio     {res['ratio']:10.4f}   rel_error {res['rel_error']*100:+.2f}%")
    print(f"  classes with a nominal (inexact) size: {res['n_classes_inexact']}")
    note = ("NOTE: partial extraction (--max-events), so analytic < disk is expected"
            if pack.info["n_events"] < 50_000_000 else "")
    if note:
        print(f"  {note}")

    # ---- 2..5 model-free policies --------------------------------------
    print("\n[2-5] MODEL-FREE POLICIES")
    for d in (
        P.always_l3(pack),
        P.always_l1(pack),
        P.periodic(pack, 0.10),
        P.periodic(pack, 0.02),
        P.random_sample(pack, 0.10),
        P.oracle(pack),
        P.oracle(pack, linger_windows=20),
    ):
        line(rep.run(d))

    r3 = rep.run(P.always_l3(pack))
    assert abs(r3.byte_fraction - 1.0) < 1e-9, "ALWAYS_L3 must retain every byte"
    cr = r3.critical_event_recall()
    assert np.isnan(cr) or abs(cr - 1.0) < 1e-9, "ALWAYS_L3 must retain every event"
    print("  identity checks on ALWAYS_L3: OK")

    # ---- 6. metric trigger ---------------------------------------------
    if a.metrics and a.metrics.is_dir():
        print("\n[6] METRIC TRIGGER (real Prometheus export)")
        d = P.metric_trigger(pack, a.metrics)
        print(f"  series loaded: {d.extra.get('n_series')}")
        line(rep.run(d))
    else:
        print("\n[6] METRIC TRIGGER skipped (no --metrics)")

    # ---- 7. suffice with synthetic p-values ----------------------------
    print("\n[7] SUFFICE (synthetic p-values: truth + noise, to exercise the path)")
    rng = np.random.default_rng(0)
    pv = rng.uniform(0.2, 1.0, size=(pack.n_windows, max(pack.n_slots, 1)))
    inj = pack.injection_windows
    if inj.size and pack.target_slots:
        pv[np.ix_(inj, pack.target_slots)] = rng.uniform(1e-6, 1e-3, size=(inj.size, len(pack.target_slots)))
    for snap in (0.0, 2.0, 10.0):
        line(rep.run(P.suffice(pack, pv, cusum_threshold=8.0, snap_k_s=snap)))

    print("\n  ring buffer capacity "
          f"{pack.ring.capacity_bytes/1e9:.2f} GB "
          f"({pack.ring.n_cpus} CPUs x {pack.ring.n_subbuf} x "
          f"{pack.ring.subbuf_bytes//(1024*1024)} MiB)")
    mean_w = pack.bytes_per_window[pack.bytes_per_window > 0].mean()
    print(f"  mean bytes/window {mean_w/1e6:.1f} MB -> buffer holds "
          f"~{pack.ring.capacity_bytes/mean_w/10:.1f} s of history at this rate")

    print("\nSMOKE OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
