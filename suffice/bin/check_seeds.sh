#!/usr/bin/env bash
source /scratch/yuvraj17/suffice-venv/bin/activate
echo "jobs still queued/running: $(squeue -u yuvraj17 -h -o %i 2>/dev/null | wc -l)"
python3 - <<'PY'
import json, glob, os
import numpy as np
rows = []
for d in sorted(glob.glob("/scratch/yuvraj17/suffice-out/final-*")):
    f = os.path.join(d, "train_summary.json")
    name = os.path.basename(d)
    if not os.path.isfile(f):
        print(f"  {name:<20} MISSING"); continue
    s = json.load(open(f))
    rows.append((name, s["n_parameters"], s["best_val_loss"],
                 s["alpha_achieved_cal"], len(s["test_runs"])))
print(f"\n{'run':<20}{'params':>10}{'val loss':>11}{'alpha':>9}{'test runs':>11}")
print("-" * 62)
for n, p, v, a, t in rows:
    print(f"{n:<20}{p/1e6:>9.2f}M{v:>11.4f}{a:>9.4f}{t:>11}")
for app in ("ss", "tt"):
    v = [r[2] for r in rows if f"-{app}-" in r[0]]
    a = [r[3] for r in rows if f"-{app}-" in r[0]]
    if v:
        print(f"\n{app.upper()}: val loss {np.mean(v):.4f} +/- {np.std(v):.4f}"
              f"   alpha {np.mean(a):.4f} +/- {np.std(a):.4f}   (n={len(v)})")
PY
