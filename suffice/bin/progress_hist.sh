#!/usr/bin/env bash
OUT=/scratch/yuvraj17/suffice-out/v2-${1:-sockshop}
python3 - "$OUT" <<'PY'
import sys, glob, os, re, collections
out=sys.argv[1]; rows=[]
for f in glob.glob(os.path.join(out,"logs","*.log")):
    try: lines=[l for l in open(f,errors="replace").read().splitlines() if "ev/s" in l]
    except OSError: continue
    if not lines: rows.append((os.path.basename(f),0.0,0)); continue
    m=re.search(r"([\d.]+)M ev\s+([\d.]+)k ev/s\s+w=(\d+)",lines[-1])
    if m: rows.append((os.path.basename(f),float(m.group(1)),int(m.group(3))))
rows.sort(key=lambda r:r[1])
print(f"runs with a log: {len(rows)}")
buckets=collections.Counter()
for _,mev,_ in rows: buckets[int(mev//20)*20]+=1
for b in sorted(buckets): print(f"  {b:>4}-{b+19:<4}M events : {buckets[b]:>3} runs")
print("\nslowest 8 (last progress line):")
for n,mev,w in rows[:8]: print(f"  {mev:>6.0f}M  w={w:>4}/2400  {n}")
print("\nfastest 3:")
for n,mev,w in rows[-3:]: print(f"  {mev:>6.0f}M  w={w:>4}/2400  {n}")
PY
