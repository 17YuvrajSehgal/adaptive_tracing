# 0039 · finding · E7: historical reference repair is stable when the reference comes from different load conditions

- **type:** finding
- **date:** 2026-12-17T02:40-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

Model-free (Oracle, Oracle+5%, full fidelity), paper's self criterion, incidents only, 3 seeds. Reference = fold's train+cal fault-free windows: all (paper; SS 132 runs, TT 104) vs only runs with a different (workload, intensity) (45 / 45) vs only a different workload (18 / 20). Oracle: SS 71.1+-1.9 -> 74.4 -> 72.2; TT 60.7+-3.6 -> 59.5 -> 59.5. Full fidelity TT 64.3 -> 60.7. Oracle equals full fidelity on SS under every reference. 'all' reproduces the paper (71.1 incidents = 66.7 paper denominator; 60.7 = 56.7) and matches hist-ss-s0 verdicts 90/90. Scope-aware scoring gives identical historical verdicts. Proxy only: other load conditions in one corpus, not weeks of software drift.

**Evidence:** artifacts/results/rebuttal/e7-{ss,tt}-s{0,1,2}.csv; suffice/analysis/rebuttal_e7_drift.py
