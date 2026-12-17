# 0046 · finding · Prometheus exports found on Trillium (dataset reorganised); copying all paper metrics to the laptop

- **type:** finding
- **date:** 2026-12-17T10:15-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

Trillium back. The driver's old path /scratch/yuvraj17/stratatrace/data/stratatrace-v2 no longer exists: the dataset was reorganised under /scratch/yuvraj17/stratatrace/dataset (runs/<category>/<family>/<app>/<new_id>/metrics, reference/<app>/... for fault-free runs). catalog/runs.csv maps old_path stratatrace-v2/<app>/<recipe>/<run_id> to the new path; all 304 paper runs map and all have metrics/ (~4.4 GB; the 13 series E1 uses = 357 MB, 208 series files absent across runs, skipped as the original loader did). provenance/v2-*-prometheus hold whole TSDB snapshots, not per-run exports. Per the user ('copy everything you need for this paper to this laptop'), catalog/, all 304 metrics/ folders and the path map are being tar-streamed to artifacts/metrics/raw (gitignored). rebuttal_e1_run.py gained --metrics-map to read the reorganised layout instead of duplicating files. Exploration scripts in scratch/.

**Evidence:** Trillium catalog/runs.csv; /c/Users/17yuv/metrics_map.tsv (304 rows, all ok=1); scratch/trillium_*.sh outputs
