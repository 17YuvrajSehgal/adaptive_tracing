#!/usr/bin/env bash
set -e
source /scratch/yuvraj17/suffice-venv-gpu/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
cd /scratch/yuvraj17/suffice
FROM="${1:-sockshop}"; TO="${2:-trainticket}"
case "$FROM" in sockshop) M=ss ;; trainticket) M=tt ;; esac
python experiments/run_policies.py \
  --pack /scratch/yuvraj17/suffice-out/pack-v3-$FROM \
  --eval-pack /scratch/yuvraj17/suffice-out/pack-v3-$TO \
  --model /scratch/yuvraj17/suffice-out/train-v4-$M \
  --npz /scratch/yuvraj17/suffice-out/v3-$TO \
  --metrics-root /scratch/yuvraj17/stratatrace/data/stratatrace-v2/$TO \
  --out /scratch/yuvraj17/suffice-out/results-transfer-$FROM-to-$TO.csv
