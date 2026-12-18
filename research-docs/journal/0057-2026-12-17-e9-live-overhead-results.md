# 0057 · decision · E9 live overhead results

- **type:** decision
- **date:** 2026-12-17T15:43-05:00
- **by:** claude
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

Results in artifacts/results/rebuttal/e9/ (runs/e9_summary.csv, e9_runs.csv, analysis.txt, raw vmstat/mpstat/pidstat/load CSVs). Recording alone (paper's S1 tier or the full dataset profile) does not measurably change app latency or throughput on Sock Shop. The live Python summarise+model step is what costs: 1.2-1.6 cores, ~400 MB, one core saturated; with full events it adds +8 ms (+14%) to p95 (p=0.002) and cannot keep up (3.2 s per 1 s of trace), so a keeping-up deployment would need ~3 cores or a faster (C/eBPF) aggregator. Correction: the 1-2% I earlier called 'steal' was iowait (wrong awk column); real steal ~0%, so host use did not visibly disturb the runs. Limits: 4-vCPU nested VM, one app, 50 users, load generator inside the VM, model not recalibrated (CUSUM decisions ignored, escalation off), full_model trace MB/s underestimated because the pipeline lags (use full_rec 8.75 MB/s).
