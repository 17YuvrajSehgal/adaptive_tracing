#!/usr/bin/env bash
set -e
source /scratch/yuvraj17/suffice-venv/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
cd /scratch/yuvraj17/suffice
python analysis/separability.py --src "${1:-/scratch/yuvraj17/suffice-out/v2-sockshop}" \
   --out /scratch/yuvraj17/suffice-out/separability.csv
