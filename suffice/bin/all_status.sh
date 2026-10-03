#!/usr/bin/env bash
echo "=== jobs ==="
squeue -u yuvraj17 -o "%.9i %.15j %.8T %.8M %.9l %R"
echo
echo "=== extraction output ==="
for d in v2-sockshop v3-sockshop v3-trainticket; do
    p=/scratch/yuvraj17/suffice-out/$d
    n=$(ls -1 "$p"/*.npz 2>/dev/null | wc -l)
    sz=$(du -sh "$p" 2>/dev/null | cut -f1)
    printf "  %-16s %4s npz   %s\n" "$d" "$n" "${sz:-0}"
done
echo
echo "=== true progress of running extractions ==="
for node in $(squeue -u yuvraj17 -h -t RUNNING -o %N); do
    echo "-- $node"
    bash /scratch/yuvraj17/suffice/bin/true_progress.sh "$node" 2>/dev/null | head -5
done
