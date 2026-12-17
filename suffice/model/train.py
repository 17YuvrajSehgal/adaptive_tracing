#!/usr/bin/env python3
"""
model/train.py — train SUFFICE's behaviour model and calibrate it.

The model is a DENSITY MODEL OF NORMAL, not a classifier: it only ever trains on
fault-free windows (the 60 s baseline phase of training runs, plus whole `normal`
runs), so nothing about an injection leaks into it.  Detection is then
distribution-free: surprise on held-out baseline windows defines a conformal
reference, and any window's p-value is its rank against that reference.

That replaces the prior work's threshold-tuned-on-validation-to-maximise-F1, which
its own Threats section concedes is a weakness, with a calibrated false-escalation
rate an operator can actually set.

Every metric in research-docs/submission-plan.md s7A is logged, per epoch, to metrics.csv.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from extract import groups as GR  # noqa: E402
from model.data import MAX_C, Pack, WindowDataset, collate  # noqa: E402
from model.net import (  # noqa: E402
    SufficeNet, duration_nll, poisson_nll, presence_nll, surprise,
)

TOP = 192
S_TOP = slice(0, TOP)
S_BKT = slice(TOP, TOP + GR.N_BUCKETS)
S_DUR = slice(TOP + GR.N_BUCKETS, TOP + GR.N_BUCKETS + GR.N_DUR_GROUPS * GR.N_DUR_BINS)
SLICES = (S_TOP, S_BKT, S_DUR)
# schema v3 appends retstat(24) + sched_detail(19) after the 16 scalars
N_RET, N_SCHED_DETAIL = 24, 19
F_V2 = TOP + GR.N_BUCKETS + GR.N_DUR_GROUPS * GR.N_DUR_BINS + 2 * GR.N_DUR_GROUPS + 16


#: Everything after the duration histogram: duration means/counts, the 16 scalars,
#: and (on v3) the syscall outcomes and scheduler detail. These were feeding the
#: encoder but were not predicted, so they contributed nothing to surprise -- which
#: is why `fork_storm`, `lock_contention` and `fd_exhaustion` lost on BOTH
#: applications. All three are thread/process churn, and `n_distinct_tid`,
#: involuntary switches and the prev_state histogram are exactly where that shows.
_EXTRA_START = TOP + GR.N_BUCKETS + GR.N_DUR_GROUPS * GR.N_DUR_BINS


def ret_slice(n_features: int):
    """The block the auxiliary head predicts. None only if the pack is tiny."""
    if n_features <= _EXTRA_START:
        return None
    return slice(_EXTRA_START, n_features)


# ------------------------------------------------------------------- splits
def make_splits(pack: Pack, mode: str, fold: int, n_folds: int, seed: int = 0):
    """
    Returns (train_runs, cal_runs, test_runs) as run indices.

    by_run : 5-fold over runs, stratified by family.  The headline split.
    lofo   : leave-one-family-out -- train on 26 families, test on the 27th.
             This is the generalisation claim no prior adaptive-tracing work makes.
    """
    fams = np.array(pack.families())
    n = len(fams)
    rng = np.random.default_rng(seed)

    if mode == "lofo":
        held = sorted(set(fams.tolist()))[fold]
        test = np.flatnonzero(fams == held)
        rest = np.flatnonzero(fams != held)
    else:
        assign = np.zeros(n, dtype=int)
        for f in sorted(set(fams.tolist())):
            idx = np.flatnonzero(fams == f)
            idx = rng.permutation(idx)
            assign[idx] = np.arange(len(idx)) % n_folds
        test = np.flatnonzero(assign == fold)
        rest = np.flatnonzero(assign != fold)

    rest = rng.permutation(rest)
    n_cal = max(4, int(0.15 * len(rest)))
    cal, train = rest[:n_cal], rest[n_cal:]
    return sorted(train.tolist()), sorted(cal.tolist()), sorted(test.tolist())


# -------------------------------------------------------------------- epoch
def run_epoch(model, loader, opt, scaler, dev, args, train: bool, sched=None):
    model.train(train)
    agg = {k: 0.0 for k in
           ("loss", "top", "bkt", "dur", "pres", "ret", "n", "gnorm", "cells")}
    t0 = time.perf_counter()
    n_batch = 0

    for batch in loader:
        X = batch["X"].to(dev, non_blocking=True)
        mask = batch["mask"].to(dev, non_blocking=True)
        cid = batch["cid"].to(dev, non_blocking=True)
        Yraw = batch["Yraw"].to(dev, non_blocking=True)
        tmask = batch["tmask"].to(dev, non_blocking=True)

        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=args.amp):
            out = model(X, mask, cid)
            l_top, _ = poisson_nll(out["log_top"], Yraw[..., S_TOP], tmask)
            l_bkt, _ = poisson_nll(out["log_bkt"], Yraw[..., S_BKT], tmask)
            hist = Yraw[..., S_DUR].reshape(
                *Yraw.shape[:2], GR.N_DUR_GROUPS, GR.N_DUR_BINS)
            l_dur, _ = duration_nll(out["dur"], hist, tmask)
            l_pre, _ = presence_nll(out["pres"], tmask)
            loss = (args.w_top * l_top + args.w_bkt * l_bkt
                    + args.w_dur * l_dur + args.w_pres * l_pre)
            l_ret = torch.zeros((), device=loss.device)
            if args.s_ret is not None and out.get("log_ret") is not None:
                l_ret, _ = poisson_nll(out["log_ret"], Yraw[..., args.s_ret], tmask)
                loss = loss + args.w_ret * l_ret

        if train:
            opt.zero_grad(set_to_none=True)
            loss.backward()
            gn = torch.nn.utils.clip_grad_norm_(model.parameters(), args.clip)
            opt.step()
            if sched is not None:
                sched.step()
            agg["gnorm"] += float(gn)

        agg["loss"] += float(loss.detach())
        agg["top"] += float(l_top.detach())
        agg["bkt"] += float(l_bkt.detach())
        agg["dur"] += float(l_dur.detach())
        agg["pres"] += float(l_pre.detach())
        agg["ret"] += float(l_ret.detach())
        agg["cells"] += float(tmask.sum())
        n_batch += 1

    dt = time.perf_counter() - t0
    for k in ("loss", "top", "bkt", "dur", "pres", "ret", "gnorm"):
        agg[k] /= max(n_batch, 1)
    agg["n_batches"] = n_batch
    agg["seconds"] = dt
    agg["batches_per_s"] = n_batch / max(dt, 1e-9)
    return agg


# --------------------------------------------------------------- calibration
@torch.no_grad()
def collect_surprise(model, loader, dev, args):
    """-> (surprise [N], container-name id [N], phase [N], run [N], window [N])"""
    model.eval()
    S, C, P, R, Wv = [], [], [], [], []
    for batch in loader:
        X = batch["X"].to(dev, non_blocking=True)
        mask = batch["mask"].to(dev, non_blocking=True)
        cid = batch["cid"].to(dev, non_blocking=True)
        Yraw = batch["Yraw"].to(dev, non_blocking=True)
        tmask = batch["tmask"].to(dev, non_blocking=True)
        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=args.amp):
            out = model(X, mask, cid)
            s = surprise(out, Yraw, tmask, SLICES,
                         args.w_top, args.w_bkt, args.w_dur,
                         args.w_ret, args.s_ret)
        s = s.float().cpu().numpy()
        m = tmask.cpu().numpy()
        c = cid.cpu().numpy()
        B, Cn = s.shape
        for b in range(B):
            keep = m[b]
            if not keep.any():
                continue
            S.append(s[b][keep]); C.append(c[b][keep])
            P.append(np.full(keep.sum(), batch["phase"][b].item()))
            R.append(np.full(keep.sum(), batch["run"][b].item()))
            Wv.append(np.full(keep.sum(), batch["w"][b].item()))
    if not S:
        return (np.zeros(0),) * 5
    return (np.concatenate(S), np.concatenate(C), np.concatenate(P),
            np.concatenate(R), np.concatenate(Wv))


class Conformal:
    """
    Split-conformal p-values, per container name.

    Per container rather than global because a quiet database and a busy front-end
    have different surprise scales, and a single global quantile would spend the
    entire false-alarm budget on the noisiest container.
    """

    def __init__(self, scores: np.ndarray, cnames: np.ndarray, min_n: int = 200):
        self.ref: dict[int, np.ndarray] = {}
        for c in np.unique(cnames):
            v = np.sort(scores[cnames == c])
            if v.size >= min_n:
                self.ref[int(c)] = v
        self.global_ref = np.sort(scores)

    def pvalue(self, scores: np.ndarray, cnames: np.ndarray) -> np.ndarray:
        out = np.ones_like(scores, dtype=np.float64)
        for c in np.unique(cnames):
            sel = cnames == c
            ref = self.ref.get(int(c), self.global_ref)
            # P(ref >= s), with the +1 that makes split conformal valid
            rank = ref.size - np.searchsorted(ref, scores[sel], side="left")
            out[sel] = (1.0 + rank) / (ref.size + 1.0)
        return out

    def to_dict(self) -> dict:
        return {
            "per_container": {str(k): v.tolist()[::max(1, len(v) // 2000)]
                              for k, v in self.ref.items()},
            "global": self.global_ref.tolist()[::max(1, len(self.global_ref) // 5000)],
        }


# --------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--split", choices=["by_run", "lofo"], default="by_run")
    ap.add_argument("--fold", type=int, default=0)
    ap.add_argument("--n-folds", type=int, default=5)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--T", type=int, default=32)
    ap.add_argument("--d-model", type=int, default=256)
    ap.add_argument("--heads", type=int, default=8)
    ap.add_argument("--layers", type=int, default=3)
    ap.add_argument("--dropout", type=float, default=0.1)
    ap.add_argument("--cid-dropout", type=float, default=0.15)
    ap.add_argument("--batch", type=int, default=192)
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--wd", type=float, default=0.01)
    ap.add_argument("--warmup", type=int, default=500)
    ap.add_argument("--clip", type=float, default=1.0)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--stride", type=int, default=2)
    ap.add_argument("--amp", action="store_true", default=True)
    ap.add_argument("--w-top", type=float, default=1.0)
    ap.add_argument("--w-bkt", type=float, default=1.0)
    ap.add_argument("--w-dur", type=float, default=1.0)
    ap.add_argument("--w-pres", type=float, default=0.1)
    ap.add_argument("--w-ret", type=float, default=1.0)
    ap.add_argument("--alpha", type=float, default=0.01)
    args = ap.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    args.out.mkdir(parents=True, exist_ok=True)

    print(f"device {dev}")
    if dev == "cuda":
        print(f"gpu    {torch.cuda.get_device_name(0)}  "
              f"{torch.cuda.get_device_properties(0).total_memory/1e9:.0f} GB")

    pack = Pack(args.pack)
    args.s_ret = ret_slice(pack.F)
    print(f"aux head covers {args.s_ret.stop - args.s_ret.start if args.s_ret else 0}"
          f" extra features (durations, scalars, outcomes, scheduler detail)")
    print(f"pack   rows={pack.X.shape[0]:,} F={pack.F} windows={pack.W:,} "
          f"runs={len(pack.runs)} container-names={pack.n_cnames}")

    tr, cal, te = make_splits(pack, args.split, args.fold, args.n_folds, args.seed)
    print(f"split  {args.split} fold {args.fold}: "
          f"train={len(tr)} cal={len(cal)} test={len(te)} runs")

    ds_tr = WindowDataset(pack, tr, args.T, phases=(0,), stride=args.stride)
    ds_va = WindowDataset(pack, cal, args.T, phases=(0,), stride=args.stride * 2)
    print(f"samples train={len(ds_tr):,} cal(baseline)={len(ds_va):,}")

    mk = lambda ds, sh: DataLoader(  # noqa: E731
        ds, batch_size=args.batch, shuffle=sh, num_workers=args.workers,
        pin_memory=True, collate_fn=collate, drop_last=sh,
        persistent_workers=args.workers > 0,
    )
    dl_tr, dl_va = mk(ds_tr, True), mk(ds_va, False)

    model = SufficeNet(
        n_features=pack.F, n_cnames=pack.n_cnames, n_top=TOP,
        n_buckets=GR.N_BUCKETS, n_dgroups=GR.N_DUR_GROUPS, n_dbins=GR.N_DUR_BINS,
        n_ret=(args.s_ret.stop - args.s_ret.start if args.s_ret else 0),
        d_model=args.d_model, heads=args.heads, n_layers=args.layers,
        dropout=args.dropout, cid_dropout=args.cid_dropout, T=args.T,
    ).to(dev)
    n_par = sum(p.numel() for p in model.parameters())
    print(f"model  {n_par/1e6:.2f}M parameters")

    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=args.wd)
    steps = max(1, len(dl_tr)) * args.epochs

    def lr_at(step):
        if step < args.warmup:
            return step / max(1, args.warmup)
        p = (step - args.warmup) / max(1, steps - args.warmup)
        return 0.5 * (1 + math.cos(math.pi * min(p, 1.0)))

    sched = torch.optim.lr_scheduler.LambdaLR(opt, lr_at)

    hist = []
    best = float("inf")
    for ep in range(args.epochs):
        tr_m = run_epoch(model, dl_tr, opt, None, dev, args, True, sched)
        va_m = run_epoch(model, dl_va, None, None, dev, args, False)
        rec = {
            "epoch": ep,
            **{f"train_{k}": v for k, v in tr_m.items()},
            **{f"val_{k}": v for k, v in va_m.items()},
            "lr": opt.param_groups[0]["lr"],
            "gpu_peak_gb": (torch.cuda.max_memory_allocated() / 1e9
                            if dev == "cuda" else 0.0),
        }
        hist.append(rec)
        print(f"ep{ep:>2}  train {tr_m['loss']:9.4f} "
              f"(top {tr_m['top']:7.3f} bkt {tr_m['bkt']:6.3f} dur {tr_m['dur']:6.3f} "
              f"ret {tr_m['ret']:6.3f}) "
              f"| val {va_m['loss']:9.4f} "
              f"| {tr_m['batches_per_s']:5.1f} b/s "
              f"| gnorm {tr_m['gnorm']:6.2f}", flush=True)
        if va_m["loss"] < best:
            best = va_m["loss"]
            torch.save({"model": model.state_dict(), "args": {k: str(v) for k, v in vars(args).items()},
                        "n_features": pack.F, "n_cnames": pack.n_cnames},
                       args.out / "best.pt")

    # ---- conformal calibration on held-out BASELINE windows ----------------
    print("\ncalibrating (held-out baseline windows) ...")
    model.load_state_dict(torch.load(args.out / "best.pt", weights_only=False)["model"])
    s_cal, c_cal, _, _, _ = collect_surprise(model, dl_va, dev, args)
    conf = Conformal(s_cal, c_cal)
    pv = conf.pvalue(s_cal, c_cal)
    achieved = float((pv < args.alpha).mean())
    print(f"  calibration cells {len(s_cal):,}  containers with own reference "
          f"{len(conf.ref)}")
    print(f"  nominal alpha {args.alpha}  ->  achieved on calibration "
          f"{achieved:.4f}  (should be ~alpha by construction)")

    (args.out / "metrics.csv").write_text(
        ",".join(hist[0].keys()) + "\n"
        + "\n".join(",".join(f"{v}" for v in r.values()) for r in hist)
    )
    json.dump(
        {
            "split": args.split, "fold": args.fold, "seed": args.seed,
            "train_runs": [pack.runs[i]["run_id"] for i in tr],
            "cal_runs": [pack.runs[i]["run_id"] for i in cal],
            "test_runs": [pack.runs[i]["run_id"] for i in te],
            "n_parameters": n_par, "best_val_loss": best,
            "alpha_nominal": args.alpha, "alpha_achieved_cal": achieved,
            "history": hist,
        },
        open(args.out / "train_summary.json", "w"), indent=1,
    )
    np.savez(args.out / "conformal.npz",
             ref_global=conf.global_ref,
             **{f"ref_{k}": v for k, v in conf.ref.items()})
    print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
