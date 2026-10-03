#!/usr/bin/env bash
set -e
source /scratch/yuvraj17/suffice-venv-gpu/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
cd /scratch/yuvraj17/suffice
python analysis/trace_controller.py \
  --pack /scratch/yuvraj17/suffice-out/pack-v2-ss \
  --model /scratch/yuvraj17/suffice-out/train-main \
  --npz /scratch/yuvraj17/suffice-out/v2-sockshop --runs "${1:-2}"
