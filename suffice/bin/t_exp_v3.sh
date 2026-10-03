#!/usr/bin/env bash
set -e
source /scratch/yuvraj17/suffice-venv-gpu/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
cd /scratch/yuvraj17/suffice
APP="${1:-sockshop}"
case "$APP" in sockshop) M=ss ;; trainticket) M=tt ;; esac
python experiments/run_policies.py \
  --pack /scratch/yuvraj17/suffice-out/pack-v3-$APP \
  --model /scratch/yuvraj17/suffice-out/train-v3-$M \
  --npz /scratch/yuvraj17/suffice-out/v3-$APP \
  --metrics-root /scratch/yuvraj17/stratatrace/data/stratatrace-v2/$APP \
  --out /scratch/yuvraj17/suffice-out/results-v3-$APP.csv
