#!/usr/bin/env python3
"""E9 (A-Q5, C-Q3): run the always-on part of the controller LIVE, to measure what it
costs the monitored application.

What runs (full-detail escalation stays OFF, as in the protocol):
  1. an LTTng kernel session with the chosen event set, rotated every --chunk-s seconds;
  2. for each finished chunk: the paper's own extractor (extract/extract_run.py) turns
     it into per-(100 ms window, container) measurements, and the paper's own feature
     builder (pack/build_pack.build_one) turns those into the model's 373 inputs;
  3. the trained model scores every window (32-window history per container), then
     conformal p-values and the per-container CUSUM are updated.
The same code path as the paper's data, so the measured cost is the cost of that path.

  --events sensing   the paper's always-on tier S1: scheduler tracepoints only
  --events full      what the model was actually trained and evaluated on: all
                     syscalls + sched/block/net/irq tracepoints (the dataset profile)
  --no-model         recording only (no summarising, no model)

Run as root (kernel tracing):  sudo -E python3 suffice_live.py --bundle ... --code ...
Writes <out>/pipeline.csv (one row per chunk: sizes, stage times, lag) and summary.json.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np

S1_TRACEPOINTS = ["sched_switch", "sched_waking", "sched_wakeup",
                  "sched_process_fork", "sched_process_exec", "sched_process_exit"]
FULL_TRACEPOINT_GROUPS = ["sched_*", "block_*", "net_*", "irq_*", "softirq_*"]
CONTEXTS = ["pid", "tid", "procname", "cgroup_ns", "pid_ns", "net_ns", "mnt_ns",
            "ipc_ns", "user_ns"]
CONTAINER_RE = re.compile(r"^docker-compose_.+_1$")


def sh(cmd: str, check: bool = True) -> str:
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit(f"command failed: {cmd}\n{r.stdout}\n{r.stderr}")
    return r.stdout


def snapshot_containers(meta: Path) -> list[str]:
    """Same format as the collection's meta/top_<container>_start.txt files."""
    meta.mkdir(parents=True, exist_ok=True)
    names = [n for n in sh("docker ps --format '{{.Names}}'").split() if CONTAINER_RE.match(n)]
    for n in names:
        out = sh(f"docker top {n} -eo pid,tid,ppid,psr,stat,comm,args", check=False)
        (meta / f"top_{n}_start.txt").write_text(out)
    return names


def start_session(name: str, out: Path, events: str, chunk_s: float) -> None:
    sh(f"lttng destroy {name}", check=False)
    sh(f"lttng create {name} --output={out}")
    # same channel as the dataset collection (8 MiB x 32 sub-buffers per CPU)
    sh(f"lttng enable-channel -k channel0 --subbuf-size=8M --num-subbuf=32 -s {name}")
    if events == "sensing":
        sh(f"lttng enable-event -k --channel channel0 -s {name} {','.join(S1_TRACEPOINTS)}")
    else:
        sh(f"lttng enable-event -k --channel channel0 -s {name} --syscall --all")
        for g in FULL_TRACEPOINT_GROUPS:
            sh(f"lttng enable-event -k --channel channel0 -s {name} '{g}'", check=False)
    for c in CONTEXTS:
        sh(f"lttng add-context -k --channel channel0 -s {name} --type={c}", check=False)
    sh(f"lttng enable-rotation -s {name} --timer={int(chunk_s * 1e6)}us")
    sh(f"lttng start {name}")


def stop_session(name: str) -> str:
    out = sh(f"lttng stop {name}", check=False)
    sh(f"lttng destroy {name}", check=False)
    return out


