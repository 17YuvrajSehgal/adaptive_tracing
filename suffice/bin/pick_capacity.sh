#!/usr/bin/env bash
# Step A verdict. Reads ONLY train_summary.json (validation loss on the 19 calibration
# runs). Deliberately does not touch any results-*.csv: capacity chosen on test numbers
# would contaminate every comparison downstream. See research-docs/submission-plan.md A7.
source /scratch/yuvraj17/suffice-venv/bin/activate
python3 - <<'PY'
import json, glob, os
rows = []
for d in sorted(glob.glob("/scratch/yuvraj17/suffice-out/cap-*")):
    f = os.path.join(d, "train_summary.json")
    if not os.path.isfile(f):
        print(f"  {os.path.basename(d):<12} (still running)"); continue
    s = json.load(open(f))
    h = s["history"][-1]
    rows.append((os.path.basename(d).replace("cap-", ""), s["n_parameters"],
                 s["best_val_loss"], h["train_loss"], s["alpha_achieved_cal"],
                 sum(x["train_seconds"] for x in s["history"]) / 60))
if not rows:
    raise SystemExit("no finished configs yet")
print(f"{'config':<10}{'params':>10}{'VAL LOSS':>11}{'train':>9}{'alpha':>9}{'min':>7}")
print("-" * 58)
for n, p, v, t, a, m in sorted(rows, key=lambda r: r[2]):
    print(f"{n:<10}{p/1e6:>9.2f}M{v:>11.4f}{t:>9.4f}{a:>9.4f}{m:>7.1f}")
best = min(rows, key=lambda r: r[2])
print(f"\nWINNER on validation: {best[0]}  ({best[1]/1e6:.2f}M params, "
      f"val {best[2]:.4f})")
print("No results-*.csv was read to produce this.")
PY
