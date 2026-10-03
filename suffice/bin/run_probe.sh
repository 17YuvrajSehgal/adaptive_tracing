#!/usr/bin/env bash
set -e
source /scratch/yuvraj17/suffice/bin/bt213_env.sh
R="${1:-/scratch/yuvraj17/stratatrace/data/stratatrace-v2/sockshop/anomaly_cpu/anomaly_cpu_aggressive_steady_r1}"
N="${2:-500000}"
cd /scratch/yuvraj17/suffice
python3 extract/probe_ctf.py --run "$R" --max-events "$N"