class Scorer:
    """Rolling 32-window history per container name -> model surprise -> conformal
    p-value -> per-container CUSUM (state kept, decisions only logged)."""

    def __init__(self, bundle: Path, code: Path, threads: int):
        sys.path.insert(0, str(code))
        import torch
        from extract import groups as GR
        from model.net import SufficeNet, surprise
        from model.train import SLICES, TOP, ret_slice
        torch.set_num_threads(threads)
        self.torch, self.surprise, self.SLICES = torch, surprise, SLICES
        voc = json.loads((bundle / "vocab.json").read_text())
        self.top_index = {n: i for i, n in enumerate(voc["top_names"])}
        self.cname_to_id = voc["cname_to_id"]
        self.F = voc["F"]
        nz = np.load(bundle / "norm.npz")
        self.mu, self.sd = nz["mu"].astype(np.float32), nz["sd"].astype(np.float32)
        ck = torch.load(bundle / "best.pt", weights_only=False, map_location="cpu")
        a = ck["args"]
        self.T = int(a["T"])
        self.s_ret = ret_slice(self.F)
        self.model = SufficeNet(
            n_features=self.F, n_cnames=voc["n_cnames"], n_top=TOP,
            n_buckets=GR.N_BUCKETS, n_dgroups=GR.N_DUR_GROUPS, n_dbins=GR.N_DUR_BINS,
            n_ret=(self.s_ret.stop - self.s_ret.start) if self.s_ret else 0,
            d_model=int(a["d_model"]), heads=int(a["heads"]), n_layers=int(a["layers"]),
            dropout=0.0, cid_dropout=0.0, T=self.T)
        self.model.load_state_dict(ck["model"])
        self.model.eval()
        cz = np.load(bundle / "conformal.npz")
        self.ref = {int(k[4:]): cz[k] for k in cz.files if k.startswith("ref_") and k != "ref_global"}
        self.ref_g = cz["ref_global"]
        self.hist: dict[str, collections.deque] = collections.defaultdict(
            lambda: collections.deque(maxlen=self.T + 1))
        self.cusum: dict[str, float] = collections.defaultdict(float)
        self.drift, self.bound = 2.49, 5.27        # calibrated values of this model (seed 0)
        self.fired = 0

    def add_window(self, rows: dict[str, np.ndarray]) -> None:
        """rows: container name -> raw (log1p) feature vector for one window."""
        for name in set(self.hist) | set(rows):
            self.hist[name].append(rows.get(name))

    def score_latest(self) -> int:
        """Score the newest window for every container with a full history."""
        torch = self.torch
        names = [n for n, h in self.hist.items()
                 if len(h) == self.T + 1 and h[-1] is not None]
        if not names:
            return 0
        C = len(names)
        X = np.zeros((1, self.T, C, self.F), dtype=np.float32)
        M = np.zeros((1, self.T, C), dtype=bool)
        Y = np.zeros((1, C, self.F), dtype=np.float32)
        cid = np.zeros((1, C), dtype=np.int64)
        for j, n in enumerate(names):
            h = list(self.hist[n])
            for t, v in enumerate(h[:-1]):
                if v is not None:
                    X[0, t, j] = (v - self.mu) / self.sd
                    M[0, t, j] = True
            Y[0, j] = h[-1]
            cid[0, j] = self.cname_to_id.get(n, 0)
        with torch.no_grad():
            o = self.model(torch.from_numpy(X), torch.from_numpy(M), torch.from_numpy(cid))
            s = self.surprise(o, torch.from_numpy(Y), torch.ones((1, C), dtype=torch.bool),
                              self.SLICES, 1.0, 1.0, 1.0, 1.0, self.s_ret)
        s = s[0].numpy()
        for j, n in enumerate(names):
            ref = self.ref.get(int(cid[0, j]), self.ref_g)
            p = (1.0 + ref.size - np.searchsorted(ref, s[j], side="left")) / (ref.size + 1.0)
            g = max(0.0, self.cusum[n] - np.log(max(p, 1e-12)) - self.drift)
            if g > self.bound:
                self.fired += 1
                g = 0.0
            self.cusum[n] = g
        return C


