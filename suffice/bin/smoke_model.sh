#!/usr/bin/env bash
# Debug the full training path on a synthetic pack. Run on trig-login01.
set -e
source /scratch/yuvraj17/suffice-venv-gpu/bin/activate
cd /scratch/yuvraj17/suffice
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
P=/scratch/yuvraj17/suffice-out/synth-pack
python model/make_synth_pack.py --out "$P" --runs 12 --windows 300
python model/train.py --pack "$P" --out /scratch/yuvraj17/suffice-out/synth-train \
    --epochs 2 --batch 32 --T 16 --d-model 128 --layers 2 --workers 2 --stride 1
