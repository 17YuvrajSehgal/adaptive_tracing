# 0027 · task-done · F3 complete: Audits: metric calibration, threshold invariance, supervisor numbers

- **type:** task-done
- **date:** 2026-12-17T00:26-05:00
- **by:** claude
- **stage:** 3 Execute
- **engine:** 0.7.0

F3 audits done (G3 2026-12-17). Paper's diagnosability % include 2 fault-free runs per seed (full fidelity is 80.0/58.3 over incidents); sufficiency code counts out-of-scope L2 rows as matched (Oracle+5% 0/45 and 0/39 on service faults; scratch fix 0/15 -> 9/15); metric trigger calibrated per run and alpha has no effect (ON 71-76% fault-free); threshold sweep 0.30-0.90 keeps full fidelity and Oracle constant. Evidence: research-docs/docs/f3-audit.md, artifacts/results/rebuttal/f3_threshold.csv.
