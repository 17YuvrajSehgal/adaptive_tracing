#!/usr/bin/env bash
# Step A of research-docs/STATUS.md s3: rank model capacity on VALIDATION LOSS ONLY.
#
# 15 epochs, not 30: we are ranking three configs, not producing the final model.
# All three get the identical budget, so the comparison is fair, and the winner is
# retrained at 30 epochs x 3 seeds afterwards.
#
# WALL CLOCK, from measured runs (never guessed):
#   256/3 over 30 epochs took 17:31 and 18:5x on Sock Shop  -> ~35 s/epoch
#   small  192/2 ~ 0.5x FLOPs -> ~18 s/epoch -> 15 ep ~  5 min
#   medium 256/3             -> ~35 s/epoch -> 15 ep ~  9 min
#   large  384/4 ~ 3.0x FLOPs -> ~105 s/epoch -> 15 ep ~ 27 min
# Plus ~2 min for pack staging and conformal calibration.
# Requested = estimate + ~60% headroom, rounded to a tidy number.
set -euo pipefail
cd /scratch/yuvraj17/suffice
PACK=/scratch/yuvraj17/suffice-out/pack-v3-sockshop

launch() {  # name dmodel layers walltime
    EPOCHS=15 DMODEL=$2 LAYERS=$3 \
    sbatch --time="$4" --job-name="cap-$1" \
        --export=ALL,EPOCHS=15,DMODEL=$2,LAYERS=$3 \
        slurm/train.sbatch "$PACK" /scratch/yuvraj17/suffice-out/cap-$1
}
launch small  192 2 00:20:00
launch medium 256 3 00:25:00
launch large  384 4 01:00:00
squeue -u yuvraj17 -o "%.9i %.10j %.8T %.10l"
