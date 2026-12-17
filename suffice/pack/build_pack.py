#!/usr/bin/env python3
"""
pack/build_pack.py — turn the per-run extractions into one RAM-resident training pack.

Design constraint from research-docs/submission-plan.md s8: the DataLoader must never do real I/O.  So
everything lands in a handful of big `.npy` memmaps (never one file per sample --
the inode quota is at 1.97M of 10M), small enough to sit in page cache for the whole
job.

Layout
------
    X.npy            float16 [N, F]    per-(window, container) feature vector
    row_run.npy      int16   [N]       index into runs.json
    row_window.npy   int16   [N]
    row_slot.npy     int8    [N]
    win_ptr.npy      int64   [W+1]     CSR-style: rows of window w are [ptr[w], ptr[w+1])
    win_run.npy      int16   [W]       which run each window belongs to
    win_idx.npy      int16   [W]       window index within that run
    win_phase.npy    int8    [W]       0 baseline, 1 injection, 2 recovery
    meta.json                          vocab, feature names, run table, splits

Rows are sorted by (run, window, slot), so a window's containers are contiguous and
the set encoder can slice them without a gather.

Class ids are mapped through NAMES, not through the CTF ids: lttng assigns
event-record-class ids per session, so two runs need not agree on them.  Verified
across runs by `--check-vocab`.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from extract import groups as GR  # noqa: E402

TOP_CLASSES = 192          # dense per-class count columns; the tail folds into buckets
HIST_BINS = GR.N_DUR_BINS
N_DGROUPS = GR.N_DUR_GROUPS
N_BUCKETS = GR.N_BUCKETS
N_SCALARS = 16


RETSTAT_NAMES = (
    [f"fail::{g}" for g in GR.DUR_GROUPS]
    + [f"errno::{n}" for n in ["EAGAIN", "EMFILE", "ENFILE", "ECONNRESET",
                               "ETIMEDOUT", "ECONNREFUSED", "EPIPE", "ENOENT",
                               "EINTR", "EINPROGRESS", "EADDRINUSE", "ENOMEM",
                               "ENOSPC", "other"]]
    + ["n_fail", "bytes_file", "bytes_net", "n_ok"]
)
SCHED_DETAIL_NAMES = (
    [f"prev_state::{b}" for b in ["0_preempted", "1_sleep", "2_disk_wait",
                                  "4", "8", "16", "32", "64", "128", "other"]]
    + [f"next_prio::{b}" for b in ["<0", "0-9", "10-19", "20", "21-39",
                                   "40-99", "100-139", ">=140"]]
    + ["prio_changed"]
)


def feature_names(top_names: list[str], schema: int = 2) -> list[str]:
    f = [f"cls::{n}" for n in top_names]
    f += [f"bkt::{b}" for b in GR.BUCKETS]
    f += [f"dur::{g}::b{i}" for g in GR.DUR_GROUPS for i in range(HIST_BINS)]
    f += [f"durmean::{g}" for g in GR.DUR_GROUPS]
    f += [f"durcnt::{g}" for g in GR.DUR_GROUPS]
    f += [
        "n_events", "n_distinct_tid", "n_involuntary_switch",
        "runq_delay_mean_ns", "runq_delay_cnt", "runq_delay_max_ns",
        "block_svc_mean_ns", "block_svc_cnt", "block_bytes",
        "net_tx_bytes", "n_tcp_retrans", "bytes_exact",
        "n_sys_entry", "n_sys_exit", "sys_dur_sum_ns", "n_unmatched_exit",
    ]
    if schema >= 3:
        f += RETSTAT_NAMES + SCHED_DETAIL_NAMES
    return f


def scan_vocab(files: list[Path], check: bool = False) -> tuple[list[str], list[str]]:
    """Global class vocabulary + the TOP_CLASSES most frequent, by total count."""
    total: Counter = Counter()
    ref: list[str] | None = None
    disagree = 0
    for f in files:
        z = np.load(f, allow_pickle=True)
        names = [str(x) for x in z["class_names"]]
        if ref is None:
            ref = names
        elif check and names != ref:
            disagree += 1
        idx = z["counts_idx"]
        val = z["counts_val"]
        agg = np.bincount(idx, weights=val, minlength=len(names))
        for i in np.flatnonzero(agg):
            total[names[i]] += float(agg[i])
        z.close()
    if check:
        print(f"  vocab: {len(total)} classes seen; "
              f"{disagree}/{len(files)} runs disagree with the reference id order "
              f"({'mapping by NAME, so this is harmless' if disagree else 'ids are stable'})")
    vocab = sorted(total)
    top = [n for n, _ in total.most_common(TOP_CLASSES)]
    return vocab, top


def build_one(path: Path, top_index: dict[str, int]) -> dict:
    z = np.load(path, allow_pickle=True)
    info = json.loads(str(z["info"]))
    names = [str(x) for x in z["class_names"]]

    indptr = z["counts_indptr"]
    idx = z["counts_idx"].astype(np.int64)
    val = z["counts_val"].astype(np.float32)
    R = len(z["row_window"])
    row_of_nz = np.repeat(np.arange(R), np.diff(indptr))

    # class id -> top-column (or -1), and -> bucket
    col = np.full(len(names), -1, dtype=np.int64)
    for i, n in enumerate(names):
        c = top_index.get(n)
        if c is not None:
            col[i] = c
    tab = GR.build_tables(names)
    bkt = tab["bucket"].astype(np.int64)

    nt = len(top_index)
    Xtop = np.zeros((R, nt), dtype=np.float32)
    c = col[idx]
    ok = c >= 0
    np.add.at(Xtop, (row_of_nz[ok], c[ok]), val[ok])

    Xbkt = np.zeros((R, N_BUCKETS), dtype=np.float32)
    np.add.at(Xbkt, (row_of_nz, bkt[idx]), val)

    dur = z["dur_hist"].astype(np.float32).reshape(R, -1)
    dsum = z["dur_sum"].astype(np.float32)
    dcnt = z["dur_cnt"].astype(np.float32)
    dmean = np.where(dcnt > 0, dsum / np.maximum(dcnt, 1e-9), 0.0)

    sc = z["scalars"].astype(np.float32)
    sc2 = sc.copy()
    sc2[:, 3] = np.where(sc[:, 4] > 0, sc[:, 3] / np.maximum(sc[:, 4], 1e-9), 0.0)  # runq mean
    sc2[:, 6] = np.where(sc[:, 7] > 0, sc[:, 6] / np.maximum(sc[:, 7], 1e-9), 0.0)  # blk mean

    parts = [Xtop, Xbkt, dur, dmean, dcnt, sc2]
    if "retstat" in z.files:
        parts.append(z["retstat"].astype(np.float32))
    if "sched_detail" in z.files:
        parts.append(z["sched_detail"].astype(np.float32))
    X = np.concatenate(parts, axis=1)
    # log1p HERE, not at load time. float16 tops out at 65504 and sys_dur_sum_ns
    # reaches 1e9, so storing raw silently turned those columns into inf.
    X = np.log1p(np.maximum(X, 0.0, out=X), out=X)

    out = {
        "X": X,
        "row_window": z["row_window"].astype(np.int32),
        "row_slot": z["row_slot"].astype(np.int32),
        "window_phase": z["window_phase"].astype(np.int8),
        "n_windows": int(z["window_utc_ns"].shape[0]),
        "info": info,
    }
    z.close()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, type=Path, help="dir of per-run .npz")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()

    files = sorted(a.src.glob("*.npz"))
    if a.limit:
        files = files[: a.limit]
    if not files:
        raise SystemExit(f"no .npz under {a.src}")
    print(f"runs: {len(files)}")

    z0 = np.load(files[0], allow_pickle=True)
    schema = int(json.loads(str(z0["info"])).get("schema_version", 2))
    z0.close()
    print(f"schema version: {schema}"
          f"{'  (has syscall ret, prev_state, priorities)' if schema >= 3 else ''}")

    print("scanning vocabulary ...")
    vocab, top = scan_vocab(files, check=True)
    top_index = {n: i for i, n in enumerate(top)}
    fnames = feature_names(top, schema)
    F = len(fnames)
    print(f"  top classes {len(top)}   feature dim {F}")

    Xs, rr, rw, rs = [], [], [], []
    win_run, win_idx, win_phase = [], [], []
    runs: list[dict] = []
    row_base = 0

    for ri, f in enumerate(files):
        d = build_one(f, top_index)
        n = d["X"].shape[0]
        Xs.append(d["X"].astype(np.float16))
        rr.append(np.full(n, ri, dtype=np.int16))
        rw.append(d["row_window"].astype(np.int16))
        rs.append(d["row_slot"].astype(np.int8))

        nw = d["n_windows"]
        win_run.append(np.full(nw, ri, dtype=np.int16))
        win_idx.append(np.arange(nw, dtype=np.int16))
        ph = d["window_phase"]
        if ph.shape[0] < nw:
            ph = np.pad(ph, (0, nw - ph.shape[0]))
        win_phase.append(ph[:nw])

        info = d["info"]
        runs.append({
            "run_id": info["run_id"], "app": info["app"], "family": info["family"],
            "intensity": info["intensity"], "workload": info["workload"],
            "repeat": info["repeat"], "target_service": info.get("target_service"),
            "fault_scope": info.get("fault_scope"),
            "slot_container": info["slot_container"],
            "n_windows": nw, "row_base": row_base, "n_rows": n,
            "disk_bytes": info.get("disk_bytes"),
            "n_events": info.get("n_events"),
        })
        row_base += n
        if (ri + 1) % 20 == 0:
            print(f"  {ri+1}/{len(files)}  rows so far {row_base:,}")

    X = np.concatenate(Xs)
    row_run = np.concatenate(rr)
    row_window = np.concatenate(rw)
    row_slot = np.concatenate(rs)
    win_run = np.concatenate(win_run)
    win_idx = np.concatenate(win_idx)
    win_phase = np.concatenate(win_phase)

    # sort rows by (run, window, slot) so a window's containers are contiguous
    order = np.lexsort((row_slot, row_window, row_run))
    X, row_run, row_window, row_slot = (
        X[order], row_run[order], row_window[order], row_slot[order]
    )

    # CSR pointer from each global window to its rows
    W = len(win_run)
    gwin_of_run = np.zeros(len(runs) + 1, dtype=np.int64)
    np.cumsum([r["n_windows"] for r in runs], out=gwin_of_run[1:])
    key_row = row_run.astype(np.int64) * 100000 + row_window.astype(np.int64)
    key_win = np.repeat(np.arange(len(runs)), [r["n_windows"] for r in runs]).astype(np.int64) \
        * 100000 + win_idx.astype(np.int64)
    win_ptr = np.searchsorted(key_row, key_win, side="left")
    win_ptr = np.append(win_ptr, len(key_row)).astype(np.int64)

    a.out.mkdir(parents=True, exist_ok=True)
    np.save(a.out / "X.npy", X)
    np.save(a.out / "row_run.npy", row_run)
    np.save(a.out / "row_window.npy", row_window)
    np.save(a.out / "row_slot.npy", row_slot)
    np.save(a.out / "win_ptr.npy", win_ptr)
    np.save(a.out / "win_run.npy", win_run)
    np.save(a.out / "win_idx.npy", win_idx)
    np.save(a.out / "win_phase.npy", win_phase)
    (a.out / "meta.json").write_text(json.dumps({
        "feature_names": fnames,
        "top_classes": top,
        "vocab_size": len(vocab),
        "n_rows": int(X.shape[0]),
        "n_windows": int(W),
        "n_runs": len(runs),
        "schema_version": schema,
        "runs": runs,
        "top_classes_n": TOP_CLASSES,
    }, indent=1))

    print(f"\nwrote {a.out}")
    print(f"  X        {X.shape}  {X.nbytes/1e9:.2f} GB  (float16)")
    print(f"  windows  {W:,}")
    print(f"  rows     {X.shape[0]:,}   mean containers/window "
          f"{X.shape[0]/max(W,1):.1f}")
    print(f"  phases   baseline={int((win_phase==0).sum()):,} "
          f"injection={int((win_phase==1).sum()):,} "
          f"recovery={int((win_phase==2).sum()):,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
