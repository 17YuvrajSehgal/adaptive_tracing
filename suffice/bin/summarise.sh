#!/usr/bin/env bash
source /scratch/yuvraj17/suffice-venv/bin/activate
python3 - "${1:?csv}" <<'PY'
import csv, collections, sys
import numpy as np
rows = list(csv.DictReader(open(sys.argv[1])))
by = collections.defaultdict(list)
for x in rows:
    by[x["policy"]].append(x)
def m(v, k):
    a = [float(x[k]) for x in v if x.get(k) not in (None, "")]
    return float(np.nanmean(a)) if a else float("nan")
print(f"{'policy':<28}{'bytes %':>9}{'crit rec %':>12}{'targeting %':>13}{'DIAGNOSABLE %':>15}")
print("-" * 78)
for p in sorted(by, key=lambda k: m(by[k], "byte_fraction")):
    v = by[p]
    diag = 100 * np.mean([x.get("sufficiency_ok", "") in ("True", "1") for x in v])
    print(f"{p:<28}{100*m(v,'byte_fraction'):>9.1f}{100*m(v,'critical_event_recall'):>12.1f}"
          f"{100*m(v,'targeting_efficiency'):>13.1f}{diag:>15.1f}")
PY
