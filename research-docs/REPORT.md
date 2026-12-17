# Report: What Should an Adaptive Tracer Optimize? Measuring Diagnostic Sufficiency Under a Byte Budget

Verified findings only. Each section matches a research question or task in `PLAN.md`. Every claim points to its evidence (a file in `suffice/experiments/`, a table, a figure). The paper is written from this file.

## Rebuttal (FSE 2027 #3253)

### F3: audits of paper vs code (G3 approved 2026-12-17)

- **Result:**
  1. Every diagnosability % in the paper divides by all held-out runs, including 2 fault-free runs per seed that are always "not sufficient". Over fault incidents only, every value scales by 32/30 (SS) and 30/28 (TT): full fidelity 75.0 / 54.4 becomes **80.0 / 58.3**; SUFFICE K=2s+5% 44.8 / 32.2 becomes 47.8 / 34.5. Rankings do not change. Recall is unaffected.
  2. The sufficiency code takes each row's fidelity from its window level, so out-of-scope containers in L2 windows (recorded at the skeleton) count as fidelity-matched. This breaks the paper's own matching rule for scoped policies (Oracle, SUFFICE). Submitted Oracle+5% is sufficient on 0 of 45 (SS) and 0 of 39 (TT) service-scope faults. A scratch fix on 15 SS seed-0 service-scope runs gives Oracle+5% 0/15 → 9/15 (= full fidelity), with Oracle alone still 0/15. Full re-scoring is task FIX-SUFF.
  3. The metric trigger is calibrated per run on its own first 60 s (~12 samples), not on the disjoint calibration set as the paper says. Its α has no effect: on fault-free runs it records at L3 71.1% (SS) and 75.7 to 76.5% (TT) of the time for α = 0.0005 to 0.05. Re-run with the stated protocol is task E1.
  4. Threshold sweep 0.30 to 0.90 (rebuilt rule reproduces every stored verdict at 0.80): full fidelity and Oracle are constant; other policies move by up to 7.8 points, mostly between 0.9 and 0.8; the order of means holds.
  5. The supervisor's draft numbers are correct under the paper's denominators; Table 3's "SUFFICE K=2s" row is the +5% variant.
- **Evidence:** `research-docs/docs/f3-audit.md`; `artifacts/results/rebuttal/f3_threshold.csv` from `suffice/analysis/rebuttal_facts/f3_threshold.py`; `scratch/scope_bug_check.py` + `scratch/sufficiency_perslot.py` (throwaway, superseded by FIX-SUFF); `final-{ss,tt}-s{0,1,2}.csv`.
- **What it means:** three errors in the submitted paper must be corrected openly in the response (Q-008, Q-009, Q-010). The first two raise our numbers; the third weakens the 1.9 to 3.1x byte-saving claim until E1 re-runs the baseline. Finding 1's mechanism (Oracle 0% without a matched baseline) holds under every check, and the scope fix makes the 5% repair look stronger.
- **Limits / threats to validity:** the scope-bug size is from 15 runs of one seed on one app; full numbers come from FIX-SUFF. The metric re-run needs Trillium (down). The historical-reference numbers (66.7 / 56.7) are not yet re-checked for the denominator issue.
