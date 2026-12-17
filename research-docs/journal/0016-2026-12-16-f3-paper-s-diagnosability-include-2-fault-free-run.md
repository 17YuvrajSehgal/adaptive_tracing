# 0016 · finding · F3: paper's diagnosability % include 2 fault-free runs per seed; threshold sweep; metric calibration is per-run

- **type:** finding
- **date:** 2026-12-16T23:48-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task F3
- **engine:** 0.7.0

Every diagnosability % in the paper divides by all held-out runs including 2 normal runs per seed (always 'no injection window'). Over incidents only: full fidelity 80.0/58.3 (paper 75.0/54.4), SUFFICE+5% 47.8/34.5 (44.8/32.2), Oracle+5% 44.4/31.0 (41.7/28.9). Uniform scale, no ranking changes. Threshold sweep 0.30-0.90: full fidelity and Oracle constant; others change at most ~6 points, mostly 0.9 vs 0.8; the Oct-3 claim that all policies are identical is not supported. METRIC_TRIGGER threshold is per-run (own first 60 s), not the disjoint calibration set as paper 6.3 says. Supervisor's draft numbers all correct (paper denominators).

**Evidence:** research-docs/docs/f3-audit.md; artifacts/results/rebuttal/f3_threshold.csv; suffice/replay/policies.py:456-469
