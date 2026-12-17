# 0023 · major-change · Plan v1: fix sufficiency scope bug, recalibrate metric baselines, incident-only denominators, run on fir

- **type:** major-change
- **date:** 2026-12-17T00:25-05:00
- **by:** Yuvraj Sehgal
- **stage:** 2 Scope · task F3
- **engine:** 0.7.0

Changes: (1) new task FIX-SUFF: sufficiency_scoped() next to the unchanged sufficiency(); out-of-scope L2 rows count as L1, fault-period fidelity per container; both verdicts for every policy; new experiments use the fixed metric. (2) E1 widened: METRIC_LOCAL and the global METRIC_TRIGGER both recalibrated on the pooled disjoint fault-free calibration runs (the protocol the paper states), false-alarm rate checked against alpha; submitted per-run METRIC_TRIGGER kept as a row; F3(a) one-run recompute moved into E1; needs Trillium, fallback = disclosure. (3) All tasks report incident-only diagnosability plus a paper-comparable column. (4) T-RUN on fir with packs rebuilt from Zenodo npz; consistency check exact for model-free rows, differences reported for model-scored rows.

**Why:** F3 audit and its Critic review found: denominators include 2 fault-free runs per seed (Q-008); the sufficiency code counts out-of-scope L2 rows as matched, so Oracle+5% scores 0% on every service-scope fault (scratch fix: 0/15 -> 9/15) (Q-009); the metric trigger's alpha has no effect, ON 71-76% of fault-free time (Q-010); Trillium down.

**Options rejected:** Keep the submitted metric and baseline, disclose only (rejected by the user in Q-009/Q-010); wait for Trillium (rejected: deadline Dec 18 AOE)
