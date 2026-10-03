#!/usr/bin/env bash
# Rebuild the training packs from artifacts/extracted/.
#
# The packs are NOT downloaded (16 GB) because they are a pure function of the per-run
# .npz. This regenerates them in ~15 min, which is cheaper than the bytes.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE/../suffice"
for app in sockshop trainticket; do
    src="$HERE/extracted/v3-$app"
    [[ -d "$src" ]] || { echo "skip $app: $src not pulled"; continue; }
    echo "=== $app ==="
    PYTHONPATH=. python pack/build_pack.py --src "$src" \
        --out "$HERE/packs/pack-v3-$app"
done
