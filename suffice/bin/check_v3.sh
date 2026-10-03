#!/usr/bin/env bash
set -e
source /scratch/yuvraj17/suffice-venv/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
python3 - "${1:-/scratch/yuvraj17/suffice-out/probe3/anomaly_cpu_aggressive_steady_r1.npz}" <<'PY'
import sys, json
import numpy as np
z=np.load(sys.argv[1],allow_pickle=True); info=json.loads(str(z["info"]))
print("schema", info.get("schema_version"), " rows", info["n_rows"])
R=z["retstat"]; S=z["sched_detail"]
cols=info["retstat_cols"]; inv={v:k for k,v in cols.items()}
print("\nRETSTAT totals over the run:")
for i in range(R.shape[1]):
    t=R[:,i].sum()
    if t: print(f"  {inv[i]:<20} {t:>18,.0f}")
tot_exit=z["scalars"][:,13].sum()
print(f"\n  syscall exits seen      {tot_exit:>18,.0f}")
print(f"  failures                {R[:,cols['n_fail']].sum():>18,.0f}"
      f"  ({100*R[:,cols['n_fail']].sum()/max(tot_exit,1):.2f}% of calls)")
print("\nSCHED_DETAIL:")
ps=info["prev_state_buckets"]; pe=info["prio_edges"]
n_ps=len(ps)
print("  prev_state (what the outgoing task was doing):")
lbl={"0":"0 running -> preempted","1":"1 interruptible sleep","2":"2 UNINTERRUPTIBLE (disk wait)"}
for i,b in enumerate(ps):
    t=S[:,i].sum()
    if t: print(f"    {lbl.get(b, b):<30} {t:>14,.0f}")
print("  next_prio buckets:")
edges=[f"<{pe[0]}"]+[f"{pe[k]}..{pe[k+1]-1}" for k in range(len(pe)-1)]+[f">={pe[-1]}"]
for k in range(len(pe)+1):
    t=S[:,n_ps+k].sum()
    if t: print(f"    prio {edges[k]:<12} {t:>14,.0f}")
print(f"  switches where priority changed: {S[:,-1].sum():,.0f}")
PY
