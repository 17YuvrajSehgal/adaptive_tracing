#!/bin/bash
#SBATCH --job-name=suffice-extract
#SBATCH --account=def-naser2
#SBATCH --partition=compute
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=192
#SBATCH --mem=0
#SBATCH --time=03:00:00
#SBATCH --output=/scratch/yuvraj17/suffice-logs/extract-%j.out
#SBATCH --error=/scratch/yuvraj17/suffice-logs/extract-%j.out
#
# One pass over every run of one application.  Each run is a single-threaded
# bt2 iteration (~79k ev/s measured, ~239M events per Sock Shop run -> ~50 min),
# so the node runs them ALL concurrently rather than in waves: 170 processes on
# 192 cores finishes in about one run's time instead of 170 of them.
#
# Resumable: a run whose .npz already exists is skipped, so a requeue costs only
# the runs that were in flight.
#
# Usage:
#   sbatch slurm/extract_all.sbatch sockshop
#   sbatch slurm/extract_all.sbatch trainticket

set -uo pipefail

APP="${1:-sockshop}"
DATA=/scratch/yuvraj17/stratatrace/data/stratatrace-v2/$APP
OUT=/scratch/yuvraj17/suffice-out/${OUT_TAG:-v2}-$APP
SUF=/scratch/yuvraj17/suffice
JOBS="${EXTRACT_JOBS:-176}"

mkdir -p "$OUT" /scratch/yuvraj17/suffice-logs "$OUT/logs" "$OUT/claims"

source /scratch/yuvraj17/suffice-venv/bin/activate
source "$SUF/bin/bt213_env.sh"
export PYTHONPATH="$SUF:$PYTHONPATH"
# every worker is single-threaded; stop numpy spawning 192 threads each
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1

echo "node        $(hostname)"
echo "app         $APP"
echo "data        $DATA"
echo "out         $OUT"
echo "concurrency $JOBS"
echo "started     $(date -u +%FT%TZ)"

# every run directory = one that carries a CTF metadata file
mapfile -t RUNS < <(find "$DATA" -mindepth 2 -maxdepth 2 -type d -not -name '*_metrics' \
                    | sort)
echo "runs found  ${#RUNS[@]}"

# Clear claims left by a job that is no longer running: a SLURM wall-clock kill
# cannot run the FAIL cleanup, so without this a killed run would be claimed
# forever and silently never extracted. Claims whose job is still in the queue
# are left alone, so overlapping jobs stay safe.
live=$(squeue -u "$USER" -h -o %i | tr '
' ' ')
cleared=0
for c in "$OUT"/claims/*.claim; do
    [[ -f "$c" ]] || continue
    nm=$(basename "$c" .claim)
    [[ -f "$OUT/$nm.npz" ]] && continue
    owner=$(cat "$c" 2>/dev/null)
    if [[ -n "$owner" && " $live " == *" $owner "* ]]; then continue; fi
    rm -f "$c"; cleared=$((cleared+1))
done
echo "claims cleared $cleared"

run_one() {
    local r="$1"
    local name
    name=$(basename "$r")
    if [[ ! -f "$r/kernel/kernel/metadata" ]]; then
        echo "SKIP-NOCTF $name"
        return 0
    fi
    if [[ -f "$OUT/$name.npz" ]]; then
        echo "SKIP-DONE  $name"
        return 0
    fi
    # Atomic claim so several jobs can share one output dir without racing on the
    # same run. noclobber makes the redirect fail if the file already exists.
    if ! ( set -o noclobber; echo "$SLURM_JOB_ID" > "$OUT/claims/$name.claim" ) 2>/dev/null; then
        echo "SKIP-CLAIM $name"
        return 0
    fi
    local t0=$SECONDS
    if python "$SUF/extract/extract_run.py" --run "$r" --out "$OUT" \
            > "$OUT/logs/$name.log" 2>&1; then
        echo "OK   $((SECONDS-t0))s  $name"
    else
        echo "FAIL $((SECONDS-t0))s  $name  (see $OUT/logs/$name.log)"
        rm -f "$OUT/claims/$name.claim"   # let another job retry it
    fi
}
export -f run_one
export OUT SUF

printf '%s\n' "${RUNS[@]}" | xargs -P "$JOBS" -I{} bash -c 'run_one "$@"' _ {}

echo "finished    $(date -u +%FT%TZ)"
echo "npz written $(ls -1 "$OUT"/*.npz 2>/dev/null | wc -l)"
