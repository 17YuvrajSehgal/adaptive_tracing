#!/usr/bin/env python3
"""F5 recomputed with the corrected (scope-aware) sufficiency, so A-Q6 uses the same
metric as every other number in the response. Same method as rebuttal_facts.f5:
paired by incident, each unique incident averaged over its seeds, paired t and
Wilcoxon; TOST sample sizes at alpha 0.05 per side, power 0.8, true difference 0.

    python suffice/analysis/rebuttal_f5_fixed.py --dir artifacts/results/rebuttal/fir
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, ttest_1samp, wilcoxon

SUFFICE = "SUFFICE(snap=2s)+base0.05"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, required=True)
    a = ap.parse_args()
    za, zb2, z2a, zb = norm.ppf(0.95), norm.ppf(0.9), norm.ppf(0.975), norm.ppf(0.8)
    out = []
    for app, name in (("ss", "Sock Shop"), ("tt", "Train Ticket")):
        d = pd.concat(pd.read_csv(f, low_memory=False).assign(seed=f.stem[-2:])
                      for f in sorted(a.dir.glob(f"rebuttal-{app}-s[012].csv")))
        d = d[(d.fault_windows > 0) & ~d.family.str.startswith("code_")]
        d["diag"] = d.scoped_sufficiency_ok.astype("boolean").fillna(False).astype(float)
        for metric, col in (("diagnosability (corrected)", "diag"),
                            ("targeting", "targeting_efficiency"),
                            ("fault-event recall", "critical_event_recall")):
            s = d[d.policy == SUFFICE].set_index(["seed", "run_id"])[col].astype(float) * 100
            l = d[d.policy == "LMAT"].set_index(["seed", "run_id"])[col].astype(float) * 100
            j = pd.concat([s.rename("s"), l.rename("l")], axis=1).dropna()
            diff = j.s - j.l
            per_inc = diff.groupby(level=1).mean()
            var_seed = (j.s.groupby(level=0).mean().var(ddof=1) + j.l.groupby(level=0).mean().var(ddof=1)) / 2
            obs = diff.mean()
            row = {"app": name, "metric": metric, "suffice": j.s.mean(), "lmat": j.l.mean(),
                   "diff": obs, "n_unique": per_inc.size,
                   "paired_t_p": ttest_1samp(per_inc, 0.0).pvalue if per_inc.std() > 0 else np.nan,
                   "wilcoxon_p": wilcoxon(per_inc[per_inc != 0]).pvalue if (per_inc != 0).sum() >= 6 else np.nan}
            for delta in (3.0, 5.0):
                row[f"tost_seeds_{delta:g}"] = int(np.ceil(2 * (za + zb2) ** 2 * var_seed / delta ** 2))
                row[f"tost_pairs_{delta:g}"] = int(np.ceil((za + zb2) ** 2 * diff.var(ddof=1) / delta ** 2))
            row["detect_pairs"] = (int(np.ceil((z2a + zb) ** 2 * diff.var(ddof=1) / obs ** 2))
                                   if abs(obs) > 1e-9 else None)
            out.append(row)
    t = pd.DataFrame(out)
    t.to_csv(a.dir.parent / "f5_tost_fixed.csv", index=False)
    pd.set_option("display.width", 220)
    print(t.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
