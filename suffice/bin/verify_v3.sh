#!/usr/bin/env bash
source /scratch/yuvraj17/suffice-venv/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
echo "=== failures recorded in job logs ==="
grep -h "^FAIL" /scratch/yuvraj17/suffice-logs/extract-*.out 2>/dev/null | head
echo "(nothing above = none)"
echo
python3 - <<'PY'
import glob, json, collections
import numpy as np
for tag in ("v3-sockshop", "v3-trainticket"):
    files = sorted(glob.glob(f"/scratch/yuvraj17/suffice-out/{tag}/*.npz"))
    print(f"=== {tag}: {len(files)} runs ===")
    if not files: continue
    nfail=nok=0.0; slots=[]; res=[]; ev=[]; rows=[]; sch=set(); inj=[]
    fams=collections.Counter(); dstate=np.zeros(3)
    for f in files:
        z=np.load(f, allow_pickle=True); i=json.loads(str(z["info"]))
        sch.add(i.get("schema_version")); fams[i["family"]]+=1
        ev.append(i["n_events"]); rows.append(i["n_rows"])
        slots.append(len(i["slot_container"]))
        res.append(i.get("n_slots_resolved", 0))
        if "retstat" in z.files:
            R=z["retstat"]; nfail+=float(R[:,20].sum()); nok+=float(R[:,23].sum())
        if "sched_detail" in z.files:
            S=z["sched_detail"]; dstate += S[:,:3].sum(axis=0)
        inj.append(i.get("injection_start_ns",-1)>0)
        z.close()
    print(f"  schema versions   {sch}")
    print(f"  families          {len(fams)}")
    print(f"  events/run        min {min(ev)/1e6:.0f}M  median {np.median(ev)/1e6:.0f}M  max {max(ev)/1e6:.0f}M")
    print(f"  rows/run          median {int(np.median(rows)):,}")
    print(f"  containers/run    median {int(np.median(slots))}   resolved median {int(np.median(res))}")
    print(f"  runs with a fault {sum(inj)} of {len(files)}")
    if nfail+nok:
        print(f"  syscall outcomes  {nfail/1e6:.1f}M failed of {(nfail+nok)/1e6:.1f}M = {100*nfail/(nfail+nok):.2f}% fail")
    if dstate.sum():
        print(f"  sched prev_state  preempted {dstate[0]/1e6:.1f}M  sleeping {dstate[1]/1e6:.1f}M  DISK-WAIT {dstate[2]/1e6:.2f}M")
    print()
PY
