#!/usr/bin/env bash
# Step D: every experiment, once, over the 3 frozen-config seeds.
set -euo pipefail
source /scratch/yuvraj17/suffice-venv-gpu/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
cd /scratch/yuvraj17/suffice
MODE="${1:?ss|tt|transfer}"; S="${2:-0}"
O=/scratch/yuvraj17/suffice-out
case "$MODE" in
  ss) python experiments/run_policies.py --sweeps --seed-tag "$S" \
        --pack $O/pack-v3-sockshop --model $O/final-ss-s$S \
        --npz $O/v3-sockshop \
        --metrics-root /scratch/yuvraj17/stratatrace/data/stratatrace-v2/sockshop \
        --out $O/final-ss-s$S.csv ;;
  tt) python experiments/run_policies.py --sweeps --seed-tag "$S" \
        --pack $O/pack-v3-trainticket --model $O/final-tt-s$S \
        --npz $O/v3-trainticket \
        --metrics-root /scratch/yuvraj17/stratatrace/data/stratatrace-v2/trainticket \
        --out $O/final-tt-s$S.csv ;;
  transfer) python experiments/run_policies.py --sweeps --seed-tag "$S" \
        --pack $O/pack-v3-sockshop --eval-pack $O/pack-v3-trainticket \
        --model $O/final-ss-s$S --npz $O/v3-trainticket \
        --metrics-root /scratch/yuvraj17/stratatrace/data/stratatrace-v2/trainticket \
        --out $O/final-transfer-s$S.csv ;;
esac
