#!/bin/bash
#SBATCH --job-name=rebuttal-packs
#SBATCH --account=def-naser2_cpu
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=01:30:00
#SBATCH --output=/scratch/yuvraj17/rebuttal/logs/packs-%j.out
#
# fir (Trillium is down, 2026-12-17). Unpacks the published Zenodo archives and
# rebuilds the training packs from the per-run .npz, exactly as artifacts/rebuild_packs.sh.
#   sbatch code/suffice/slurm/rebuttal_packs.sbatch
set -euo pipefail
R=/scratch/yuvraj17/rebuttal
module load python/3.12.4
source "$R/../suffice-rebuttal-venv/bin/activate"
cd "$R/data"
for f in derived-sockshop.tar.gz derived-trainticket.tar.gz; do
    d="v3-${f#derived-}"; d="${d%.tar.gz}"
    [ -d "$d" ] || tar -xzf "$f"
done
[ -d core ] || unzip -q -o replication-package-core.zip -d core
ls -d v3-* core/models/final-*
cd "$R/code/suffice"
for app in sockshop trainticket; do
    out="$R/packs/pack-v3-$app"
    [ -f "$out/meta.json" ] && { echo "skip $app: pack exists"; continue; }
    echo "=== $app ==="
    PYTHONPATH=. python pack/build_pack.py --src "$R/data/v3-$app" --out "$out"
done
du -sh "$R/packs"/*
