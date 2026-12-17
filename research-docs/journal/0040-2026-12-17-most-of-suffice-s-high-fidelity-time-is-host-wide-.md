# 0040 · finding · Most of SUFFICE's high-fidelity time is host-wide; fault-free duty 38-63% despite 0.0098 firing rate

- **type:** finding
- **date:** 2026-12-17T02:42-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

From the submitted final-*.csv (3 seeds, code-defect excluded). SUFFICE(snap=2s)+base0.05 per incident: escalated windows SS 1467/2438 (host-wide rule 843, lookback 225, per-container L2 ~400 = 27%), TT 1318/2485 (host-wide 531, lookback 345, L2 ~440 = 34%). 'Where' (scoped L2) covers only about a third of escalated time; explains small container-targeting (~2%) and modest E2 effects. Fault-free test runs, share of time at raised fidelity: SUFFICE K=2s SS 38.1 / TT 63.2, +5% 41.2 / 65.0; LMAT 31.8 / 34.8; metric trigger 71.1 / 76.1. The paper's 0.0096-0.0098 is the per-window CUSUM firing rate; linger and lookback turn each firing into seconds of recording. Both must be stated in the response; the duty numbers also explain E3 (false escalations supply the matched healthy data).

**Evidence:** artifacts/results/final-{ss,tt}-s{0,1,2}.csv columns escalated_windows, hostwide_windows, snap_windows, duty_cycle
