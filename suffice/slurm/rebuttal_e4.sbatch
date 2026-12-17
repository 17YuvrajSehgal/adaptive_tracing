#!/bin/bash
#SBATCH --job-name=rebuttal-e4
#SBATCH --account=def-naser2_cpu
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=01:00:00
#SBATCH --output=/scratch/yuvraj17/rebuttal/logs/e4-%j.out
#
# E4 (B-Q2) simple per-feature detector on Train Ticket, CPU only (no model, so the
# result does not depend on the machine). Sock Shop runs on the laptop; the laptop
# cannot build the 10 GB Train Ticket pack. Code from code-e4/ so the GPU jobs keep
# their own code version. --time from: ~22 s/run x 90 runs + 3 x ~4 min set-up, +20%.
#   sbatch code-e4/suffice/slurm/rebuttal_e4.sbatch            # alpha 0.01 (as the model)
#   sbatch code-e4/suffice/slurm/rebuttal_e4.sbatch 0.05       # Q-014 budget sweep
set -uo pipefail
ALPHA=${1:-0.01}
PFX=$([ "$ALPHA" = 0.01 ] && echo e4-simple || echo "e4a$ALPHA-simple")
R=/scratch/yuvraj17/rebuttal
module load python/3.12.4
source "$R/../suffice-rebuttal-venv/bin/activate"
cd "$R/code-e4/suffice"
export PYTHONPATH=.
echo "code rev $(cat "$R/code-e4/REV" 2>/dev/null || echo unknown)  job $SLURM_JOB_ID"
end=$(date -d "$(squeue -h -j "$SLURM_JOB_ID" -o %e)" +%s)
for s in 0 1 2; do
    python experiments/run_policies.py \
        --pack "$R/packs/pack-v3-trainticket" --model "$R/data/core/models/final-tt-s$s" \
        --npz "$R/data/v3-trainticket" --metrics-root /nonexistent \
        --out "$R/results/$PFX-tt-s$s.csv" --seed-tag "s$s" --alpha "$ALPHA" \
        --detector simple --resume --deadline $(( end - 120 )) || { echo "seed $s stopped (rc=$?)"; break; }
done
echo "job $SLURM_JOB_ID exits with $(( end - $(date +%s) ))s unused"
