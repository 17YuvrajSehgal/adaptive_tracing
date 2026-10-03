#!/usr/bin/env bash
# One-shot status of the extraction, with an ETA.
# Lives in the repo because quoting a multi-variable command through
# `wsl -> ssh -> bash -lc` mangles $VARs.
APP="${1:-sockshop}"
OUT=/scratch/yuvraj17/suffice-out/v2-$APP

echo "=== squeue ==="
squeue -u yuvraj17 -o "%.10i %.16j %.9P %.8T %.8M %.11l %R"

echo
echo "=== $APP ==="
tot=$(find /scratch/yuvraj17/stratatrace/data/stratatrace-v2/$APP -mindepth 2 -maxdepth 2 \
        -type d -not -name '*_metrics' 2>/dev/null | wc -l)
done_n=$(ls -1 "$OUT"/*.npz 2>/dev/null | wc -l)
claim=$(ls -1 "$OUT"/claims/*.claim 2>/dev/null | wc -l)
echo "runs total   $tot"
echo "npz written  $done_n"
echo "claimed      $claim"
[[ $done_n -gt 0 ]] && echo "npz bytes    $(du -sh "$OUT" 2>/dev/null | cut -f1)"

echo
echo "=== throughput / ETA (from per-run progress lines) ==="
python3 - "$OUT" <<'PY'
import sys, glob, os, re
out = sys.argv[1]
rows = []
for f in glob.glob(os.path.join(out, "logs", "*.log")):
    try:
        lines = [l for l in open(f, errors="replace").read().splitlines() if "ev/s" in l]
    except OSError:
        continue
    if not lines:
        continue
    m = re.search(r"([\d.]+)M ev\s+([\d.]+)k ev/s\s+w=(\d+)", lines[-1])
    if m:
        rows.append((os.path.basename(f), float(m.group(1)), float(m.group(2)), int(m.group(3))))
if not rows:
    print("  no progress lines yet")
    raise SystemExit
mev   = sum(r[1] for r in rows) / len(rows)
rate  = sum(r[2] for r in rows) / len(rows)
w     = sum(r[3] for r in rows) / len(rows)
# events per run projected from the window the run has reached: windows are 100 ms
# and a run is 240 s, so total = seen * (2400 / w)
proj  = mev * (2400.0 / max(w, 1))
eta_s = (proj - mev) * 1e6 / (rate * 1e3)
print(f"  runs reporting   {len(rows)}")
print(f"  mean progress    {mev:.1f}M events  (window {w:.0f}/2400)")
print(f"  mean rate        {rate:.1f}k ev/s")
print(f"  projected total  {proj:.0f}M events per run")
print(f"  ETA from now     {eta_s/60:.0f} min   (total ~{proj*1e6/(rate*1e3)/60:.0f} min per run)")
slow = sorted(rows, key=lambda r: r[1])[:3]
print("  slowest runs:    " + ", ".join(f"{n[:34]}={m:.0f}M" for n, m, _, _ in slow))
PY

echo
echo "=== running job log ==="
jid=$(squeue -u yuvraj17 -h -t RUNNING -o %i | head -1)
[[ -n "$jid" ]] && tail -6 "/scratch/yuvraj17/suffice-logs/extract-$jid.out" 2>/dev/null

echo
echo "=== failures ==="
grep -h "^FAIL" /scratch/yuvraj17/suffice-logs/extract-*.out 2>/dev/null | head -10
echo "(none above = no failures recorded)"
