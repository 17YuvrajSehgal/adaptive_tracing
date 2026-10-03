#!/usr/bin/env bash
# Wall clocks: measured rate, then rounded UP generously (see below): ~5 s/run Sock Shop, ~30 s/run Train
# Ticket. SS has 38 test runs, TT 30, transfer evaluates all 134 TT runs.
set -euo pipefail
cd /scratch/yuvraj17/suffice
for s in 1 2; do sbatch --time=02:00:00 -J "d-ss$s" slurm/step_d.sbatch ss $s; done
for s in 0 1 2; do sbatch --time=02:00:00 -J "d-tt$s" slurm/step_d.sbatch tt $s; done
sbatch --time=04:00:00 -J d-xfer slurm/step_d.sbatch transfer 0
squeue -u yuvraj17 -o "%.9i %.9j %.8T %.9l"
