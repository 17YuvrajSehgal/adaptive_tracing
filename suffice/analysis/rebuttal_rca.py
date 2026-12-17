#!/usr/bin/env python3
"""E5 (A-Q1, B-D2): does diagnostic sufficiency agree with existing RCA methods?

Runs two published metric-based RCA methods from RCAEval -- BARO (Pham et al.,
FSE 2024) and N-Sigma (the RCAEval baseline) -- on the per-container, per-second
kernel feature tables that the rebuttal driver dumps (`--rca-dump`) for every
service-scope test incident: once on the FULL trace and once on each policy's
RETAINED trace. Each column is "<slot>|<container>::<feature>"; the top-ranked
column names the blamed container.

epsilon-Diagnosis (the default in Q-005) is not used: RCAEval's implementation tests
every PAIR of columns (~2,900 columns here, so ~4M pairs x 200 bootstraps per
incident), which is not feasible; N-Sigma is the cheap second method instead.

Per (incident, policy, method):
    top1_full / top1_ret    blamed container on the full / retained trace
    same_top1               the two agree
    correct_full / _ret     the blamed container is the injected target
Summary per (policy, method), on incidents where the method is correct on the FULL
trace (the supervisor's test): P(correct on retained | our metric says sufficient)
vs P(correct on retained | insufficient), the gap, and Cohen's kappa between our
verdict and RCA correctness on the retained trace. Both the submitted and the
scope-aware (FIX-SUFF) verdicts are reported.

Run with the RCAEval venv (no GPU):
    PYTHONPATH=suffice scratch/rca-venv/Scripts/python suffice/analysis/rebuttal_rca.py \
        --rca-dir <dumps> --npz-dir <v3-app npz dir> --results <rebuttal-*.csv> --out <csv>
"""
from __future__ import annotations

import argparse
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

from RCAEval.e2e.baro import baro               # noqa: E402
from RCAEval.e2e import nsigma                  # noqa: E402

from replay.core import TracePack               # noqa: E402

METHODS = {"BARO": baro, "NSigma": nsigma}
SKIP = {"__host__"}


def frame(X, phase, keep, names):
    """Per-second table for phases 0 (normal) and 1 (fault) only."""
    rows = np.flatnonzero((phase == 0) | (phase == 1))
    cols = {}
    for k in keep:
        for j in range(X.shape[2]):
            cols[f"{k}|{names[k]}::{j}"] = X[rows, k, j]
    df = pd.DataFrame(cols)
    df.insert(0, "time", rows.astype(float))
    return df, float(np.flatnonzero(phase == 1)[0])


def top_container(method, df, t_inj):
    # dataset=<any name> makes RCAEval apply its standard preprocessing (drop the time
    # and constant columns), as in every RCAEval benchmark; None would keep constant
    # columns, whose zero spread gives meaningless huge robust z-scores
    out = method(df.copy(), inject_time=t_inj, dataset="kernel-rebuttal")
    for col in out["ranks"]:
        return col.split("::")[0]               # "<slot>|<name>"
    return None


def kappa(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a.astype(bool), b.astype(bool)
    if len(a) == 0:
        return float("nan")
    po = (a == b).mean()
    pe = a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean())
    return float((po - pe) / (1 - pe)) if pe < 1 else float("nan")


def one_incident(args):
    f, d, npz_of, verdict = args
    seed = "s" + d.name.split("-s")[-1]
    rows = []
    z = np.load(f, allow_pickle=False)
    tp = TracePack(npz_of[f.stem])
    names = [str(x) for x in z["containers"]]
    slots = sorted(set(tp.row_slot.tolist()))
    blind = {tp.slot_container.get(s, str(s)) for s in tp.injector_slots}
    keep_all = [k for k, n in enumerate(names) if n not in SKIP and n not in blind]
    # application containers only: unresolved namespaces are observability sidecars and
    # never fault targets (paper 4.1); they are the main candidate set, "all" is reported too
    keep_app = [k for k in keep_all if not names[k].startswith("__")]
    target = {f"{slots.index(s)}|{tp.slot_container.get(s, str(s))}"
              for s in tp.target_slots if s in slots}
    phase = z["phase"]
    pols = [str(p) for p in z["policies"]]
    fam = tp.info.get("family", "")
    for cand, keep in (("app", keep_app), ("all", keep_all)):
        full_df, t_inj = frame(z["full_X"], phase, keep, names)
        for mname, m in METHODS.items():
            t_full = top_container(m, full_df, t_inj)
            for k, pol in enumerate(pols):
                df, _ = frame(z[f"p{k}_X"], phase, keep, names)
                t_ret = top_container(m, df, t_inj)
                v = verdict.loc[(seed, f.stem, pol)] if (seed, f.stem, pol) in verdict.index \
                    else pd.Series({"sufficiency_ok": np.nan, "scoped_sufficiency_ok": np.nan})
                rows.append({"seed": seed, "run_id": f.stem, "family": fam, "candidates": cand,
                             "policy": pol, "method": mname,
                             "top1_full": t_full, "top1_ret": t_ret,
                             "same_top1": (t_full or "|").split("|")[1] == (t_ret or "|").split("|")[1],
                             "correct_full": t_full in target,
                             "correct_ret": t_ret in target,
                             "suff_submitted": bool(v["sufficiency_ok"]),
                             "suff_scoped": bool(v["scoped_sufficiency_ok"]),
                             "target": ";".join(sorted(target))})
    print(f"{seed} {f.stem}: {len(pols)} policies", flush=True)

    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rca-dir", type=Path, nargs="+", required=True)
    ap.add_argument("--npz-dir", type=Path, nargs="+", required=True)
    ap.add_argument("--results", type=Path, nargs="+", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()

    res = pd.concat(pd.read_csv(f) for f in a.results)
    verdict = res.set_index(["seed", "run_id", "policy"])[
        ["sufficiency_ok", "scoped_sufficiency_ok"]]
    npz_of = {p.stem: p for d in a.npz_dir for p in d.glob("*.npz")}

    jobs = [(d, f) for d in a.rca_dir for f in sorted(d.glob("*.npz"))]
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        parts = list(ex.map(one_incident, [(f, d, npz_of, verdict) for d, f in jobs]))
    rows = [r for part in parts for r in part]
    r = pd.DataFrame(rows)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    r.to_csv(a.out, index=False)

    summ = []
    r = r[~r.family.astype(str).str.startswith("code_")]      # excluded as in the paper
    for (cand, pol, m), g in r.groupby(["candidates", "policy", "method"]):
        cf = g[g.correct_full]
        row = {"candidates": cand, "policy": pol, "method": m, "n": len(g),
               "same_top1": g.same_top1.mean(), "correct_full": g.correct_full.mean(),
               "correct_ret": g.correct_ret.mean(), "n_correct_full": len(cf)}
        for tag in ("scoped", "submitted"):
            s = cf[f"suff_{tag}"]
            row[f"{tag}_P_ok_if_suff"] = cf.loc[s, "correct_ret"].mean() if s.any() else np.nan
            row[f"{tag}_P_ok_if_insuff"] = cf.loc[~s, "correct_ret"].mean() if (~s).any() else np.nan
            row[f"{tag}_n_suff"] = int(s.sum())
            row[f"{tag}_kappa"] = kappa(s.to_numpy(), cf.correct_ret.to_numpy())
        summ.append(row)
    S = pd.DataFrame(summ)
    S.to_csv(a.out.with_name(a.out.stem + "_summary.csv"), index=False)
    pd.set_option("display.width", 200)
    print(S.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
