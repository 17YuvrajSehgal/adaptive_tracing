# 0019 · finding · Metric-trigger calibration does not work: alpha has no effect, ON 71-76% of fault-free time

- **type:** finding
- **date:** 2026-12-17T00:17-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task F3
- **engine:** 0.7.0

Critic review of F3, verified: on fault-free test runs METRIC_TRIGGER records at L3 71.1% (SS) and 75.7-76.5% (TT) of the time for every alpha from 0.0005 to 0.05. Cause: threshold is the (1-alpha) quantile over ~12 samples (60 s at 5 s steps) of the run's own baseline, so every alpha gives about the max. Paper 6.3 (calibrated on disjoint set, matched false-alarm rate) and the code docstring are not supported. The 1.9-3.1x byte saving over the metric trigger rests on this baseline.

**Evidence:** final-*.csv, policy METRIC_TRIGGER(a=*), family=normal, duty_cycle
