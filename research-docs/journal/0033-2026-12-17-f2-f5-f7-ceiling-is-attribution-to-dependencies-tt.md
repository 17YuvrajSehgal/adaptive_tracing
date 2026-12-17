# 0033 · finding · F2/F5/F7: ceiling is attribution to dependencies; TT recall significant but not byte-matched; false alarms give 9-12x more matched rows

- **type:** finding
- **date:** 2026-12-17T01:31-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

F2: full fidelity keeps sign and size in 100% of incidents; all failures are attribution on service-scope faults (SS 27/45 sufficient, TT 4/39); strongest contrast lands on the target's dependency or caller (catalogue-db, rabbitmq, mysql, nacos); 2+5 failures blame the injector proxy toxiproxy (sufficiency attribution not blinded to injectors, unlike the controller). F5: SS SUFFICE vs LMAT indistinguishable (p 0.16-1.0); TOST at +-3 pts diagnosability needs ~850 incident pairs or 57 seeds, targeting 6 seeds; TT recall +10.7 pts paired p=0.003 (70 unique incidents) but SUFFICE 39.3% vs LMAT 34.6% bytes, not matched. F7: 5% sampling costs our controller +1.8/+2.2 pts bytes and moves diagnosability -1.1/+1.2 (within seed SD); false escalations leave 5,406/15,230 matched rows per incident vs 580/1,226 for Oracle+5%; sensing floor 43-46% of SUFFICE bytes on SS.

**Evidence:** research-docs/docs/f2-f5-f7-facts.md; artifacts/results/rebuttal/f2_ceiling.csv, f5_tost.csv, f7_sampling.csv
