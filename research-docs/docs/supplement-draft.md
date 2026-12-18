# Supplementary results for the author response (FSE 2027, paper #3253)

DRAFT v2 (final numbers), 2026-12-17. Moves to `rebuttal-supplement/README.md` with its CSVs and scripts (task W1). Must stay anonymous: no names, institutions, cluster or user names.

**How to read this.** All results use the paper's corpus, replay simulator, folds, calibration and the same three seeds. Unless a table says otherwise: means over the 3 seeds ± standard deviation across seeds; code-defect families excluded (as in the paper); **diagnosability over fault incidents only** (see C1); "our controller" = SUFFICE with 2 s lookback and 5% scheduled sampling (the paper's Table 3 row). The replay of every policy the paper reports reproduces the submitted results exactly before anything new is computed (see "Reproduction checks"). Each section names the CSV and script behind it.

Reviewer IDs: A, B, C; Q = question for the author response, W = weakness, D = detailed comment.

---

## Reproduction checks

| check | result |
|---|---|
| replay of the submitted policies (all rows for SUFFICE, LMAT, Oracle, full fidelity, sampling baselines) | identical to the submitted results on every compared row; CUSUM calibration bound identical (e.g. 5.27 / 8.63) |
| submitted metric-triggered baseline, recomputed from the per-run metric exports | identical on 201 of 201 held-out runs (3 seeds, both applications) |
| submitted historical-reference analysis | identical verdicts on all compared incidents |
| transfer, seed 0 | identical to the submitted transfer results (except three periodic-sampling sweep points computed before a later fix to that policy) |

---

## Corrections to the submitted paper

**C1. Diagnosability denominators.** The paper's percentages included 2 fault-free runs per seed, which can never be diagnosable. Over fault incidents only, each value scales by 32/30 (Sock Shop) and 30/28 (Train Ticket); no ranking changes.

**C2. Fidelity matching for scoped policies.** For policies recording only some containers, containers outside the scope were compared at mismatched fidelity. Corrected: each container is compared at the fidelity of its own fault-period rows.

*Table C2. Diagnosable incidents (%), submitted vs corrected rule. Paper-printed value (all held-out runs) in brackets.*

| policy | Sock Shop submitted | Sock Shop corrected | Train Ticket submitted | Train Ticket corrected |
|---|---|---|---|---|
| Full fidelity | 80.0 ± 0.0 (75.0) | 80.0 ± 0.0 | 58.3 ± 4.1 (54.4) | 58.3 ± 4.1 |
| Oracle | 0.0 | 0.0 | 0.0 | 0.0 |
| Oracle + 5% sampling | 44.4 ± 5.1 (41.7) | **72.2 ± 3.8** | 31.0 ± 2.1 (28.9) | **48.8 ± 2.1** |
| our controller | 47.8 ± 6.9 (44.8) | 43.3 ± 6.7 | 34.5 ± 7.4 (32.2) | 35.7 ± 9.4 |
| our controller, no lookback (K = 0) | 38.9 ± 6.9 | 36.7 ± 8.8 | 28.6 ± 3.6 | 29.8 ± 2.1 |
| LMAT | 50.0 ± 3.3 (46.9) | 50.0 ± 3.3 | 27.4 ± 2.1 (25.6) | 26.2 ± 4.1 |
| Periodic 25% | 5.6 ± 3.8 | 5.6 ± 3.8 | 10.7 ± 3.6 | 10.7 ± 3.6 |

Policies that never scope (full fidelity, periodic, random, LMAT) are unchanged except one LMAT incident on Train Ticket (seed 1), whose key container was present for only part of the fault period. *Files: `tables/fixsuff.csv`; script `analysis/rebuttal_tables.py`; rule in `analysis/sufficiency.py` (`sufficiency_scoped`).*

**C3. Metric-trigger calibration.** The paper (§6.3) describes calibration on the disjoint fault-free calibration runs; the submitted code calibrated each run on its own first 60 s, so α had no effect (71% / 76% of fault-free time recorded at full fidelity for every α). Re-run with the described protocol in A-Q2. The paper's "1.9–3.1× fewer bytes" compares our controller without lookback (K = 0) with the submitted trigger:

