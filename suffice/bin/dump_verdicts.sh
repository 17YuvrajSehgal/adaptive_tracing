#!/usr/bin/env bash
# Dump run_id -> verification verdict + expected modality as a small CSV.
# RQ2 needs this: the dataset pre-registers which families have NO metric signature,
# and that subset is where a metrics-triggered tracer is blind by construction.
source /scratch/yuvraj17/suffice-venv/bin/activate
python3 - <<'PY'
import json, glob, csv, sys, os
D = "/scratch/yuvraj17/stratatrace/data/stratatrace-v2"
w = csv.writer(sys.stdout)
w.writerow(["run_id", "app", "family", "verdict", "expected_modality",
            "target_service", "scope"])
for app in ("sockshop", "trainticket"):
    for g in sorted(glob.glob(f"{D}/{app}/*/*/ground_truth.json")):
        run = os.path.basename(os.path.dirname(g))
        try:
            f = json.load(open(g))["fault"]
        except Exception:
            continue
        vp = os.path.join(os.path.dirname(g), "verification.json")
        verdict = ""
        if os.path.isfile(vp):
            try:
                verdict = json.load(open(vp)).get("verification_status", "")
            except Exception:
                pass
        w.writerow([run, app, f.get("name", ""), verdict,
                    f.get("expected_winning_modality", ""),
                    f.get("target_service", ""), f.get("scope", "")])
PY
