#!/usr/bin/env bash
echo "=== running ==="
squeue -u yuvraj17 -o "%.9i %.8j %.8T %.6M"
echo
echo "=== today's step-D jobs ==="
sacct -X --format=JobID,JobName%8,State,Elapsed,ExitCode -S today 2>/dev/null \
  | grep -E "dss|dtt|dxfer" | tail -14
echo
echo "=== last stepd logs ==="
for f in $(ls -t /scratch/yuvraj17/suffice-logs/stepd-*.out 2>/dev/null | head -8); do
    printf "%-22s " "$(basename $f)"
    tail -2 "$f" | tr '\n' ' ' | cut -c1-130; echo
done
