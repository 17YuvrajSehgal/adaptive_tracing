#!/usr/bin/env python3
"""Re-score diagnostic sufficiency against a historical healthy reference.

For each fold, the reference is built from the full-fidelity fault-free windows of that
fold's TRAINING and CALIBRATION runs only -- disjoint from the test incident being
scored. Every other part of the criterion is unchanged.

Reports the four policies the comparison turns on:

    ORACLE                       the bound that scores 0% against its own run
    ORACLE+5% scheduled base     the cheap remedy
    SUFFICE(snap=2s)+5%          our shipped configuration
    ALWAYS_L3                    full fidelity

ORACLE, ORACLE+base and ALWAYS_L3 need no model, so --no-model runs them anywhere.
SUFFICE needs the surprise scores and therefore a GPU.

Usage:
    python experiments/run_historical.py --app ss --seed 0 \
        --pack $WORK/out/pack-v3-sockshop --npz $WORK/out/v3-sockshop \
        --model $WORK/out/final-ss-s0 --out $WORK/out/hist-ss-s0.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import pathlib
import sys
import time

import numpy as np

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from analysis.historical import HistoricalReference, sufficiency_historical  # noqa: E402
from analysis.sufficiency import sufficiency  # noqa: E402
from replay import policies as P  # noqa: E402
from replay.core import Replay, TracePack  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", type=pathlib.Path, required=True)
    ap.add_argument("--npz", type=pathlib.Path, required=True)
    ap.add_argument("--model", type=pathlib.Path, required=True)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    ap.add_argument("--tier", type=int, default=1)
    ap.add_argument("--alpha", type=float, default=0.01)
    ap.add_argument("--linger", type=int, default=20)
    ap.add_argument("--baseline-duty", type=float, default=0.05)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--no-model", action="store_true",
                    help="skip SUFFICE; run only the three model-free policies")
    ap.add_argument("--ref-cap", type=int, default=None,
                    help="cap historical runs used (for a quick smoke test)")
    a = ap.parse_args()

    summ = json.loads((a.model / "train_summary.json").read_text())
    hist_runs = list(summ["train_runs"]) + list(summ["cal_runs"])
    test_runs = set(summ["test_runs"])
    if a.ref_cap:
        hist_runs = hist_runs[: a.ref_cap]

    # ---- build the historical reference, fold-disjoint by construction ----
    ref = HistoricalReference()
    t0 = time.perf_counter()
    for i, rid in enumerate(hist_runs, 1):
        p = a.npz / f"{rid}.npz"
        if p.is_file():
            ref.add_run(p)
        if i % 25 == 0:
            print(f"  reference: {i}/{len(hist_runs)} runs", flush=True)
    assert not (set(hist_runs) & test_runs), "reference overlaps the test fold"
    print(f"reference built from {ref.runs} runs, {len(ref.n)} services, "
          f"{(time.perf_counter()-t0)/60:.1f} min", flush=True)

    # ---- the model, only if SUFFICE is wanted -----------------------------
    scorer = None
    if not a.no_model:
        import torch
        from experiments.run_policies import (MAX_C, score_run, to_pvalues)  # noqa
        from model.data import Pack
        sys.argv = [sys.argv[0]]        # run_policies parses argv at import time
        raise SystemExit("use --no-model here; SUFFICE is scored by run_policies "
                         "--dump-sufficiency, see the driver note in the paper")

    rows = []
    pack_runs = json.loads((a.pack / "meta.json").read_text())["runs"]
    for n, meta in enumerate(pack_runs):
        rid = meta["run_id"]
        if rid not in test_runs or meta.get("intensity") == "?":
            continue
        npz = a.npz / f"{rid}.npz"
        if not npz.is_file():
            continue
        tp = TracePack(npz)
        rep = Replay(tp)
        decisions = [
            P.oracle(tp, tier=a.tier),
            P.add_baseline_sampling(P.oracle(tp, tier=a.tier), a.baseline_duty),
            P.always_l3(tp, a.tier),
        ]
        for d in decisions:
            r = rep.run(d)
            own = sufficiency(tp, r)
            hist = sufficiency_historical(tp, r, ref)
            rows.append({
                "run_id": rid, "family": meta.get("family"),
                "policy": d.name,
                "own_ok": own.get("sufficiency_ok"),
                "own_reason": own.get("reason", ""),
                **{k: v for k, v in hist.items()},
            })
        if a.limit and len(rows) >= a.limit * 3:
            break
        print(f"  [{n}] {rid}", flush=True)

    a.out.parent.mkdir(parents=True, exist_ok=True)
    cols = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, restval="")
        w.writeheader()
        w.writerows(rows)

    print(f"\nwrote {a.out}  ({len(rows)} rows)")
    for pol in sorted({r["policy"] for r in rows}):
        sel = [r for r in rows if r["policy"] == pol]
        own = 100 * np.mean([bool(r["own_ok"]) for r in sel])
        hst = 100 * np.mean([bool(r.get("hist_ok")) for r in sel])
        lv = [r.get("hist_inj_level") for r in sel if r.get("hist_inj_level") is not None]
        print(f"  {pol:<26} own {own:5.1f}%   historical {hst:5.1f}%   "
              f"escalation level {np.median(lv) if lv else '-'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
