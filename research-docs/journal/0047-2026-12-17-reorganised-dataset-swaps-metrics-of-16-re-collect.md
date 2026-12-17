# 0047 · finding · Reorganised dataset swaps metrics of 16 re-collected runs; F3(a) otherwise exact; recovering originals

- **type:** finding
- **date:** 2026-12-17T10:42-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

E1 SS seed 0 with the copied metrics: the submitted per-run METRIC_TRIGGER is reproduced exactly on 33 of 37 runs; the 4 failures are anomaly_mem / svc_mem_cap runs whose catalog entry points to a re-collection (campaign v2-sockshop-recollected, Oct 30) with the same run names: their metric timestamps are ~55 days after the kernel trace (zero overlap). Scan of all 304: 287 overlap; 16 SS memory-family runs plus tt_anomaly_net_aggressive_steady_r1 (106 s overlap, original campaign) do not. Some re-collected runs were gzip-compressed (16 dirs, unpacked locally). The September originals are in archives/sockshop/{anomaly_mem,svc_mem_cap}.tar.gz (Sep 6); extracting only their metrics. Separate issue: the calibrated global metric trigger fired on 0% of samples in one held-out fault-free run and 100% in the other (seed 0 has only 2): cross-run calibration of a max over ~440 series is fragile; to be assessed on all seeds.

**Evidence:** artifacts/results/rebuttal/e1-ss-s0.csv; scratch/metrics_mismatch.txt; Trillium archives/INVENTORY-v2-20260921.csv