*Table C3. K = 0 controller vs metric-triggered escalation (fault incidents).*

| | Sock Shop bytes | Sock Shop diagnosable | Train Ticket bytes | Train Ticket diagnosable |
|---|---|---|---|---|
| our controller, K = 0 | 41.5 | 36.7 | 25.5 | 29.8 |
| metric trigger, as submitted | 78.0 (1.9×) | 34.4 | 77.0 (3.0×) | 14.3 |
| metric trigger, corrected | 42.3 (1.0×) | 22.2 | 43.6 (1.7×) | 27.4 |

*Files: `tables/e1_metric.csv`, `tables/e4_simple.csv` (K = 0 row), `e1-*.csv`.*

**C4. Firing rate vs time at raised fidelity.** The paper's 0.0096–0.0098 is the per-window CUSUM firing rate. Share of fault-free time recorded at raised fidelity (held-out fault-free runs): our controller 41.2% (Sock Shop) / 65.0% (Train Ticket); LMAT 31.8% / 34.8%; metric trigger as submitted 71.1% / 76.1%.

**C5. Transfer.** See A-W6: with 3 seeds, transfer without retraining does not reliably beat the no-decision level.

**C6. Smaller items.** Five output heads, four in the surprise score; Train Ticket has 20 retained families; Table 3's "SUFFICE K=2s" row includes 5% sampling.

---

## (A-Q1) Does diagnostic sufficiency track an independent diagnosis?

> *"How closely does diagnostic sufficiency track engineer judgement? Have you checked any retained traces against human diagnosis?"*

No engineer study yet (revision item). Independent check: two published metric-based root-cause methods from RCAEval, **BARO** (FSE 2024) and **N-Sigma**, run on the same per-container kernel features (1 s resolution) of the full trace and of each policy's retained trace; service-targeted faults only; candidates = application containers (unresolved observability sidecars are never fault targets, §4.1; the fault injector is excluded as in §8.1).

*Table A-Q1a. Share of incidents where the method names the injected service (Sock Shop n = 45, Train Ticket n = 39 incident-seed pairs).*

| | BARO SS | N-Sigma SS | BARO TT | N-Sigma TT |
|---|---|---|---|---|
| full trace | 0.22 | 0.64 | 0.33 | 0.36 |
| Oracle, retained | 0.80 | **1.00** | 0.38 | 0.74 |
| Oracle + 5%, retained | 1.00 | 0.98 | 0.33 | 0.87 |
| our controller, retained | 0.31 | 0.49 | 0.26 | 0.31 |
| LMAT, retained | 0.31 | 0.56 | 0.21 | 0.23 |
| periodic 25%, retained | 0.27 | 0.47 | 0.21 | 0.23 |

*Table A-Q1b. Among incidents the method gets right on the full trace: share still right on the retained trace, split by our sufficiency verdict (corrected rule); Cohen's κ between the verdict and "still right". Sock Shop, N-Sigma (29 incidents right on full).*

| retained trace of | n sufficient | right if sufficient | right if insufficient | κ |
|---|---|---|---|---|
| LMAT | 17 | 0.71 | 0.83 | −0.14 |
| our controller | 14 | 0.64 | 0.73 | −0.09 |
| our controller, host-wide (B-W2) | 18 | 0.67 | 1.00 | −0.37 |
| Oracle + 5% | 18 | 1.00 | 1.00 | 0.00 |

Reading: (1) these metric RCA methods localise poorly on kernel features even on full traces; (2) on Oracle's retained trace they are right more often than on the full trace because only the target was recorded at full fidelity during the fault: the method reads the recording decision; (3) our verdict does not predict whether the method's answer survives retention (κ from −0.45 to −0.09 across policies and methods on Sock Shop). Train Ticket has too few incidents where the methods work (13–14) to split further. Conclusion: neither is a reference for the other; sufficiency remains an unvalidated proxy. *Files: `e5_rca_{ss,tt}.csv`, `e5_rca_{ss,tt}_summary.csv`; script `analysis/rebuttal_rca.py` (RCAEval 1.12.3).*

