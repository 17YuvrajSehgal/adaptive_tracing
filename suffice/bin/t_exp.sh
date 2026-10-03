#!/usr/bin/env bash
set -e
source /scratch/yuvraj17/suffice-venv-gpu/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
cd /scratch/yuvraj17/suffice
python experiments/run_policies.py \
  --pack /scratch/yuvraj17/suffice-out/pack-v2-ss \
  --model "${2:-/scratch/yuvraj17/suffice-out/train-main}" \
  --npz /scratch/yuvraj17/suffice-out/v2-sockshop \
  --out "${3:-/scratch/yuvraj17/suffice-out/results-main.csv}" \
  ${1:+--limit $1}
