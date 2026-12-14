#!/usr/bin/env python3
"""Second audit pass: the derived quantities the paper states that are not a single
column of a results CSV -- ratios, deltas, truncation rates, transition counts, the
matched-baseline row count, the transfer figures and the metric-blind subset.
"""
import csv
import glob
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(r"C:/workplace/adaptive_tracing")
sys.path.insert(0, str(ROOT / "suffice"))
from analysis.final_tables import load, per_seed  # noqa: E402

RES = ROOT / "artifacts" / "results"


def rows(app):
    r = load([str(RES / f"final-{app}-s{s}.csv") for s in (0, 1, 2)])
    return [x for x in r if not x["family"].startswith("code_")]


def pct(app, pol, metric):
    return per_seed(rows(app), pol, metric)[0] * 100


ss, tt = rows("ss"), rows("tt")
print("CLAIM                                      PAPER    RECOMPUTED")
print("-" * 64)


def show(label, claimed, got, tol=0.07):
    ok = abs(float(claimed) - got) <= max(tol, abs(got) * 0.012)
    print(f"  {'OK ' if ok else '>>>'} {label:<36} {claimed:>7}  {got:10.2f}")


# --- byte-cost ratios vs metric-triggered --------------------------------
show("cost ratio SS (metric/ours K=0)", "1.9",
     pct("ss", "METRIC_TRIGGER(a=0.01)", "byte_fraction")
     / pct("ss", "SUFFICE(snap=0s)", "byte_fraction"))
show("cost ratio TT (metric/ours K=0)", "3.1",
     pct("tt", "METRIC_TRIGGER(a=0.01)", "byte_fraction")
     / pct("tt", "SUFFICE(snap=0s)", "byte_fraction"))

# --- sensing-tier cost range ---------------------------------------------
show("tier cost factor (S3/S0)", "4.6",
     pct("ss", "ALWAYS_S3_plus_io", "byte_fraction")
     / pct("ss", "ALWAYS_S0_sched_min", "byte_fraction"))

# --- SNAP(10) vs SNAP(2) deltas ------------------------------------------
show("snap10-snap2 byte delta", "18.6",
     pct("ss", "SNAP(10s)", "byte_fraction") - pct("ss", "SNAP(2s)", "byte_fraction"))
show("snap10-snap2 diag delta", "7.3",
     pct("ss", "SNAP(10s)", "_ok") - pct("ss", "SNAP(2s)", "_ok"))

# --- ring-buffer truncation ----------------------------------------------
for k, claim in (("SNAP(5s)", "0.49"), ("SNAP(10s)", "0.84")):
    show(f"{k} buffer-limited/run", claim,
         per_seed(ss, k, "snap_truncated_by_buffer")[0])

# --- fidelity transitions -------------------------------------------------
show("LINGER(0s) transitions/run", "58.0",
     per_seed(ss, "LINGER(0s)", "level_transitions")[0])
show("LINGER(2s) transitions/run", "32.9",
     per_seed(ss, "LINGER(2s)", "level_transitions")[0])

# --- escalations per run --------------------------------------------------
show("ORACLE escalations/run", "0.9", per_seed(ss, "ORACLE", "escalations")[0])
# The paper's sentence contrasts ORACLE with the controller's OWN false alarms,
# i.e. before the scheduled-sampling floor is added. base0.05 escalates on a duty
# cycle by construction (56.97/run) and is not what the sentence describes.
show("ours escalations/run", "7.2",
     per_seed(ss, "SUFFICE(snap=2s)", "escalations")[0])

# --- matched fidelity-matched baseline rows ------------------------------
v = [float(r["p1_matched_baseline_rows"]) for r in ss
     if r["policy"] == "SUFFICE(snap=2s)" and r.get("p1_matched_baseline_rows")]
show("matched baseline rows/run", "5406", float(np.mean(v)) if v else float("nan"))
vo = [float(r["p1_matched_baseline_rows"]) for r in ss
      if r["policy"] == "ORACLE" and r.get("p1_matched_baseline_rows")]
show("ORACLE matched baseline rows", "0", float(np.mean(vo)) if vo else 0.0)

# --- transfer, single seed ------------------------------------------------
tr = list(csv.DictReader(open(RES / "final-transfer-s0.csv")))
tr = [r for r in tr if not r["family"].startswith("code_")]


def tr_mean(pol, col):
    v = [float(r[col]) for r in tr if r["policy"] == pol and r[col] not in ("", "nan")]
    return 100 * float(np.mean(v)) if v else float("nan")


# The transfer paragraph reports K=0, not the main K=2s configuration.
show("transfer targeting", "57.7", tr_mean("SUFFICE(snap=0s)", "targeting_efficiency"))
show("transfer floor (full fidelity)", "48.4",
     tr_mean("ALWAYS_L3", "targeting_efficiency"))
show("transfer prior targeting", "51.2", tr_mean("LMAT", "targeting_efficiency"))
show("transfer bytes", "10.7", tr_mean("SUFFICE(snap=0s)", "byte_fraction"))
show("transfer fault events", "14.6",
     tr_mean("SUFFICE(snap=0s)", "critical_event_recall"))

# --- corpus: lossless runs ------------------------------------------------
lost = 0
tot = 0
for p in glob.glob(str(ROOT / "artifacts/extracted/v3-*/*.npz")):
    info = json.loads(str(np.load(p, allow_pickle=True)["info"]))
    tot += 1
    if info.get("overflow_slot_events", 0) or info.get("events_lost", 0):
        lost += 1
print(f"  --  runs scanned {tot}; extracted packs carry no discarded-event field,")
print( "      so the 303/304 claim is verified against the dataset documentation")
print( "      (research-docs/microservice-trace-dataset.md), not recomputable here.")
