#!/usr/bin/env python3
"""Full-recording check (journal 0054): how much do the controller's decisions depend
on features its S1 sensing tier does not record?

Compares the submitted setting (detector reads all 373 features) with --feature-tier s1
(detector sees and scores only the 29 features S1 records exactly; conformal references
and CUSUM recalibrated on the same calibration runs). Same model weights, so the s1 row
is a pessimistic estimate of a model trained on S1 features.

Same population and statistics as rebuttal_tables.py: Sock Shop, code-defect families
excluded, diagnosability over fault incidents with the corrected (scoped) rule, mean over
seeds +- std; false-escalation duty on fault-free runs.

    python suffice/analysis/rebuttal_s1_check.py --full artifacts/results/rebuttal/fir \
        --s1 artifacts/results/rebuttal/s1check
"""
import argparse
from pathlib import Path

import pandas as pd
from scipy import stats

from rebuttal_tables import B, seed_mean

POL = ["SUFFICE(snap=0s)", "SUFFICE(snap=2s)+base0.05", "LMAT", "ORACLE+base0.05",
       "PERIODIC(0.25)"]


def load(files: list[Path], label: str) -> pd.DataFrame:
    parts = []
    for f in files:
        x = pd.read_csv(f, low_memory=False)
        x["seed"] = f.stem[-2:]
        parts.append(x)
    x = pd.concat(parts, ignore_index=True)
    x = x[~x.family.astype(str).str.startswith("code_") & x.policy.isin(POL)]
    x["scoped_sufficiency_ok"] = B(x["scoped_sufficiency_ok"])
    x["incident"] = x.fault_windows.fillna(0) > 0
    x["detector_features"] = label
    return x


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", type=Path, required=True)
    ap.add_argument("--s1", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("artifacts/results/rebuttal/tables"))
    a = ap.parse_args()
    full = load(sorted(a.full.glob("rebuttal-ss-s[012].csv")), "all 373")
    s1 = load(sorted(a.s1.glob("s1-ss-s[012].csv")), "S1 only (29)")
    full = full[full.seed.isin(s1.seed.unique())]
    x = pd.concat([full, s1], ignore_index=True)
    by = ["policy", "detector_features"]
    inc = x[x.incident]
    t = seed_mean(inc, by, {
        "bytes_%": ("byte_fraction", 100), "fault_event_recall_%": ("critical_event_recall", 100),
        "diagnosable_%": ("scoped_sufficiency_ok", 100), "targeting_%": ("targeting_efficiency", 100)})
    ff = seed_mean(x[~x.incident & (x.family.astype(str) == "normal")], by,
                   {"false_escalation_duty_%": ("duty_cycle", 100)})
    t = t.merge(ff.drop(columns="seeds"), on=by, how="left")
    a.out.mkdir(parents=True, exist_ok=True)
    t.to_csv(a.out / "s1_feature_check.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(t.to_string(index=False))
    # paired over (seed, run) incidents: does restricting the features change the verdict?
    print("\npaired over incidents (seed, run), full vs S1-only:")
    for p in POL[:3]:
        k = ["seed", "run_id"]
        m = (inc[(inc.policy == p) & (inc.detector_features == "all 373")].set_index(k)
             .join(inc[(inc.policy == p) & (inc.detector_features == "S1 only (29)")]
                   .set_index(k), lsuffix="_f", rsuffix="_s", how="inner"))
        if m.empty:
            continue
        for col in ("critical_event_recall", "targeting_efficiency"):
            d = m[col + "_f"] - m[col + "_s"]
            print(f"  {p:28s} {col:22s} n={len(m):3d} mean diff {100*d.mean():+6.1f} "
                  f"pts  Wilcoxon p={stats.wilcoxon(d).pvalue if d.abs().sum() else 1:.3f}")
        lost = int((m.scoped_sufficiency_ok_f & ~m.scoped_sufficiency_ok_s).sum())
        gained = int((~m.scoped_sufficiency_ok_f & m.scoped_sufficiency_ok_s).sum())
        p_mc = stats.binomtest(lost, lost + gained).pvalue if lost + gained else 1.0
        print(f"  {p:28s} diagnosable: {lost} lost, {gained} gained (sign test p={p_mc:.3f})")


if __name__ == "__main__":
    main()
