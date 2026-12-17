# 0010 · decision · Final rebuttal plan: supervisor's experiments added, completeness over length

- **type:** decision
- **date:** 2026-12-16T23:37-05:00
- **by:** Yuvraj Sehgal
- **stage:** 1 Plan
- **engine:** 0.7.0

PLAN.md rewritten from mahsa-doc.txt (supervisor's suggested experiments and draft answers for B and C; red = B, green = C, white = supervisor) plus Reviewer A. Every reviewer comment now has an id (A/B/C-Q/W/D), and is answered by a New experiment, a Fact from existing data, or a Commit. New experiments: E1 METRIC_LOCAL, E2 scope ablation, E3 false-alarm suppression (0-100%), E4 simple per-feature detector, E5 RCA agreement (service-targeted faults, correct-on-full conditional test, kappa), E6 held-out-block contrast stability, E7 drift proxy, E8 transfer seeds, E9 live overhead (if host), E10 per-CPU buffer bound (if data). One --rebuttal driver pass, 8 H100 jobs (~20 GPU-h estimate).

**Why:** User: no word limit while drafting; make the response as strong and complete as possible; a major revision is a good outcome.

**Evidence:** Checked against final-*.csv (3 seeds, code_* excluded): supervisor's numbers correct (Oracle+5% 41.7/28.9 at +2.4/+2.6 pp; SUFFICE recall 67.6/50.2). New fact for A-D5: sampling costs our controller +1.8/+2.1 pp bytes, sufficiency 45.8->44.8 (SS), 31.1->32.2 (TT).
