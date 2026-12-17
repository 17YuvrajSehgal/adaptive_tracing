# 0032 · decision · E5 RCA setup: BARO + N-Sigma (not epsilon-Diagnosis); leak through recording scope

- **type:** decision
- **date:** 2026-12-17T01:07-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

suffice/analysis/rebuttal_rca.py runs RCAEval 1.12.3 BARO and N-Sigma on the per-container 1 s kernel feature tables dumped by the driver for service-scope incidents (full trace vs each policy's retained trace), injector containers and __host__ excluded, RCAEval standard preprocessing (dataset name set). epsilon-Diagnosis dropped: RCAEval's version tests every column pair (~2,900 columns -> ~4M pairs x 200 bootstraps per incident), infeasible; N-Sigma is the second, simpler RCAEval baseline (Q-005 default changed, user to confirm). Runs on the laptop (scratch/rca-venv: rcaeval 1.12.3, numpy 2.5.5, pandas 3.1.2, scikit-learn 1.10.0), no cluster install. Local test on 2 SS runs: on Oracle's retained trace N-Sigma blames the target although our metric says insufficient, because the target is the only container recorded at full fidelity during the fault: RCA reads the answer from the recording scope. So E5's main agreement test is reported on host-wide policies (ALWAYS_L3, LMAT, PERIODIC, SUFFICE-HOST); scoped policies reported separately with this leak named.

**Evidence:** scratch/rca-test/e5.csv (2 SS seed-0 runs x 3 model-free policies)
