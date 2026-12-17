# 0035 · finding · Preliminary (SS s0-s1, TT s0): fix helps Oracle not SUFFICE; scoping buys bytes; false alarms matter; contrast stable in 50%

- **type:** finding
- **date:** 2026-12-17T02:00-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

FIX-SUFF: Oracle+5% SS 45.0->73.3, TT 32.1->50.0; SUFFICE+5% SS 46.7->43.3, TT 32.1->32.1; LMAT/full/periodic unchanged (asserted). E2: host-wide variant of the same SUFFICE escalations costs +17.4 (SS) / +14.2 (TT) pts bytes, gives +9.4 / +12.8 pts recall and +8.4 / +3.6 pts diagnosability; container-targeting only ~2% (most extra bytes are host-wide: L3 lookback flushes and the host-wide rule) - check before claiming 'where'. E3: removing 100% of false alarms at constant recall drops diagnosability 43.3->35.0 (SS) and 28.6->17.9 (TT); with +5% sampling 43.3->38.3 and 32.1->28.6. E6: top contrast stable on held-out 10 s blocks in 50% of incidents; sufficiency with a held-out-checked contrast nearly unchanged; policy order holds. E4 (TT s0): simple detector at the same alpha records 0-5% of fault-free time vs 49-67% for the model; 15.8% bytes vs 37.9; recall 20.0 vs 49.7; diagnosable 14.3 vs 32.1 - not budget-matched. New issue: SUFFICE duty on fault-free runs 47-67% while the paper reports a 0.0096-0.0098 false-escalation (firing) rate; both must be stated.

**Evidence:** artifacts/results/rebuttal/tables/*.csv from suffice/analysis/rebuttal_tables.py on rebuttal-ss-s0, ss-s1, tt-s0, e4-simple-tt-s0