**Contrast stability (also B-D2).** The strongest contrast is selected on alternating 10 s blocks of the full trace and tested on the held-out blocks (same sign, ≥ 80% of the size).

*Table A-Q1c. Stability, and diagnosability re-scored with a held-out-checked contrast.*

| | Sock Shop | Train Ticket |
|---|---|---|
| contrast holds on held-out blocks | 50.0% ± 0.0 | 45.2% ± 5.5 |
| full fidelity: corrected → checked contrast | 80.0 → 80.0 | 58.3 → 58.3 |
| Oracle + 5% | 72.2 → 71.1 | 48.8 → 53.6 |
| our controller | 43.3 → 41.1 | 35.7 → 32.1 |
| LMAT | 50.0 → 48.9 | 26.2 → 22.6 |

Every ordering between policies is unchanged. *Files: `tables/e6_stability.csv`, `tables/e6_policies.csv`.*

**Threshold.** Full fidelity and Oracle are identical at every retained-effect threshold from 0.30 to 0.90; other policies move by up to 7.8 points (mostly between 0.9 and 0.8), with the order of means unchanged. *File: `f3_threshold.csv` (submitted rule).*

---

## (A-Q2, C-Q1) A metric-based controller that localises the service

> *"What happens against a metric-based controller that localises the service before scoping tracing? Does the kernel-sensing advantage survive?"* (A) — *"How does SUFFICE compare against a per-container metric-triggered baseline that escalates L2 tracing only for services with anomalous container metrics?"* (C)

METRIC_LOCAL: per-container cAdvisor series (CPU, memory, network, file system, descriptors, threads; 5 s step), z-scored against the fold's calibration runs; score per container = max |z|; one threshold so that any container fires on α = 0.01 of fault-free calibration samples (as our controller's CUSUM); firing containers escalated to L2 (top 6); host-wide L3 if node series or more than 40% of containers fire; same linger. The corrected global trigger uses the same calibration.

*Table A-Q2. Fault incidents.*

| policy | SS bytes | SS recall | SS diagnosable | SS container targeting | TT bytes | TT recall | TT diagnosable | TT container targeting |
|---|---|---|---|---|---|---|---|---|
| metric trigger, as submitted | 78.0 | 89.8 | 34.4 ± 1.9 | 1.5 | 77.0 | 88.8 | 14.3 ± 0.0 | 0.4 |
| metric trigger, corrected | 42.3 | 49.6 | 22.2 ± 3.8 | 2.6 | 43.6 | 48.0 | 27.4 ± 10.3 | 0.5 |
| METRIC_LOCAL | 21.3 | 22.0 | 10.0 ± 3.3 | 13.4 | 6.0 | 15.6 | 14.3 ± 3.6 | 16.0 |
| METRIC_LOCAL + 5% | 24.2 | 27.6 | 10.0 ± 3.3 | 3.4 | 8.8 | 17.9 | 14.3 ± 3.6 | 9.2 |
| our controller | 51.2 | 67.6 | 43.3 ± 6.7 | 2.2 | 39.3 | 50.2 | 35.7 ± 9.4 | 0.6 |
| LMAT | 54.9 | 67.8 | 50.0 ± 3.3 | 2.2 | 34.6 | 39.5 | 26.2 ± 4.1 | 0.4 |

*Container targeting = share of bytes above the sensing floor that land in the target container during the fault (service-targeted faults).* Not at matched cost. Calibration caveat: on held-out fault-free runs the corrected trigger fires on 0–8% of samples in most runs but on almost all samples in 2 of 6 runs per application (cross-run calibration of a maximum over ~440 series is fragile). Data note: 16 Sock Shop runs of two memory families were later re-collected under the same names; their original metric exports were recovered from the archived originals and verified by timestamp overlap with the kernel trace. *Files: `e1-{ss,tt}-s*.csv`, `tables/e1_metric.csv`; scripts `analysis/rebuttal_metric.py`, `analysis/rebuttal_e1_run.py`.*

---

## (A-Q3, A-W4) Why full fidelity is 80.0% / 58.3% diagnosable

