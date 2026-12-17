# 0038 · finding · E4 (SS): simple per-feature detector is worse than the 15M model at matched or higher byte cost

- **type:** finding
- **date:** 2026-12-17T02:19-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

SUFFICE(snap=2s)+base0.05 pipeline, fixed sufficiency, incidents only. Model alpha 0.01 (2 seeds so far): bytes 51.9, recall 68.2, diagnosable 43.3, targeting 56.4. Simple detector (3 seeds): alpha 0.01: 45.8/44.3/17.8/40.7; alpha 0.05: 57.1/51.5/25.6/42.7; alpha 0.1: 59.8/56.3/28.9/44.2; alpha 0.2: 52.6/50.4/20.0/44.4. At equal or higher bytes the simple detector keeps 12-17 pts fewer fault events and 15-18 pts lower diagnosability, and its targeting stays at the ~44% no-decision floor. Fault-free duty: simple 50-100% vs model 47%. TT pending (fir CPU jobs).

**Evidence:** artifacts/results/rebuttal/e4*-simple-ss-s*.csv, artifacts/results/rebuttal/fir/rebuttal-ss-s{0,1}.csv
