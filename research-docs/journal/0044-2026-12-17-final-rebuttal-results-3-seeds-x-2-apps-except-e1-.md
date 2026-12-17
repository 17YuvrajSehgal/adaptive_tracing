# 0044 · finding · Final rebuttal results (3 seeds x 2 apps) except E1 and E8

- **type:** finding
- **date:** 2026-12-17T03:28-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

FIX-SUFF (incidents only, fixed metric): Oracle+5% SS 44.4->72.2, TT 31.0->48.8; SUFFICE+5% SS 47.8->43.3, TT 34.5->35.7; LMAT SS 50.0, TT 27.4->26.2 (1 of 186 non-scoping rows differs: per-container majority-level rule, tt_error_storm_aggressive_burst_r2 s1, reported). E2 scope ablation: host-wide variant of SUFFICE's own escalations SS bytes 51.2->67.1, recall 67.6->76.8, diag 43.3->53.3, targeting 55.8->50.2; TT bytes 39.3->57.8, recall 50.2->67.9, diag 35.7->36.9; container targeting ~2%/0.6%. E3 (no sampling): removing 100% of false alarms at constant recall SS 43.3->36.7, TT 35.7->21.4; with +5% SS 43.3->38.9, TT 35.7->28.6. E6: top contrast stable on held-out blocks SS 50.0%, TT 45.2%; re-scoring with the checked contrast keeps every ordering (SS SUFFICE 43.3->41.1, LMAT 50.0->48.9; TT SUFFICE 35.7->32.1, LMAT 26.2->22.6). E4 matched cost: SS simple a=0.05 57.1% bytes recall 51.5 diag 25.6 vs model 51.2/67.6/43.3; TT simple a=0.1 40.3% bytes recall 41.3 diag 20.2 targeting 46.2 vs model 39.3/50.2/35.7/53.4. E5: RCA correct on full traces SS BARO 20% N-Sigma 67%, TT BARO 33% N-Sigma 36% (39 incidents); sufficiency stricter than RCA top-1 survival. E7: historical repair stable under other load conditions.

**Evidence:** artifacts/results/rebuttal/tables/*.csv (fixsuff, e2_scope, e3_false_alarms, e6_*, e4_simple, e4_alpha_sweep); e5_rca_{ss,tt}*.csv; e7-*.csv; scratch/tables-final.log
