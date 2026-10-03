#!/usr/bin/env bash
source /scratch/yuvraj17/suffice-venv/bin/activate
echo "=== CSVs ==="
ls -la /scratch/yuvraj17/suffice-out/final-*.csv 2>/dev/null
echo
echo "=== job outcomes ==="
sacct -X --format=JobID,JobName%9,State,Elapsed,ExitCode -S today 2>/dev/null | grep -E "d-ss|d-tt|d-xfer" | tail -10
echo
python3 - <<'PY'
import csv, glob, collections
for p in sorted(glob.glob("/scratch/yuvraj17/suffice-out/final-*.csv")):
    rows = list(csv.DictReader(open(p)))
    pols = {r["policy"] for r in rows}
    runs = {r["run_id"] for r in rows}
    fams = {r["family"] for r in rows}
    # sanity: ALWAYS_L3 must retain exactly 100% of bytes
    l3 = [float(r["byte_fraction"]) for r in rows if r["policy"] == "ALWAYS_L3"]
    bad = sum(1 for x in l3 if abs(x - 1.0) > 1e-6)
    metric = sorted(p2 for p2 in pols if p2.startswith("METRIC"))
    print(f"{p.split('/')[-1]:<26} runs {len(runs):>4}  policies {len(pols):>3}  "
          f"families {len(fams):>3}  L3-identity {'OK' if not bad else f'{bad} BAD'}")
    print(f"{'':<26} metric variants: {len(metric)}")
PY
