#!/usr/bin/env bash
O=/scratch/yuvraj17/suffice-out
echo "=== derived artefacts, by kind ==="
printf "%-34s %8s  %s\n" "what" "size" "files"
for d in v3-sockshop v3-trainticket; do
    printf "%-34s %8s  %s\n" "per-run npz  $d" \
      "$(du -sh $O/$d 2>/dev/null | cut -f1)" "$(ls -1 $O/$d/*.npz 2>/dev/null | wc -l)"
done
for d in pack-v3-sockshop pack-v3-trainticket; do
    printf "%-34s %8s  %s\n" "training pack  $d" \
      "$(du -sh $O/$d 2>/dev/null | cut -f1)" "$(ls -1 $O/$d 2>/dev/null | wc -l)"
done
printf "%-34s %8s  %s\n" "trained models (9 x best.pt)" \
  "$(du -shc $O/final-*/ $O/cap-*/ $O/train-v*/ 2>/dev/null | tail -1 | cut -f1)" \
  "$(ls -1 $O/*/best.pt 2>/dev/null | wc -l)"
printf "%-34s %8s  %s\n" "results CSVs" \
  "$(du -shc $O/*.csv 2>/dev/null | tail -1 | cut -f1)" "$(ls -1 $O/*.csv 2>/dev/null | wc -l)"
printf "%-34s %8s  %s\n" "code (suffice/)" \
  "$(du -sh --exclude=__pycache__ /scratch/yuvraj17/suffice 2>/dev/null | cut -f1)" \
  "$(find /scratch/yuvraj17/suffice -name '*.py' -o -name '*.sh' -o -name '*.sbatch' | wc -l)"
echo
echo "=== the minimum to reproduce EVERYTHING on a laptop ==="
du -shc $O/pack-v3-sockshop $O/pack-v3-trainticket 2>/dev/null | tail -1 \
  | sed 's/total/ packs only (train + all experiments)/'
du -shc $O/v3-sockshop $O/v3-trainticket 2>/dev/null | tail -1 \
  | sed 's/total/ + per-run npz (needed by the replay simulator)/'
echo
echo "=== per-file breakdown of a pack ==="
ls -la $O/pack-v3-sockshop | awk '{printf "  %-22s %10.1f MB\n", $9, $5/1e6}' | grep -v '^\s*$'
echo
echo "=== Prometheus exports (needed for the METRIC_TRIGGER baseline) ==="
du -shc /scratch/yuvraj17/stratatrace/data/stratatrace-v2/sockshop/*/*_metrics 2>/dev/null | tail -1
