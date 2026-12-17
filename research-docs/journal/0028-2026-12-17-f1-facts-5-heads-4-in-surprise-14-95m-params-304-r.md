# 0028 · finding · F1 facts: 5 heads (4 in surprise), 14.95M params, 304 runs, Train Ticket has 20 families

- **type:** finding
- **date:** 2026-12-17T00:38-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

Frozen model: 373 features, T=32, cell MLP 373-768-384, 4 axial layers (container + causal time), d 384, 8 heads, 14,945,654 params (95% attention). Five heads: top-event counts (192, Poisson), bucket counts (14, Poisson), duration histograms (6x16, multinomial), extra block (71, Poisson), presence (Bernoulli, weight 0.1, NOT in surprise). Surprise = sum of the four count/histogram NLLs. 304 runs = SS 170 (134 incidents, 25 code-defect, 10 fault-free, 1 stray proof_n_plus_one_r1) + TT 134 (124 incidents, 10 fault-free). Train Ticket has 20 retained families (no dns_delay, queue_backlog); paper says 22 without qualification. 71/70 unique test incidents contain no fault-free runs. Zenodo package lacks Prometheus exports.

**Evidence:** research-docs/docs/f1-model-and-dataset.md; artifacts/results/rebuttal/f1_family_counts.csv
