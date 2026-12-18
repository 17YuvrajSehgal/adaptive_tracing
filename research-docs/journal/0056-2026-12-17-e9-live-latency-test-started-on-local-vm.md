# 0056 · decision · E9 live latency test started on local VM

- **type:** decision
- **date:** 2026-12-17T14:23-05:00
- **by:** claude
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

Built suffice/live/ (suffice_live.py: LTTng rotation every 1 s, paper's extract_run + build_one + final-ss-s0 model on CPU, conformal+CUSUM, escalation off; e9_overhead.sh: 5 conditions baseline/sensing_rec/sensing_model/full_rec/full_model x 5 repeats, rotated order, 50 users, 100 s; e9_analyse.py). Functional test: 14 Sock Shop containers named; trace 0.48 MB/s (sensing) vs 2.9 MB/s (full); 1-s chunk processing mean 0.76 s / 1.55 s, so the Python pipeline does NOT keep up with full events on this 4-vCPU VM. CUSUM fires a lot (model not recalibrated for VM; irrelevant since escalation is off). Load calibration 50 users: p50 46 ms, p95 81 ms, 52 req/s.
