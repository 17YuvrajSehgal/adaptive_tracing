# 0043 · decision · E1 code ready and tested on synthetic metrics; waiting for the real Prometheus exports (Q-015 = wait)

- **type:** decision
- **date:** 2026-12-17T03:11-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

suffice/analysis/rebuttal_metric.py + rebuttal_e1_run.py: METRIC_TRIGGER(cal) (global max |z|, z and threshold from the fold's calibration runs' fault-free samples, the protocol paper 6.3 states), METRIC_LOCAL(cal) (per-container max |z|, L2 scoped to firing containers, top-6, host-wide L3 on node series or >40% containers), +5% variant, and the submitted per-run METRIC_TRIGGER with an F3(a) reproduction check against final-*.csv. Design fix found in testing: per-container alpha thresholds fired on 32% of fault-free time (multiple testing); now ONE family-wise threshold so any-container firing = alpha, as SUFFICE's CUSUM calibration. Synthetic test (scratch/make_fake_metrics.py): 14/14 container names matched, fault-free duty 4.3% for both calibrated baselines, METRIC_LOCAL container-targeting 0.73 vs 0.04 global. Model-free: runs on the laptop once the exports are copied. User decided (Q-015 C) to wait for E1 before drafting.
