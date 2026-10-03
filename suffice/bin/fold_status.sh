#!/usr/bin/env bash
# Full fold status: which trained, which evaluated, and whether the chain is alive.
O=/scratch/yuvraj17/suffice-out
echo "=== trained ==="
for f in 1 2 3 4; do
    d=$O/fold-ss-f$f
    if [ -f "$d/train_summary.json" ]; then
        s=$(python3 -c "import json;s=json.load(open('$d/train_summary.json'));print('val %.4f  alpha %.4f  test %d'%(s['best_val_loss'],s['alpha_achieved_cal'],len(s['test_runs'])))" 2>/dev/null)
        echo "  f$f  DONE   $s"
    elif [ -f "$d/best.pt" ]; then
        echo "  f$f  TRAINING, checkpoint $(( $(date +%s) - $(stat -c%Y $d/best.pt) ))s ago"
    else
        echo "  f$f  not started"
    fi
done
echo
echo "=== evaluated ==="
ls -la $O/fold-ss-f*.csv 2>/dev/null || echo "  none yet"
echo
echo "=== chain alive? ==="
pgrep -f launch_folds.sh >/dev/null && echo "  driver RUNNING" || echo "  driver GONE"
ps -eo etimes,args --no-headers | grep -E "train\.py|run_policies" | grep -v grep | head -2 | cut -c1-110
