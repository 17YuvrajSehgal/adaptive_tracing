#!/usr/bin/env python3
"""FIX-SUFF self-check on model-free policies (no GPU, no packs needed).

For every .npz in --npz-dir: replays ALWAYS_L3, PERIODIC(0.25), ORACLE and
ORACLE+base0.05, scores sufficiency as submitted and scope-aware, and asserts:
  1. policies that never scope (ALWAYS_L3, PERIODIC) get identical verdicts;
  2. the submitted verdict equals the stored one in final-*.csv when given;
  3. out-of-scope rows of an L2 window are counted as L1 (one run).
Writes artifacts/results/rebuttal/fixsuff_check.csv.

    PYTHONPATH=suffice python suffice/analysis/rebuttal_fixsuff_check.py \
        --npz-dir scratch/npz/v3-sockshop --stored artifacts/results/final-ss-s0.csv
"""
import argparse
import csv
from pathlib import Path

import numpy as np

from analysis.sufficiency import row_levels, sufficiency, sufficiency_scoped
from replay import policies as P
from replay.core import L1, L2, Replay, TracePack

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--npz-dir", type=Path, required=True)
    ap.add_argument("--stored", type=Path, default=None)
    ap.add_argument("--out", type=Path,
                    default=ROOT / "artifacts/results/rebuttal/fixsuff_check.csv")
    a = ap.parse_args()

    stored = {}
    if a.stored:
        with open(a.stored, newline="") as fh:
            for r in csv.DictReader(fh):
                stored[(r["run_id"], r["policy"])] = r["sufficiency_ok"] == "True"

    rows, checked_rows = [], False
    for f in sorted(a.npz_dir.glob("*.npz")):
        tp = TracePack(f)
        rep = Replay(tp)
        for d in (P.always_l3(tp), P.periodic(tp, 0.25), P.oracle(tp),
                  P.add_baseline_sampling(P.oracle(tp), 0.05)):
            r = rep.run(d)
            sub, fix = sufficiency(tp, r), sufficiency_scoped(tp, r)
            if d.name in ("ALWAYS_L3", "PERIODIC(0.25)"):
                assert sub["sufficiency_ok"] == fix["scoped_sufficiency_ok"], (f.stem, d.name)
            key = (f.stem, d.name)
            if key in stored:
                assert stored[key] == bool(sub["sufficiency_ok"]), key
            if not checked_rows and d.name == "ORACLE":
                lw = row_levels(tp, r, scoped=False)
                lr = row_levels(tp, r, scoped=True)
                m2 = lw == L2
                out = ~r.decision.scope[tp.row_window[m2], tp.row_slot[m2]]
                assert out.any() and (lr[m2][out] == L1).all() and (lr[m2][~out] == L2).all()
                checked_rows = True
            rows.append({"run_id": f.stem, "policy": d.name,
                         "fault_scope": tp.info.get("fault_scope"),
                         "submitted_ok": bool(sub["sufficiency_ok"]),
                         "scoped_ok": bool(fix["scoped_sufficiency_ok"]),
                         "submitted_container": sub.get("p1_container_retained"),
                         "scoped_container": fix.get("scoped_p1_container_retained"),
                         "target": tp.target_service})
    assert checked_rows, "no ORACLE run to check row levels"
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for pol in ("ALWAYS_L3", "PERIODIC(0.25)", "ORACLE", "ORACLE+base0.05"):
        x = [r for r in rows if r["policy"] == pol]
        print(f"{pol:18s} submitted {sum(r['submitted_ok'] for r in x):3d}/{len(x)}"
              f"   scoped {sum(r['scoped_ok'] for r in x):3d}/{len(x)}")
    print(f"checks passed; wrote {a.out}")


if __name__ == "__main__":
    main()
