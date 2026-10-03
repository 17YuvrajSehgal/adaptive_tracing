#!/usr/bin/env bash
# True progress: how many bytes each extractor has actually read, from /proc/<pid>/io.
# The log-line estimate is unreliable because the progress print sits after a
# `continue` on the syscall branch, so it is skipped whenever the 20M-event
# boundary lands on a syscall event (which is most of the time).
NODE="${1:-tri0050}"
ssh -o BatchMode=yes "$NODE" 'bash -s' <<'REMOTE'
python3 - <<'PY'
import os, glob, re, collections
rows=[]
for p in glob.glob("/proc/[0-9]*"):
    try:
        cmd=open(p+"/cmdline","rb").read().decode(errors="replace")
        if "extract_run.py" not in cmd: continue
        m=re.search(r"--run (\S+)", cmd.replace("\x00"," "))
        name=os.path.basename(m.group(1)) if m else "?"
        io=dict(l.split(": ") for l in open(p+"/io").read().splitlines())
        rb=int(io["read_bytes"])
        et=float(open(p+"/stat").read().split(")")[1].split()[19])
        rows.append((name, rb))
    except Exception: continue
if not rows:
    print("no extractor processes found"); raise SystemExit
tot=sum(r[1] for r in rows)
# each sockshop run is ~21 GB of CTF
SZ=21.0e9
fr=[(n, rb/SZ) for n,rb in rows]
fr.sort(key=lambda x:x[1])
print(f"processes alive : {len(rows)}")
print(f"bytes read      : {tot/1e12:.2f} TB of ~{len(rows)*SZ/1e12:.2f} TB")
print(f"mean progress   : {100*sum(f for _,f in fr)/len(fr):.1f} %")
b=collections.Counter()
for _,f in fr: b[int(f*10)*10]+=1
for k in sorted(b): print(f"   {k:>3}-{k+9:<3}% : {b[k]:>3} runs")
print("slowest 5:"); [print(f"   {100*f:5.1f}%  {n}") for n,f in fr[:5]]
print("fastest 3:"); [print(f"   {100*f:5.1f}%  {n}") for n,f in fr[-3:]]
PY
REMOTE
