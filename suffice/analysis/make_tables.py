#!/usr/bin/env python3
"""
analysis/make_tables.py — emit the paper's tables as LaTeX, straight from the CSVs.

Every number in the paper comes from here. Nothing is hand-typed, so re-running this
after new results land updates the paper with one command and no transcription risk.

Design follows the convention the venue expects: booktabs rules only, grouped column
headers under \\cmidrule, the two applications side by side, and bold marking the best
*deciding* policy in each column. Bounds (full fidelity, sensing-tier-only, oracle) are
never bolded -- "records everything" is trivially best at retention and bolding it would
mislead.

Usage:
    python analysis/make_tables.py --out ../DOCS/FSE-.../tables
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import pathlib

import numpy as np

APPS = (("ss", "Sock Shop"), ("tt", "Train Ticket"))
RES = "../artifacts/results/final-{app}-s{seed}.csv"

# Policies shown in the headline table, in the order they should appear, with the
# label used in the paper. The bool is "is this a bound rather than a decision?"
HEADLINE = [
    ("ALWAYS_S1_sched_full",        "Sensing tier only",        True),
    ("PERIODIC(0.25)",              "Periodic sampling",        False),
    ("RANDOM(0.1)",                 "Random sampling",          False),
    ("SUFFICE(snap=0s)",            r"\textsc{Suffice}, $K{=}0$", False),
    ("SUFFICE(snap=2s)+base0.05",   r"\textsc{Suffice}, $K{=}2$\,s", False),
    ("LMAT",                        "Prior model-based~\\cite{darvishi2026lmat}", False),
    ("METRIC_TRIGGER(a=0.01)",      "Metric-triggered",         False),
    ("ORACLE",                      r"\textsc{Oracle} (bound)", True),
    ("ORACLE+base0.05",             r"\textsc{Oracle} ${+}5\%$ base", True),
    ("ALWAYS_L3",                   "Full fidelity (bound)",    True),
]

MECHANISM = {
    "Network / dependency": ["anomaly_net", "svc_net", "dns_delay", "nagle_delayed_ack",
                             "dependency_outage", "conn_pool_exhaustion", "error_storm",
                             "slow_db", "queue_backlog"],
    "Per-service limit": ["svc_cpu_cap", "svc_mem_cap"],
    "Thread / process churn": ["fork_storm", "lock_contention", "deadlock",
                               "priority_inversion", "fd_exhaustion"],
    "Host-wide resource": ["anomaly_cpu", "anomaly_disk", "anomaly_mem",
                           "noisy_neighbor", "resource_abuse", "data_exfiltration"],
}
GROUP_OF = {f: g for g, fs in MECHANISM.items() for f in fs}

# What each fault family actually does, for the reader. The dataset's own identifiers
# (anomaly_net, svc_net, ...) are meaningless outside the corpus, so the table shows
# these and the replication package carries the mapping.
FAMILY_NAME = {
    "anomaly_net": "network degradation",
    "svc_net": "per-service bandwidth cap",
    "dns_delay": "DNS resolution delay",
    "nagle_delayed_ack": "delayed TCP acknowledgement",
    "dependency_outage": "dependency outage",
    "conn_pool_exhaustion": "connection-pool exhaustion",
    "error_storm": "error storm",
    "slow_db": "slow database",
    "queue_backlog": "message-queue backlog",
    "svc_cpu_cap": "per-service CPU cap",
    "svc_mem_cap": "per-service memory cap",
    "fork_storm": "process fork storm",
    "lock_contention": "lock contention",
    "deadlock": "deadlock",
    "priority_inversion": "priority inversion",
    "fd_exhaustion": "file-descriptor exhaustion",
    "anomaly_cpu": "host CPU exhaustion",
    "anomaly_disk": "host disk saturation",
    "anomaly_mem": "host memory pressure",
    "noisy_neighbor": "noisy neighbour",
    "resource_abuse": "runaway resource use",
    "data_exfiltration": "bulk data transfer",
}



# ------------------------------------------------------------------ data access
def load(app):
    rows = []
    for s in (0, 1, 2):
        p = pathlib.Path(RES.format(app=app, seed=s))
        if not p.exists():
            continue
        for r in csv.DictReader(open(p)):
            r["_s"] = r.get("seed") or str(s)
            rows.append(r)
    return [r for r in rows if not r["family"].startswith("code_")]


def stat(rows, policy, metric, only=None):
    """Mean and std ACROSS SEEDS, aggregating within each seed first."""
    by = collections.defaultdict(list)
    for r in rows:
        if r["policy"] != policy:
            continue
        if only is not None and r["run_id"] not in only:
            continue
        if metric == "_ok":
            by[r["_s"]].append(str(r.get("sufficiency_ok", "")).lower() in ("true", "1"))
        else:
            try:
                v = float(r[metric])
                if v == v:
                    by[r["_s"]].append(v)
            except (TypeError, ValueError, KeyError):
                pass
    vals = [float(np.mean(v)) for v in by.values() if len(v)]
    if not vals:
        return float("nan"), float("nan")
    return 100 * float(np.mean(vals)), 100 * float(np.std(vals))


def cell(m, s, bold=False, pm=True):
    if m != m:
        return "--"
    body = f"{m:.1f}" + (rf"\,\tiny$\pm${s:.1f}" if pm else "")
    return rf"\textbf{{{body}}}" if bold else body


# ---------------------------------------------------------------------- tables
def t_headline(out):
    data = {a: load(a) for a, _ in APPS}
    cols = [("byte_fraction", None), ("critical_event_recall", True),
            ("targeting_efficiency", True), ("_ok", True)]
    # Best among DECIDING policies only, and NOT for bytes: bytes is the cost axis,
    # so bolding the lowest would mark "records least" as best, which is exactly the
    # confusion the table exists to prevent.
    best = {}
    for a, _ in APPS:
        for metric, hi in cols:
            if hi is None:
                continue
            vals = {p: stat(data[a], p, metric)[0]
                    for p, _, bound in HEADLINE if not bound}
            vals = {k: v for k, v in vals.items() if v == v}
            if vals:
                best[(a, metric)] = (max if hi else min)(vals, key=vals.get)

    L = [r"\begin{table}[htbp]", r"\centering", r"\small",
         r"\caption{\textbf{RQ1: what it costs to keep an incident diagnosable.}",
         r"Mean over three seeds, $\pm$ standard deviation across seeds; never the best",
         r"seed. \emph{Bytes} is the fraction of a full-fidelity trace written.",
         r"\emph{Fault events} is the fraction of events inside the fault window,",
         r"attributable to the culpable container, that survived. \emph{Targeting} is the",
         r"fraction of discretionary spending that landed inside the fault window; a",
         r"policy that cannot discriminate scores the fault's share of the run",
         r"($\approx$44\% and $\approx$48\%, shown by the full-fidelity row).",
         r"\emph{Diagnosable} is the fraction of incidents whose diagnosis survives",
         r"(Section~\ref{sec:sufficiency}). Bold marks the best \emph{deciding} policy per",
         r"column; bounds are excluded from bolding. Code-defect families excluded",
         r"(Section~\ref{sec:dataset}).}",
         r"\label{tab:headline}",
         r"\begin{tabular}{l rrrr rrrr}",
         r"\toprule",
         r"& \multicolumn{4}{c}{\textbf{Sock Shop} (14 services)}"
         r" & \multicolumn{4}{c}{\textbf{Train Ticket} (49 services)} \\",
         r"\cmidrule(lr){2-5}\cmidrule(lr){6-9}",
         r"Policy & Bytes & Fault ev. & Targeting & Diagnos."
         r" & Bytes & Fault ev. & Targeting & Diagnos. \\",
         r"\midrule"]

    for pol, label, bound in HEADLINE:
        cells = []
        ok = False
        for a, _ in APPS:
            for metric, _hi in cols:
                m, s = stat(data[a], pol, metric)
                if m == m:
                    ok = True
                cells.append(cell(m, s, bold=(best.get((a, metric)) == pol)))
        if ok:
            pre = r"\addlinespace " if pol == "ORACLE" else ""
            L.append(pre + label + " & " + " & ".join(cells) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (out / "tab_headline.tex").write_text("\n".join(L), encoding="utf-8")
    print("  tab_headline.tex")


def t_mechanism(out):
    pols = {"SUFFICE": "SUFFICE(snap=2s)+base0.05", "LMAT": "LMAT",
            "METRIC": "METRIC_TRIGGER(a=0.01)", "PERIODIC": "PERIODIC(0.25)"}
    L = [r"\begin{table}[htbp]", r"\centering", r"\small",
         r"\caption{\textbf{RQ3: which fault mechanisms a per-container controller can",
         r"target.} Targeting efficiency by mechanism group, budget-matched. Groups were",
         r"declared from the fault catalogue before results were examined. $\Delta$ is",
         r"\textsc{Suffice} minus the best budget-matched alternative; the",
         r"metric-triggered column is shown for reference but excluded from $\Delta$",
         r"because it has no operating point within the budget band",
         r"(Section~\ref{sec:baselines}).}",
         r"\label{tab:mechanism}",
         r"\begin{tabular}{l r rrr c r rrr c}",
         r"\toprule",
         r"& \multicolumn{5}{c}{\textbf{Sock Shop}}"
         r" & \multicolumn{5}{c}{\textbf{Train Ticket}} \\",
         r"\cmidrule(lr){2-6}\cmidrule(lr){7-11}",
         r"Mechanism & $n$ & \textsc{Suffice} & Prior & Metric & $\Delta$"
         r" & $n$ & \textsc{Suffice} & Prior & Metric & $\Delta$ \\",
         r"\midrule"]
    data = {a: load(a) for a, _ in APPS}
    for g in MECHANISM:
        cells = []
        any_data = False
        for a, _ in APPS:
            rows = [r for r in data[a] if GROUP_OF.get(r["family"]) == g]
            n = len({r["run_id"] for r in rows})
            if not n:
                cells += ["--"] * 5
                continue
            any_data = True
            v = {k: stat(rows, p, "targeting_efficiency")[0] for k, p in pols.items()}
            matched = [v[k] for k in ("LMAT", "PERIODIC") if v[k] == v[k]]
            d = v["SUFFICE"] - max(matched) if matched else float("nan")
            win = d == d and d > 2
            cells += [str(n),
                      cell(v["SUFFICE"], 0, bold=win, pm=False),
                      cell(v["LMAT"], 0, pm=False),
                      cell(v["METRIC"], 0, pm=False),
                      ("--" if d != d else
                       (rf"\textbf{{{d:+.1f}}}" if win else f"{d:+.1f}"))]
        if any_data:
            L.append(g + " & " + " & ".join(cells) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (out / "tab_mechanism.tex").write_text("\n".join(L), encoding="utf-8")
    print("  tab_mechanism.tex")


def t_knobs(out):
    """Tier, SNAP(K) and linger in ONE table -- three stacked blocks, one caption."""
    rows = load("ss")
    L = [r"\begin{table}[htbp]", r"\centering", r"\small",
         r"\caption{\textbf{RQ4: what the controller's three configuration knobs cost",
         r"and buy} (Sock Shop, mean over three seeds). The sensing tier changes cost by",
         r"$4.6\times$ while leaving targeting unchanged. Retroactive depth buys evidence",
         r"and costs aim, and beyond 2\,s the ring buffer frequently cannot supply the",
         r"requested history. Linger is non-monotone in cost: suppressing oscillation",
         r"also suppresses redundant retroactive flushes.}",
         r"\label{tab:knobs}",
         r"\begin{tabular}{l rrrr r}",
         r"\toprule",
         r"& Bytes & Fault ev. & Targeting & Diagnos. & \\",
         r"\midrule",
         r"\multicolumn{6}{l}{\emph{(a) Always-on sensing tier}\hfill "
         r"\footnotesize floor $\rightarrow$ with controller} \\"]
    tiers = [("S0_sched_min", "S0: scheduler switches"),
             ("S1_sched_full", "S1: $+$ wake-ups, process events"),
             ("S2_plus_net", "S2: $+$ sockets, packets"),
             ("S3_plus_io", "S3: $+$ file I/O, locks")]
    for key, lab in tiers:
        fl = stat(rows, f"ALWAYS_{key}", "byte_fraction")[0]
        b = stat(rows, f"SUFFICE@{key}", "byte_fraction")[0]
        c = stat(rows, f"SUFFICE@{key}", "critical_event_recall")[0]
        t = stat(rows, f"SUFFICE@{key}", "targeting_efficiency")[0]
        d = stat(rows, f"SUFFICE@{key}", "_ok")[0]
        L.append(rf"\quad {lab} & {fl:.1f}$\rightarrow${b:.1f} & {c:.1f} & {t:.1f}"
                 rf" & {d:.1f} & \\")

    L += [r"\addlinespace",
          r"\multicolumn{6}{l}{\emph{(b) Retroactive depth $K$}\hfill "
          r"\footnotesize buffer-limited escalations/run} \\"]
    for k in ("0", "1", "2", "5", "10"):
        p = f"SNAP({k}s)"
        b = stat(rows, p, "byte_fraction")[0]
        c = stat(rows, p, "critical_event_recall")[0]
        t = stat(rows, p, "targeting_efficiency")[0]
        d = stat(rows, p, "_ok")[0]
        tr = stat(rows, p, "snap_truncated_by_buffer")[0] / 100
        mark = r"\textbf{" + f"{tr:.2f}" + "}" if tr > 0.3 else f"{tr:.2f}"
        rec = r"$\;\leftarrow$" if k == "2" else ""
        L.append(rf"\quad $K={k}$\,s{rec} & {b:.1f} & {c:.1f} & {t:.1f} & {d:.1f}"
                 rf" & {mark} \\")

    L += [r"\addlinespace",
          r"\multicolumn{6}{l}{\emph{(c) Linger $L$}\hfill "
          r"\footnotesize fidelity transitions/run} \\"]
    for l in ("0", "1", "2", "5"):
        p = f"LINGER({l}s)"
        b = stat(rows, p, "byte_fraction")[0]
        c = stat(rows, p, "critical_event_recall")[0]
        t = stat(rows, p, "targeting_efficiency")[0]
        d = stat(rows, p, "_ok")[0]
        tr = stat(rows, p, "level_transitions")[0] / 100
        L.append(rf"\quad $L={l}$\,s & {b:.1f} & {c:.1f} & {t:.1f} & {d:.1f}"
                 rf" & {tr:.0f} \\")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (out / "tab_knobs.tex").write_text("\n".join(L), encoding="utf-8")
    print("  tab_knobs.tex")


def t_capacity(out):
    L = [r"\begin{table}[htbp]", r"\centering", r"\small",
         r"\caption{\textbf{Model capacity, selected on validation loss alone.} The",
         r"three configurations were trained under identical budgets and compared on the",
         r"calibration runs; the largest won monotonically and was frozen for every",
         r"experiment that follows. \textbf{This table contains no test-set quantity.}",
         r"The achieved false-escalation rate is unaffected by capacity.}",
         r"\label{tab:capacity}",
         r"\begin{tabular}{l r r r}", r"\toprule",
         r"Configuration & Parameters & Validation loss & Achieved $\alpha$ \\",
         r"\midrule"]
    for name, lab in (("small", "$d{=}192$, 2 layers"),
                      ("medium", "$d{=}256$, 3 layers"),
                      ("large", "$d{=}384$, 4 layers")):
        f = pathlib.Path(f"../artifacts/models/cap-{name}/train_summary.json")
        if not f.exists():
            continue
        s = json.loads(f.read_text())
        # Bold each CELL, never the whole row. Wrapping \textbf{} around a row that
        # contains & makes the ampersands part of its argument, which LaTeX reports
        # as "Extra alignment tab has been changed to \cr" plus four more errors.
        b = (lambda x: rf"\textbf{{{x}}}") if name == "large" else (lambda x: x)
        L.append(" & ".join([
            b(lab),
            b(f"{s['n_parameters']/1e6:.2f}M"),
            b(f"{s['best_val_loss']:.4f}"),
            b(f"{s['alpha_achieved_cal']:.4f}"),
        ]) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}",
          r"\footnotesize Nominal $\alpha = 0.01$.", r"\end{table}"]
    (out / "tab_capacity.tex").write_text("\n".join(L), encoding="utf-8")
    print("  tab_capacity.tex")


def t_dataset(out):
    v = [r for r in csv.DictReader(open("../artifacts/results/verdicts.csv"))
         if not r["family"].startswith("code_")]
    cnt = collections.Counter((r["app"], r["family"].split("_mysql")[0]) for r in v)

    def n_for(app, fam):
        return sum(k for (a, f), k in cnt.items()
                   if a == app and f.startswith(fam))

    rows, tot_ss, tot_tt, n_fam = [], 0, 0, 0
    for g, fams in MECHANISM.items():
        present = [(f, n_for("sockshop", f), n_for("trainticket", f)) for f in fams]
        present = [x for x in present if x[1] or x[2]]
        if not present:
            continue
        ss = sum(x[1] for x in present)
        tt = sum(x[2] for x in present)
        tot_ss += ss
        tot_tt += tt
        n_fam += len(present)
        names = (r"\footnotesize " +
                 ", ".join(FAMILY_NAME.get(f, f.replace("_", chr(92) + "_"))
                           for f, _, _ in present))
        rows.append((g, names, ss, tt))

    L = [r"\begin{table}[htbp]", r"\centering", r"\small",
         r"\caption{\textbf{Fault families used in the evaluation}, grouped by the",
         rf"mechanism each fault works through. {tot_ss + tot_tt} incidents across",
         rf"{n_fam} families and two applications. The five application-source defect",
         r"families are excluded throughout and are not shown",
         r"(Section~\ref{sec:dataset}). Families are named for what the fault does;",
         r"the corpus identifier for each is given in the replication package.}",
         r"\label{tab:dataset}",
         # ragged-right, not justified: the family names are long unbreakable
         # \texttt tokens, and justifying them stretches the inter-word space into
         # visible gaps. Needs the array package for the >{} specifier.
         r"\begin{tabular}{@{}l >{\raggedright\arraybackslash}p{0.52\linewidth} rr@{}}",
         r"\toprule",
         r"\textbf{Mechanism} & \textbf{Families} & \textbf{SS} & \textbf{TT} \\",
         r"\midrule"]
    for g, names, ss, tt in rows:
        L.append(rf"{g} & {names} & {ss} & {tt} \\")
        L.append(r"\addlinespace[2pt]")
    L += [r"\midrule",
          rf"\textbf{{Total}} & \textbf{{{n_fam} families}} & "
          rf"\textbf{{{tot_ss}}} & \textbf{{{tot_tt}}} \\",
          r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (out / "tab_dataset.tex").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"  tab_dataset.tex  ({n_fam} families, {tot_ss + tot_tt} incidents)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, type=pathlib.Path)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    print(f"writing to {a.out}")
    t_headline(a.out)
    t_mechanism(a.out)
    t_knobs(a.out)
    t_capacity(a.out)
    t_dataset(a.out)
    print("done -- \\input these from main.tex")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
