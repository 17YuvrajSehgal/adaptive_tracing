#!/usr/bin/env python3
"""F3(b): diagnostic sufficiency at retained-effect thresholds 0.30..0.90.

Rebuilds sufficiency from the per-run columns of the submitted results
(final-{ss,tt}-s{0,1,2}.csv), exactly as analysis/sufficiency.py combines them:
    ok(t) = p1_sign_ok AND p1_effect_ratio >= t AND p1_rank_ok
Early-exit rows (no matched baseline, too few rows) carry ratio 0 or NaN flags and
fail at every t, as in the original code. Code-defect families are excluded, as in
the paper. Means over the three seeds of the per-seed percentages.

    python suffice/analysis/rebuttal_facts/f3_threshold.py
"""
import glob
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
RES = ROOT / "artifacts" / "results"
OUT = RES / "rebuttal" / "f3_threshold.csv"
POLICIES = ["ALWAYS_L3", "ORACLE", "ORACLE+base0.05", "SUFFICE(snap=2s)",
            "SUFFICE(snap=2s)+base0.05", "LMAT", "METRIC_TRIGGER(a=0.01)",
            "PERIODIC(0.25)"]
THRESHOLDS = [0.90, 0.80, 0.70, 0.60, 0.50, 0.40, 0.30]


def ok_at(d: pd.DataFrame, t: float) -> pd.Series:
    sign = d.p1_sign_ok.fillna(False).astype(bool)
    rank = d.p1_rank_ok.fillna(False).astype(bool)
    return sign & (d.p1_effect_ratio.fillna(0.0) >= t) & rank


def main() -> None:
    rows = []
    for app in ("ss", "tt"):
        for f in sorted(glob.glob(str(RES / f"final-{app}-s[012].csv"))):
            d = pd.read_csv(f)
            d = d[~d.family.str.startswith("code_")]
            seed = Path(f).stem.split("-")[-1]
            for p in POLICIES:
                x = d[d.policy == p]
                if x.empty:
                    continue
                # the rebuilt rule must reproduce the stored verdict at 0.80
                stored = x.sufficiency_ok.fillna(False).astype(bool)
                assert (ok_at(x, 0.80) == stored).all(), (app, seed, p)
                for t in THRESHOLDS:
                    rows.append({"app": app, "seed": seed, "policy": p,
                                 "threshold": t, "n": len(x),
                                 "sufficient_pct": 100 * ok_at(x, t).mean()})
    r = pd.DataFrame(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    r.to_csv(OUT, index=False)
    tab = (r.groupby(["app", "policy", "threshold"]).sufficient_pct.mean()
            .round(1).unstack("threshold")[THRESHOLDS])
    print(tab.to_string())


if __name__ == "__main__":
    main()
