#!/usr/bin/env bash
set -e
source /scratch/yuvraj17/suffice-venv/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
cd /scratch/yuvraj17/suffice
python pack/build_pack.py --src "${1:-/scratch/yuvraj17/suffice-out/v2-sockshop}" \
    --out "${2:-/scratch/yuvraj17/suffice-out/pack-v2-ss}" ${3:+--limit $3}
