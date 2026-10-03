#!/usr/bin/env python3
"""
analysis/trace_controller.py — watch the controller decide, window by window.

Written after two wrong guesses about why detection takes ~45 s. Surprise is
sustained at ~2x baseline for the whole injection, and the CUSUM drift is now
calibrated below that, so by arithmetic the bound should be crossed within a second.
It is not. This prints the actual per-container surprise and the actual CUSUM state
around the injection boundary, so the answer comes from the numbers.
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
from model.data import MAX_C, Pack  # noqa: E402
from model.net import SufficeNet  # noqa: E402
from model.train import TOP, N_RET, ret_slice  # noqa: E402
from replay import policies as P  # noqa: E402
from replay.core import TracePack  # noqa: E402
from experiments.run_policies import score_run, to_pvalues  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True, type=Path)
    ap.add_argument("--model", required=True, type=Path)
    ap.add_argument("--npz", required=True, type=Path)
    ap.add_argument("--runs", type=int, default=2)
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
    print(f"conformal reference sizes: global={len(conf['global']):,}  "
          f"per-container median="
          f"{int(np.median([len(v) for k, v in conf.items() if k != 'global'])):,}")
    print(f"=> the smallest p-value a container reference can express is "
          f"1/(n+1), i.e. max surprise ~"
          f"{np.log(np.median([len(v) for k, v in conf.items() if k != 'global'])):.2f}\n")

    # calibrate exactly as the driver does
    cal_ids = set(summ["cal_runs"])
    cal_idx = [i for i, r in enumerate(pack.runs) if r["run_id"] in cal_ids][:8]
    parts = []
    for ri in cal_idx:
        npz = a.npz / f"{pack.runs[ri]['run_id']}.npz"
        if not npz.is_file():
            continue
        tp = TracePack(npz)
        pv = to_pvalues(score_run(model, pack, ri, T, dev, a), conf,
                        tp.n_windows, max(tp.n_slots, 1))
        b = tp.window_phase == 0
        if b.sum() > 20:
            pad = np.ones((int(b.sum()), MAX_C))
            w_ = min(pv.shape[1], MAX_C)
            pad[:, :w_] = pv[b][:, :w_]
            parts.append(pad)
    pv_cal = np.vstack(parts)
    thr, drift = P.calibrate_cusum(pv_cal, 0.01, None)
    sc = -np.log(np.clip(pv_cal, 1e-12, 1.0))
    live = sc[sc > 0]
    print(f"BASELINE surprise over {live.size:,} live cells: "
          f"mean {live.mean():.2f}  sd {live.std():.2f}  "
          f"p95 {np.quantile(live, 0.95):.2f}  max {live.max():.2f}")
    print(f"calibrated drift {drift:.2f}   bound {thr:.2f}\n")

    test_idx = [i for i, r in enumerate(pack.runs)
                if r["run_id"] in set(summ["test_runs"])][: a.runs]
    for ri in test_idx:
        run_id = pack.runs[ri]["run_id"]
        npz = a.npz / f"{run_id}.npz"
        if not npz.is_file():
            continue
        tp = TracePack(npz)
        pv = to_pvalues(score_run(model, pack, ri, T, dev, a), conf,
                        tp.n_windows, max(tp.n_slots, 1))
        for s_ in tp.injector_slots:          # blind, exactly as the driver does
            if s_ < pv.shape[1]:
                pv[:, s_] = 1.0
        srp = -np.log(np.clip(pv, 1e-12, 1.0))
        inj = np.flatnonzero(tp.window_phase == 1)
        i0 = int(inj[0])

        print(f"=== {run_id}   target={tp.target_service} ===")
        print(f"  injection starts at window {i0} ({i0/10:.1f}s)")
        print(f"  blinded injector slots: "
              f"{[tp.slot_container.get(x) for x in sorted(tp.injector_slots)]}")
        # per-container CUSUM, exactly as the policy runs it
        fired_at = {}
        for s_ in range(srp.shape[1]):
            f = P.cusum_escalate(srp[:, s_], thr, drift)
            w = np.flatnonzero(f & (np.arange(len(f)) >= i0))
            if w.size:
                fired_at[s_] = int(w[0])
        if fired_at:
            best = min(fired_at.values())
            who = [s_ for s_, w in fired_at.items() if w == best]
            print(f"  first fire at window {best} "
                  f"(+{(best-i0)/10:.1f}s) by slot {who} "
                  f"= {[tp.slot_container.get(x) for x in who]}")
        else:
            print("  never fired")

        print(f"  {'slot':<5}{'container':<34}{'base srp':>9}{'fault srp':>10}"
              f"{'per-win climb':>14}{'fires +s':>9}")
        order = np.argsort(-srp[inj].mean(axis=0))[:8]
        for s_ in order:
            b = float(srp[max(i0 - 200, 0):i0, s_].mean())
            f = float(srp[i0:i0 + 300, s_].mean())
            climb = f - drift
            fa = (fired_at[s_] - i0) / 10 if s_ in fired_at else float("inf")
            print(f"  {s_:<5}{str(tp.slot_container.get(int(s_)))[:32]:<34}"
                  f"{b:>9.2f}{f:>10.2f}{climb:>14.2f}{fa:>9.1f}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
