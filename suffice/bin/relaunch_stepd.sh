#!/usr/bin/env bash
# Relaunch Step D. A FILE, not an inline loop through nested ssh quoting -- the
# previous attempt lost $s to the outer shell, so all three jobs ran seed 0 and
# overwrote one another's output. Job names carry the seed so squeue proves it.
set -euo pipefail
cd /scratch/yuvraj17/suffice
for s in 0 1 2; do
    sbatch --time=02:00:00 -J "dss$s" slurm/step_d.sbatch ss "$s"
    sbatch --time=02:00:00 -J "dtt$s" slurm/step_d.sbatch tt "$s"
done
sbatch --time=04:00:00 -J dxfer slurm/step_d.sbatch transfer 0
sleep 3
squeue -u yuvraj17 -o "%.9i %.8j %.8T"

# WALL-CLOCK POLICY (learned twice, the hard way):
#   A too-long request costs minutes of queue. A too-short one costs the ENTIRE run.
#   These are not symmetric, so pad generously.
#     short/exploratory (< 15 min measured) : measured x 3
#     mid-size (15-60 min measured)         : measured + 1-2 h
#     long (> 1 h measured)                 : measured x 2
#   And RE-MEASURE after changing the model. The 1:45 transfer wall came from a 5.2M
#   model; the frozen config is 14.95M, per-run cost nearly doubled, and the job was
#   killed at 110 of 134 runs with nothing written.
