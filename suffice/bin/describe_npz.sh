#!/usr/bin/env bash
# Describe exactly what one extracted .npz contains: arrays, shapes, dtypes, bytes.
set -e
source /scratch/yuvraj17/suffice-venv/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
NPZ="${1:-/scratch/yuvraj17/suffice-out/probe/anomaly_cpu_aggressive_steady_r1.npz}"
python3 - "$NPZ" <<'PY'
import sys, json, zipfile, os
import numpy as np

p = sys.argv[1]
z = np.load(p, allow_pickle=True)
info = json.loads(str(z["info"]))

print("=" * 76)
print(f"FILE  {p}")
print(f"      {os.path.getsize(p)/1e6:.1f} MB on disk")
print("=" * 76)
print(f"run        {info['run_id']}   family={info['family']} "
      f"intensity={info['intensity']} workload={info['workload']}")
print(f"events     {info['n_events']:,}   rows={info['n_rows']:,}  "
      f"windows={info['n_windows']}")
print(f"rate       {info['extract_rate_ev_s']:,} ev/s  in {info['extract_seconds']}s")
print()
print(f"{'array':<18}{'shape':<22}{'dtype':<10}{'MB':>8}   what it is")
print("-" * 92)
WHAT = {
 "row_window":      "which 100 ms window this row is",
 "row_slot":        "which container (pid_ns slot)",
 "counts_indptr":   "CSR row pointer over the class vocabulary",
 "counts_idx":      "CSR column = CTF event-record-class id",
 "counts_val":      "EXACT count of that class in this (window, container)",
 "dur_hist":        "syscall duration: [rows, 6 groups, 16 log bins]",
 "dur_sum":         "duration sum per group (so means survive binning)",
 "dur_cnt":         "matched entry/exit pairs per group",
 "scalars":         "16 things not derivable from counts (see below)",
 "tokens":          "first 64 class ids in order, for the ordering ablation",
 "tokens_indptr":   "ragged pointer into tokens",
 "window_utc_ns":   "UTC ns of each window start (joins metrics/logs/spans)",
 "window_phase":    "0 baseline / 1 injection / 2 recovery",
 "class_names":     "CTF class id -> name (the vocabulary)",
 "class_size":      "analytic on-disk BYTES per record  <- the cost model",
 "class_exact":     "is that size exact or a declared nominal",
 "class_bucket":    "class -> tracing bucket (the controller's action space)",
}
tot = 0
for k in z.files:
    if k == "info":
        continue
    a = z[k]
    mb = a.nbytes / 1e6
    tot += mb
    print(f"{k:<18}{str(a.shape):<22}{str(a.dtype):<10}{mb:>8.1f}   {WHAT.get(k,'')}")
print("-" * 92)
print(f"{'TOTAL (in RAM)':<50}{tot:>8.1f} MB")

nnz = len(z["counts_idx"])
R = len(z["row_window"])
print()
print(f"counts sparsity: {nnz:,} nonzeros over {R:,} rows "
      f"= {nnz/max(R,1):.1f} distinct event classes per (window, container)")
print(f"vocabulary:      {len(z['class_names']):,} CTF event-record classes "
      f"({int((~z['class_exact']).sum())} carry a nominal size)")

sc = z["scalars"]
names = ["n_events","n_distinct_tid","n_involuntary_switch","runq_delay_sum_ns",
         "runq_delay_cnt","runq_delay_max_ns","block_svc_sum_ns","block_svc_cnt",
         "block_bytes","net_tx_bytes","n_tcp_retrans","bytes_exact","n_sys_entry",
         "n_sys_exit","sys_dur_sum_ns","n_unmatched_exit"]
print("\nscalars (column -> total over the run):")
for i, n in enumerate(names):
    print(f"  {i:>2} {n:<22} {sc[:, i].sum():>18,.0f}")

print("\nslot -> container:")
for k, v in sorted(info["slot_container"].items(), key=lambda kv: int(kv[0])):
    ev = info.get("slot_pid_evidence", {}).get(k, "?")
    print(f"  {k:>3}  {v:<34} (pid matches: {ev})")
PY
