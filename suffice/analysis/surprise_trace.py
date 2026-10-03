#!/usr/bin/env python3
"""
analysis/surprise_trace.py — what does the model's surprise actually do over a run?

Testing one hypothesis, because the symptom points straight at it: the controller
takes ~46 s to react to a fault that starts instantly.

HYPOTHESIS.  The model predicts the next window from the previous T=32 windows, i.e.
3.2 s of history.  Once the fault has been running for 3.2 s, the history the model
conditions on is ITSELF faulty, so it predicts faulty behaviour and stops being
surprised.  An autoregressive model does not detect a sustained shift; it adapts to
it.  If that is what is happening, surprise should spike at the onset and decay back
toward baseline within a few seconds, and the CUSUM then never accumulates enough.

The alternative is that surprise is simply flat and the model sees nothing, which
would be a different problem with a different fix.

Prints the surprise profile around the injection boundary so the two can be told
apart by looking.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from extract import groups as GR  # noqa: E402
from model.data import Pack  # noqa: E402
from model.net import SufficeNet  # noqa: E402
from model.train import TOP, N_RET, ret_slice  # noqa: E402
from replay.core import TracePack  # noqa: E402
from experiments.run_policies import score_run, to_pvalues  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True, type=Path)
    ap.add_argument("--model", required=True, type=Path)
    ap.add_argument("--npz", required=True, type=Path)
    ap.add_argument("--runs", type=int, default=4)
    a = ap.parse_args()
    a.w_top = a.w_bkt = a.w_dur = a.w_ret = 1.0

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    ck = torch.load(a.model / "best.pt", weights_only=False, map_location=dev)
    summ = json.loads((a.model / "train_summary.json").read_text())
    margs = ck["args"]
    T = int(margs["T"])
    pack = Pack(a.pack)
    a.s_ret = ret_slice(pack.F)
    model = SufficeNet(
        n_features=pack.F, n_cnames=pack.n_cnames, n_top=TOP,
        n_buckets=GR.N_BUCKETS, n_dgroups=GR.N_DUR_GROUPS, n_dbins=GR.N_DUR_BINS,
        n_ret=(lambda r: r.stop - r.start if r else 0)(ret_slice(pack.F)),
        d_model=int(margs["d_model"]), heads=int(margs["heads"]),
        n_layers=int(margs["layers"]), dropout=0.0, cid_dropout=0.0, T=T,
    ).to(dev)
    model.load_state_dict(ck["model"])
    model.eval()

    cz = np.load(a.model / "conformal.npz")
    conf = {"global": cz["ref_global"]}
    for k in cz.files:
        if k.startswith("ref_") and k != "ref_global":
            conf[int(k[4:])] = cz[k]

    test_ids = set(summ["test_runs"])
    idx = [i for i, r in enumerate(pack.runs) if r["run_id"] in test_ids][: a.runs]

    print(f"model history T = {T} windows = {T/10:.1f} s\n")
    for ri in idx:
        run_id = pack.runs[ri]["run_id"]
        npz = a.npz / f"{run_id}.npz"
        if not npz.is_file():
            continue
        tp = TracePack(npz)
        sc = score_run(model, pack, ri, T, dev, a)
        pv = to_pvalues(sc, conf, tp.n_windows, max(tp.n_slots, 1))
        srp = -np.log(np.clip(pv, 1e-12, 1.0))
        # the most surprised container per window
        s = srp.max(axis=1)

        inj = np.flatnonzero(tp.window_phase == 1)
        if inj.size == 0:
            continue
        i0, i1 = int(inj[0]), int(inj[-1])

        def win(lo, hi):
            lo, hi = max(lo, 0), min(hi, len(s))
            return float(np.mean(s[lo:hi])) if hi > lo else float("nan")

        print(f"{run_id}")
        print(f"  baseline (last 20 s)      {win(i0-200, i0):6.2f}")
        print(f"  fault  +0.0 to +1.0 s     {win(i0, i0+10):6.2f}")
        print(f"  fault  +1.0 to +3.2 s     {win(i0+10, i0+32):6.2f}")
        print(f"  fault  +3.2 to +10 s      {win(i0+32, i0+100):6.2f}")
        print(f"  fault  +10  to +30 s      {win(i0+100, i0+300):6.2f}")
        print(f"  fault  +30  to end        {win(i0+300, i1):6.2f}")
        print(f"  recovery (first 10 s)     {win(i1, i1+100):6.2f}")
        onset = win(i0, i0 + 32)
        late = win(i0 + 300, i1)
        base = win(i0 - 200, i0)
        print(f"  -> onset/baseline {onset/max(base,1e-9):5.2f}x   "
              f"late/baseline {late/max(base,1e-9):5.2f}x   "
              f"{'ADAPTS (decays back)' if late < 0.5*onset else 'sustained'}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
