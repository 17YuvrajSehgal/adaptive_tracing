# 0048 · finding · E1: kernel sensing beats metric scoping; the 1.9-3.1x byte claim does not survive the corrected metric baseline

- **type:** finding
- **date:** 2026-12-17T10:51-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

All 6 shards, F3(a) exact on 201/201 runs (16 re-collected SS runs pointed to their Sep originals recovered from archives/sockshop/{anomaly_mem,svc_mem_cap}.tar.gz, 239-240 s overlap). Fault incidents, fixed metric, 3 seeds. SS / TT bytes, recall, diagnosable: submitted per-run trigger 78.0/89.8/34.4, 77.0/88.8/14.3; corrected global trigger (calibrated on the disjoint calibration runs as paper 6.3 states) 42.3/49.6/22.2, 43.6/48.0/27.4; METRIC_LOCAL 21.3/22.0/10.0, 6.0/15.6/14.3; SUFFICE+5% 51.2/67.6/43.3, 39.3/50.2/35.7; LMAT 54.9/67.8/50.0, 34.6/39.5/26.2. METRIC_LOCAL container-targeting 13-16% vs SUFFICE ~2% but it misses the faults. Corrected trigger: fault-free firing rate 0-8% on most held-out fault-free runs but 100% on 2 of 6 per app (cross-run calibration of a max over ~440 series is fragile). Consequence: the paper's 1.9-3.1x byte saving came from the broken calibration (C3); against the corrected baseline SUFFICE is at similar cost and more diagnosable (+21 pts SS at +9 pts bytes; +8 pts TT at -4 pts bytes).

**Evidence:** artifacts/results/rebuttal/e1-{ss,tt}-s{0,1,2}.csv; artifacts/results/rebuttal/tables/e1_metric.csv; artifacts/metrics/metrics_map_fixed.tsv
