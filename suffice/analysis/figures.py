#!/usr/bin/env python3
"""
analysis/figures.py -- the paper's figures, from the same Step D CSVs the tables use.

The aggregation is IMPORTED from final_tables, never re-implemented: a figure whose
numbers disagree with the table beside it is worse than no figure. Mean within a seed
first, then mean and std ACROSS seeds, and code_* families excluded throughout.

Usage:
    python analysis/figures.py f3 --out DOCS/.../figures
"""
from __future__ import annotations

import argparse
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from analysis.final_tables import load, per_seed

RESULTS = pathlib.Path("artifacts/results")
APPS = (("Sock Shop", "ss"), ("Train Ticket", "tt"))

# One colour per policy family. Chosen to stay distinguishable in greyscale print and
# under the common forms of colour blindness.
C_OURS = "#1b5e9c"
C_LMAT = "#b8521a"
C_METRIC = "#7a1f6d"
C_BLIND = "#9a9a9a"
C_REF = "#2a2a2a"

# Our policy with the lookback K swept. SNAP(K) and SUFFICE(snap=K) are the same
# policy -- verified identical in the CSVs -- so one line serves for both.
OURS = [("SNAP(0s)", "0"), ("SNAP(1s)", "1"), ("SNAP(2s)", "2"),
        ("SNAP(5s)", "5"), ("SNAP(10s)", "10")]
METRIC = [f"METRIC_TRIGGER(a={a})" for a in ("0.0005", "0.002", "0.01", "0.02", "0.05")]
PERIODIC = [f"PERIODIC({d})" for d in ("0.1", "0.25", "0.4", "0.6", "0.8")]
RANDOM = [f"RANDOM({d})" for d in ("0.1", "0.4", "0.6", "0.8")]


def rows_for(app: str):
    paths = [RESULTS / f"final-{app}-s{s}.csv" for s in (0, 1, 2)]
    missing = [p for p in paths if not p.exists()]
    if missing:
        sys.exit(f"missing seed CSVs: {missing}")
    rows = load([str(p) for p in paths])
    return [r for r in rows if not r["family"].startswith("code_")]


def xy(rows, policies, metric):
    """(bytes%, metric%, bytes-std, metric-std) for a list of policies."""
    out = []
    for p in policies:
        b = per_seed(rows, p, "byte_fraction")
        m = per_seed(rows, p, "_ok" if metric == "diag" else metric)
        out.append((b[0] * 100, m[0] * 100, b[1] * 100, m[1] * 100))
    return np.array(out, dtype=float)


def panel(ax, rows, metric, ylim):
    """One panel: metric against retained bytes, every policy family on it."""
    ax.set_ylim(*ylim)
    # the no-decision floor -- a policy that makes no decisions spends in proportion
    # to elapsed time, so its targeting is just the fault's share of the run
    if metric == "targeting_efficiency":
        floor = per_seed(rows, "ALWAYS_L3", "targeting_efficiency")[0] * 100
        ax.axhline(floor, color=C_REF, ls=":", lw=0.8, zorder=1)
        ax.text(104, floor - 1.2, f"no-decision floor, {floor:.0f}%", fontsize=5.6,
                color=C_REF, va="top", ha="right")

    # blind baselines: fixed schedule and random, neither reads the trace
    d = xy(rows, PERIODIC, metric)
    ax.plot(d[:, 0], d[:, 1], "-", lw=0.9, color=C_BLIND, marker="s", ms=3.0, zorder=2)

    # metric-triggered: shown at its mean, because sweeping alpha over two orders of
    # magnitude moves it 0.9 points of bytes -- it is a point, not a curve
    d = xy(rows, METRIC, metric).mean(axis=0)
    ax.plot([d[0]], [d[1]], "^", ms=5.0, color=C_METRIC, zorder=4)

    # prior work, cited in third person
    d = xy(rows, ["LMAT"], metric)
    ax.errorbar(d[:, 0], d[:, 1], xerr=d[:, 2], yerr=d[:, 3], fmt="D", ms=3.8,
                color=C_LMAT, elinewidth=0.7, capsize=1.4, zorder=5)

    # ours, lookback K swept
    d = xy(rows, [p for p, _ in OURS], metric)
    ax.errorbar(d[:, 0], d[:, 1], xerr=d[:, 2], yerr=d[:, 3], fmt="-o", ms=4.0,
                lw=1.4, color=C_OURS, elinewidth=0.7, capsize=1.4, zorder=6)
    # references: full fidelity, and the oracle
    for pol, mk, ms in (("ALWAYS_L3", "s", 4.0), ("ORACLE", "*", 6.5)):
        d = xy(rows, [pol], metric)
        x, y = d[0, 0], d[0, 1]
        top = ax.get_ylim()[1]
        if y > top:
            # off-scale: park it on the frame and say what it really is, rather than
            # stretch the axis and squash the range where the comparison happens
            ax.plot([x], [top], mk, ms=ms, color=C_REF, zorder=7, clip_on=False)
            ax.annotate(f"oracle, {y:.0f}% (off scale)", (x, top),
                        textcoords="offset points", xytext=(8, -1.5), ha="left",
                        va="center", fontsize=5.6, color=C_REF)
        else:
            ax.plot([x], [y], mk, ms=ms, color=C_REF, zorder=5)

    ax.set_xlim(0, 106)
    ax.grid(True, lw=0.3, color="#dddddd", zorder=0)
    ax.tick_params(labelsize=6.4, length=2.2, pad=1.5)
    for s in ax.spines.values():
        s.set_linewidth(0.6)


