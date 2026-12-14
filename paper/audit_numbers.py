#!/usr/bin/env python3
"""Audit every number in the paper against the data it claims to come from.

check.py compares decimals to a hand-written VERIFIED table, which is only as good as
whoever typed it, and ignores integers entirely. This recomputes the headline
quantities straight from the results CSVs and the corpus, then reports every numeric
token in main.tex that nothing accounts for.
"""
from __future__ import annotations

import collections
import csv
import glob
import json
import pathlib
import re
import sys

import numpy as np

ROOT = pathlib.Path(r"C:/workplace/adaptive_tracing")
sys.path.insert(0, str(ROOT / "suffice"))
from analysis.final_tables import load, per_seed  # noqa: E402

TEX = pathlib.Path(__file__).with_name("main.tex")
RES = ROOT / "artifacts" / "results"
EXT = ROOT / "artifacts" / "extracted" / "v3-sockshop"

POL = {
    "ours K=0": "SUFFICE(snap=0s)", "ours K=2": "SUFFICE(snap=2s)+base0.05",
    "prior": "LMAT", "metric": "METRIC_TRIGGER(a=0.01)", "full": "ALWAYS_L3",
    "oracle": "ORACLE", "oracle+base": "ORACLE+base0.05",
    "tier only": "ALWAYS_S1_sched_full", "periodic25": "PERIODIC(0.25)",
    "random10": "RANDOM(0.1)",
    "snap0": "SNAP(0s)", "snap2": "SNAP(2s)", "snap5": "SNAP(5s)", "snap10": "SNAP(10s)",
    "tierS0": "ALWAYS_S0_sched_min", "tierS3": "ALWAYS_S3_plus_io",
    "sufS0": "SUFFICE@S0_sched_min", "sufS3": "SUFFICE@S3_plus_io",
    "linger0": "LINGER(0s)", "linger2": "LINGER(2s)",
}
MET = {"bytes": "byte_fraction", "crit": "critical_event_recall",
       "targ": "targeting_efficiency", "diag": "_ok"}


def recompute():
    """Every quantity the paper quotes that can be derived from the CSVs."""
    out = {}
    for app in ("ss", "tt"):
        rows = load([str(RES / f"final-{app}-s{s}.csv") for s in (0, 1, 2)])
        rows = [r for r in rows if not r["family"].startswith("code_")]
        for plabel, pol in POL.items():
            for mlabel, metric in MET.items():
                m, sd, k = per_seed(rows, pol, metric)
                if m == m:
                    out[f"{app} {plabel} {mlabel}"] = (m * 100, sd * 100)
    return out


def corpus_facts():
    f = {}
    v = list(csv.DictReader(open(RES / "verdicts.csv")))
    nocode = [r for r in v if not r["family"].startswith("code_")]
    f["incidents evaluated"] = len(nocode)
    f["runs extracted"] = len(glob.glob(str(EXT / "*.npz"))) + len(
        glob.glob(str(ROOT / "artifacts/extracted/v3-trainticket/*.npz")))
    f["SS incidents"] = sum(1 for r in nocode if r["app"] == "sockshop")
    f["TT incidents"] = sum(1 for r in nocode if r["app"] == "trainticket")

    ev, gb, types = [], [], []
    for p in glob.glob(str(EXT / "*.npz")):
        z = np.load(p, allow_pickle=True)
        info = json.loads(str(z["info"]))
        ev.append(info["n_events"])
        gb.append(info.get("disk_bytes", 0))
        types.append(len(np.unique(z["counts_idx"])))
    f["events per run (median, M)"] = np.median(ev) / 1e6
    f["GB per run (median)"] = np.median([g for g in gb if g]) / 1e9
    f["MB/s (median)"] = np.median([g for g in gb if g]) / 240 / 1e6
    f["event types per run (median)"] = np.median(types)
    z0 = np.load(glob.glob(str(EXT / "*.npz"))[0], allow_pickle=True)
    f["declared event types"] = len(z0["class_names"])
    f["exact-size types"] = int(z0["class_exact"].sum())
    f["nominal-size types"] = int((~z0["class_exact"]).sum())
    pack = json.loads((ROOT / "artifacts/packs/pack-v3-sockshop/meta.json").read_text())
    f["event types ever observed"] = pack["vocab_size"]
    f["features per cell"] = len(pack["feature_names"])
    return f


def main() -> int:
    derived = recompute()
    facts = corpus_facts()

    print("=" * 72)
    print("RECOMPUTED FROM artifacts/results/final-*.csv  (3 seeds, code_* excluded)")
    print("=" * 72)
    for k in sorted(derived):
        m, sd = derived[k]
        print(f"  {k:<28} {m:6.1f}  +/- {sd:4.1f}")
    print()
    print("=" * 72)
    print("RECOMPUTED FROM THE CORPUS")
    print("=" * 72)
    for k, v in facts.items():
        print(f"  {k:<32} {v:,.1f}" if isinstance(v, float) else f"  {k:<32} {v:,}")

    # every numeric token the prose actually states
    s = TEX.read_text(encoding="utf-8")
    s = re.sub(r"(?m)^\s*%.*$", "", s)
    s = re.sub(re.escape(chr(92) + "begin{CCSXML}") + r".*?"
               + re.escape(chr(92) + "end{CCSXML}"), "", s, flags=re.S)
    quoted = sorted({t for t in re.findall(r"(?<![\d.A-Za-z])\d+(?:\.\d+)?(?![\d])", s)},
                    key=lambda x: float(x))
    print()
    print("=" * 72)
    print(f"NUMERIC TOKENS IN PROSE: {len(quoted)}")
    print("=" * 72)
    pool = {f"{m:.1f}" for m, _ in derived.values()}
    pool |= {f"{sd:.1f}" for _, sd in derived.values()}
    pool |= {f"{v:.1f}" for v in facts.values() if isinstance(v, float)}
    pool |= {str(int(v)) for v in facts.values()}
    pool |= {f"{m:.0f}" for m, _ in derived.values()}
    for t in quoted:
        mark = "ok " if t in pool else "   "
        print(f"  {mark}{t}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
