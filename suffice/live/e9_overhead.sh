#!/bin/bash
# E9 (A-Q5, C-Q3): application latency/throughput with and without the controller's
# always-on pipeline. Same fair protocol as the dataset's collect_overhead.sh: every
# repeat runs all conditions, the order rotates per repeat, a cooldown separates runs.
# Full-detail escalation is OFF in every condition.
#
#   conditions: baseline | sensing_rec | sensing_model | full_rec | full_model
#   env: USERS (50) REPEATS (5) DURATION (100) COOLDOWN (20) WARMUP (15) THREADS (2)
#        CONDITIONS (all five) ROOT (~/e9/runs)
#   run inside the VM with the Sock Shop stack up:  bash e9_overhead.sh
set -uo pipefail
E9=${E9:-$HOME/e9}
USERS=${USERS:-50}; REPEATS=${REPEATS:-5}; DURATION=${DURATION:-100}
COOLDOWN=${COOLDOWN:-20}; WARMUP=${WARMUP:-15}; THREADS=${THREADS:-2}
CONDITIONS=${CONDITIONS:-"baseline sensing_rec sensing_model full_rec full_model"}
ROOT=${ROOT:-$E9/runs}
HOST=${HOST:-http://localhost:80}
mkdir -p "$ROOT"
arr=($CONDITIONS); NC=${#arr[@]}
MAN="$ROOT/manifest.csv"
[ -f "$MAN" ] || echo "condition,users,repeat,run_dir,started_utc,ended_utc" > "$MAN"
echo "plan: users=$USERS repeats=$REPEATS duration=${DURATION}s conditions=[$CONDITIONS]"
echo "      about $(( REPEATS * NC * (DURATION + WARMUP + COOLDOWN + 10) / 60 )) min"

pipeline() {   # condition out_dir -> starts the live pipeline in the background (sets $pid)
  local c=$1 out=$2 ev mod=""
  case "$c" in
    sensing_rec)   ev=sensing; mod=--no-model ;;
    sensing_model) ev=sensing ;;
    full_rec)      ev=full; mod=--no-model ;;
    full_model)    ev=full ;;
  esac
  sudo -E python3 "$E9/code/live/suffice_live.py" --bundle "$E9/bundle" --code "$E9/code" \
      --events "$ev" $mod --threads "$THREADS" --duration $((WARMUP + DURATION + 5)) \
      --out "$out/pipeline" > "$out/pipeline.log" 2>&1 &
  pid=$!     # set here, not echoed: $(pipeline) would make it a grandchild that `wait` cannot see
}

for REP in $(seq 1 "$REPEATS"); do
  off=$(( (REP - 1) % NC )); order=()
  for k in $(seq 0 $((NC - 1))); do order+=("${arr[$(((k + off) % NC))]}"); done
  echo "--- repeat $REP order: ${order[*]}"
  for c in "${order[@]}"; do
    out="$ROOT/$c/u$(printf %03d "$USERS")_r$(printf %02d "$REP")"
    mkdir -p "$out"
    s=$(date -u +%FT%TZ)
    pid=""
    if [ "$c" != baseline ]; then pipeline "$c" "$out"; fi
    sleep "$WARMUP"                                    # session up, model loaded
    # whole-VM CPU/memory/run-queue, per-CPU use, and per-process CPU + memory of our
    # pipeline and LTTng's daemons, every second, only while the load runs
    vmstat -n -w 1 > "$out/vmstat.txt" & vm=$!
    mpstat -P ALL 1 > "$out/mpstat.txt" & mp=$!
    pidstat -u -r -h -l -C 'python3|lttng' 1 > "$out/pidstat.txt" & ps_=$!
    python3 "$E9/load_generator.py" --host "$HOST" --users "$USERS" --duration "$DURATION" \
        --think-min 0.2 --think-max 1.0 --log-level WARNING --output "$out/load_results.csv" \
        > "$out/load.log" 2>&1
    kill $vm $mp $ps_ 2>/dev/null
    [ -n "$pid" ] && wait "$pid"
    e=$(date -u +%FT%TZ)
    echo "$c,$USERS,$REP,$out,$s,$e" >> "$MAN"
    echo "    $c done: $(($(wc -l < "$out/load_results.csv") - 1)) requests"
    sudo chown -R "$USER" "$out" 2>/dev/null || true
    sleep "$COOLDOWN"
  done
done
echo "=== done; analyse with: python3 $E9/code/live/e9_analyse.py --root $ROOT"
