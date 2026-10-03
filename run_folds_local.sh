#!/usr/bin/env bash
# Folds 1-4 on the LAPTOP RTX 5060. No ulimit, no queue, no fairshare.
#
# Why local rather than the cluster:
#   - trig-login01 enforces `ulimit -t 3600` (CPU-seconds per process) and killed
#     fold 1 at epoch 26 with "CPU time limit exceeded"
#   - the GPU partition has ~1000 jobs queued and our fairshare has fallen to 0.087,
#     so a submitted job starts tomorrow
#   - the 5060 has 8.5 GB and runs the 14.95M-parameter model comfortably
#
# Resumable: a fold whose train_summary.json exists is skipped.
set -uo pipefail
cd "$(dirname "$0")/suffice"
PY=../.venv/Scripts/python.exe
export PYTHONPATH=.
A=../artifacts

for f in 1 2 3 4; do
    if [ ! -f "$A/models/fold-ss-f$f/train_summary.json" ]; then
        echo "=== fold $f : train  $(date +%H:%M:%S) ==="
        $PY model/train.py --pack $A/packs/pack-v3-sockshop \
            --out $A/models/fold-ss-f$f \
            --epochs 20 --d-model 384 --layers 4 --heads 8 --seed 0 --fold $f \
            --batch 96 --workers 0 || { echo "FOLD $f TRAIN FAILED"; continue; }
    fi
    if [ ! -f "$A/results/fold-ss-f$f.csv" ]; then
        echo "=== fold $f : evaluate  $(date +%H:%M:%S) ==="
        $PY experiments/run_policies.py --sweeps --seed-tag "f$f" \
            --pack $A/packs/pack-v3-sockshop --model $A/models/fold-ss-f$f \
            --npz $A/extracted/v3-sockshop \
            --metrics-root $A/metrics/sockshop \
            --out $A/results/fold-ss-f$f.csv
    fi
done
echo "ALL FOLDS DONE $(date +%H:%M:%S)"
