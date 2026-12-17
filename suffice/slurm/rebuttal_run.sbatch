#!/bin/bash
#SBATCH --job-name=rebuttal-run
#SBATCH --account=def-naser2_gpu
#SBATCH --gpus-per-node=h100:1
#SBATCH --cpus-per-task=12
#SBATCH --mem=128G
#SBATCH --time=02:50:00
#SBATCH --output=/scratch/yuvraj17/rebuttal/logs/run-%j.out
#
# fir H100 (type is mandatory on fir). 12 cores / 128 GB stay inside one GPU's share
# (fir: 12 cores, 280 GB per GPU), so the job is billed as exactly one GPU.
# --time is set from the smoke-test speed (see RUNLOG.md) and kept <= 3 h so the job
# fits the b1 lane, which has the most nodes.
#
# WORK QUEUE. $R/queue/shards.txt lists one shard per line: "<app> <seed> [--transfer]".
# Each job claims the next unfinished shard (atomic mkdir), runs the driver with
# --resume and a deadline taken from its own SLURM end time, marks the shard done
# when the driver finishes it, and takes the next one while time is left. A shard
# cut by the deadline keeps its progress (<out>.jsonl) and is released for the next job.
#
#   sbatch code/suffice/slurm/rebuttal_run.sbatch            # work queue
#   sbatch code/suffice/slurm/rebuttal_run.sbatch smoke      # smoke: sockshop s0, 2 runs
set -uo pipefail
R=/scratch/yuvraj17/rebuttal
module load python/3.12.4
source "$R/../suffice-rebuttal-venv/bin/activate"
cd "$R/code/suffice"
export PYTHONPATH=.
mkdir -p "$R/results" "$R/rca" "$R/queue/claimed" "$R/queue/done"
nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
python -c "import torch;print('torch',torch.__version__,'cuda',torch.version.cuda)"
# Fail fast if the GPU is not usable: on 2026-12-17 node fc10611's GPU driver failed
# (NVML errors), torch fell back to CPU, and a job ran 2 h at 407 s/run on CPU while
# being charged for an H100. CPU scores also differ from the H100 the paper used.
python -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)" || {
    echo "FATAL: no usable GPU on $(hostname); exiting before any work"; exit 2; }
echo "code rev $(cat "$R/code/REV" 2>/dev/null || echo unknown)  job $SLURM_JOB_ID"

job_end() { date -d "$(squeue -h -j "$SLURM_JOB_ID" -o %e)" +%s; }
MARGIN=300        # seconds kept free at the end for writing results

run_shard() {     # app seed [--transfer] [extra driver args]
    local APP=$1 SEED=$2; shift 2
    local short; short=$([ "$APP" = sockshop ] && echo ss || echo tt)
    local TAG="$short-s$SEED" MODEL="$R/data/core/models/final-$short-s$SEED"
    local PACK="$R/packs/pack-v3-$APP" EXTRA=(--rebuttal --rca-dump "$R/rca/$short-s$SEED")
    if [ "${1:-}" = "--transfer" ]; then
        shift
        # E8: same protocol as the paper's final-transfer-s0.csv (standard policies +
        # sweeps, no rebuttal extras), so the new seeds are directly comparable
        MODEL="$R/data/core/models/final-ss-s$SEED"; PACK="$R/packs/pack-v3-sockshop"
        EXTRA=(--eval-pack "$R/packs/pack-v3-trainticket"); TAG="transfer-s$SEED"
    fi
    local deadline=$(( $(job_end) - MARGIN ))
    echo "=== shard $TAG  start $(date +%T)  deadline in $(( deadline - $(date +%s) ))s"
    python experiments/run_policies.py \
        --pack "$PACK" --model "$MODEL" --npz "$R/data/v3-$APP" \
        --metrics-root /nonexistent-metrics-on-trillium-only \
        --out "$R/results/rebuttal-$TAG.csv" --seed-tag "s$SEED" \
        --sweeps --resume --deadline "$deadline" "${EXTRA[@]}" "$@"
}

if [ "${1:-}" = "smoke" ]; then
    run_shard sockshop 0 --limit 2
    exit $?
fi
if [ "${1:-}" = "smoke-transfer" ]; then        # E8 check: seed 0 must reproduce the paper
    run_shard trainticket 0 --transfer --limit 2 --out "$R/results/smoke-transfer-s0.csv"
    exit $?
fi

while read -r line; do
    [ -z "$line" ] && continue
    key=$(echo "$line" | tr ' ' '_')
    [ -e "$R/queue/done/$key" ] && continue
    mkdir "$R/queue/claimed/$key" 2>/dev/null || {
        owner=$(cat "$R/queue/claimed/$key/job" 2>/dev/null)
        if [ -n "$owner" ] && squeue -h -j "$owner" 2>/dev/null | grep -q .; then continue; fi
        echo "reclaiming $key from ended job ${owner:-?}"
    }
    echo "$SLURM_JOB_ID" > "$R/queue/claimed/$key/job"
    # shellcheck disable=SC2086
    run_shard $line; rc=$?
    if [ $rc -eq 0 ]; then
        touch "$R/queue/done/$key"; rm -rf "$R/queue/claimed/$key"
    else
        rm -rf "$R/queue/claimed/$key"
        echo "shard $key stopped (rc=$rc); progress kept, released for the next job"
        [ $rc -eq 3 ] && break
    fi
done < "$R/queue/shards.txt"
left=$(( $(job_end) - $(date +%s) ))
echo "job $SLURM_JOB_ID exits with ${left}s of its allocation unused"