> *"Why is full fidelity only 75.0% / 54.4% diagnosable — is the statistic too strict, or are those incidents undiagnosable from kernel data at all?"*

*Table A-Q3. Full fidelity, 90 (SS) and 84 (TT) incident-seed pairs.*

| | Sock Shop | Train Ticket |
|---|---|---|
| direction kept | 100% | 100% |
| ≥ 80% of size kept | 100% | 100% |
| attribution correct | 80.0% | 58.3% |
| host-scope faults sufficient (attribution not scored) | 45 / 45 | 45 / 45 |
| service-scope faults sufficient | 27 / 45 | 4 / 39 |
| failures: strongest contrast on another application service | 15 | 29 |
| failures: on an unresolved sidecar or the injector proxy | 2 | 5 |
| failures: on the host-level pseudo-container | 1 | 1 |

Most frequent wrong blames: carts → catalogue-db, front-end → carts, queue-master → rabbitmq (SS); ts-travel-service → nacos, mysql ↔ ts-order-service (TT). The threshold plays no part; the limit is single-contrast attribution when faults propagate. *Files: `f2_ceiling.csv`, `f2_blamed_{ss,tt}.csv`; script `analysis/rebuttal_facts.py`.*

---

## (A-Q4) Historical reference under different conditions

> *"How stable is the historical healthy reference under workload or software drift over weeks, rather than across disjoint runs in the same corpus?"*

