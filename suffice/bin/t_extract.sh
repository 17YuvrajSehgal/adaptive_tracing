#!/usr/bin/env bash
set -e
source /scratch/yuvraj17/suffice-venv/bin/activate
source /scratch/yuvraj17/suffice/bin/bt213_env.sh
cd /scratch/yuvraj17/suffice
R="${1:-/scratch/yuvraj17/stratatrace/data/stratatrace-v2/sockshop/anomaly_cpu/anomaly_cpu_aggressive_steady_r1}"
N="${2:-2000000}"
OUT="${3:-/scratch/yuvraj17/suffice-out/probe}"
if [ "$N" = "all" ]; then
  python extract/extract_run.py --run "$R" --out "$OUT" --force
else
  python extract/extract_run.py --run "$R" --out "$OUT" --max-events "$N" --force
fi
