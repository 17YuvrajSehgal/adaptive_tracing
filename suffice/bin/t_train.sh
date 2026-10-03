#!/usr/bin/env bash
set -e
source /scratch/yuvraj17/suffice-venv-gpu/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
cd /scratch/yuvraj17/suffice
python model/train.py \
  --pack /scratch/yuvraj17/suffice-out/pack-v2-ss \
  --out /scratch/yuvraj17/suffice-out/train-smoke \
  --epochs "${1:-2}" --batch 128 --T 32 --d-model 192 --layers 2 \
  --workers 6 --stride 4
