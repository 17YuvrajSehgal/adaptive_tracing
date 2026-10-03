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
    if o.get("type")=="data-stream-class":
        print(json.dumps(o,indent=1)); print("---")
kinds=collections.Counter(); strf=collections.Counter()
def walk(fc,cls=None):
    if isinstance(fc,str): kinds["ALIAS:"+fc]+=1; return
    if not isinstance(fc,dict): return
    t=fc.get("type"); kinds[t]+=1
    if t and "string" in t: strf[cls]+=1
    for m in fc.get("member-classes",[]) or []: walk(m.get("field-class"),cls)
    if "element-field-class" in fc: walk(fc["element-field-class"],cls)
    for opt in fc.get("options",[]) or []: walk(opt.get("field-class"),cls)
n=0
for p in parts:
    try:o=json.loads(p)
    except Exception:continue
    if o.get("type")=="event-record-class":
        n+=1
        walk(o.get("payload-field-class"),o.get("name"))
        walk(o.get("specific-context-field-class"),o.get("name"))
print("ERCs:",n)
print("FIELD CLASS KINDS:",dict(kinds))
print("classes containing strings:",len(strf))
PY
