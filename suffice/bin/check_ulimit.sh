#!/usr/bin/env bash
echo "=== login node CPU limits ==="
ulimit -t   # CPU seconds
echo "cpu-seconds limit above (unlimited = no cap)"
echo
echo "=== what fold 1 consumed before the kill ==="
echo "wall ~2400s x 8 dataloader workers + main = well over any per-process cap"
echo
echo "=== SLURM GPU queue right now ==="
squeue -p compute -t PENDING -h -o %i | wc -l | xargs echo "pending jobs:"
sshare -U 2>/dev/null | tail -1
