# Supplementary results for the author response (FSE 2027, paper #3253)

DRAFT 2026-12-17. Moves to `rebuttal-supplement/README.md` (task W1). Cells marked *pending* wait for the Train Ticket seeds still running. Every number traces to a CSV in `artifacts/results/rebuttal/` (path under each table). Unless stated otherwise: means over 3 seeds ± std across seeds, code-defect families excluded, **diagnosability over fault incidents only** (see C1).

Reviewer IDs: A, B, C. Q = question for author response, W = weakness, D = detailed comment.

---

## Corrections to the submitted paper

We found these while preparing the requested experiments. We state them first because some answers below depend on them. None reverses a finding; C2 strengthens Finding 1.

**C1. Diagnosability denominators.** Every diagnosability % in the paper divides by all held-out runs, including 2 fault-free runs per seed that can never be diagnosable. Over fault incidents only, every value scales by 32/30 (Sock Shop) and 30/28 (Train Ticket); no ranking changes. Full fidelity is **80.0% / 58.3%**, not 75.0% / 54.4%. Fault-event recall is unaffected.

**C2. Fidelity matching for scoped policies.** The sufficiency code took each row's fidelity from its *window*, but in a scoped (L2) window containers outside the scope are recorded at the sensing tier only. Those containers were compared at mismatched fidelity, against the paper's own rule (§3.2). Corrected, each container is compared at its own recorded fidelity. Effect (Sock Shop, 3 seeds):

| policy | submitted | corrected |
|---|---|---|
| Full fidelity | 80.0 ± 0.0 | 80.0 ± 0.0 |
| Oracle | 0.0 | 0.0 |
| **Oracle + 5% sampling** | 44.4 ± 5.1 | **72.2 ± 3.8** |
| SUFFICE K=2 s + 5% | 47.8 ± 6.9 | 43.3 ± 6.7 |
| LMAT | 50.0 ± 3.3 | 50.0 ± 3.3 (never scopes) |

Train Ticket: *pending* (seed 0: Oracle + 5% 32.1 → 50.0; SUFFICE 32.1 → 32.1). Finding 1 holds and its remedy is stronger: with 5% sampling, Oracle reaches 72.2% of a full-fidelity ceiling of 80.0%. Our controller does not benefit; all of its change is on host-scope faults. *(tables/fixsuff.csv)*

**C3. Metric-trigger calibration.** §6.3 says the metric baseline's threshold comes from the disjoint calibration set. The code calibrates each run on its own first 60 s (~12 samples at 5 s), so α has no effect: on fault-free runs it records at full fidelity 71% (Sock Shop) and 76% (Train Ticket) of the time for every α from 0.0005 to 0.05. *Re-run with the stated protocol: pending (E1, needs the metrics archive on a cluster that was down; see A-Q2).*

**C4. Two quantities called "false escalation".** The paper's 0.0096–0.0098 is the per-window rate at which the CUSUM test fires. Each firing is followed by linger and a lookback flush, so the share of fault-free time actually recorded at raised fidelity is larger:

| policy | Sock Shop | Train Ticket |
|---|---|---|
| SUFFICE K=2 s | 38.1% | 63.2% |
| LMAT | 31.8% | 34.8% |
| metric trigger | 71.1% | 76.1% |

**C5. Smaller items.** The model has five output heads; four form the surprise score (a presence head is trained but not scored). Train Ticket has 20 retained families, not 22 (no `dns_delay`, `queue_backlog`). One stray Sock Shop run (`proof_n_plus_one_r1`) is in the corpus and skipped. Table 3's "SUFFICE K=2s" row is the variant with 5% sampling.

---

## (A-Q1, B-D2) Does diagnostic sufficiency track an independent diagnosis?

*E5 RCA agreement and E6 contrast stability. E5 table: pending final Sock Shop run.*

**E5. Existing RCA methods on full and retained traces.** BARO (FSE 2024) and N-Sigma from RCAEval, applied to the same per-container kernel features (1 s resolution), on service-targeted faults only, candidates = application containers (observability sidecars are never fault targets, §4.1).

[table: correct on full trace; same top-1 on full vs retained; among incidents correct on full: P(correct on retained | sufficient) vs | insufficient; per policy]

What it shows (preliminary, 2 Sock Shop seeds):
1. Metric RCA methods localise poorly on kernel features: on full traces BARO is correct for 20% and N-Sigma for 67% of Sock Shop incidents (our attribution: 60%).
2. On adaptively retained traces RCA reads the recording decision: on Oracle's retained trace N-Sigma is *more* often correct (100%) than on the full trace (67%), because only the target was recorded at full fidelity during the fault. This is the fidelity mismatch of Finding 1 seen through an independent tool, and why sufficiency compares only fidelity-matched data.
3. Where RCA works, its top-1 answer survives retention more often than our criterion predicts (e.g. LMAT: 0.88 if insufficient vs 0.75 if sufficient). Sufficiency is therefore conservative relative to "the same service ranks first"; it requires the effect's size and direction to survive, not only its rank.

