#!/usr/bin/env bash
set -e
source /scratch/yuvraj17/suffice-venv/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
cd /scratch/yuvraj17/suffice
for app in sockshop trainticket; do
    echo "=== $app ==="
    python pack/build_pack.py \
        --src /scratch/yuvraj17/suffice-out/v3-$app \
        --out /scratch/yuvraj17/suffice-out/pack-v3-$app 2>&1 | tail -8
done
