#!/usr/bin/env bash
# Pull the research artefacts from Trillium into artifacts/.
#
# Deliberately does NOT pull the training packs (16 GB). They are a pure function of
# the per-run .npz via pack/build_pack.py, so copying both would waste 16 GB of a
# 59 GB disk for nothing. `artifacts/rebuild_packs.sh` regenerates them in ~15 min.
#
# Order is smallest-and-most-valuable first, so an interrupted run still leaves you
# with everything needed to produce the paper's tables.
#
# Resumable: rsync --partial --append-verify. Re-run it as often as you like.
set -uo pipefail

R=trillium:/scratch/yuvraj17/suffice-out
HERE="$(cd "$(dirname "$0")" && pwd)"
RS=(rsync -azh --partial --append-verify --info=progress2)

step() { echo; echo "=== $* ==="; }

step "1/5  results CSVs (9 MB) -- every table in the paper comes from these"
"${RS[@]}" "$R"/*.csv "$HERE/results/"

step "2/5  model summaries + conformal references (small, and they are evidence)"
for d in final-ss-s0 final-ss-s1 final-ss-s2 final-tt-s0 final-tt-s1 final-tt-s2 \
         cap-small cap-medium cap-large; do
    mkdir -p "$HERE/models/$d"
    "${RS[@]}" "$R/$d/train_summary.json" "$R/$d/metrics.csv" \
               "$R/$d/conformal.npz" "$HERE/models/$d/" 2>/dev/null
done

step "3/5  trained weights (522 MB) -- needed to re-score without retraining"
for d in final-ss-s0 final-ss-s1 final-ss-s2 final-tt-s0 final-tt-s1 final-tt-s2; do
    "${RS[@]}" "$R/$d/best.pt" "$HERE/models/$d/" 2>/dev/null
done

step "4/5  Prometheus exports (2 GB) -- the METRIC_TRIGGER baseline reads these"
mkdir -p "$HERE/metrics/sockshop" "$HERE/metrics/trainticket"
for app in sockshop trainticket; do
    "${RS[@]}" --include='*/' --include='*_metrics/**' --exclude='*' \
      "trillium:/scratch/yuvraj17/stratatrace/data/stratatrace-v2/$app/" \
      "$HERE/metrics/$app/"
done

step "5/5  per-run extractions (22 GB) -- the replay simulator's input"
mkdir -p "$HERE/extracted/v3-sockshop" "$HERE/extracted/v3-trainticket"
"${RS[@]}" "$R/v3-sockshop/"*.npz     "$HERE/extracted/v3-sockshop/"
"${RS[@]}" "$R/v3-trainticket/"*.npz  "$HERE/extracted/v3-trainticket/"

step "done"
du -shc "$HERE"/*/ 2>/dev/null
