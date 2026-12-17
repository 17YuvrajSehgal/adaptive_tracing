# 0034 · finding · E5 preliminary (SS seed 0): BARO weak on kernel features; RCA reads the recording scope; sufficiency stricter than RCA top-1 survival

- **type:** finding
- **date:** 2026-12-17T01:51-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

15 service-scope SS seed-0 incidents, application containers only (unresolved observability sidecars excluded, paper 4.1; all-container version also reported), code-defect runs excluded. Correct on FULL trace: BARO 3/15, N-Sigma 10/15 (our attribution on SS service faults: 60%). Oracle retained trace: N-Sigma 100%, BARO 87% correct, higher than on the full trace: the RCA reads which container was recorded (leak through recording scope). Host-wide policies (LMAT, SUFFICE-HOST), N-Sigma, among 10 correct-on-full: P(correct retained | sufficient) 0.83 (n=6) vs | insufficient 1.00 (n=4); PERIODIC never sufficient yet N-Sigma correct 60%. Sufficiency does not predict top-1 RCA survival here (kappa <= 0): it is stricter. Fixes made: code-defect exclusion and app-only candidates added to rebuttal_rca.py. Possible cleaner variant (fidelity-matched RCA) needs per-second recording levels in the dumps, not saved by the running GPU pass. Wait for all seeds before concluding.

**Evidence:** artifacts/results/rebuttal/e5_rca_ss-s0.csv, e5_rca_ss-s0_summary.csv
