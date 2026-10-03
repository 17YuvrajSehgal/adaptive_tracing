#!/usr/bin/env bash
set -e
source /scratch/yuvraj17/suffice-venv/bin/activate
source /scratch/yuvraj17/suffice/bin/bt213_env.sh
cd /scratch/yuvraj17/suffice
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
NPZ="${1:-/scratch/yuvraj17/suffice-out/probe/anomaly_cpu_aggressive_steady_r1.npz}"
MET="${2:-/scratch/yuvraj17/stratatrace/data/stratatrace-v2/sockshop/anomaly_cpu/anomaly_cpu_aggressive_steady_r1_metrics}"
python replay/smoke.py --npz "$NPZ" --metrics "$MET"
