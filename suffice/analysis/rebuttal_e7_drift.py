#!/usr/bin/env python3
"""E7 (A-Q4): how stable is the historical healthy reference when conditions differ?

The paper's historical reference (Section 7.1.1) pools the fault-free windows of the
fold's training and calibration runs. Here the reference is rebuilt per test incident
WITHOUT the runs that share the incident's conditions, as a proxy for workload drift:

    all            the paper's reference (unrestricted)
    diff_cond      only runs whose (workload, intensity) differs from the incident's
    diff_workload  only runs whose workload differs (steady vs burst)

Model-free policies only (ORACLE, ORACLE+5%, ALWAYS_L3), so it runs anywhere with the
same result. Scored with the paper's "self" criterion (the historical reference selects
its own contrast), both as submitted and scope-aware (FIX-SUFF).

    PYTHONPATH=suffice python suffice/analysis/rebuttal_e7_drift.py --app ss --seed 0 \
        --npz artifacts/extracted/v3-sockshop --model <final-ss-s0 dir> --out <csv>
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

import numpy as np

from analysis.historical import HistoricalReference, sufficiency_historical
from replay import policies as P
from replay.core import Replay, TracePack

COND = re.compile(r"_(?P<int>aggressive|subtle|none)_(?P<wl>steady|burst)_r\d+$")


def cond(run_id: str):
    m = COND.search(run_id)
    return (m.group("wl"), m.group("int")) if m else (None, None)


def merged(parts: list[HistoricalReference]) -> HistoricalReference:
    out = HistoricalReference()
    for r in parts:
        for k in r.n:
            if k not in out.n:
                out.n[k], out.s1[k], out.s2[k] = 0, np.zeros_like(r.s1[k]), np.zeros_like(r.s2[k])
            out.n[k] += r.n[k]
            out.s1[k] += r.s1[k]
            out.s2[k] += r.s2[k]
        out.runs += r.runs
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True)
    ap.add_argument("--seed", required=True)
    ap.add_argument("--npz", type=Path, required=True)
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    summ = json.loads((a.model / "train_summary.json").read_text())
    hist_ids = list(summ["train_runs"]) + list(summ["cal_runs"])
    test_ids = [r for r in summ["test_runs"] if cond(r)[0] is not None]
    assert not set(hist_ids) & set(test_ids)

    groups: dict[tuple, HistoricalReference] = {}
    for rid in hist_ids:
        p = a.npz / f"{rid}.npz"
        if not p.is_file():
            continue
        groups.setdefault(cond(rid), HistoricalReference()).add_run(p)
    print(f"{a.app}-s{a.seed}: reference groups "
          f"{ {f'{k[0]}/{k[1]}': v.runs for k, v in groups.items()} }", flush=True)
    ref_all = merged(list(groups.values()))

    rows = []
    for rid in test_ids:
        npz = a.npz / f"{rid}.npz"
        if not npz.is_file():
            continue
        tp = TracePack(npz)
        if not (tp.window_phase == 1).any() or tp.info.get("family", "").startswith("code_"):
            continue
        wl, it = cond(rid)
        refs = {"all": ref_all,
                "diff_cond": merged([g for k, g in groups.items() if k != (wl, it)]),
                "diff_workload": merged([g for k, g in groups.items() if k[0] != wl])}
        rep = Replay(tp)
        for d in (P.oracle(tp), P.add_baseline_sampling(P.oracle(tp), 0.05), P.always_l3(tp)):
            r = rep.run(d)
            for rname, ref in refs.items():
                for scoped in (False, True):
                    h = sufficiency_historical(tp, r, ref, scoped=scoped)
                    rows.append({"app": a.app, "seed": f"s{a.seed}", "run_id": rid,
                                 "family": tp.info.get("family"), "workload": wl,
                                 "intensity": it, "policy": d.name, "reference": rname,
                                 "ref_runs": ref.runs, "scoped": scoped,
                                 "self_ok": bool(h.get("self_ok")),
                                 "self_effect_ratio": h.get("self_effect_ratio")})
        print(f"  {rid}", flush=True)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {a.out} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
