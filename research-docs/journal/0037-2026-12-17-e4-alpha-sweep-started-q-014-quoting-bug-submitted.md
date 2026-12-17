# 0037 · decision · E4 alpha sweep started (Q-014); quoting bug submitted 3 argument-less jobs, no damage; E5 with 2 SS seeds

- **type:** decision
- **date:** 2026-12-17T02:12-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

E4 at alpha 0.01 finished: SS 3 seeds on the laptop (e4-simple-ss-s*.csv), TT 3 seeds on fir CPU job 11270936 (18m46s). Q-014 answered A: alpha sweep 0.05/0.1/0.2 for budget-matched comparison; SS running on the laptop (e4a<alpha>-simple-ss-s*), TT as fir CPU jobs 11273566/67/68 (35 min each). rebuttal_e4.sbatch now takes alpha as an argument. First TT submission (11273154/56/58) lost the alpha argument through shell quoting; they started before scancel, found all alpha-0.01 runs done and wrote nothing (checked: 390 unique rows per seed, no duplicates); resubmitted via a script file. E5 on SS s0-s1 + TT s0: full-trace accuracy BARO 20%/38%, N-Sigma 67%/23%; on SS (N-Sigma, 20 correct-on-full incidents) RCA top-1 stays correct more often when our metric says insufficient (e.g. LMAT 0.88 vs 0.75, SUFFICE 0.80 vs 0.60): sufficiency is stricter than RCA top-1 survival; TT too few incidents.

**Evidence:** research-docs/RUNLOG.md; artifacts/results/rebuttal/e5_rca_partial.csv; scratch/check_dups.sh output
