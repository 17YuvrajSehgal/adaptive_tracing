# 0054 · finding · Controller model reads full-fidelity features, not the sensing tier (paper says otherwise)

- **type:** finding
- **date:** 2026-12-17T14:10-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

The paper states the controller observes only the sensing tier (main.tex lines 346, 361 'It observes only what the sensing tier recorded -- it cannot condition on data it chose not to collect', 443 'using only the sensing tier'). In the code, the tier only changes the byte ledger (replay/core.py cnt_tier/bytes_tier/exits_g_tier) and the retained trace; the model is trained and scored on pack.X, the 373 features built from the FULL trace (model/data.py, run_policies.score_run), for every tier. The default tier S1 records only scheduler tracepoints (groups.py _S1_TP), so most model inputs (syscall counts, durations, outcomes) would not exist live. Affected: every result that depends on SUFFICE's or LMAT's decisions (targeting, comparisons with LMAT and metric baselines, E2, E3, E4, transfer) and the RQ4 conclusion 'sensing tier is a cost knob, not an accuracy knob' (model input never changed with tier). Not affected: Finding 1 (Oracle, scheduled sampling), sufficiency, replay, byte ledger, periodic/random/metric baselines. Blocks a faithful live overhead test (E9). Size of the effect unknown without retraining on tier-limited features.

**Evidence:** paper/main.tex:346,361,443; suffice/replay/core.py:145-170,330; suffice/experiments/run_policies.py score_run (pack.X); suffice/extract/groups.py _S1_TP
