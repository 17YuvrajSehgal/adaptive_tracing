# 0021 · question · Q-010 answered: A: re-run global and per-container metric baselines with...

- **type:** question
- **date:** 2026-12-17T00:22-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task F3
- **engine:** 0.7.0

**Question (Q-010, blocking):** How do we handle the metric trigger whose alpha has no effect (records 71-76% of fault-free time)?

**Answer:** A: re-run global and per-container metric baselines with the paper's stated protocol (pooled disjoint fault-free calibration runs, check false-alarm rate near alpha), report both versions; needs Trillium; fall back to B (disclose) if Trillium stays down.

Asked by claude on 2026-12-17T00:18. Answered by Yuvraj Sehgal on 2026-12-17T00:22.