**E6. Is the selected contrast stable?** We select the strongest (container, feature) contrast on alternating 10 s blocks of the full trace and test it on the held-out blocks (same sign, ≥ 80% of the size). It holds in 50% of incidents. Re-scoring every policy with a contrast that passed the held-out check leaves every comparison unchanged:

| policy (Sock Shop) | corrected | with held-out-checked contrast |
|---|---|---|
| Full fidelity | 80.0 | 80.0 |
| Oracle + 5% | 72.2 | *final numbers from tables/e6_policies.csv* |
| SUFFICE K=2 s + 5% | 43.3 | 43.3 |
| LMAT | 50.0 | 50.0 |

**Threshold.** Rebuilt from the submitted per-run results, full fidelity and Oracle are identical at every retained-effect threshold from 0.30 to 0.90; other policies move by up to 7.8 points, mostly between 0.9 and 0.8, and their order is unchanged. *(f3_threshold.csv)*

---

## (A-Q2, C-Q1, B-W2, C-D2) Scoping vs kernel sensing

**E2. Same escalations, recorded scoped vs host-wide.** We replay SUFFICE's own decisions twice, changing only the recording scope (same timing, fidelity, lookback, linger, sampling):

| | bytes % | fault-event recall % | diagnosable (corrected) % | targeting % |
|---|---|---|---|---|
| SS scoped (SUFFICE) | *tables/e2_scope.csv* | | | |
| SS host-wide | | | | |
| TT scoped | *pending* | | | |
| TT host-wide | *pending* | | | |

Preliminary (2 SS seeds): scoping saves 17.4 points of bytes, and costs 9.4 points of recall and 8.4 points of diagnosability.

**Where the controller's recording goes.** Of SUFFICE's windows at raised fidelity, per-container (scoped) recording is only 27% (SS) and 34% (TT); the rest is host-wide (the many-containers rule and lookback flushes). "Deciding where" is therefore a real but partial part of the controller; we narrow the claim accordingly.

**E1. Per-container metric-triggered baseline.** *Pending: needs the Prometheus archive (on a cluster that was down). If it cannot run before the deadline, it is the first revision item, together with the corrected global metric baseline (C3).*

---

## (A-Q3, A-W4) Why full fidelity is 80.0% / 58.3% diagnosable

| | Sock Shop | Train Ticket |
|---|---|---|
| sign kept | 100% | 100% |
| ≥ 80% of size kept | 100% | 100% |
| attribution correct | 80.0% | 58.3% |
| host-scope faults sufficient | 45/45 | 45/45 |
| service-scope faults sufficient | 27/45 | 4/39 |

The ceiling is entirely attribution: the strongest single contrast lands on the target's dependency or caller (catalogue-db, rabbitmq, mysql, the configuration registry nacos). The threshold plays no part, and kernel data is not missing. It is a limit of "strongest univariate contrast" as a localiser when faults propagate, weakest on the 49-service application. Relative to this ceiling SUFFICE keeps 60% (SS) and 59% (TT). *(f2_ceiling.csv, f2_blamed_*.csv)*

---

## (A-Q4) Historical reference under different conditions

**E7.** The reference is rebuilt per incident from runs whose workload or intensity *differs* from the incident's:

| app | policy | all runs (paper) | different workload or intensity | different workload only |
|---|---|---|---|---|
| SS | Oracle (= Oracle + 5% = full) | 71.1 ± 1.9 | 74.4 ± 1.9 | 72.2 ± 1.9 |
| TT | Oracle, Oracle + 5% | 60.7 ± 3.6 | 59.5 ± 2.1 | 59.5 ± 2.1 |
| reference size (runs, SS/TT) | | 132 / 104 | 45 / 45 | 18 / 20 |

The repair holds within seed noise with a reference about seven times smaller and from other load conditions. This is a proxy within one corpus, not weeks of software drift. *(e7-*.csv)*

---

## (A-Q6) Sample size to separate SUFFICE from LMAT

Paired by incident (both replay the same incident), each unique incident averaged over seeds:

| app | metric | SUFFICE | LMAT | diff | paired t p | Wilcoxon p |
|---|---|---|---|---|---|---|
| SS | diagnosability | 47.8 | 50.0 | −2.2 | 0.84 | 1.00 |
| SS | targeting | 55.8 | 56.5 | −0.6 | 0.43 | 0.33 |
| TT | fault-event recall | 50.2 | 39.5 | +10.7 | 0.003 | 0.013 |

