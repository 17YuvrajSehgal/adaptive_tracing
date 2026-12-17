#!/usr/bin/env python3
"""F4 (A-D4, C-D3, C-D4): per-family results, not only mechanism groups.

Per (app, family, policy), pooled over the 3 seeds' test incidents (n given; a family
has only 1-3 test incidents per seed, so per-family values are pooled, not seed means):
bytes, targeting, fault-event recall, diagnosability as submitted, and the scope-aware
(FIX-SUFF) diagnosability where the rebuttal run exists. Code-defect families are shown
in a separate block (excluded from every paper number).

    python suffice/analysis/rebuttal_f4_families.py --fir artifacts/results/rebuttal/fir
"""
import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "artifacts" / "results"
POL = {"SUFFICE(snap=2s)+base0.05": "SUFFICE", "LMAT": "LMAT", "ORACLE+base0.05": "Oracle+5%",
       "METRIC_TRIGGER(a=0.01)": "Metric", "PERIODIC(0.25)": "Periodic25", "ALWAYS_L3": "Full"}
B = lambda s: s.astype("boolean").fillna(False).astype(bool)   # noqa: E731


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fir", type=Path, default=RES / "rebuttal" / "fir")
    a = ap.parse_args()
    rows = []
    for app, name in (("ss", "Sock Shop"), ("tt", "Train Ticket")):
        d = pd.concat(pd.read_csv(f, low_memory=False).assign(seed=f.stem[-2:])
                      for f in sorted(RES.glob(f"final-{app}-s[012].csv")))
        d = d[(d.fault_windows > 0) & d.policy.isin(POL)]
        d["suff"] = B(d.sufficiency_ok)
        fx = [f for f in sorted(a.fir.glob(f"rebuttal-{app}-s[012].csv"))]
        if fx:
            r = pd.concat(pd.read_csv(f, low_memory=False, usecols=["run_id", "policy",
                          "scoped_sufficiency_ok"]).assign(seed=f.stem[-2:]) for f in fx)
            r["fixed"] = B(r.scoped_sufficiency_ok)
            d = d.merge(r[["seed", "run_id", "policy", "fixed"]], on=["seed", "run_id", "policy"],
                        how="left")
        else:
            d["fixed"] = pd.NA
        g = d.groupby(["family", "fault_scope", "policy"]).agg(
            n=("run_id", "size"), bytes=("byte_fraction", "mean"),
            targeting=("targeting_efficiency", "mean"), recall=("critical_event_recall", "mean"),
            diag_submitted=("suff", "mean"), diag_fixed=("fixed", "mean"),
            fixed_n=("fixed", "count")).reset_index()
        g.insert(0, "app", name)
        g["policy"] = g.policy.map(POL)
        rows.append(g)
    t = pd.concat(rows, ignore_index=True)
    for c in ("bytes", "targeting", "recall", "diag_submitted", "diag_fixed"):
        t[c] = (100 * t[c].astype(float)).round(1)
    t["block"] = t.family.str.startswith("code_").map({True: "excluded (code defect)",
                                                       False: "retained"})
    out = RES / "rebuttal" / "f4_per_family.csv"
    t.to_csv(out, index=False)
    piv = t[t.block == "retained"].pivot_table(index=["app", "fault_scope", "family"],
                                               columns="policy", values="targeting")
    n = t[(t.block == "retained") & (t.policy == "SUFFICE")].set_index(["app", "fault_scope", "family"]).n
    piv.insert(0, "n", n)
    pd.set_option("display.width", 220)
    print("targeting % by family (pooled over 3 seeds' test incidents)\n", piv.round(1).to_string())
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
