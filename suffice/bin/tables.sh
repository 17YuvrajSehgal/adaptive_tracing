#!/usr/bin/env bash
source /scratch/yuvraj17/suffice-venv/bin/activate
export PYTHONPATH=/scratch/yuvraj17/suffice:$PYTHONPATH
cd /scratch/yuvraj17/suffice
python analysis/final_tables.py "$@"
