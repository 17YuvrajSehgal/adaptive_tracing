#!/usr/bin/env bash
set -e
M=/scratch/yuvraj17/stratatrace/data/stratatrace-v2/sockshop/anomaly_cpu/anomaly_cpu_aggressive_steady_r1/kernel/kernel/metadata
python3 - "$M" <<'PY'
import sys, json, collections
raw = open(sys.argv[1],'rb').read()
parts=[p for p in raw.split(b'\x1e') if p.strip()]
for p in parts:
    try:o=json.loads(p)
    except Exception:continue
    if o.get("type") in ("data-stream-class","field-class-alias"):
        print(">>>",o.get("type"),o.get("name",""))
        print(json.dumps(o,indent=1))
        print("---")
# census of field class types used anywhere
kinds=collections.Counter()
def walk(fc):
    if isinstance(fc,str): kinds["ALIAS:"+fc]+=1; return
    if not isinstance(fc,dict): return
    kinds[fc.get("type")]+=1
    for m in fc.get("member-classes",[]) or []: walk(m.get("field-class"))
    if "element-field-class" in fc: walk(fc["element-field-class"])
    for opt in fc.get("options",[]) or []: walk(opt.get("field-class"))
for p in parts:
    try:o=json.loads(p)
    except Exception:continue
    if o.get("type")=="event-record-class":
        walk(o.get("payload-field-class"))
        walk(o.get("specific-context-field-class"))
print("FIELD CLASS KINDS:",dict(kinds))
PY
