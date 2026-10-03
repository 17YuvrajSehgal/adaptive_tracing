#!/usr/bin/env bash
# The folds.log is EMPTY by construction: launch_folds.sh pipes training through
# `tail -3`, which buffers until the process exits. Progress must be read from the
# checkpoint file instead -- best.pt is rewritten whenever validation improves.
for d in /scratch/yuvraj17/suffice-out/fold-ss-f*; do
    [ -d "$d" ] || continue
    printf "%-40s " "$(basename $d)"
    if [ -f "$d/best.pt" ]; then
        printf "best.pt %6.0f MB  written %s  (%s s ago)\n" \
          "$(stat -c%s $d/best.pt | awk '{print $1/1e6}')" \
          "$(stat -c%y $d/best.pt | cut -d. -f1)" \
          "$(( $(date +%s) - $(stat -c%Y $d/best.pt) ))"
    else
        echo "no checkpoint yet"
    fi
    [ -f "$d/metrics.csv" ] && echo "    epochs in metrics.csv: $(( $(wc -l < $d/metrics.csv) - 1 ))"
done
echo
echo "elapsed for the running train.py: $(ps -eo etimes,args --no-headers | grep 'train\.py' | grep -v grep | head -1 | awk '{print $1}')s"
