#!/usr/bin/env python3
"""
model/make_synth_pack.py — a small synthetic pack in the real pack's exact format.

Purpose: debug data.py / net.py / train.py NOW, while the 170-run extraction is still
running, so that training works on the first attempt when the real pack lands.  The
numbers it produces are meaningless; only the shapes, dtypes and code paths matter.

It deliberately reproduces the awkward parts of the real pack: variable container
counts per window, the 60/120/60 phase structure, container names shared across runs,
and counts that are Poisson-ish so the Poisson heads see something plausible.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from extract import groups as GR

TOP = 192
F = TOP + GR.N_BUCKETS + GR.N_DUR_GROUPS * GR.N_DUR_BINS + 2 * GR.N_DUR_GROUPS + 16

CONTAINERS = [
    "__host__", "docker-compose_front-end_1", "docker-compose_catalogue_1",
    "docker-compose_carts_1", "docker-compose_orders_1", "docker-compose_user_1",
    "docker-compose_payment_1", "docker-compose_shipping_1",
    "docker-compose_queue-master_1", "docker-compose_rabbitmq_1",
    "docker-compose_carts-db_1", "docker-compose_orders-db_1",
    "docker-compose_user-db_1", "docker-compose_catalogue-db_1",
]
FAMILIES = ["normal", "anomaly_cpu", "anomaly_mem", "slow_db", "svc_net", "deadlock"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--runs", type=int, default=12)
    ap.add_argument("--windows", type=int, default=300)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)

    Xs, rr, rw, rs = [], [], [], []
    win_run, win_idx, win_phase = [], [], []
    runs = []
    row_base = 0
    nb, nw_tot = a.windows, 0

    # real runs are 60 s / 120 s / 60 s; scale that to `windows`
    b_end = int(nb * 0.25)
    i_end = int(nb * 0.75)

    for ri in range(a.runs):
        fam = FAMILIES[ri % len(FAMILIES)]
        n_c = rng.integers(10, len(CONTAINERS) + 1)
        slots = list(range(n_c))
        base_rate = rng.uniform(2, 60, size=(n_c, F)).astype(np.float32)

        for w in range(nb):
            phase = 0 if w < b_end else (1 if w < i_end else 2)
            live = slots if rng.random() > 0.05 else slots[: max(3, n_c - 2)]
            mult = 1.0
            if phase == 1 and fam != "normal":
                mult = rng.uniform(1.5, 4.0)
            for s in live:
                v = rng.poisson(base_rate[s] * mult).astype(np.float32)
                Xs.append(v)
                rr.append(ri); rw.append(w); rs.append(s)
            win_run.append(ri); win_idx.append(w); win_phase.append(phase)

        n_rows_run = sum(1 for x in rr if x == ri)
        runs.append({
            "run_id": f"{fam}_aggressive_steady_r{ri//len(FAMILIES)+1}",
            "app": "sockshop", "family": fam, "intensity": "aggressive",
            "workload": "steady", "repeat": ri // len(FAMILIES) + 1,
            "target_service": "host" if fam in ("normal", "anomaly_cpu") else CONTAINERS[2],
            "fault_scope": "host", "n_windows": nb,
            "slot_container": {str(s): CONTAINERS[s % len(CONTAINERS)] for s in slots},
            "row_base": row_base, "n_rows": n_rows_run,
            "disk_bytes": 21_000_000_000, "n_events": 276_000_000,
        })
        row_base = len(rr)
        nw_tot += nb

    X = np.stack(Xs).astype(np.float16)
    row_run = np.asarray(rr, dtype=np.int16)
    row_window = np.asarray(rw, dtype=np.int16)
    row_slot = np.asarray(rs, dtype=np.int8)
    order = np.lexsort((row_slot, row_window, row_run))
    X, row_run, row_window, row_slot = (
        X[order], row_run[order], row_window[order], row_slot[order])

    win_run = np.asarray(win_run, dtype=np.int16)
    win_idx = np.asarray(win_idx, dtype=np.int16)
    win_phase = np.asarray(win_phase, dtype=np.int8)

    key_row = row_run.astype(np.int64) * 100000 + row_window.astype(np.int64)
    key_win = win_run.astype(np.int64) * 100000 + win_idx.astype(np.int64)
    win_ptr = np.append(np.searchsorted(key_row, key_win, side="left"),
                        len(key_row)).astype(np.int64)

    a.out.mkdir(parents=True, exist_ok=True)
    for n, arr in (("X", X), ("row_run", row_run), ("row_window", row_window),
                   ("row_slot", row_slot), ("win_ptr", win_ptr),
                   ("win_run", win_run), ("win_idx", win_idx),
                   ("win_phase", win_phase)):
        np.save(a.out / f"{n}.npy", arr)

    fnames = [f"cls::c{i}" for i in range(TOP)]
    fnames += [f"bkt::{b}" for b in GR.BUCKETS]
    fnames += [f"dur::{g}::b{i}" for g in GR.DUR_GROUPS for i in range(GR.N_DUR_BINS)]
    fnames += [f"durmean::{g}" for g in GR.DUR_GROUPS]
    fnames += [f"durcnt::{g}" for g in GR.DUR_GROUPS]
    fnames += [f"scal::{i}" for i in range(16)]
    assert len(fnames) == F, (len(fnames), F)

    (a.out / "meta.json").write_text(json.dumps({
        "feature_names": fnames, "top_classes": [f"c{i}" for i in range(TOP)],
        "vocab_size": 1564, "n_rows": int(X.shape[0]), "n_windows": int(nw_tot),
        "n_runs": len(runs), "runs": runs, "top_classes_n": TOP,
    }, indent=1))

    print(f"synthetic pack -> {a.out}")
    print(f"  X {X.shape} ({X.nbytes/1e6:.1f} MB)  windows {nw_tot}  runs {len(runs)}")
    return 0


if __name__ == "__main__":
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    sys.exit(main())
