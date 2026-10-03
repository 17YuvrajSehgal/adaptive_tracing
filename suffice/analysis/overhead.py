#!/usr/bin/env python3
"""Measure the controller's inference cost, so the feasibility claim is a measurement
rather than an assertion.

The question a reviewer asks is simple: a 14.95M-parameter model is asked to score
every container every 100 ms -- does it fit in 100 ms? This times exactly that, on the
real weights and real window tensors, and reports the decision latency against the
budget it has to meet.

Two regimes matter and they are different numbers:

  deployment   one window at a time, all containers in it, batch size 1. This is the
               latency that must fit inside the 100 ms window, because the controller
               cannot decide for window w until window w has happened.
  replay       large batches, as used for the offline experiments in this paper. This
               is throughput, and it is what makes 258 incidents tractable.

Usage:
    python analysis/overhead.py --model ../artifacts/models/final-ss-s0 \
                                --pack  ../artifacts/packs/pack-v3-sockshop
"""
from __future__ import annotations

import argparse
import json
import pathlib
import statistics
import sys
import time

import numpy as np
import torch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from extract import groups as GR  # noqa: E402
from model.data import Pack, WindowDataset, collate  # noqa: E402
from model.net import SufficeNet  # noqa: E402
from model.train import TOP, ret_slice  # noqa: E402


def build(model_dir: pathlib.Path, pack: Pack, device: str):
    ck = torch.load(model_dir / "best.pt", weights_only=False, map_location=device)
    a = ck["args"]
    net = SufficeNet(
        n_features=pack.F, n_cnames=pack.n_cnames, n_top=TOP,
        n_buckets=GR.N_BUCKETS, n_dgroups=GR.N_DUR_GROUPS, n_dbins=GR.N_DUR_BINS,
        n_ret=(lambda r: r.stop - r.start if r else 0)(ret_slice(pack.F)),
        d_model=int(a["d_model"]), heads=int(a["heads"]), n_layers=int(a["layers"]),
        dropout=0.0, cid_dropout=0.0, T=int(a["T"]),
    ).to(device)
    net.load_state_dict(ck["model"])
    net.eval()
    n_par = sum(p.numel() for p in net.parameters())
    return net, int(a["T"]), n_par


@torch.no_grad()
def time_batches(net, batches, device, repeats: int):
    """Median wall-clock per forward pass, after warm-up."""
    for b in batches[:3]:                       # warm up kernels / autotune
        net(b["X"], b["mask"], b["cid"])
    if device == "cuda":
        torch.cuda.synchronize()
    out = []
    for _ in range(repeats):
        for b in batches:
            t0 = time.perf_counter()
            net(b["X"], b["mask"], b["cid"])
            if device == "cuda":
                torch.cuda.synchronize()
            out.append((time.perf_counter() - t0) * 1e3)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", type=pathlib.Path, required=True)
    ap.add_argument("--pack", type=pathlib.Path, required=True)
    ap.add_argument("--out", default="../artifacts/results/overhead.json")
    ap.add_argument("--repeats", type=int, default=20)
    # Login nodes cap CPU-SECONDS (ulimit -t), not wall-clock, and the cpu device
    # loop burns that budget fast enough to be killed mid-run. Measure the GPU there
    # and the CPU somewhere without the cap.
    ap.add_argument("--devices", default="auto",
                    choices=["auto", "cuda", "cpu", "both"])
    a = ap.parse_args()

    pack = Pack(a.pack)
    report = {}
    has_cuda = torch.cuda.is_available()
    if a.devices == "auto":
        devs = (["cuda"] if has_cuda else []) + ["cpu"]
    elif a.devices == "both":
        devs = (["cuda"] if has_cuda else []) + ["cpu"]
    else:
        devs = [a.devices]
    for device in devs:
        net, T, n_par = build(a.model, pack, device)
        ds = WindowDataset(pack, [0], T, phases=(0, 1, 2), stride=1)
        m = ds[0]["mask"]
        n_cont = int(m[-1].sum().item()) if m.dim() == 2 else int(m.sum().item())
        hist_T = int(m.shape[0]) if m.dim() == 2 else 1

        res = {"parameters_M": n_par / 1e6, "containers_in_window": n_cont,
               "history_windows_T": hist_T}
        for label, bs in (("deployment (batch 1)", 1), ("replay (batch 256)", 256)):
            items = [ds[i] for i in range(min(bs * 8, len(ds)))]
            batches = [collate(items[i:i + bs]) for i in range(0, len(items), bs)
                       if len(items[i:i + bs]) == bs][:8]
            if not batches:
                continue
            batches = [{k: (v.to(device) if hasattr(v, "to") else v)
                        for k, v in b.items()} for b in batches]
            ms = time_batches(net, batches, device, a.repeats)
            per_window = statistics.median(ms) / bs
            res[label] = {
                "per_forward_ms": round(statistics.median(ms), 2),
                "per_window_ms": round(per_window, 3),
                "p95_forward_ms": round(sorted(ms)[int(0.95 * len(ms)) - 1], 2),
                "windows_per_s": round(1000.0 / per_window),
                "budget_used_pct": round(100.0 * per_window / 100.0, 2),
            }
        if device == "cuda":
            res["gpu_peak_MB"] = round(torch.cuda.max_memory_allocated() / 1e6, 1)
        report[device] = res
        del net
        if device == "cuda":
            torch.cuda.empty_cache()

    print(json.dumps(report, indent=2))
    out = pathlib.Path(a.out)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
