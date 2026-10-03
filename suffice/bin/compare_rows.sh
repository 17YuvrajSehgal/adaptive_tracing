#!/usr/bin/env bash
set -e
source /scratch/yuvraj17/suffice-venv/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
NPZ="${1:-/scratch/yuvraj17/suffice-out/v2-sockshop/anomaly_cpu_aggressive_steady_r1.npz}"
python3 - "$NPZ" <<'PY'
import sys, json
import numpy as np
from extract import groups as GR
z=np.load(sys.argv[1],allow_pickle=True); info=json.loads(str(z["info"]))
names=[str(x) for x in z["class_names"]]
rw,rs=z["row_window"],z["row_slot"]; phase=z["window_phase"]
sn={int(k):v for k,v in info["slot_container"].items()}
fe=[s for s,n in sn.items() if "front-end" in n][0]
sc=z["scalars"]; dc=z["dur_cnt"]; ds=z["dur_sum"]
def stats(ph):
    sel=np.flatnonzero((rs==fe)&(phase[rw]==ph))
    S=sc[sel]; D=dc[sel]; U=ds[sel]
    live=S[:,0]>0
    out={"rows":len(sel),"events/window":S[live,0].mean()}
    out["CPU wait us"]=(S[:,3].sum()/max(S[:,4].sum(),1))/1000
    out["max CPU wait ms"]=S[:,5].max()/1e6
    out["involuntary switches"]=S[live,2].mean()
    out["syscalls/window"]=S[live,12].mean()
    for g,gn in enumerate(GR.DUR_GROUPS):
        if D[:,g].sum()>0:
            out[f"{gn} syscall mean us"]=(U[:,g].sum()/D[:,g].sum())/1000
    out["MB/window if traced"]=S[live,11].mean()/1e6
    return out
b,i=stats(0),stats(1)
print(f"container: {sn[fe]}      run: {info['run_id']}")
print(f"{'measure':<26}{'baseline':>14}{'injection':>14}{'change':>12}")
print("-"*66)
for k in b:
    if k=="rows":
        print(f"{k:<26}{b[k]:>14,}{i[k]:>14,}{'':>12}"); continue
    r=i[k]/b[k] if b[k] else float('inf')
    print(f"{k:<26}{b[k]:>14.1f}{i[k]:>14.1f}{r:>11.2f}x")
PY
