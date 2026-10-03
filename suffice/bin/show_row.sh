#!/usr/bin/env bash
# Print ONE row of the extracted data in human-readable form, so you can see
# exactly what a training example looks like.
set -e
source /scratch/yuvraj17/suffice-venv/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
NPZ="${1:-/scratch/yuvraj17/suffice-out/v2-sockshop/anomaly_cpu_aggressive_steady_r1.npz}"
python3 - "$NPZ" <<'PY'
import sys, json
import numpy as np
from extract import groups as GR

z = np.load(sys.argv[1], allow_pickle=True)
info = json.loads(str(z["info"]))
names = [str(x) for x in z["class_names"]]
rw, rs = z["row_window"], z["row_slot"]
phase = z["window_phase"]
slot_name = {int(k): v for k, v in info["slot_container"].items()}

# pick a busy row for the front-end during the INJECTION phase
fe = [s for s, n in slot_name.items() if "front-end" in n]
fe = fe[0] if fe else 2
inj = np.flatnonzero(phase == 1)
cand = np.flatnonzero((rs == fe) & np.isin(rw, inj))
if cand.size == 0:
    cand = np.flatnonzero(rs == fe)
# the busiest such row
indptr = z["counts_indptr"]
sizes = np.diff(indptr)[cand]
r = int(cand[np.argmax(sizes)])

w = int(rw[r]); s = int(rs[r])
ph = ["baseline", "INJECTION", "recovery"][int(phase[w])]
utc = int(z["window_utc_ns"][w])
import datetime as dt
ts = dt.datetime.fromtimestamp(utc/1e9, dt.timezone.utc)

print("=" * 72)
print("ONE ROW OF TRAINING DATA")
print("=" * 72)
print(f"run        {info['run_id']}")
print(f"window     {w} of {info['n_windows']}   starts {ts.isoformat()}")
print(f"covers     {ts.strftime('%H:%M:%S')}.{(utc//10**8)%10}00 to "
      f"+100 ms")
print(f"container  slot {s} = {slot_name.get(s)}")
print(f"phase      {ph}")

a, b = int(indptr[r]), int(indptr[r+1])
idx, val = z["counts_idx"][a:b], z["counts_val"][a:b]
order = np.argsort(-val)
print(f"\n--- EVENT COUNTS ({b-a} different event types fired here) ---")
print(f"{'count':>9}  {'%':>6}  event type")
tot = val.sum()
for i in order[:14]:
    print(f"{val[i]:>9,}  {100*val[i]/tot:>5.1f}%  {names[idx[i]]}")
print(f"{'...':>9}         ({b-a-14} more types with smaller counts)")
print(f"{tot:>9,}  100.0%  TOTAL events in this 100 ms, this container")

print("\n--- SYSCALL DURATIONS (how long calls took) ---")
dh = z["dur_hist"][r]; dc = z["dur_cnt"][r]; ds = z["dur_sum"][r]
edges = GR.DUR_BIN_EDGES_NS
print(f"{'group':<8}{'calls':>8}{'mean':>12}   histogram over 16 log bins")
for g, gname in enumerate(GR.DUR_GROUPS):
    if dc[g] == 0:
        continue
    mean_ns = ds[g]/dc[g]
    bar = "".join("#" if c > 0 else "." for c in dh[g])
    print(f"{gname:<8}{int(dc[g]):>8}{mean_ns/1000:>9.1f} us   {bar}")
print(f"         bins run from {edges[1]:.0f} ns to {edges[-1]:.0e} ns, log spaced")

print("\n--- THE 16 SCALARS (things counts cannot tell us) ---")
sc = z["scalars"][r]
lbl = ["n_events","n_distinct_tid","n_involuntary_switch","runq_delay_sum_ns",
       "runq_delay_cnt","runq_delay_max_ns","block_svc_sum_ns","block_svc_cnt",
       "block_bytes","net_tx_bytes","n_tcp_retrans","bytes_exact","n_sys_entry",
       "n_sys_exit","sys_dur_sum_ns","n_unmatched_exit"]
for i, n in enumerate(lbl):
    print(f"  {i:>2} {n:<22} {sc[i]:>16,.0f}")
if sc[4] > 0:
    print(f"\n  -> mean CPU wait = {sc[3]/sc[4]/1000:.1f} us over {int(sc[4])} wakeups")
print(f"  -> this row would cost {sc[11]/1e6:.2f} MB on disk if recorded in full")

print("\n--- WHAT THE MODEL SEES ---")
nz_classes = b - a
print(f"  a vector of 330 numbers:")
print(f"    192  counts for the 192 most common event types")
print(f"     14  totals per tracing bucket (sched, block, net, syscalls, ...)")
print(f"     96  duration histogram (6 groups x 16 bins)")
print(f"     12  duration mean and count per group")
print(f"     16  the scalars above")
print(f"  then log(1+x) and z-scored against baseline statistics")
PY
