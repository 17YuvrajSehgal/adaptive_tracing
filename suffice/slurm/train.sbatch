#!/bin/bash
#SBATCH --job-name=suffice-train
#SBATCH --account=def-naser2
#SBATCH --partition=compute
#SBATCH --nodes=1
#SBATCH --gpus-per-node=1
#SBATCH --cpus-per-task=24
#SBATCH --time=02:00:00
#SBATCH --output=/scratch/yuvraj17/suffice-logs/train-%j.out
#SBATCH --error=/scratch/yuvraj17/suffice-logs/train-%j.out
#
# SUBMIT FROM trig-login01, not tri-login01 -- the GPUs are on the other half of
# Trillium and `sinfo` on the default login node reports none. See
# research-docs/trillium-access.md.
#
# NO --mem on Trillium: the scheduler rejects it outright. Memory comes with the
# GPU -- 186 GiB of host RAM per GPU, or the node's full 745 GiB for a whole-node
# job. CPU and memory also bill at zero on the H100 partitions
# (TRESBillingWeights GRES/gpu=1.0, CPU=0, Mem=0), so the cores are free.
#
#   ssh trig-login01
#   sbatch slurm/train.sbatch <pack-dir> <out-dir> [extra args...]

set -uo pipefail
PACK="${1:-/scratch/yuvraj17/suffice-out/pack-v2-ss}"
OUT="${2:-/scratch/yuvraj17/suffice-out/train-main}"
shift 2 2>/dev/null || true

source /scratch/yuvraj17/suffice-venv-gpu/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
cd /scratch/yuvraj17/suffice

echo "node $(hostname)   pack $PACK   out $OUT"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

# Stage the pack into node-local scratch so the DataLoader never touches /scratch.
# The pack is ~5 GB and SLURM_TMPDIR is local disk, so this pays for itself in the
# first epoch.
if [[ -n "${SLURM_TMPDIR:-}" && -d "$PACK" ]]; then
    cp -r "$PACK" "$SLURM_TMPDIR/pack"
    PACK="$SLURM_TMPDIR/pack"
    echo "staged pack -> $PACK"
fi

python model/train.py \
    --pack "$PACK" \
    --out "$OUT" \
    --epochs "${EPOCHS:-30}" \
    --batch "${BATCH:-192}" \
    --T "${T:-32}" \
    --d-model "${DMODEL:-256}" \
    --layers "${LAYERS:-3}" \
    --heads 8 \
    --lr "${LR:-3e-4}" \
    --stride "${STRIDE:-1}" \
    --workers 12 \
    "$@"

echo "done $(date -u +%FT%TZ)"
