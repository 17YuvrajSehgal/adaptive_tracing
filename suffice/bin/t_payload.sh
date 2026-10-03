#!/usr/bin/env bash
set -e
source /scratch/yuvraj17/suffice-venv/bin/activate
source /scratch/yuvraj17/suffice/bin/bt213_env.sh
cd /scratch/yuvraj17/suffice
python extract/probe_payload.py \
  --run /scratch/yuvraj17/stratatrace/data/stratatrace-v2/sockshop/anomaly_cpu/anomaly_cpu_aggressive_steady_r1 \
  --n "${1:-250000}"
