# 0051 · decision · W3 number check: 7 errors and several overstatements fixed; draft v2

- **type:** decision
- **date:** 2026-12-17T13:12-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

Critic (independent, read-only) traced every number in rebuttal.md. Re-derived and confirmed: (1) C3 re-tested the 1.9-3.1x claim on the wrong configuration; the claim is K=0 vs the metric trigger (reproduced 1.88x / 3.02x); vs the corrected trigger K=0 is 1.02x (SS) and 1.71x (TT), diagnosable 36.7 vs 22.2 and 29.8 vs 27.4. (2) 'false escalations give 9-12x more matched data' came from the buggy metric; corrected rows: SUFFICE (no sampling) 6141 vs Oracle+5% 5217 (SS), 17650 vs 10934 (TT). (3) C4 duty now for the +5% variant (41/65). (4) matched-budget B-W2 compares SNAP(10s) without sampling to HOST with sampling: 1-5 pts more bytes, buffer limits K=10s 0.8-0.9 per run; downgraded to weak support and 'where' claim removed. (5) 'quieter at same alpha' wrong on SS -> 'spends fewer bytes'. (6) container targeting 0.6-2.2%. (7) A-Q4 numbers belong to the different-workload reference (18-20 runs); diff_cond 74.4/59.5 added. Overstatements fixed: 'conservative criterion' removed (kappa -0.45..-0.09: verdict does not predict RCA survival; sufficiency stays an unvalidated proxy); host-scope 45/45 passes by construction; 7 attribution failures blame the injector proxy; paper-printed values shown next to corrected ones; one definition of 'our controller'; E3 paired tests added (SS p=0.028, TT p=0.010); Holm correction for A-Q6 (TT recall 0.017, diag 0.07); per-family result described as mixed; D6 now backed by 0 truncations at K=2s; corrected metric baseline fragility and missing metric exports disclosed.

**Evidence:** research-docs/docs/rebuttal.md v2; Critic report; recomputation in this session
