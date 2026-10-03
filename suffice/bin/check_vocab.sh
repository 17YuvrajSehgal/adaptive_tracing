#!/usr/bin/env bash
# Is the 1564-class vocabulary the same in every run, and how many of those
# classes actually FIRE?  Answers from the extracted .npz files, not from memory.
set -e
source /scratch/yuvraj17/suffice-venv/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
OUT="${1:-/scratch/yuvraj17/suffice-out/v2-sockshop}"
python3 - "$OUT" <<'PY'
import sys, glob, collections, hashlib
import numpy as np

files = sorted(glob.glob(sys.argv[1] + "/*.npz"))
print(f"npz files checked: {len(files)}")
if not files:
    raise SystemExit

declared = collections.Counter()      # how many classes the metadata DECLARES
order_hash = collections.Counter()    # is the id->name order identical?
fired_union = set()
fired_per_run = []
name_union = set()

for f in files:
    z = np.load(f, allow_pickle=True)
    names = [str(x) for x in z["class_names"]]
    declared[len(names)] += 1
    order_hash[hashlib.md5("\n".join(names).encode()).hexdigest()[:12]] += 1
    name_union.update(n for n in names if n)
    idx = np.unique(z["counts_idx"])
    fired = {names[i] for i in idx if names[i]}
    fired_per_run.append(len(fired))
    fired_union |= fired
    z.close()

print("\nDECLARED in the CTF metadata")
for k, v in declared.most_common():
    print(f"  {k} classes : {v} runs")
print("\nid -> name ORDER")
for h, v in order_hash.most_common():
    print(f"  hash {h} : {v} runs")
print(f"  -> {'identical in every run' if len(order_hash)==1 else 'DIFFERS between runs; mapping by NAME is required'}")

fp = np.array(fired_per_run)
print(f"\nACTUALLY FIRED (non-zero count somewhere in the run)")
print(f"  per run : min {fp.min()}  median {int(np.median(fp))}  max {fp.max()}")
print(f"  union over all checked runs : {len(fired_union)}")
print(f"  declared but NEVER fired    : {len(name_union) - len(fired_union)}")

byprefix = collections.Counter()
for n in fired_union:
    if n.startswith("syscall_") or n.startswith("compat_syscall_"):
        byprefix["syscalls"] += 1
    else:
        byprefix[n.split("_")[0] + "_*"] += 1
print("\n  fired classes by family:")
for k, v in byprefix.most_common(14):
    print(f"    {k:<16} {v:>5}")
PY
