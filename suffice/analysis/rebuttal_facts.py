#!/usr/bin/env python3
"""Rebuttal facts from the SUBMITTED results only (no new runs): F2, F5, F7.

    F2  why full fidelity is not 100% diagnosable (A-Q3, A-W4)
    F5  sample size to separate SUFFICE from LMAT, or show equivalence (A-Q6)
    F7  cost of the 5% scheduled sampling on our controller; the sensing floor (A-D5, A-W7)

Population: final-{ss,tt}-s{0,1,2}.csv, code-defect families excluded, fault incidents
only (Q-008: the 2 fault-free runs per seed are dropped from every denominator); a
"paper" column with the submitted all-runs denominator is kept where it differs.

    python suffice/analysis/rebuttal_facts.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "artifacts" / "results"
OUT = RES / "rebuttal"
APPS = {"ss": "Sock Shop", "tt": "Train Ticket"}
SUFFICE = "SUFFICE(snap=2s)+base0.05"       # Table 3's "SUFFICE K=2s" row


def load(app: str) -> pd.DataFrame:
    d = pd.concat(pd.read_csv(f).assign(seed=f.stem[-2:])
                  for f in sorted(RES.glob(f"final-{app}-s[012].csv")))
    d = d[~d.family.str.startswith("code_")]
    for c in ("sufficiency_ok", "p1_sign_ok", "p1_size_ok", "p1_rank_ok"):
        d[c] = d[c].astype("boolean").fillna(False).astype(bool)
    return d


def incidents(d):
    return d[d.fault_windows > 0]


# ------------------------------------------------------------------------- F2
def f2(d: pd.DataFrame, app: str) -> pd.DataFrame:
    """Full fidelity keeps everything, so sign and size hold by construction; any
    failure is attribution or a missing contrast. Who gets blamed instead?"""
    x = incidents(d[d.policy == "ALWAYS_L3"]).copy()
    x["blamed"] = x.p1_container_retained.astype(str)
    tgt = x.target_service.astype(str)
    x["blamed_is_target"] = [t in b for t, b in zip(tgt, x.blamed)]
    def kind(r):
        if r.sufficiency_ok:
            return "sufficient"
        if isinstance(r.reason, str) and r.reason:
            return f"no contrast ({r.reason})"
        if not r.p1_rank_ok:
            b = r.blamed
            if "__unresolved__" in b or "toxiproxy" in b:
                return "attribution: unresolved sidecar or proxy"
            if b == "__host__":
                return "attribution: host-level pseudo-container"
            return "attribution: another application service"
        return "other"
    x["outcome"] = x.apply(kind, axis=1)
    rows = x.groupby(["fault_scope", "outcome"]).size().rename("n").reset_index()
    rows.insert(0, "app", APPS[app])
    rows["share_of_scope"] = rows.n / rows.groupby("fault_scope").n.transform("sum")
    blamed = (x[x.outcome.str.startswith("attribution")]
              .groupby(["target_service", "blamed"]).size().rename("n").reset_index()
              .sort_values("n", ascending=False))
    blamed.insert(0, "app", APPS[app])
    blamed.to_csv(OUT / f"f2_blamed_{app}.csv", index=False)
    print(f"\nF2 {APPS[app]}: full fidelity over {len(x)} test incidents (3 seeds)")
    print(f"  sign {100*x.p1_sign_ok.mean():.1f}%  size {100*x.p1_size_ok.mean():.1f}%  "
          f"attribution {100*x.p1_rank_ok.mean():.1f}%  sufficient {100*x.sufficiency_ok.mean():.1f}%")
    print(rows.to_string(index=False))
    print("  most frequent wrong blames:\n" + blamed.head(8).to_string(index=False))
    return rows


# ------------------------------------------------------------------------- F5
def f5(d: pd.DataFrame, app: str) -> list[dict]:
    """Two views of 'how many would we need':
    (a) seeds  -- unpaired, from the per-seed spread of each policy's mean;
    (b) incidents -- paired, from the per-incident difference SUFFICE - LMAT on the
        same incidents (each policy replays the identical incident).
    TOST equivalence at margin delta, alpha 0.05 per side, power 0.8, true difference
    assumed 0: n = (z_{1-a} + z_{1-b/2})^2 * var / delta^2 (paired: var of differences;
    unpaired seeds: 2 * pooled seed variance). Also n to DETECT the observed difference
    (two-sided 0.05, power 0.8)."""
    za, zb2, z2a, zb = norm.ppf(0.95), norm.ppf(0.9), norm.ppf(0.975), norm.ppf(0.8)
    out = []
    inc = incidents(d)
    for metric, col, scale in (("diagnosability", "sufficiency_ok", 100.0),
                               ("targeting", "targeting_efficiency", 100.0),
                               ("fault-event recall", "critical_event_recall", 100.0)):
        a = inc[inc.policy == SUFFICE].set_index(["seed", "run_id"])[col].astype(float) * scale
        b = inc[inc.policy == "LMAT"].set_index(["seed", "run_id"])[col].astype(float) * scale
        j = pd.concat([a.rename("s"), b.rename("l")], axis=1).dropna()
        diff = j.s - j.l
        seed_s = j.s.groupby(level=0).mean()
        seed_l = j.l.groupby(level=0).mean()
        var_seed = (seed_s.var(ddof=1) + seed_l.var(ddof=1)) / 2
        obs = diff.mean()
        # Tests on what we HAVE. An incident appears in up to 3 seeds' test sets, so the
        # 90 / 84 pairs are not independent: average each unique incident over its seeds
        # first (n = 71 / 70), then paired t and Wilcoxon signed-rank.
        from scipy.stats import ttest_1samp, wilcoxon
        per_inc = diff.groupby(level=1).mean()
        t_p = ttest_1samp(per_inc, 0.0).pvalue if per_inc.std() > 0 else float("nan")
        w_p = (wilcoxon(per_inc[per_inc != 0]).pvalue
               if (per_inc != 0).sum() >= 6 else float("nan"))
        for delta in (3.0, 5.0):
            out.append({
                "app": APPS[app], "metric": metric, "margin_pts": delta,
                "suffice_mean": j.s.mean(), "lmat_mean": j.l.mean(),
                "observed_diff_pts": obs, "seed_sd_pts": np.sqrt(var_seed),
                "incident_diff_sd_pts": diff.std(ddof=1), "n_incident_pairs_now": len(diff),
                "n_seeds_now": seed_s.size,
                "n_unique_incidents": int(per_inc.size),
                "paired_t_p": t_p, "wilcoxon_p": w_p,
                "tost_seeds_needed": int(np.ceil(2 * (za + zb2) ** 2 * var_seed / delta ** 2)),
                "tost_incident_pairs_needed": int(np.ceil((za + zb2) ** 2 * diff.var(ddof=1) / delta ** 2)),
                "detect_obs_incident_pairs_needed": (int(np.ceil((z2a + zb) ** 2 * diff.var(ddof=1) / obs ** 2))
                                                     if abs(obs) > 1e-9 else None),
            })
    return out


# ------------------------------------------------------------------------- F7
def f7(d: pd.DataFrame, app: str) -> list[dict]:
    inc = incidents(d)
    out = []
    for pol in ("SUFFICE(snap=2s)", SUFFICE, "ORACLE", "ORACLE+base0.05", "LMAT",
                "ALWAYS_S1_sched_full", "ALWAYS_L3"):
        x = inc[inc.policy == pol]
        if x.empty:
            continue
        per_seed = x.groupby("seed").agg(b=("byte_fraction", "mean"),
                                         s=("sufficiency_ok", "mean"))
        floor_share = (x.floor_bytes_mb / (x.floor_bytes_mb + x.bytes_above_floor_mb)).mean()
        allruns = d[d.policy == pol].groupby("seed").sufficiency_ok.mean()
        out.append({"app": APPS[app], "policy": pol,
                    "bytes_pct": 100 * per_seed.b.mean(),
                    "diagnosable_pct": 100 * per_seed.s.mean(),
                    "diagnosable_sd_pts": 100 * per_seed.s.std(ddof=1),
                    "diagnosable_pct_paper_denominator": 100 * allruns.mean(),
                    "floor_share_of_bytes_pct": 100 * floor_share,
                    "escalations_per_incident": x.escalations.mean(),
                    "matched_baseline_rows": x.p1_matched_baseline_rows.mean()})
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    f2_rows, f5_rows, f7_rows = [], [], []
    for app in APPS:
        d = load(app)
        f2_rows.append(f2(d, app))
        f5_rows += f5(d, app)
        f7_rows += f7(d, app)
    pd.concat(f2_rows).to_csv(OUT / "f2_ceiling.csv", index=False)
    t5 = pd.DataFrame(f5_rows); t5.to_csv(OUT / "f5_tost.csv", index=False)
    t7 = pd.DataFrame(f7_rows); t7.to_csv(OUT / "f7_sampling.csv", index=False)
    pd.set_option("display.width", 220)
    print("\nF5\n" + t5.round(2).to_string(index=False))
    print("\nF7\n" + t7.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
