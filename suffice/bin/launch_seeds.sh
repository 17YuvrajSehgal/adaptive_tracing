#!/usr/bin/env bash
# Step C of research-docs/STATUS.md: 3 seeds of the FROZEN config (384/4, won on validation).
#
# Wall clock from the sweep, not guessed: large took 13.5 min for 15 epochs on the
# Sock Shop pack -> ~27 s/epoch -> 30 epochs ~ 14 min. Train Ticket's pack has 1.8x
# the rows -> ~26 min. Requested with ~2x headroom because losing a 6-job batch to a
# wall-clock kill costs more than a slightly longer queue.
set -euo pipefail
cd /scratch/yuvraj17/suffice
for s in 0 1 2; do
  sbatch --time=02:00:00 --job-name="s$s-ss" \
    --export=ALL,EPOCHS=30,DMODEL=384,LAYERS=4 \
    slurm/train.sbatch /scratch/yuvraj17/suffice-out/pack-v3-sockshop \
                       /scratch/yuvraj17/suffice-out/final-ss-s$s --seed $s
  sbatch --time=03:00:00 --job-name="s$s-tt" \
    --export=ALL,EPOCHS=30,DMODEL=384,LAYERS=4 \
    slurm/train.sbatch /scratch/yuvraj17/suffice-out/pack-v3-trainticket \
                       /scratch/yuvraj17/suffice-out/final-tt-s$s --seed $s
done
squeue -u yuvraj17 -o "%.9i %.9j %.8T %.9l"
