#!/usr/bin/env bash
source /scratch/yuvraj17/suffice-venv/bin/activate
python3 - <<'PY'
import csv, glob, os, time
import numpy as np
print(f"{'file':<26}{'mtime':<9}{'P(0.1)':>9}{'P(0.25)':>9}{'P(0.4)':>9}{'P(0.6)':>9}{'P(0.8)':>9}  verdict")
print("-" * 96)
for p in sorted(glob.glob("/scratch/yuvraj17/suffice-out/final-*.csv")):
    rows = list(csv.DictReader(open(p)))
    v = {}
    for d in ("0.1", "0.25", "0.4", "0.6", "0.8"):
        x = [float(r["byte_fraction"]) for r in rows if r["policy"] == f"PERIODIC({d})"]
        v[d] = 100 * np.mean(x) if x else float("nan")
    # post-fix: 0.4 and 0.6 must differ, and 0.8 must not be 100%
    ok = (abs(v["0.4"] - v["0.6"]) > 1.0) and (v["0.8"] < 99.0)
    mt = time.strftime("%H:%M", time.localtime(os.path.getmtime(p)))
    print(f"{os.path.basename(p):<26}{mt:<9}" +
          "".join(f"{v[d]:>9.1f}" for d in ("0.1","0.25","0.4","0.6","0.8")) +
          f"  {'FIXED' if ok else 'STALE - rerun'}")
PY
