#!/usr/bin/env python3
"""E1 runner: metric baselines for one (app, seed), model-free.

Calibrates on the fault-free samples of the fold's calibration runs, then replays on
the fold's held-out runs:
    METRIC_TRIGGER(a=<alpha>)       the submitted per-run protocol (for comparison, and
                                    F3(a): must reproduce final-*.csv byte_fraction)
    METRIC_TRIGGER(cal)             the protocol the paper states
    METRIC_LOCAL(cal)               per-container scoping
    METRIC_LOCAL(cal)+base0.05      with the same 5% scheduled sampling as SUFFICE
Writes rows in the driver's format (submitted and scope-aware sufficiency, control
metrics, container targeting, duty on fault-free runs).

    PYTHONPATH=suffice python suffice/analysis/rebuttal_e1_run.py --app ss --seed 0 \
        --npz <v3-app dir> --model <final-app-sX dir> --metrics-root <stratatrace-v2/app> \
        --out <csv> [--submitted artifacts/results/final-ss-s0.csv]
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from analysis import rebuttal_metric as M
from analysis.control import control_metrics
from analysis.rebuttal_policies import container_targeting
from analysis.sufficiency import sufficiency, sufficiency_scoped
from replay import policies as P
from replay.core import Replay, TracePack


MAP: dict = {}


def mdir(root: Path, tp, run_id: str) -> Path:
    """Old layout <root>/<recipe>/<run_id>_metrics, or, with --metrics-map, the
    reorganised dataset (catalog/runs.csv old_path -> <path>/metrics)."""
    if MAP:
        return root / MAP[run_id]
    return root / tp.info["recipe"] / f"{run_id}_metrics"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True)
    ap.add_argument("--seed", required=True)
    ap.add_argument("--npz", type=Path, required=True)
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--metrics-root", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--alpha", type=float, default=0.01)
    ap.add_argument("--linger", type=int, default=20)
    ap.add_argument("--submitted", type=Path, default=None)
    ap.add_argument("--metrics-map", type=Path, default=None,
                    help="TSV app, recipe, run_id, abs path on the cluster, ok (from the "
                         "dataset catalog); paths are taken relative to the dataset root")
    a = ap.parse_args()
    if a.metrics_map:
        for line in a.metrics_map.read_text().splitlines():
            app_, _recipe, rid, src, _ok = line.split("\t")
            # cluster paths are taken relative to the dataset root; anything else is
            # already relative to --metrics-root (e.g. the corrected map, which points
            # the 16 re-collected runs at their September originals)
            MAP[rid] = (src.split("/stratatrace/dataset/", 1)[1]
                        if "/stratatrace/dataset/" in src else src)

    summ = json.loads((a.model / "train_summary.json").read_text())
    tables = []
    for rid in summ["cal_runs"]:
        p = a.npz / f"{rid}.npz"
        if not p.is_file():
            continue
        tp = TracePack(p)
        t = M.series_table(mdir(a.metrics_root, tp, rid))
        if t is not None:
            tables.append(M.faultfree_part(t, tp))
    cal = M.MetricCalibration(tables, a.alpha)
    print(f"{a.app}-s{a.seed}: calibrated on {len(tables)} runs, {cal.n_samples} fault-free "
          f"samples; global threshold z={cal.thr_global:.2f}; local threshold z={cal.thr_local:.2f}",
          flush=True)

    stored = {}
    if a.submitted and a.submitted.is_file():
        with open(a.submitted, newline="") as fh:
            for r in csv.DictReader(fh):
                if r["policy"] == f"METRIC_TRIGGER(a={a.alpha:g})":
                    stored[r["run_id"]] = float(r["byte_fraction"])

    rows, repro = [], []
    for rid in summ["test_runs"]:
        p = a.npz / f"{rid}.npz"
        if not p.is_file():
            continue
        tp = TracePack(p)
        if tp.info.get("intensity") == "?":
            continue
        md = mdir(a.metrics_root, tp, rid)
        t = M.series_table(md)
        if t is None:
            print(f"  skip {rid}: no metrics", flush=True)
            continue
        rep = Replay(tp)
        loc = M.metric_local(tp, t, cal, a.linger)
        decisions = [P.metric_trigger(tp, md, a.alpha, a.linger),
                     M.metric_trigger_cal(tp, t, cal, a.linger),
                     loc, P.add_baseline_sampling(loc, 0.05)]
        for d in decisions:
            r = rep.run(d)
            s = r.summary()
            s.update(sufficiency(tp, r))
            s.update(sufficiency_scoped(tp, r))
            s.update(control_metrics(tp, r))
            s.update(container_targeting(tp, r))
            s.update({"seed": f"s{a.seed}", "target_service": tp.target_service,
                      "fault_scope": tp.info.get("fault_scope"), "alpha": a.alpha,
                      **{k: v for k, v in d.extra.items() if k != "scheduled"}})
            rows.append(s)
            if d.name.startswith("METRIC_TRIGGER(a=") and rid in stored:
                repro.append(abs(s["byte_fraction"] - stored[rid]))
        print(f"  {rid}", flush=True)
    if repro:
        print(f"F3(a) check: submitted METRIC_TRIGGER byte_fraction reproduced on "
              f"{sum(x < 1e-9 for x in repro)} of {len(repro)} runs (max |diff| {max(repro):.2e})")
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
    print(f"wrote {a.out} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
