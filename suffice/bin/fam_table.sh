#!/usr/bin/env bash
source /scratch/yuvraj17/suffice-venv/bin/activate
python3 - "${1:?csv}" <<'PY'
import csv, collections, sys
import numpy as np
rows = [r for r in csv.DictReader(open(sys.argv[1]))
        if r.get("fault_windows") not in (None, "", "0")]
fam = collections.defaultdict(lambda: collections.defaultdict(list))
for r in rows:
    fam[r["family"]][r["policy"]].append(r)
pols = ["SUFFICE(snap=2s)+base0.05", "LMAT", "METRIC_TRIGGER(a=0.01)", "PERIODIC(0.25)"]
print(f"{'family':<24}{'scope':<9}" + "".join(f"{p[:13]:>15}" for p in pols) + "   winner")
print("-" * (33 + 15 * len(pols) + 10))
wins = collections.Counter()
for f in sorted(fam):
    r0 = next(iter(fam[f].values()))[0]
    scope = "host" if r0.get("fault_scope") == "host" else "service"
    vals = {}
    for p in pols:
        v = fam[f].get(p, [])
        vals[p] = float(np.nanmean([float(x["targeting_efficiency"]) for x in v])) if v else float("nan")
    best = max(vals, key=lambda k: (vals[k] if vals[k] == vals[k] else -1))
    wins[best] += 1
    cells = "".join(f"{100*vals[p]:>15.1f}" if vals[p] == vals[p] else f"{'-':>15}" for p in pols)
    print(f"{f:<24}{scope:<9}{cells}   {best.split('(')[0][:12]}")
print()
for p, n in wins.most_common():
    print(f"  {p:<30} wins {n} families")
PY
