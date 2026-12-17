# 0049 · finding · E8: transfer result rests on a favourable seed; with 3 seeds targeting is at the no-decision floor

- **type:** finding
- **date:** 2026-12-17T12:07-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

Sock Shop models scored on Train Ticket (all 134 runs), same protocol as final-transfer-s0.csv (seed 0 reproduces the paper exactly except the pre-fix PERIODIC sweep rows). SUFFICE K=0 (the configuration behind the paper's RQ5 numbers), fault incidents: targeting s0 57.7, s1 45.1, s2 45.3 (mean 49.4 +- 7.2) vs no-decision floor 48.4; LMAT 51.2 / 39.7 / 50.0 (47.0 +- 6.3); recall 14.6 / 12.6 / 12.2; bytes 9.7 / 8.4 / 8.0. The paper's RQ5 claim (targeting 57.7% vs floor 48.4%, above LMAT 51.2%) holds for seed 0 only. With 3 seeds, transfer without retraining does not reliably beat the no-decision floor; it is very conservative (~9% bytes, ~13% of fault events). Answers A-W6; RQ5 must be narrowed.

**Evidence:** artifacts/results/rebuttal/tables/e8_transfer_k0.csv, e8_transfer.csv; artifacts/results/rebuttal/fir/rebuttal-transfer-s{1,2}.csv; artifacts/results/final-transfer-s0.csv