def fig3(out: pathlib.Path):
    plt.rcParams.update({"font.size": 7, "font.family": "serif",
                         "mathtext.fontset": "dejavuserif"})
    fig, axes = plt.subplots(2, 2, figsize=(5.2, 4.3), sharex=True)

    for col, (title, app) in enumerate(APPS):
        rows = rows_for(app)
        for row, metric in enumerate(("targeting_efficiency", "diag")):
            ax = axes[row][col]
            # the targeting comparison happens inside a 20-point band; the oracle at
            # 100% is drawn on the frame rather than allowed to set the scale
            panel(ax, rows, metric, (41, 64) if row == 0 else (-4, 80))
            if row == 0:
                ax.set_title(title, fontsize=7.6, pad=7)
            if col == 0:
                ax.set_ylabel("targeting efficiency (%)" if row == 0
                              else "runs still diagnosable (%)", fontsize=7)
            if row == 1:
                ax.set_xlabel("retained bytes (% of full fidelity)", fontsize=7)

    handles = [
        plt.Line2D([], [], color=C_OURS, marker="o", ms=4, lw=1.4,
                   label="ours, lookback K = 0 to 10 s"),
        plt.Line2D([], [], color=C_LMAT, marker="D", ms=3.8, ls="none",
                   label="prior adaptive tracer"),
        plt.Line2D([], [], color=C_METRIC, marker="^", ms=5.0, ls="none",
                   label="metric-triggered"),
        plt.Line2D([], [], color=C_BLIND, marker="s", ms=3.0, lw=0.9,
                   label="blind sampling, duty swept"),
        plt.Line2D([], [], color=C_REF, marker="s", ms=4, ls="none",
                   label="full fidelity"),
        plt.Line2D([], [], color=C_REF, marker="*", ms=6.5, ls="none",
                   label="oracle (knows the fault window)"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=6.4,
               frameon=False, handlelength=2.2, columnspacing=1.4,
               bbox_to_anchor=(0.5, -0.012))
    fig.tight_layout(rect=(0, 0.105, 1, 1), h_pad=0.9, w_pad=1.2)

    out.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(out / f"fig3_pareto.{ext}", dpi=300)
    print(f"wrote {out / 'fig3_pareto.pdf'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("which", choices=["f1", "f2", "f3", "f4", "all"])
    ap.add_argument("--out", default="DOCS/FSE-research-paper-2027-Yuvraj-Sehgal/figures")
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    for k in (("f1", "f2", "f3", "f4") if a.which == "all" else (a.which,)):
        {"f1": fig1, "f2": fig2, "f3": fig3, "f4": fig4}[k](out)




# ---------------------------------------------------------------- F4 ------
# Two incidents from the held-out Sock Shop runs, drawn from the timelines the
# driver dumps during the same replay that produces the results CSVs.
#
# One is a case the controller handles and one it misses, chosen before drawing:
# a service-scoped fault (slow_db) and a host-wide one (fork_storm). Showing only
# the first would be a demonstration; showing both is evidence.
F4_RUNS = (
    ("slow_db_aggressive_steady_r2", "a database slows down",
     "service-scoped fault, catalogue-db"),
    ("fork_storm_aggressive_steady_r5", "a process storm floods the host",
     "host-wide fault, no single service to blame"),
)
TL = pathlib.Path("DOCS/FSE-research-paper-2027-Yuvraj-Sehgal/figures/timeline")


def _timeline(run: str, policy: str = "SUFFICE(snap=2s)"):
    import csv as _csv
    path = TL / f"{run}__{policy}.csv"
    if not path.exists():
        sys.exit(f"missing timeline {path}; run run_policies.py --dump-timeline first")
    rows = list(_csv.DictReader(open(path)))
    g = lambda k, f=float: np.array([f(r[k]) for r in rows])  # noqa: E731
    return {"t": g("t_s"), "level": g("level", int), "phase": g("phase", int),
            "bytes": g("bytes_mb"), "full": g("bytes_full_mb"),
            "scope": g("n_scoped"), "svc": rows[0]["target_service"]}


def fig4(out: pathlib.Path):
    plt.rcParams.update({"font.size": 7, "font.family": "serif",
                         "mathtext.fontset": "dejavuserif"})
    fig, axes = plt.subplots(2, 2, figsize=(5.4, 3.0), sharex=True,
                             gridspec_kw={"height_ratios": [1.5, 1.0]})

    for col, (run, headline, sub) in enumerate(F4_RUNS):
        d = _timeline(run)
        t, fault = d["t"], d["phase"] == 1
        t0, t1 = t[fault].min(), t[fault].max()

        ax = axes[0][col]
        ax.axvspan(t0, t1, color="#f0d9b5", alpha=0.55, lw=0, zorder=0)
        ax.fill_between(t, 0, d["level"], step="post", color=C_OURS, alpha=0.22,
                        lw=0, zorder=2)
        ax.step(t, d["level"], where="post", color=C_OURS, lw=0.7, zorder=3)
        ax.set_ylim(0, 3.5)
        ax.set_yticks([0, 1, 2, 3])
        ax.set_yticklabels(["off", "sensing", "scoped", "all"] if col == 0 else [])
        ax.set_title(headline, fontsize=7.4, pad=11)
        ax.text(0.5, 1.005, sub, transform=ax.transAxes, fontsize=5.8,
                ha="center", va="bottom", color="#555555")
        if col == 0:
            ax.set_ylabel("fidelity", fontsize=7)

        # where the bytes actually went, against what full fidelity would have cost
        axb = axes[1][col]
        axb.axvspan(t0, t1, color="#f0d9b5", alpha=0.55, lw=0, zorder=0)
        tot = d["full"].sum()
        axb.plot(t, 100 * np.cumsum(d["full"]) / tot, color=C_REF, ls="--", lw=0.8,
                 zorder=3)
        axb.plot(t, 100 * np.cumsum(d["bytes"]) / tot, color=C_OURS, lw=1.3, zorder=4)
        frac = 100 * d["bytes"].sum() / tot
        axb.annotate(f"{frac:.0f}% of full", (t[-1], frac), fontsize=6,
                     color=C_OURS, xytext=(-2, 5), textcoords="offset points",
                     ha="right")
        axb.set_ylim(0, 108)
        axb.set_xlim(0, t[-1])
        axb.set_xlabel("time into the run (s)", fontsize=7)
        if col == 0:
            axb.set_ylabel("bytes written\n(% of full-fidelity total)", fontsize=7)
        else:
            axb.set_yticklabels([])

        for a_ in (ax, axb):
            a_.tick_params(labelsize=6.4, length=2.2, pad=1.5)
            a_.grid(True, axis="x", lw=0.3, color="#dddddd", zorder=0)
            for sp in a_.spines.values():
                sp.set_linewidth(0.6)

    # the point of the left panel that is easy to miss: the controller also fires
    # when nothing is wrong, and that is what leaves it a fidelity-matched baseline
    axes[0][0].annotate("also fires when nothing is wrong:\nthis is the matched baseline",
                        (26, 3), fontsize=5.6, color="#444444",
                        xytext=(6, 1.12), textcoords="data",
                        arrowprops=dict(arrowstyle="-", lw=0.5, color="#444444"))
    axes[0][1].annotate("never locks on", (120, 1), fontsize=5.8, color="#444444",
                        xytext=(96, 2.3), textcoords="data",
                        arrowprops=dict(arrowstyle="-", lw=0.5, color="#444444"))

    handles = [
        plt.Line2D([], [], color=C_OURS, lw=1.3, label="ours"),
        plt.Line2D([], [], color=C_REF, ls="--", lw=0.8, label="full fidelity"),
        matplotlib.patches.Patch(facecolor="#f0d9b5", edgecolor="none",
                                 label="fault window"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=6.6,
               frameon=False, handlelength=2.2, columnspacing=1.5,
               bbox_to_anchor=(0.5, -0.015))
    fig.tight_layout(rect=(0, 0.075, 1, 1), h_pad=0.6, w_pad=1.0)
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(out / f"fig4_timeline.{ext}", dpi=300)
    print(f"wrote {out / 'fig4_timeline.pdf'}")




# ---------------------------------------------------------------- F2 ------
# RQ1's finding, which is the one a reader is most likely to disbelieve: a policy can
# retain every event of an incident and still leave it undiagnosable, because
# diagnosis is a comparison and the comparison needs a fault-free half recorded the
# same way. Scheduled sampling buys that half back, and the figure is about what it
# costs.
DUTY = [(0.0, "SUFFICE(snap=2s)"), (2.0, "SUFFICE(snap=2s)+base0.02"),
        (5.0, "SUFFICE(snap=2s)+base0.05"), (10.0, "SUFFICE(snap=2s)+base0.1")]
DUTY_ORACLE = [(0.0, "ORACLE"), (5.0, "ORACLE+base0.05")]


def _duty_series(rows, spec):
    x, y, e, b = [], [], [], []
    for duty, pol in spec:
        d = per_seed(rows, pol, "_ok")
        bb = per_seed(rows, pol, "byte_fraction")
        x.append(duty)
        y.append(d[0] * 100)
        e.append(d[1] * 100)
        b.append(bb[0] * 100)
    return np.array(x), np.array(y), np.array(e), np.array(b)


def fig2(out: pathlib.Path):
    plt.rcParams.update({"font.size": 7, "font.family": "serif",
                         "mathtext.fontset": "dejavuserif"})
    fig, axes = plt.subplots(1, 2, figsize=(5.2, 2.5), sharey=True)

    for col, (title, app) in enumerate(APPS):
        rows = rows_for(app)
        ax = axes[col]

        # the ceiling: what full fidelity leaves diagnosable. Nothing here can beat it.
        ceil = per_seed(rows, "ALWAYS_L3", "_ok")[0] * 100
        ax.axhline(ceil, color=C_REF, ls=":", lw=0.8, zorder=1)
        ax.text(10.2, ceil, f"full fidelity, {ceil:.0f}%", fontsize=5.8, color=C_REF,
                ha="right", va="bottom")

        xo, yo, eo, bo = _duty_series(rows, DUTY_ORACLE)
        ax.errorbar(xo, yo, yerr=eo, fmt="--*", ms=7, lw=1.0, color=C_REF,
                    elinewidth=0.7, capsize=1.6, zorder=4)
        xs, ys, es, bs = _duty_series(rows, DUTY)
        ax.errorbar(xs, ys, yerr=es, fmt="-o", ms=4, lw=1.4, color=C_OURS,
                    elinewidth=0.7, capsize=1.6, zorder=5)

        # what the sampling costs, stated where the gain is claimed
        ax.annotate(f"+{bo[1] - bo[0]:.1f} pts bytes", (xo[1], yo[1]),
                    fontsize=5.8, color=C_REF, xytext=(-4, -12),
                    textcoords="offset points", ha="right")
        ax.annotate(f"+{bs[-1] - bs[0]:.1f} pts bytes", (xs[-1], ys[-1]),
                    fontsize=5.8, color=C_OURS, xytext=(2, 8),
                    textcoords="offset points", ha="right")

        ax.set_title(title, fontsize=7.6, pad=4)
        ax.set_xlabel("scheduled full-fidelity sampling (% duty)", fontsize=7)
        ax.set_xlim(-0.8, 10.8)
        ax.set_ylim(-6, 84)
        ax.set_xticks([0, 2, 5, 10])
        ax.grid(True, lw=0.3, color="#dddddd", zorder=0)
        ax.tick_params(labelsize=6.4, length=2.2, pad=1.5)
        for sp in ax.spines.values():
            sp.set_linewidth(0.6)
        if col == 0:
            ax.set_ylabel("incidents still diagnosable (%)", fontsize=7)

    axes[0].annotate("perfect aim, nothing to compare against", (0, 0),
                     fontsize=5.8, color=C_REF, xytext=(1.0, 12),
                     textcoords="data",
                     arrowprops=dict(arrowstyle="-", lw=0.5, color=C_REF))

    handles = [
        plt.Line2D([], [], color=C_OURS, marker="o", ms=4, lw=1.4,
                   label="our controller"),
        plt.Line2D([], [], color=C_REF, marker="*", ms=7, ls="--", lw=1.0,
                   label="oracle (escalates only during the fault)"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=2, fontsize=6.4,
               frameon=False, handlelength=2.4, bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=(0, 0.11, 1, 1), w_pad=1.0)
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(out / f"fig2_duty.{ext}", dpi=300)
    print(f"wrote {out / 'fig2_duty.pdf'}")


# ---------------------------------------------------------------- F1 ------
# The only hand-drawn figure: a schematic of what replay does. Drawn here rather
# than in TikZ so it can be checked without a LaTeX toolchain, and so it shares the
# other figures' fonts.
NL = chr(10)


def _box(ax, x, y, w, h, lines, fc, ec, fs=6.4, bold_first=True, lw=0.8):
    import matplotlib.patches as mp
    ax.add_patch(mp.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.006,rounding_size=0.012",
                                   facecolor=fc, edgecolor=ec, linewidth=lw, zorder=2))
    if bold_first and len(lines) > 1:
        ax.text(x + w / 2, y + h - 0.06, lines[0], ha="center", va="top",
                fontsize=fs + 0.6, weight="bold", zorder=3)
        ax.text(x + w / 2, y + (h - 0.13) / 2, NL.join(lines[1:]), ha="center",
                va="center", fontsize=fs, zorder=3, linespacing=1.5)
    else:
        ax.text(x + w / 2, y + h / 2, NL.join(lines), ha="center", va="center",
                fontsize=fs, zorder=3, linespacing=1.5)


def _arrow(ax, x0, y0, x1, y1, lw=0.9):
    import matplotlib.patches as mp
    ax.add_patch(mp.FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>",
                                    mutation_scale=7, linewidth=lw, color="#444444",
                                    shrinkA=0, shrinkB=0, zorder=1))


def fig1(out: pathlib.Path):
    plt.rcParams.update({"font.size": 7, "font.family": "serif"})
    fig, ax = plt.subplots(figsize=(5.3, 2.0))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    BLUE_F, BLUE_E = "#e8f0f8", C_OURS
    GREY_F, GREY_E = "#f4f4f4", "#888888"

    _box(ax, 0.002, 0.33, 0.155, 0.34,
         ("One incident", "recorded once", "at full fidelity"),
         GREY_F, GREY_E, fs=6.0)
    _arrow(ax, 0.159, 0.50, 0.195, 0.50)

    _box(ax, 0.197, 0.14, 0.300, 0.72,
         ("Replay", "what this policy", "would have kept:",
          "counts times on-disk sizes,", "and a ring buffer that caps",
          "how far back it can reach"), BLUE_F, BLUE_E, fs=6.0)
    _arrow(ax, 0.499, 0.50, 0.535, 0.50)

    _box(ax, 0.537, 0.33, 0.160, 0.34,
         ("Retained trace", "and its exact", "byte cost"), GREY_F, GREY_E, fs=6.0)

    # the policy is the only thing that varies, so it enters from outside the chain
    _box(ax, 0.185, 0.885, 0.324, 0.105,
         ("a policy: a fidelity rung and a scope,", "chosen every 100 ms"),
         "#ffffff", BLUE_E, fs=5.7, bold_first=False)
    _arrow(ax, 0.347, 0.882, 0.347, 0.864)

    for y, name, q in ((0.80, "targeting efficiency", "did the bytes reach the fault?"),
                       (0.50, "diagnostic sufficiency",
                        "can the incident still be diagnosed?"),
                       (0.20, "critical-event recall",
                        "are the fault's events still there?")):
        _arrow(ax, 0.699, 0.50, 0.718, y)
        ax.text(0.726, y + 0.055, name, fontsize=6.4, weight="bold", va="center")
        ax.text(0.726, y - 0.055, q, fontsize=5.7, va="center", color="#555555")

    ax.text(0.079, 0.14, "every policy meets" + NL + "the same incident",
            fontsize=5.7, ha="center", va="center", color="#555555", style="italic")

    fig.tight_layout(pad=0.12)
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(out / f"fig1_replay.{ext}", dpi=300)
    print(f"wrote {out / 'fig1_replay.pdf'}")


if __name__ == "__main__":
    main()
