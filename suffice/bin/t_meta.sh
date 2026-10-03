#!/usr/bin/env bash
set -e
source /scratch/yuvraj17/suffice/bin/bt213_env.sh
cd /scratch/yuvraj17/suffice
python3 extract/ctf_meta.py /scratch/yuvraj17/stratatrace/data/stratatrace-v2/sockshop/anomaly_cpu/anomaly_cpu_aggressive_steady_r1/kernel/kernel/metadata
