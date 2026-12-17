# 0018 · finding · Sufficiency bug: out-of-scope L2 rows counted as fidelity-matched; penalises scoped policies

- **type:** finding
- **date:** 2026-12-17T00:17-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task F3
- **engine:** 0.7.0

suffice/analysis/sufficiency.py:93 takes each row's fidelity from the WINDOW level, but replay (suffice/replay/core.py:346-352) records out-of-scope containers at the skeleton in L2 windows. Out-of-scope containers therefore compare skeleton injection rows with full-fidelity baseline samples, creating large artificial contrasts that win attribution. Affects only scoping policies (ORACLE, SUFFICE). Submitted results: ORACLE+base0.05 sufficient 0.0% on every service-scope fault (SS 0/45, TT 0/39); all of its 41.7/28.9 comes from host-scope faults where attribution is skipped. Scratch check with per-container matched fidelity (scratch/sufficiency_perslot.py, scratch/scope_bug_check.py) on the 15 service-scope SS seed-0 test runs: ORACLE+base0.05 0/15 -> 9/15 (= full fidelity 9/15); ORACLE stays 0/15; ALWAYS_L3 unchanged 9/15.

**Evidence:** scratch/scope_bug_check.py output; final-*.csv grouped by fault_scope
