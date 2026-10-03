source /scratch/yuvraj17/suffice-venv/bin/activate
python3 - <<'PY'
import csv, collections
rows=list(csv.DictReader(open("/scratch/yuvraj17/suffice-out/results-smoke.csv")))
for pol in ("ALWAYS_L3","ORACLE","ORACLE+base0.02","SUFFICE(snap=2s)+base0.02","LMAT"):
    v=[r for r in rows if r["policy"]==pol]
    if not v: continue
    print(f"\n=== {pol}  ({len(v)} runs) ===")
    reasons=collections.Counter(r.get("reason","") for r in v)
    print("  bail reasons:", dict(reasons))
    for r in v[:3]:
        print(f"  {r['run_id'][:40]:<42} sign={r.get('p1_sign_ok'):<5} "
              f"size={r.get('p1_size_ok'):<5} rank={r.get('p1_rank_ok'):<5} "
              f"ratio={float(r.get('p1_effect_ratio') or 0):6.2f} "
              f"matched_base={r.get('p1_matched_baseline_rows','')}")
        print(f"      d_full={r.get('p1_d_full','')} d_kept={r.get('p1_d_retained','')} "
              f"feat={r.get('p1_feature','')}")
        print(f"      container full={r.get('p1_container_full','')} "
              f"kept={r.get('p1_container_retained','')}")
PY