Equivalence within ±3 points of diagnosability (TOST, α 0.05, power 0.8) would need about 57 seeds or 850 incident pairs; within ±5 points, 21 seeds. Targeting equivalence is within reach (6 seeds at ±3). The Train Ticket recall difference is significant but not at matched cost (39.3% vs 34.6% of bytes). *(f5_tost.csv)*

---

## (B-Q1) What is new beyond comparing problem and non-problem periods?

Comparing problem and non-problem periods is established (Sambasivan et al., NSDI 2011) and is our premise. In that work both periods come from one always-on tracer at a fixed sampling rate (p. 7), so a comparable baseline exists by design; the paper notes its count threshold depends on the sampling rate (p. 4). What we add is the measurement of what happens when the tracer itself decides what to record:

**E3. Fewer false alarms, same fault evidence, less diagnosis.** We replay SUFFICE removing a fraction of its false escalations (episodes that miss the fault window including their lookback), leaving every fault-window decision unchanged:

| removed | 0% | 25% | 50% | 75% | 100% |
|---|---|---|---|---|---|
| SS diagnosable (corrected) | *tables/e3_false_alarms.csv* | | | | |
| SS fault-event recall | constant | | | | |
| TT diagnosable | *pending* | | | | |

Preliminary: removing all false alarms at constant recall lowers diagnosability from 43.3 to 35.0 (SS) and 28.6 to 17.9 (TT seed 0); with 5% sampling the drop is 5.0 and 3.5 points. Together with Oracle (0% → 72.2% with 5% sampling, C2), this shows the effect is not specific to an idealised bound.

---

## (B-Q2) Is the 15M-parameter model needed?

**E4.** The same pipeline (conformal p-values, CUSUM calibration, collective trigger, lookback, linger, 5% sampling) with the model replaced by per-feature robust z-scores (median/MAD from the same fault-free training windows; score = mean of the 10 largest |z|). Swept over α to compare at equal cost:

| Sock Shop | bytes % | recall % | diagnosable % | targeting % |
|---|---|---|---|---|
| 15M model, α 0.01 | 51.9 | 68.2 | 43.3 | 56.4 |
| simple, α 0.01 | 45.8 | 44.3 | 17.8 | 40.7 |
| simple, α 0.05 | 57.1 | 51.5 | 25.6 | 42.7 |
| simple, α 0.1 | 59.8 | 56.3 | 28.9 | 44.2 |

At equal or higher cost the simple detector keeps 12–17 points fewer fault events and 15–18 points lower diagnosability, and its targeting stays at the no-decision level (~44%). Train Ticket: *pending table*. *(tables/e4_simple.csv)*

---

## (C-Q2, B-D3) Model specification and per-family counts

Full specification: `f1-model-and-dataset.md` (to be copied here). Summary: 373 features per (100 ms window, container); 32-window history; cell MLP 373→768→384; 4 axial layers (attention across containers, then causal attention across time), width 384, 8 heads; 14.95M parameters (95% in attention); five linear heads predicting the next window: top-192 event counts (Poisson), 14 event-bucket counts (Poisson), 6×16 duration histograms (multinomial), 71 outcome/scheduler features (Poisson), container presence (Bernoulli, training only). Surprise = sum of the four count/histogram negative log-likelihoods.

Runs: 304 = Sock Shop 170 (134 incidents in 22 families, 25 code-defect runs in 5 families, 10 fault-free, 1 stray) + Train Ticket 134 (124 incidents in 20 families, 10 fault-free). Per-family run and test counts: *f1_family_counts.csv*; per-family results for every policy: *f4_per_family.csv*.

---

## Other concerns

- **(A-D5) 5% sampling on our controller:** +1.8 (SS) and +2.2 (TT) points of bytes, diagnosability −1.1 / +1.2 (within seed SD). False escalations already leave 5,406 / 15,230 fidelity-matched healthy rows per incident, 9 to 12 times more than 5% sampling gives Oracle. Design recommendation: a controller with near-zero false escalations must add scheduled matched sampling. *(f7_sampling.csv)*
- **(A-W7) Sensing floor:** 43–46% of SUFFICE's bytes on Sock Shop, 18–25% on Train Ticket; targeting excludes it by definition (Eq. 2).
- **(A-D6) Per-CPU ring buffer:** the released measurements are per (window, container), not per CPU, so the per-CPU bound cannot be computed from them; the headline K = 2 s is never limited by the buffer.
- **(A-Q5, C-Q3) Live overhead:** not measurable before the deadline; protocol for the revision: same workload with and without L1 tracing + 100 ms aggregation + inference (L2 off), median and p95 latency and throughput, 5 runs each.
- **(C-D1) Presentation:** abstract with one main contribution, SUFFICE introduced in §1, overview figure (what to keep / when to escalate / which container).
- **Attribution leak:** 7 full-fidelity attribution failures blame the fault-injector proxy; the controller is blinded to injectors but the sufficiency attribution is not. Corrected in the revision.
