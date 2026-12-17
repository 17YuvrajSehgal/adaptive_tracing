#!/usr/bin/env python3
"""
analysis/separability.py — does the extracted feature set actually see each fault?

This is P1 from research-docs/submission-plan.md s3, run early and used here as a honesty check on the
extraction rather than as a result: for every run, compare the TARGET container's
feature vectors during the injection window against the same container's own
baseline window, and report the largest standardised difference (Cohen's d).

Why this is the right test:
  * it uses the run's OWN baseline, so load level and machine are controlled
  * it needs no model, no training and no threshold
  * if a family's best |d| is near zero, the fault is INVISIBLE in what we extracted,
    and no amount of modelling will recover it

Cohen's d of 0.8 is conventionally "large". Below ~0.3 the fault is effectively
not represented.

Usage:
    python analysis/separability.py --src <dir of per-run npz> [--out report.csv]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from extract import groups as GR  # noqa: E402

SCALAR_NAMES = [
    "n_events", "n_distinct_tid", "n_involuntary_switch", "runq_delay_sum_ns",
    "runq_delay_cnt", "runq_delay_max_ns", "block_svc_sum_ns", "block_svc_cnt",
    "block_bytes", "net_tx_bytes", "n_tcp_retrans", "bytes_exact",
    "n_sys_entry", "n_sys_exit", "sys_dur_sum_ns", "n_unmatched_exit",
]


def features_for(z, rows: np.ndarray, names: list[str]):
    """Build a [n_rows, n_feat] matrix and the feature labels."""
    indptr = z["counts_indptr"]
    idx = z["counts_idx"]
    val = z["counts_val"].astype(np.float64)

    # per-class counts, dense over the classes that fire in this run
    fired = np.unique(idx)
    pos = {c: i for i, c in enumerate(fired)}
    C = np.zeros((len(rows), len(fired)))
    for i, r in enumerate(rows):
        a, b = int(indptr[r]), int(indptr[r + 1])
        for k in range(a, b):
            C[i, pos[idx[k]]] = val[k]
    flab = [f"count::{names[c]}" for c in fired]

    dh = z["dur_hist"][rows].reshape(len(rows), -1).astype(np.float64)
    flab += [f"durbin::{g}::{b}" for g in GR.DUR_GROUPS for b in range(GR.N_DUR_BINS)]

    dc = z["dur_cnt"][rows]
    ds = z["dur_sum"][rows]
    dm = np.where(dc > 0, ds / np.maximum(dc, 1e-9), 0.0)
    flab += [f"durmean::{g}" for g in GR.DUR_GROUPS]

    sc = z["scalars"][rows].copy()
    with np.errstate(divide="ignore", invalid="ignore"):
        sc[:, 3] = np.where(sc[:, 4] > 0, sc[:, 3] / np.maximum(sc[:, 4], 1e-9), 0)
        sc[:, 6] = np.where(sc[:, 7] > 0, sc[:, 6] / np.maximum(sc[:, 7], 1e-9), 0)
    flab += [f"scalar::{n}" for n in SCALAR_NAMES]

    return np.hstack([C, dh, dm, sc]), flab


def cohens_d(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    ma, mb = a.mean(0), b.mean(0)
    va, vb = a.var(0, ddof=1), b.var(0, ddof=1)
    na, nb = len(a), len(b)
    sp = np.sqrt(((na - 1) * va + (nb - 1) * vb) / max(na + nb - 2, 1))
    sp = np.where(sp < 1e-12, np.inf, sp)
    return (mb - ma) / sp


def analyse(path: Path) -> dict | None:
    z = np.load(path, allow_pickle=True)
    info = json.loads(str(z["info"]))
    names = [str(x) for x in z["class_names"]]
    rw, rs = z["row_window"], z["row_slot"]
    phase = z["window_phase"]
    slot_name = {int(k): v for k, v in info["slot_container"].items()}

    target = info.get("target_service")
    if target in (None, "host", "n/a"):
        slots = sorted(slot_name)              # host-scope: everything is the target
    else:
        slots = [s for s, c in slot_name.items() if target in c or c.endswith(target)]
        if not slots:
            slots = sorted(slot_name)

    # PER CONTAINER, then take the best container.
    #
    # Pooling containers together is wrong and badly so: a host namespace emitting
    # 90k events per window and a database emitting 500 have wildly different
    # variances, so the pooled standard deviation swamps any within-container
    # effect. Measured: pooling reported |d|=0.62 for anomaly_cpu on a run whose
    # front-end CPU wait actually rose 4.5x and involuntary switches 7.2x.
    ph_of_row = phase[rw]
    best = None
    for s_ in slots:
        sel = rs == s_
        base = np.flatnonzero(sel & (ph_of_row == 0))
        inj = np.flatnonzero(sel & (ph_of_row == 1))
        if len(base) < 30 or len(inj) < 30:
            continue
        X, lab = features_for(z, np.concatenate([base, inj]), names)
        d = cohens_d(X[: len(base)], X[len(base):])
        ad_ = np.abs(np.nan_to_num(d, nan=0.0, posinf=0.0, neginf=0.0))
        if best is None or ad_.max() > best[0]:
            best = (float(ad_.max()), d, ad_, lab, s_, len(base), len(inj))
    z.close()
    if best is None:
        return None
    _, d, ad, lab, s_, nb, ninj = best
    order = np.argsort(-ad)
    return {
        "run_id": info["run_id"],
        "family": info["family"],
        "intensity": info["intensity"],
        "target": target,
        "n_base": int(nb),
        "n_inj": int(ninj),
        "best_slot": int(s_),
        "best_d": float(ad[order[0]]),
        "best_feature": lab[order[0]],
        "top5": [(lab[i], float(d[i])) for i in order[:5]],
        "n_features_d_gt_0.8": int((ad > 0.8).sum()),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()

    files = sorted(a.src.glob("*.npz"))
    print(f"runs: {len(files)}\n")
    res = []
    for f in files:
        try:
            r = analyse(f)
        except Exception as exc:  # noqa: BLE001
            print(f"  ERROR {f.name}: {exc}")
            continue
        if r:
            res.append(r)

    byfam = defaultdict(list)
    for r in res:
        byfam[r["family"]].append(r)

    print(f"{'family':<26}{'runs':>5}{'median |d|':>12}{'min |d|':>9}"
          f"   strongest feature (median run)")
    print("-" * 104)
    rows = []
    for fam in sorted(byfam):
        rs = byfam[fam]
        ds = np.array([r["best_d"] for r in rs])
        med = float(np.median(ds))
        mid = rs[int(np.argsort(ds)[len(ds) // 2])]
        flag = "" if med >= 0.8 else ("  <-- WEAK" if med >= 0.3 else "  <-- INVISIBLE")
        print(f"{fam:<26}{len(rs):>5}{med:>12.2f}{ds.min():>9.2f}   "
              f"{mid['best_feature'][:46]}{flag}")
        rows.append((fam, len(rs), med, float(ds.min()), mid["best_feature"]))

    print("\nCohen's d:  >0.8 large   0.3-0.8 moderate   <0.3 effectively invisible")
    print("Compared against the target container's OWN baseline in the SAME run.")

    weak = [r for r in rows if r[2] < 0.8]
    if weak:
        print(f"\n{len(weak)} families below 0.8 -- detail:")
        for fam, _, med, mn, _ in weak:
            ex = byfam[fam][0]
            print(f"\n  {fam}  (median |d| {med:.2f})")
            for lb, dv in ex["top5"]:
                print(f"      {dv:+7.2f}  {lb}")

    if a.out:
        import csv
        with open(a.out, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["family", "run_id", "intensity", "best_d", "best_feature",
                        "n_features_d_gt_0.8"])
            for r in res:
                w.writerow([r["family"], r["run_id"], r["intensity"],
                            f"{r['best_d']:.4f}", r["best_feature"],
                            r["n_features_d_gt_0.8"]])
        print(f"\nwrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
