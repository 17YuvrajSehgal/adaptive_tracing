#!/usr/bin/env python3
"""Rebuttal tables from the --rebuttal driver output: FIX-SUFF, E2, E3, E6 (and E4 rows).

Population: rebuttal-{ss,tt}-s{0,1,2}.csv (and e4-simple-*.csv), code-defect families
excluded, FAULT INCIDENTS only for diagnosability (Q-008); a paper-comparable value over
all held-out runs is given for FIX-SUFF. Every number = mean over seeds of the per-seed
value, +- std across seeds (as in the paper). Partial runs are fine: the script reports
how many seeds each cell rests on.

    python suffice/analysis/rebuttal_tables.py --dir artifacts/results/rebuttal/fir
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

APPS = {"ss": "Sock Shop", "tt": "Train Ticket"}
MAIN = ["ALWAYS_L3", "ORACLE", "ORACLE+base0.05", "SUFFICE(snap=0s)", "SUFFICE(snap=2s)",
        "SUFFICE(snap=2s)+base0.05", "LMAT", "PERIODIC(0.25)", "ALWAYS_S1_sched_full"]
NEVER_SCOPE = ["ALWAYS_L3", "LMAT", "PERIODIC(0.25)", "PERIODIC(0.1)", "RANDOM(0.1)"]
B = lambda s: s.astype("boolean").fillna(False).astype(bool)   # noqa: E731


def load(d: Path, prefix: str) -> pd.DataFrame:
    parts = []
    for app in APPS:
        for f in sorted(d.glob(f"{prefix}-{app}-s[012].csv")):
            x = pd.read_csv(f, low_memory=False)
            x["app"] = APPS[app]
            x["seed"] = f.stem[-2:]
            parts.append(x)
    if not parts:
        return pd.DataFrame()
    x = pd.concat(parts, ignore_index=True)
    x = x[~x.family.astype(str).str.startswith("code_")]
    for c in [c for c in x.columns if c.endswith("sufficiency_ok") or c in ("stab_ok",)]:
        x[c] = B(x[c])
    x["incident"] = x.fault_windows.fillna(0) > 0
    return x


def seed_mean(x: pd.DataFrame, by: list, cols: dict) -> pd.DataFrame:
    """cols: out_name -> (column, scale). Mean over seeds of per-seed means, +- std."""
    g = x.groupby(by + ["seed"]).agg(**{k: (c, "mean") for k, (c, _) in cols.items()})
    for k, (_, s) in cols.items():
        g[k] *= s
    m = g.groupby(level=list(range(len(by)))).agg(["mean", "std"])
    out = pd.DataFrame(index=m.index)
    for k in cols:
        out[k] = [f"{a:.1f} ± {b:.1f}" if np.isfinite(b) else f"{a:.1f}"
                  for a, b in zip(m[(k, "mean")], m[(k, "std")])]
    out["seeds"] = x.groupby(by).seed.nunique()
    return out.reset_index()


def fix_suff(x: pd.DataFrame) -> pd.DataFrame:
    # Policies that never scope can still differ in one case: the corrected rule
    # compares each container at the fidelity of MOST OF ITS OWN fault-period rows, the
    # submitted rule at the most common level over all containers' rows. They differ
    # only when a container is present for part of the fault period. Reported, not hidden.
    for p in NEVER_SCOPE:
        y = x[x.policy == p]
        bad = y[y.sufficiency_ok != y.scoped_sufficiency_ok]
        print(f"  non-scoping {p}: verdict differs on {len(bad)} of {len(y)} rows"
              + (f" {bad[['app', 'seed', 'run_id']].values.tolist()}" if len(bad) else ""))
        assert len(bad) <= 0.01 * max(len(y), 1), f"{p}: too many differences ({len(bad)})"
    inc = x[x.incident & x.policy.isin(MAIN)]
    t = seed_mean(inc, ["app", "policy"], {"submitted_%": ("sufficiency_ok", 100),
                                           "fixed_%": ("scoped_sufficiency_ok", 100)})
    sc = seed_mean(inc[inc.fault_scope == "service"], ["app", "policy"],
                   {"service_submitted_%": ("sufficiency_ok", 100),
                    "service_fixed_%": ("scoped_sufficiency_ok", 100)})
    allruns = seed_mean(x[x.policy.isin(MAIN)], ["app", "policy"],
                        {"fixed_%_paper_denominator": ("scoped_sufficiency_ok", 100)})
    return (t.merge(sc.drop(columns="seeds"), on=["app", "policy"])
             .merge(allruns.drop(columns="seeds"), on=["app", "policy"]))


def e2(x: pd.DataFrame) -> pd.DataFrame:
    pols = ["SUFFICE(snap=2s)+base0.05", "SUFFICE-HOST(snap=2s)+base0.05"]
    inc = x[x.incident & x.policy.isin(pols)]
    return seed_mean(inc, ["app", "policy"], {
        "bytes_%": ("byte_fraction", 100), "fault_event_recall_%": ("critical_event_recall", 100),
        "diagnosable_fixed_%": ("scoped_sufficiency_ok", 100),
        "diagnosable_submitted_%": ("sufficiency_ok", 100),
        "targeting_%": ("targeting_efficiency", 100),
        "container_targeting_%": ("container_targeting", 100)})


def e3(x: pd.DataFrame) -> pd.DataFrame:
    y = x[x.incident & x.policy.str.contains(r"-FA\d+", regex=True)].copy()
    y["level_%"] = y.policy.str.extract(r"-FA(\d+)")[0].astype(int)
    y["sampling"] = np.where(y.policy.str.endswith("+base0.05"), "+5%", "none")
    # one value per (seed, run, level, sampling): mean over the random draws first
    y = (y.groupby(["app", "sampling", "level_%", "seed", "run_id"], as_index=False)
          .agg(scoped=("scoped_sufficiency_ok", "mean"), recall=("critical_event_recall", "mean"),
               bytes=("byte_fraction", "mean"), rows=("scoped_p1_matched_baseline_rows", "mean"),
               fa_total=("fa_total", "mean")))
    return seed_mean(y, ["app", "sampling", "level_%"], {
        "diagnosable_fixed_%": ("scoped", 100), "fault_event_recall_%": ("recall", 100),
        "bytes_%": ("bytes", 100), "matched_healthy_rows": ("rows", 1),
        "false_episodes_per_incident": ("fa_total", 1)})


def e6(x: pd.DataFrame) -> pd.DataFrame:
    inc = x[x.incident & x.policy.isin(MAIN) & x.stab_ok.notna()]
    stab = seed_mean(inc[inc.policy == "ALWAYS_L3"], ["app"], {"contrast_stable_%": ("stab_ok", 100)})
    pol = seed_mean(inc, ["app", "policy"], {"fixed_%": ("scoped_sufficiency_ok", 100),
                                             "stable_contrast_%": ("stab_sufficiency_ok", 100)})
    return stab, pol


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("artifacts/results/rebuttal/tables"))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    x = load(a.dir, "rebuttal")
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    for name, t in (("fixsuff", fix_suff(x)), ("e2_scope", e2(x)), ("e3_false_alarms", e3(x))):
        t.to_csv(a.out / f"{name}.csv", index=False)
        print(f"\n== {name}\n{t.to_string(index=False)}")
    s, p = e6(x)
    s.to_csv(a.out / "e6_stability.csv", index=False)
    p.to_csv(a.out / "e6_policies.csv", index=False)
    print(f"\n== e6 contrast stability\n{s.to_string(index=False)}\n{p.to_string(index=False)}")
    e4 = load(a.dir, "e4-simple")
    if not e4.empty:
        e4 = e4[e4.policy.isin(["SUFFICE(snap=2s)+base0.05", "SUFFICE(snap=0s)"])]
        e4["policy"] = "SIMPLE-Z " + e4.policy.str.replace("SUFFICE", "", regex=False)
        model = x[x.policy.isin(["SUFFICE(snap=2s)+base0.05", "SUFFICE(snap=0s)"])]
        both = pd.concat([model, e4], ignore_index=True)
        inc = both[both.incident]
        t = seed_mean(inc, ["app", "policy"], {
            "bytes_%": ("byte_fraction", 100), "recall_%": ("critical_event_recall", 100),
            "diagnosable_fixed_%": ("scoped_sufficiency_ok", 100),
            "targeting_%": ("targeting_efficiency", 100)})
        ff = both[~both.incident & (both.family == "normal")]
        if not ff.empty:
            fa = seed_mean(ff, ["app", "policy"], {"false_escalation_duty_%": ("duty_cycle", 100)})
            t = t.merge(fa.drop(columns="seeds"), on=["app", "policy"], how="left")
        t.to_csv(a.out / "e4_simple.csv", index=False)
        print(f"\n== e4 simple detector vs model\n{t.to_string(index=False)}")


if __name__ == "__main__":
    main()
