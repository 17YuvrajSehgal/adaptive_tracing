#!/usr/bin/env bash
O=/scratch/yuvraj17/suffice-out
echo "=== what f1 produced ==="
ls -la $O/fold-ss-f1/ 2>/dev/null
echo
echo "=== driver log (all of it -- it is tiny because of the tail -3 buffering) ==="
cat /scratch/yuvraj17/suffice-logs/folds.log 2>/dev/null | tail -20
echo
echo "=== f2 summary for comparison ==="
ls -la $O/fold-ss-f2/ 2>/dev/null
