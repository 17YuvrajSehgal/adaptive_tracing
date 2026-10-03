#!/usr/bin/env bash
echo "=== log ==="
ls -la /scratch/yuvraj17/suffice-logs/folds.log 2>/dev/null
tail -4 /scratch/yuvraj17/suffice-logs/folds.log 2>/dev/null
echo
echo "=== my python processes (etimes = seconds alive) ==="
ps -eo pid,etimes,pcpu,rss,args --no-headers 2>/dev/null \
  | grep -E "train\.py|run_policies" | grep -v grep | cut -c1-140
echo
echo "=== GPUs ==="
nvidia-smi --query-gpu=index,utilization.gpu,memory.used --format=csv,noheader 2>/dev/null
echo
echo "=== fold outputs ==="
ls -d /scratch/yuvraj17/suffice-out/fold-* 2>/dev/null
ls -la /scratch/yuvraj17/suffice-out/fold-*.csv 2>/dev/null
