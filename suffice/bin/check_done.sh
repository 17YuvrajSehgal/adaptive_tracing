#!/usr/bin/env bash
APP="${1:-sockshop}"
OUT=/scratch/yuvraj17/suffice-out/v2-$APP
DATA=/scratch/yuvraj17/stratatrace/data/stratatrace-v2/$APP

echo "=== jobs ==="
sacct -X --format=JobID,State,Elapsed,ExitCode,Start,End -S today 2>/dev/null | head -12
echo
echo "=== counts ==="
tot=$(find "$DATA" -mindepth 2 -maxdepth 2 -type d -not -name '*_metrics' | wc -l)
don=$(ls -1 "$OUT"/*.npz 2>/dev/null | wc -l)
echo "runs total $tot   npz done $don   missing $((tot-don))"
echo "size       $(du -sh "$OUT" 2>/dev/null | cut -f1)   mean $(python3 -c "
import os,glob
f=glob.glob('$OUT/*.npz')
print(f'{sum(os.path.getsize(x) for x in f)/max(len(f),1)/1e6:.1f} MB/run' if f else 'n/a')")"
echo
echo "=== missing runs ==="
comm -23 <(find "$DATA" -mindepth 2 -maxdepth 2 -type d -not -name '*_metrics' -printf '%f\n' | sort) \
         <(ls -1 "$OUT" 2>/dev/null | sed -n 's/\.npz$//p' | sort) | head -70
echo
echo "=== done, by family ==="
ls -1 "$OUT"/*.npz 2>/dev/null | xargs -n1 basename 2>/dev/null \
  | sed 's/\.npz$//; s/_\(aggressive\|subtle\|none\)_\(steady\|burst\)_r[0-9]*$//' \
  | sort | uniq -c | sort -rn
echo
echo "=== failures in job logs ==="
grep -h "^FAIL" /scratch/yuvraj17/suffice-logs/extract-*.out 2>/dev/null | head
