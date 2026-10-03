source /scratch/yuvraj17/suffice-venv/bin/activate
python3 - <<'PY'
import json, glob, collections, os
D="/scratch/yuvraj17/stratatrace/data/stratatrace-v2/sockshop"
c=collections.Counter(); byfam={}
for f in glob.glob(D+"/*/*/ground_truth.json"):
    try: g=json.load(open(f))["fault"]
    except Exception: continue
    p=g.get("parameters",{}) or {}
    name=p.get("container") or p.get("target") or ""
    c[(g["name"], str(name))]+=1
for (fam,name),n in sorted(c.items()):
    print(f"  {fam:<28} container={name!r:<28} x{n}")
PY
