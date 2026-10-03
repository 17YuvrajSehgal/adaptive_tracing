#!/usr/bin/env bash
set -e
M=/scratch/yuvraj17/stratatrace/data/stratatrace-v2/sockshop/anomaly_cpu/anomaly_cpu_aggressive_steady_r1/kernel/kernel/metadata
python3 - "$M" <<'PY'
import sys, json, collections
raw = open(sys.argv[1], 'rb').read()
# CTF2 metadata = sequence of JSON texts separated by RS (0x1e)
parts = [p for p in raw.split(b'\x1e') if p.strip()]
print("fragments:", len(parts))
types = collections.Counter()
erc = []
for p in parts:
    try: o = json.loads(p)
    except Exception: continue
    types[o.get("type")] += 1
    if o.get("type") == "event-record-class": erc.append(o)
print("fragment types:", dict(types))
print("event-record-classes:", len(erc))
for o in erc[:2]:
    print(json.dumps(o, indent=1)[:1500])
    print("---")
for o in parts[:1]:
    pass
# find the stream class / packet + event header layout
for p in parts:
    try: o = json.loads(p)
    except Exception: continue
    if o.get("type") in ("data-stream-class","trace-class","clock-class"):
        print(">>>", o.get("type"))
        print(json.dumps(o, indent=1)[:2500]); print("---")
PY
