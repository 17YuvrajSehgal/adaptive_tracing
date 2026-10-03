#!/bin/bash
#SBATCH --account=def-naser2
#SBATCH --partition=compute
#SBATCH --nodes=1
#SBATCH --gpus-per-node=1
#SBATCH --cpus-per-task=16
#SBATCH --output=/scratch/yuvraj17/suffice-logs/stepd-%j.out
#SBATCH --error=/scratch/yuvraj17/suffice-logs/stepd-%j.out
bash /scratch/yuvraj17/suffice/bin/step_d.sh "$1" "$2"
