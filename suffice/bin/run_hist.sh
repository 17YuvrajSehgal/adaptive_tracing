#!/usr/bin/env bash
# One fold of the historical-reference experiment.
#
#   ssh trillium 'ssh trig-login01 "bash /scratch/yuvraj17/suffice/bin/run_hist.sh ss 0"'
#
# Run ONE fold per ssh invocation. Login nodes cap ulimit -t (CPU-seconds, not
# wall-clock), and a single shell running all six folds would accumulate past it; a
# fresh invocation gets a fresh budget.
set -euo pipefail

app="${1:?usage: run_hist.sh <ss|tt> <seed>}"
seed="${2:?usage: run_hist.sh <ss|tt> <seed>}"
case "$app" in
    ss) a=sockshop ;;
    tt) a=trainticket ;;
    *)  echo "app must be ss or tt"; exit 1 ;;
esac

W=/scratch/yuvraj17
cd "$W/suffice"
source "$W/suffice-venv-gpu/bin/activate"
export PYTHONPATH="$W/suffice:${PYTHONPATH:-}"

echo "host $(hostname)  app=$app seed=$seed  $(date)"
nvidia-smi --query-gpu=name --format=csv,noheader | head -1

python -u experiments/run_policies.py \
    --pack  "$W/suffice-out/pack-v3-$a" \
    --npz   "$W/suffice-out/v3-$a" \
    --model "$W/suffice-out/final-$app-s$seed" \
    --metrics-root "$W/stratatrace/data/stratatrace-v2/$a" \
    --out   "$W/suffice-out/hist-$app-s$seed.csv" \
    --historical --seed-tag "$seed"

echo "DONE $app s$seed  $(date)"