def process_chunk(chunk: Path, meta: Path, work: Path, code: Path, scorer: Scorer) -> dict:
    """Extract -> features -> score every window of one finished rotation chunk."""
    sys.path.insert(0, str(code))
    from extract.extract_run import extract
    from pack.build_pack import build_one
    t0 = time.perf_counter()
    run = work / chunk.name
    (run / "kernel").mkdir(parents=True, exist_ok=True)
    kdir = next((p.parent for p in chunk.rglob("metadata")), None)
    if kdir is None:
        return {"skipped": "no metadata"}
    for p in kdir.iterdir():
        dst = run / "kernel" / p.name
        if not dst.exists():
            dst.symlink_to(p)
    if not (run / "meta").exists():
        (run / "meta").symlink_to(meta)
    out = work / (chunk.name + "_out")
    out.mkdir(parents=True, exist_ok=True)
    try:
        extract(run, out)
    except SystemExit as e:                      # e.g. "no rows produced" in an idle chunk
        shutil.rmtree(run, ignore_errors=True)
        shutil.rmtree(out, ignore_errors=True)
        return {"skipped": str(e)[:80], "extract_s": time.perf_counter() - t0,
                "features_s": 0.0, "model_s": 0.0}
    t1 = time.perf_counter()
    npz = next(out.glob("*.npz"))
    b = build_one(npz, scorer.top_index)
    names = b["info"].get("slot_container", {})
    t2 = time.perf_counter()
    n_scored = 0
    for w in np.unique(b["row_window"]):
        sel = b["row_window"] == w
        rows = {str(names.get(str(s), names.get(s, s))): b["X"][i]
                for i, s in zip(np.flatnonzero(sel), b["row_slot"][sel])}
        scorer.add_window(rows)
        n_scored += scorer.score_latest()
    t3 = time.perf_counter()
    shutil.rmtree(run, ignore_errors=True)
    shutil.rmtree(out, ignore_errors=True)
    return {"windows": int(len(np.unique(b["row_window"]))), "rows": int(len(b["row_window"])),
            "scored_cells": n_scored, "extract_s": t1 - t0, "features_s": t2 - t1,
            "model_s": t3 - t2}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", type=Path, required=True)
    ap.add_argument("--code", type=Path, required=True, help="the suffice/ code directory")
    ap.add_argument("--events", choices=["sensing", "full"], required=True)
    ap.add_argument("--no-model", action="store_true", help="recording only")
    ap.add_argument("--duration", type=float, required=True)
    ap.add_argument("--chunk-s", type=float, default=1.0)
    ap.add_argument("--threads", type=int, default=2, help="CPU threads for the model")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--session", default="e9live")
    a = ap.parse_args()

    a.out.mkdir(parents=True, exist_ok=True)
    trace = a.out / "trace"
    work = a.out / "work"
    meta = a.out / "meta"
    names = snapshot_containers(meta)
    scorer = None if a.no_model else Scorer(a.bundle, a.code, a.threads)
    start_session(a.session, trace, a.events, a.chunk_s)
    t_start = time.time()
    done: set[str] = set()
    rows = []
    while True:
        elapsed = time.time() - t_start
        if elapsed >= a.duration:
            break
        arch = trace / "archives"
        chunks = sorted(p for p in arch.iterdir()) if arch.is_dir() else []
        for ch in chunks:
            if ch.name in done:
                continue
            done.add(ch.name)
            size = sum(f.stat().st_size for f in ch.rglob("*") if f.is_file())
            rec = {"chunk": ch.name, "bytes": size, "t_since_start": time.time() - t_start}
            if scorer is not None:
                rec.update(process_chunk(ch, meta, work, a.code, scorer))
            rec["lag_s"] = time.time() - t_start - rec["t_since_start"]
            shutil.rmtree(ch, ignore_errors=True)          # keep the disk bounded
            rows.append(rec)
        time.sleep(0.05)
    stop_out = stop_session(a.session)
    shutil.rmtree(trace, ignore_errors=True)
    cols = sorted({k for r in rows for k in r})
    with open(a.out / "pipeline.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    proc = [r for r in rows if "extract_s" in r]
    summ = {
        "events": a.events, "model": not a.no_model, "duration_s": a.duration,
        "containers": names, "chunks": len(rows),
        "trace_MB_per_s": sum(r["bytes"] for r in rows) / 1e6 / max(a.duration, 1e-9),
        "chunk_processing_s_mean": float(np.mean([r["extract_s"] + r["features_s"] + r["model_s"]
                                                  for r in proc])) if proc else None,
        "chunk_processing_s_p95": float(np.percentile([r["extract_s"] + r["features_s"] + r["model_s"]
                                                       for r in proc], 95)) if proc else None,
        "keeps_up": (all(r["extract_s"] + r["features_s"] + r["model_s"] < a.chunk_s for r in proc)
                     if proc else None),
        "cusum_fired": scorer.fired if scorer else None,
        "lttng_stop": stop_out[-2000:],
    }
    (a.out / "summary.json").write_text(json.dumps(summ, indent=2))
    print(json.dumps({k: v for k, v in summ.items() if k != "lttng_stop"}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
