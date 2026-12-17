#!/bin/bash
# Read-only progress of the rebuttal work queue on fir: done / total runs per shard.
#   wsl.exe -d Ubuntu -- bash -c "ssh fir 'bash -s' < /mnt/c/workplace/adaptive_tracing/suffice/bin/rebuttal_progress.sh"
R=/scratch/yuvraj17/rebuttal
cd "$R" || exit 1
squeue -u yuvraj17 -o "%.10i %.8T %.10M %.10L %R"
for ids in results/*.ids.txt; do
    [ -e "$ids" ] || continue
    base=${ids%.ids.txt}
    total=$(wc -l < "$ids")
    done_n=0
    [ -e "$base.jsonl" ] && done_n=$(grep -o '"run_id": "[^"]*"' "$base.jsonl" | sort -u | wc -l)
    failed=0
    [ -e "$base.failed.jsonl" ] && failed=$(wc -l < "$base.failed.jsonl")
    echo "$(basename "$base"): $done_n / $total runs done, $failed failed"
done
echo "claimed: $(ls queue/claimed 2>/dev/null | tr '\n' ' ')"
echo "done:    $(ls queue/done 2>/dev/null | tr '\n' ' ')"
for d in rca/*/; do [ -d "$d" ] && echo "rca dumps $(basename "$d"): $(ls "$d" | wc -l)"; done
