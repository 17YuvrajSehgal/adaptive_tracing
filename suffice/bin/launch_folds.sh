#!/usr/bin/env bash
# Folds 1-4 for full run coverage. Runs on the LOGIN NODE because the GPU partition
# has ~1000 jobs queued and our fairshare is 0.087, so a submitted job starts tomorrow.
#
# THE LOGIN NODE ENFORCES `ulimit -t 3600` -- ONE HOUR OF CPU TIME PER PROCESS.
# That is CPU-seconds, not wall-clock, so 8 dataloader workers burn the budget 8x
# faster than the clock suggests. Fold 1 was killed at epoch 26 with
# "CPU time limit exceeded" and left no train_summary.json, which then broke its
# evaluation step. Two changes keep every process inside the cap:
#   --workers 2   (was 8)  -- the pack is memmapped and page-cache resident, so the
#                             loader is not the bottleneck; 8 workers bought nothing
#                             and cost 4x the CPU budget
#   --epochs 20   (was 30) -- validation loss was flat from ~epoch 15 in every run
#                             we have (0.2510 -> 0.2517 over epochs 24-26, i.e. rising)
#
# Resumable: a fold whose train_summary.json exists is skipped, so re-running this
# after a kill costs only the fold that was in flight.
set -uo pipefail
cd /scratch/yuvraj17/suffice
source /scratch/yuvraj17/suffice-venv-gpu/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
O=/scratch/yuvraj17/suffice-out

for f in 1 2 3 4; do
    if [ -f "$O/fold-ss-f$f/train_summary.json" ]; then
        echo "=== fold $f : already trained, skipping ==="
    else
        echo "=== fold $f : train  $(date -u +%H:%M:%S) ==="
        python model/train.py --pack $O/pack-v3-sockshop --out $O/fold-ss-f$f \
            --epochs 20 --d-model 384 --layers 4 --heads 8 --seed 0 --fold $f \
            --batch 192 --workers 2
        [ -f "$O/fold-ss-f$f/train_summary.json" ] || { echo "FOLD $f TRAIN FAILED"; continue; }
    fi
    if [ -f "$O/fold-ss-f$f.csv" ]; then
        echo "=== fold $f : already evaluated ==="
        continue
    fi
    echo "=== fold $f : evaluate  $(date -u +%H:%M:%S) ==="
    python experiments/run_policies.py --sweeps --seed-tag "f$f" \
        --pack $O/pack-v3-sockshop --model $O/fold-ss-f$f \
        --npz $O/v3-sockshop \
        --metrics-root /scratch/yuvraj17/stratatrace/data/stratatrace-v2/sockshop \
        --out $O/fold-ss-f$f.csv
done
echo "ALL FOLDS DONE $(date -u +%H:%M:%S)"