Historical-reference sufficiency (the measure of §7.1.1, healthy half from the fold's training and calibration runs). For each incident, the reference is rebuilt without runs that share its conditions. Proxy for drift only (other load conditions in one corpus, not weeks of software change).

*Table A-Q4. Diagnosable (%) under the historical reference.*

| app | policy | all runs (paper) | different workload or intensity | different workload only |
|---|---|---|---|---|
| SS | Oracle (= Oracle + 5% = full fidelity) | 71.1 ± 1.9 | 74.4 ± 1.9 | 72.2 ± 1.9 |
| TT | Oracle, Oracle + 5% | 60.7 ± 3.6 | 59.5 ± 2.1 | 59.5 ± 2.1 |
| TT | full fidelity | 64.3 | 60.7 | 60.7 |
| reference size (runs, SS / TT) | | 132 / 104 | 45 / 45 | 18 / 20 |

*Files: `e7-{ss,tt}-s*.csv`; script `analysis/rebuttal_e7_drift.py`.*

---

## (A-Q5, C-Q3) Live overhead on a running application

**Setup.** Different hardware from the corpus: a 4-vCPU, 8 GB KVM guest (Ubuntu 24.04, kernel 6.8, LTTng 2.15.1, Docker 29) on a laptop-class host. Sock Shop with the same 14 services and image versions as the corpus. Load: 50 closed-loop users, think time 0.2–1.0 s, 100 s per run after a 15 s warm-up; the load generator runs in the same guest. Five conditions × five repeats, order rotated every repeat, 20 s cooldown between runs. L2 escalation is off in every condition.

The pipeline is the paper's own code, run live: an LTTng kernel session with the corpus channel settings and contexts, rotated every 1 s; each 1 s chunk goes through the paper's extractor (100 ms windows per container) and feature builder (373 features), then the trained Sock Shop model (seed 0, CPU, 2 threads), conformal p-values and the per-container CUSUM. Each second we sample guest CPU (vmstat, mpstat) and per-process CPU and memory (pidstat). Statistics: the run is the unit; mean ± 95% CI over 5 runs; Welch t-test against no tracing.

| condition | what runs |
|---|---|
| no tracing | application only |
| S1 tracing | the paper's always-on sensing tier S1 (6 scheduler tracepoints), recording only |
| full tracing | the corpus event set (all syscalls; sched, block, net, irq tracepoints), recording only |
| S1 + aggregation + inference | S1 tracing, 100 ms aggregation, model, conformal, CUSUM |
| full + aggregation + inference | the same on the full event set, the features the evaluated model reads |

*Table A-Q5a. Application latency and throughput (mean ± 95% CI over 5 runs).*

| condition | p50 ms | p90 ms | p95 ms | Δ p95 (p) | throughput req/s |
|---|---|---|---|---|---|
| no tracing | 44.1 ± 1.1 | 51.6 ± 1.1 | 57.9 ± 3.3 | | 47.6 ± 1.5 |
| S1 tracing | 40.8 ± 7.9 | 51.5 ± 0.6 | 58.0 ± 4.8 | +0.1% (0.98) | 48.3 ± 0.7 |
| full tracing | 44.3 ± 1.4 | 52.2 ± 1.7 | 59.8 ± 7.4 | +3.2% (0.55) | 48.3 ± 0.5 |
| S1 + aggregation + inference | 44.5 ± 0.5 | 53.2 ± 2.4 | 60.5 ± 5.0 | +4.5% (0.27) | 47.9 ± 0.9 |
| full + aggregation + inference | 44.5 ± 0.8 | 55.6 ± 1.7 | 66.2 ± 3.9 | **+14.3% (0.002)** | 48.1 ± 0.4 |

p90 changes significantly only for full + aggregation + inference (+7.6%, p = 0.001). Per endpoint, p95 of `/catalogue` is 51.3 ms without tracing, 54.8 ms with S1 + inference (p = 0.014) and 58.7 ms with full + inference (p = 0.004); `/cart` 59.1 → 64.2 (p = 0.19) and 70.6 ms (p = 0.013). No request failed in any condition; 1.9–2.2% of orders are declined by the application's payment service in every condition, including no tracing. The p50 of S1 tracing is lower because latency is bimodal (pages under 10 ms and pages near 45 ms) and the median falls between the modes; p90 and p95 are stable.

*Table A-Q5b. Resource cost (mean over 5 runs; "% core" = percent of one CPU).*

| condition | guest CPU busy | busiest core | LTTng daemons, % core | pipeline, % core | pipeline peak RSS | trace MB/s | processing per 1 s chunk (model part) |
|---|---|---|---|---|---|---|---|
| no tracing | 22% | 28% | 1.7 (idle) | – | – | – | – |
| S1 tracing | 19% | 22% | 2.4 | 1.4 | 33 MB | 1.56 | – |
| full tracing | 21% | 24% | 6.1 | 1.4 | 33 MB | 8.75 | – |
| S1 + aggregation + inference | 59% | 97% | 2.4 | 164 | 394 MB | 1.56 | 1.31 s (0.90 s) |
| full + aggregation + inference | 53% | 99% | 7.9 | 124 | 403 MB | 8.75 | 3.21 s (0.86 s) |

LTTng discarded 0 events and lost 0 packets in every run. Guest CPU steal time was 0.0–0.1%, so other activity on the host did not visibly disturb the runs.

**Reading.**
1. Kernel recording alone has no measurable effect on the application: p95 within 3%, throughput unchanged, at 2.4% (S1) and 6.1% (full event set) of one core.
2. The cost is in aggregation and inference, which run in Python. They saturate one core; with the full event set they add 8.3 ms (+14%) to p95. Throughput does not change.
3. This pipeline does not keep up on a 4-vCPU guest: each 1 s of trace takes 1.31 s (S1) or 3.21 s (full) to process (82% and 96% of chunks over 1 s). Model inference is about 0.9 s of each chunk (about 10 forward passes over all containers); extraction is the rest and grows with the event set. A pipeline that keeps up needs more CPU than measured here, a batched model, or a native aggregator; the cost above is that of a pipeline running at full speed while falling behind.
4. p99 and above are not reported: the application itself stalls for about 4 s in some runs without any tracing (48 requests in one no-tracing run), which makes p99 depend on stalls rather than on the condition.

**Limits.** One application, one load level, a small guest, load generator in the same guest; the model was not recalibrated for this host, so CUSUM decisions are not interpreted (escalation is off). *Files: `e9/runs/e9_summary.csv` (per condition, with CI and p-values), `e9/runs/e9_runs.csv` (per run), raw `load_results.csv`, `vmstat.txt`, `mpstat.txt`, `pidstat.txt`, `pipeline/pipeline.csv` per run; scripts `live/suffice_live.py`, `live/e9_overhead.sh`, `live/e9_analyse.py`.*

---

## (A-Q6) Sample size to separate SUFFICE from LMAT

> *"With only three seeds and a null result against LMAT, what sample would distinguish a real difference from equivalence?"*

Paired by incident; each unique incident averaged over the seeds it appears in (71 SS, 70 TT). Corrected sufficiency.

*Table A-Q6a. Our controller vs LMAT.*

| app | measure | ours | LMAT | diff | paired t p | Wilcoxon p |
|---|---|---|---|---|---|---|
| SS | diagnosable | 43.3 | 50.0 | −6.7 | 0.145 | 0.207 |
| SS | targeting | 55.8 | 56.5 | −0.6 | 0.432 | 0.330 |
| SS | fault-event recall | 67.6 | 67.8 | −0.2 | 0.466 | 0.165 |
| TT | diagnosable | 35.7 | 26.2 | +9.5 | 0.015 | 0.016 |
| TT | targeting | 53.4 | 50.7 | +2.6 | 0.242 | 0.431 |
| TT | fault-event recall | 50.2 | 39.5 | +10.7 | 0.003 | 0.013 |

Holm correction over the six tests: TT recall stays significant (0.017), TT diagnosable does not (0.07). TT is not at matched cost (39.3% vs 34.6% of bytes).

*Table A-Q6b. Equivalence test (TOST, α = 0.05 per side, power 0.8, true difference 0), Sock Shop.*

| measure | margin | seeds needed (have 3) | incident pairs needed (have 90) |
|---|---|---|---|
| diagnosable | ±3 pts | 53 | 1,027 |
| diagnosable | ±5 pts | 20 | 370 |
| targeting | ±3 pts | 6 | 180 |
| fault-event recall | ±5 pts | 13 | 154 |

*Files: `f5_tost_fixed.csv`; script `analysis/rebuttal_f5_fixed.py`.*

---

## (A-D4, C-D3, C-D4) Per-family results

Per family, application and policy: test incidents (n), bytes, targeting, recall, diagnosability (submitted and corrected), pooled over the three seeds' test incidents (families have only 3–9). Excluded code-defect families are listed separately. Results are mixed at family level (e.g. targeting on svc_mem_cap: our controller 80.7, LMAT 66.4; on conn_pool_exhaustion: 63.8 vs 73.8). Note: corrected diagnosability is not available for the metric baseline in this table (see A-Q2). *File: `f4_per_family.csv`; script `analysis/rebuttal_f4_families.py`.*

---

## (A-D5, A-W7) Scheduled sampling on our controller; sensing floor

*Table A-D5. Fault incidents.*

| | SS bytes | SS diagnosable (corrected) | SS matched healthy rows | TT bytes | TT diagnosable (corrected) | TT matched healthy rows |
|---|---|---|---|---|---|---|
| our controller, no sampling | 49.4 | 43.3 | 6,141 | 37.1 | 35.7 | 17,650 |
| our controller + 5% | 51.2 | 43.3 | 6,028 | 39.3 | 35.7 | 17,229 |
| Oracle + 5% | 40.6 | 72.2 | 5,217 | 32.3 | 48.8 | 10,934 |

Sensing floor share of our controller's bytes: 43–46% (SS), 18–25% (TT). *Files: `tables/e3_false_alarms.csv`, `f7_sampling.csv`, `rebuttal-*.csv` (`scoped_p1_matched_baseline_rows`).*

---

## (A-D6) Ring buffer

The released measurements are per window and container, not per CPU, so a per-CPU bound cannot be computed from them. Buffer truncations per run: 0 at K = 2 s; 0.80–0.90 at K = 10 s (shared-pool model, an optimistic bound).

---

## (A-W6) Transfer, three seeds

*Table A-W6. Sock Shop models on Train Ticket without retraining, K = 0 (the configuration of the paper's RQ5), fault incidents.*

| | seed 0 (paper) | seed 1 | seed 2 | mean ± sd |
|---|---|---|---|---|
| our controller, targeting % | 57.7 | 45.1 | 45.3 | 49.4 ± 7.2 |
| LMAT, targeting % | 51.2 | 39.7 | 50.0 | 47.0 ± 6.3 |
| no-decision level (periodic) | 48.4 | 48.4 | 48.4 | 48.4 |
| our controller, recall % | 14.6 | 12.6 | 12.2 | 13.1 ± 1.3 |
| our controller, bytes % | 9.7 | 8.4 | 8.0 | 8.7 ± 0.9 |

*Files: `tables/e8_transfer_k0.csv`, `rebuttal-transfer-s{1,2}.csv`.*

---

## (B-Q1) Fewer false alarms, same fault evidence

> *"What is new about the diagnostic-sufficiency finding beyond established baseline comparison, such as Sambasivan et al. (NSDI 2011)?"*

Our controller replayed while removing a fraction of its false escalation episodes (episodes that miss the fault window including their lookback), chosen at random (5 draws per level); every fault-window decision is unchanged (asserted).

*Table B-Q1. Mean over draws and seeds; corrected sufficiency.*

| removed | 0% | 25% | 50% | 75% | 100% |
|---|---|---|---|---|---|
| SS diagnosable, no sampling | 43.3 ± 6.7 | 43.1 | 42.4 | 40.4 | 36.7 ± 8.8 |
| SS diagnosable, + 5% | 43.3 ± 6.7 | 43.3 | 43.3 | 42.0 | 38.9 ± 8.4 |
| SS fault-event recall | constant (64.4 / 67.6) | | | | |
| SS bytes, no sampling | 49.4 | 47.5 | 45.5 | 43.5 | 41.6 |
| TT diagnosable, no sampling | 35.7 ± 12.4 | 35.2 | 33.8 | 31.4 | 21.4 ± 6.2 |
| TT diagnosable, + 5% | 35.7 ± 9.4 | 35.2 | 34.0 | 31.7 | 28.6 ± 3.6 |
| TT fault-event recall | constant (48.5 / 50.2) | | | | |
| TT bytes, no sampling | 37.1 | 34.4 | 31.4 | 28.3 | 25.2 |

0% vs 100% removed, no sampling, paired over unique incidents: SS −6.3 points, p = 0.028 (5 incidents lose their diagnosis, none gain); TT −12.9 points, p = 0.010 (12 lose, 2 gain). *Files: `tables/e3_false_alarms.csv`, `rebuttal-*.csv`; code `analysis/rebuttal_policies.py` (`suppress_false_alarms`).*

---

## (B-Q2) A simple per-feature detector instead of the model

> *"Would a simple per-feature detector with the same CUSUM rule perform as well as the 15M-parameter model?"*

Same 373 features, robust z per feature and container name (median / MAD from the fold's fault-free training windows), score = mean of the 10 largest |z|; conformal p-values, CUSUM calibration, collective trigger, 2 s lookback, linger and 5% sampling unchanged.

*Table B-Q2. Fault incidents; α swept for the simple detector.*

| app | detector | bytes | recall | diagnosable | targeting |
|---|---|---|---|---|---|
| SS | 15M model, α 0.01 | 51.2 | 67.6 | 43.3 | 55.8 |
| SS | simple, α 0.01 | 45.8 | 44.3 | 17.8 | 40.7 |
| SS | simple, α 0.05 | 57.1 | 51.5 | 25.6 | 42.7 |
| SS | simple, α 0.1 | 59.8 | 56.3 | 28.9 | 44.2 |
| SS | simple, α 0.2 | 52.6 | 50.4 | 20.0 | 44.4 |
| TT | 15M model, α 0.01 | 39.3 | 50.2 | 35.7 | 53.4 |
| TT | simple, α 0.01 | 21.5 | 23.4 | 17.9 | 47.6 |
| TT | simple, α 0.05 | 29.7 | 31.9 | 20.2 | 48.3 |
| TT | simple, α 0.1 | 40.3 | 41.3 | 20.2 | 46.2 |
| TT | simple, α 0.2 | 46.8 | 44.3 | 22.6 | 44.8 |

No-decision targeting level: 44.1 (SS), 48.1 (TT). *Files: `tables/e4_alpha_sweep.csv`, `e4*-simple-*.csv`; code `analysis/rebuttal_simple_detector.py`.*

---

## (B-W2, C-D2, C-D3) What recording scope contributes

Our controller's own decisions replayed twice: as decided (selected containers) and with every escalated window widened to the whole host (same timing, fidelity, lookback, linger, sampling; asserted).

*Table B-W2a. Same escalations, scoped vs host-wide.*

| | bytes | recall | diagnosable | targeting | container targeting |
|---|---|---|---|---|---|
| SS scoped | 51.2 ± 3.1 | 67.6 | 43.3 ± 6.7 | 55.8 | 2.2 |
| SS host-wide | 67.1 ± 8.0 | 76.8 | 53.3 ± 5.8 | 50.2 | 1.9 |
| TT scoped | 39.3 ± 3.9 | 50.2 | 35.7 ± 9.4 | 53.4 | 0.6 |
| TT host-wide | 57.8 ± 5.9 | 67.9 | 36.9 ± 5.5 | 53.6 | 0.4 |

*Table B-W2b. Near-equal cost: scoped with a 10 s lookback (no scheduled sampling) vs host-wide (2 s lookback, 5% sampling).*

| | bytes | recall | diagnosable |
|---|---|---|---|
| SS scoped, 10 s lookback | 68.2 | 76.9 | 56.7 ± 12.0 |
| SS host-wide | 67.1 | 76.8 | 53.3 ± 5.8 |
| TT scoped, 10 s lookback | 60.7 | 65.8 | 46.4 ± 3.6 |
| TT host-wide | 57.8 | 67.9 | 36.9 ± 5.5 |

Weak support only: the two differ in more than scope (sampling), and the 10 s lookback is limited by the buffer 0.8–0.9 times per run. Share of our controller's raised-fidelity windows that are per-container: 27% (SS), 34% (TT); the rest are host-wide. *Files: `tables/e2_scope.csv`, `tables/e2_matched_budget.csv`; code `analysis/rebuttal_policies.py` (`widen_scope`).*

---

## (C-Q2, B-D3) Model specification and run counts

| item | value |
|---|---|
| input | 373 features per (100 ms window, container); history 32 windows |
| cell encoder | MLP 373 → 768 → 384, GELU, dropout 0.1 |
| container identity | learned name embedding, dropped with p = 0.15 in training |
| encoder | 4 axial layers: attention across containers (within a window), then causal attention across time (within a container); width 384, 8 heads, FFN 4×, pre-norm |
| parameters | 14,945,654 (Sock Shop); 95% in attention |
| training | AdamW, lr 3e-4, weight decay 0.01, batch 192, 30 epochs, best epoch by validation loss; fault-free windows of training runs only |

| head | predicts | distribution / loss | in surprise |
|---|---|---|---|
| top events | counts of the 192 most frequent event types | Poisson NLL | yes |
| buckets | counts per 14 event buckets | Poisson NLL | yes |
| durations | 6 syscall groups × 16 log-duration bins | multinomial NLL | yes |
| outcomes / scheduler | 71 features (duration mean and count per group, 16 scheduler scalars, 24 syscall outcomes, 19 scheduler states) | Poisson NLL | yes |
| presence | container alive in the next window | Bernoulli, weight 0.1 | no |

Surprise = sum of the four count/histogram NLLs, summed over features; converted to a per-container conformal p-value.

| | Sock Shop | Train Ticket | total |
|---|---|---|---|
| retained fault families / incidents | 22 / 134 | 20 / 124 | 22 distinct / 258 |
| excluded code-defect families / runs | 5 / 25 | 0 / 0 | 25 runs |
| fault-free runs | 10 | 10 | 20 |
| stray run (skipped) | 1 | 0 | 1 |
| total runs | 170 | 134 | **304** |
| test incidents per seed / unique over 3 seeds | 30 / 71 | 28 / 70 | |

Per-family counts with scope and test counts per seed: *`f1_family_counts.csv`; script `analysis/rebuttal_f1_counts.py`.*
