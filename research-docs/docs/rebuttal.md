# Author response, FSE 2027 paper #3253 — full draft

DRAFT v2, 2026-12-17 (after the W3 number check). No word limit yet; the 1000-word HotCRP version is cut from this. Sources: `artifacts/results/rebuttal/` (tables, CSVs), the submitted results `artifacts/results/final-*.csv`, and the paper. `[S: x]` = section of the anonymous supplement. `[LINK]` = anonymous supplement URL (Q-006).

Conventions in this response: means over three seeds; diagnosability is over fault incidents only (C1), with the paper's printed value given where it differs; "our controller" is the configuration of Table 3, SUFFICE with 2 s lookback and 5% scheduled sampling, unless another variant is named.

---

We thank the reviewers for careful and constructive reviews. To answer the questions, we ran the experiments the reviewers asked for on the same corpus, replay simulator, folds, calibration and three seeds as the paper. Full tables, scripts and per-run results are in an anonymous supplement: [LINK]. Every new number below is labelled with the question that asked for it.

## Corrections we found while preparing this response

Re-running everything exposed errors in the submitted paper. We report them first. None reverses the main finding; C2 strengthens it; C3 and C5 narrow two claims. [S: Corrections]

**C1. Denominators.** The paper's diagnosability percentages also counted two fault-free runs per seed, which can never be diagnosable. Over fault incidents only, every value rises by the same factor (32/30 on Sock Shop, 30/28 on Train Ticket) and no ranking changes. Full fidelity is 80.0% and 58.3%, not 75.0% and 54.4%.

**C2. Fidelity matching for scoped policies.** For policies that record only some containers (Oracle and our controller), the code compared containers outside the recording scope at mismatched fidelity, against the paper's own rule (§3.2). Corrected (incidents only; the paper's printed value in brackets):

| | Sock Shop: submitted → corrected | Train Ticket: submitted → corrected |
|---|---|---|
| Oracle + 5% sampling | 44.4 (41.7) → **72.2** | 31.0 (28.9) → **48.8** |
| Oracle | 0.0 → 0.0 | 0.0 → 0.0 |
| our controller | 47.8 (44.8) → 43.3 | 34.5 (32.2) → 35.7 |
| LMAT | 50.0 (46.9) → 50.0 | 27.4 (25.6) → 26.2 |
| full fidelity | 80.0 (75.0) → 80.0 | 58.3 (54.4) → 58.3 |

LMAT does not scope; its one change on Train Ticket comes from a single incident where the corrected rule compares each container at the fidelity of most of its own fault-period rows. Finding 1 holds, and its remedy is stronger than the paper reported: with 5% scheduled sampling, Oracle reaches 72.2% of an 80.0% ceiling.

**C3. Metric-trigger calibration, and the "1.9 to 3.1 times" claim.** §6.3 says the metric baseline is calibrated on the disjoint fault-free calibration runs. The code calibrated each run on its own first 60 s (about 12 samples), so α had no effect and the trigger recorded 71–76% of fault-free time. We re-ran it with the protocol §6.3 describes (A-Q2). The paper's claim compares our controller without lookback (K = 0) with this baseline: 1.9× (Sock Shop) and 3.0× (Train Ticket) fewer bytes, which we reproduce. Against the corrected baseline, K = 0 spends about the same on Sock Shop (41.5% vs 42.3% of bytes) and 1.7× less on Train Ticket (25.5% vs 43.6%), while leaving more incidents diagnosable (36.7% vs 22.2%; 29.8% vs 27.4%). We will replace the claim with these numbers. Two caveats: the corrected baseline is itself fragile (calibrated on other runs, it fires on almost every sample of 2 of the 6 held-out fault-free runs per application), and the per-run metric exports are not in the submitted package; we will add them.

**C4. Two meanings of "false escalation".** The 0.0096–0.0098 the paper reports is the per-window rate at which the CUSUM test fires. Each firing is followed by a lookback and a linger, so the share of fault-free time recorded at raised fidelity is larger: 41% (Sock Shop) and 65% (Train Ticket) for our controller, 32% and 35% for LMAT. We will report both quantities.

**C5. Transfer (RQ5) rested on one favourable seed.** With the two additional seeds Reviewer A asked for, targeting on the unseen application (K = 0, as in the paper) is 57.7%, 45.1% and 45.3% (mean 49.4%), against a no-decision level of 48.4%; LMAT gives 51.2%, 39.7%, 50.0%. Transfer without retraining therefore does not reliably beat the no-decision level; we will narrow RQ5 to say so.

**C6. Smaller items.** The model has five output heads; four form the surprise score (a fifth, container presence, is trained but not scored). Train Ticket has 20 retained families, not 22. Table 3's "SUFFICE K=2s" row is the variant with 5% sampling.

---

## Reviewer A

**A-Q1. Does sufficiency track engineer judgement?** We have not run a study with engineers; it is the first item of our revision plan. As an independent check we ran two published root-cause methods from RCAEval (BARO, FSE 2024, and N-Sigma) on the same service-targeted incidents, on full and retained traces [S: A-Q1]. The result does not validate our criterion, and we report it as such:
1. These metric RCA methods localise poorly on kernel features even on full traces: BARO names the injected service in 22% (Sock Shop) and 33% (Train Ticket) of incidents, N-Sigma in 64% and 36%.
2. On adaptively retained traces they can be right for the wrong reason. On Oracle's retained trace N-Sigma is correct in 100% of Sock Shop incidents, more than on the full trace (64%), because the target is the only container recorded at full fidelity during the fault: the tool reads the recording decision, not the fault. This is the fidelity mismatch of Finding 1 seen through an independent tool.
3. Our verdict does not predict whether the RCA tool's answer survives retention (Cohen's κ between −0.45 and −0.09 on Sock Shop; e.g. LMAT with N-Sigma: correct in 83% of incidents our criterion calls insufficient and 71% of those it calls sufficient, on small numbers). Train Ticket has too few incidents where the tools work to say more.

So existing RCA tools cannot serve as a reference on kernel traces, and our criterion remains an unvalidated proxy. We will say exactly this, soften the claims that rest on it, and run the expert study.

**A-Q2. A metric controller that localises the service first.** We added METRIC_LOCAL: per-container cAdvisor metrics, calibrated like our controller (one threshold so that any container fires on α of fault-free samples), escalating full tracing only for the firing containers, host-wide when node metrics or many containers fire [S: A-Q2]. Our data path reproduces the submitted metric trigger exactly on all 201 held-out runs.

| (fault incidents) | Sock Shop bytes / recall / diagnosable | Train Ticket bytes / recall / diagnosable |
|---|---|---|
| METRIC_LOCAL | 21.3 / 22.0 / 10.0 | 6.0 / 15.6 / 14.3 |
| metric trigger, corrected (C3) | 42.3 / 49.6 / 22.2 | 43.6 / 48.0 / 27.4 |
| our controller | 51.2 / 67.6 / 43.3 | 39.3 / 50.2 / 35.7 |
| LMAT | 54.9 / 67.8 / 50.0 | 34.6 / 39.5 / 26.2 |

METRIC_LOCAL does aim at containers (13–16% of its extra bytes land on the target container, against 0.6–2.2% for our controller and LMAT), but it misses most faults: it keeps 16–22% of fault events and leaves 10–14% of incidents diagnosable, against 50–68% and 36–43% for our controller. This comparison is not at matched cost. On the second half of the question, see B-W2: scoping saves bytes, and the evidence that it helps at equal cost is only partial. We will attribute the advantage over metric escalation to kernel sensing finding the faults, and present scoping separately.

**A-Q3. Why is full fidelity only 80.0% / 58.3% diagnosable (C1)?** At full fidelity the direction and size of the strongest contrast are kept in 100% of incidents, so the 80% threshold plays no part (the value is identical at every threshold from 0.30 to 0.90). The failures are all attribution, and attribution is only scored for service-targeted faults: host-scope faults pass by construction (45/45 on both applications), while service-scope faults pass 27/45 on Sock Shop and 4/39 on Train Ticket [S: A-Q3]. In most failures the strongest contrast lands on the target's dependency or caller (e.g. catalogue-db, rabbitmq, mysql, the configuration registry nacos); in 7 it lands on the fault injector's proxy, a leak of the kind §8.1 describes, which we will remove. So the limit is "the single strongest contrast names the faulty service" as a localiser when faults propagate, weakest on the 49-service application, not missing kernel data. Relative to this ceiling our controller keeps about 54% (Sock Shop) and 61% (Train Ticket).

**A-Q4. Is the historical reference stable under drift?** We cannot measure weeks of software drift with this corpus. As a proxy, we rebuilt the reference for each incident only from runs with a different workload pattern (steady vs burst) [S: A-Q4]. Historical-reference sufficiency of Oracle (the measure of §7.1.1, where full fidelity scores the same) changes from 71.1% to 72.2% on Sock Shop and from 60.7% to 59.5% on Train Ticket, within seed noise, although the reference shrinks to 18–20 runs. Restricting instead to runs with a different workload *or* intensity (45 runs) gives 74.4% and 59.5%.

**A-Q5. Live overhead.** We measured it on different hardware, live: Sock Shop (same 14 services and images as the corpus) in a 4-vCPU, 8 GB VM, 50 closed-loop users, 100 s per run, five conditions × five runs in rotated order, L2 off [S: A-Q5]. The pipeline is the paper's own code run online: LTTng rotated every 1 s, the paper's extractor into 100 ms windows, the trained model on CPU, conformal p-values and CUSUM. Mean over 5 runs; p-values are Welch tests against no tracing, with the run as the unit:

| | p50 ms | p95 ms | throughput req/s | CPU of tracing / pipeline |
|---|---|---|---|---|
| no tracing | 44.1 | 57.9 | 47.6 | |
| S1 tracing (always-on tier) | 40.8 | 58.0 (+0.1%) | 48.3 | 2.4% of a core |
| full event set, tracing | 44.3 | 59.8 (+3.2%, p = 0.55) | 48.3 | 6.1% of a core |
| S1 + 100 ms aggregation + inference | 44.5 | 60.5 (+4.5%, p = 0.27) | 47.9 | 1.6 cores, 394 MB |
| full event set + aggregation + inference | 44.5 | 66.2 (+14.3%, p = 0.002) | 48.1 | 1.2 cores, 403 MB |

Kernel recording alone has no measurable effect (0 events discarded). The cost is in our Python aggregation and inference: they saturate one core and, on the full event set, add 8 ms to p95; throughput does not change and no request failed. This prototype does not keep up on 4 vCPUs (1.3 s of processing per 1 s of trace with S1, 3.2 s with the full event set), so a deployment that keeps up needs more CPU or a native aggregator; we report the measured cost as such. We do not report p99: the application stalls for about 4 s in some runs even without tracing. Limits: one application, one load level, a small VM. *[Author note: the last row is the event set the evaluated model reads; its wording depends on how we disclose that (see journal 0054).]*

**A-Q6. What sample would separate SUFFICE from LMAT?** Both replay the same incidents, so we used paired tests over unique incidents [S: A-Q6]. On Sock Shop no measure differs significantly (diagnosability 43.3% vs 50.0%, paired p = 0.15; targeting and recall p ≥ 0.43). An equivalence test (TOST, α = 0.05, power 0.8) within ±3 points of diagnosability would need about 53 seeds or 1,000 incident pairs; within ±5 points, about 20 seeds. Diagnosability is binary per incident, so its variance is high; targeting equivalence is within reach (6 seeds at ±3 points). On Train Ticket our controller is ahead on fault-event recall (50.2% vs 39.5%, p = 0.003, 0.017 after Holm correction over the six tests) and on diagnosability (35.7% vs 26.2%, p = 0.015, 0.07 after correction), but at 4.7 points more bytes, so we do not claim superiority from it. The matched-budget result remains a tie.

**Other points.**
- *(D4) Per-family results:* a per-family table for every policy, both applications, with test counts, is in the supplement [S: A-D4] and will go into the appendix. It is mixed at family level (e.g. our controller leads on svc_mem_cap, 80.7% vs 66.4% targeting, and LMAT leads on conn_pool_exhaustion, 73.8% vs 63.8%), and family samples are small (3–9 test incidents).
- *(D5) Cost of 5% sampling on our controller:* +1.8 (Sock Shop) and +2.2 (Train Ticket) points of bytes, with no change in diagnosability beyond seed noise. Without sampling, our controller already keeps a similar amount of fidelity-matched healthy data as Oracle with 5% sampling (6,141 vs 5,217 rows per incident on Sock Shop; 17,650 vs 10,934 on Train Ticket). We tested the reviewer's reading directly (B-Q1): removing its false escalations lowers diagnosability. Design recommendation for the revision: a controller with few false escalations must add scheduled matched-fidelity sampling.
- *(D6) Ring buffer:* the released measurements are per window and container, not per CPU, so the per-CPU bound cannot be computed from them. At K = 2 s the buffer limit never binds in our replay (0 truncations); at K = 10 s it binds on 0.8–0.9 escalations per run, and the per-CPU effect would make that worse. We will state the bias.
- *(W6) Transfer:* see C5. *(W7) Sensing floor:* agreed; it is 43–46% of our controller's bytes on Sock Shop. Targeting (Eq. 2) excludes it, and RQ4 shows the tier is a cost knob.

---

## Reviewer B

**B-Q1. What is new beyond comparing problem and non-problem periods (Sambasivan et al., NSDI 2011)?** We agree that comparing problematic and healthy executions is established; it is the premise of our paper, and we will cite Spectroscope. In Spectroscope both periods come from one always-on tracer at one fixed sampling rate, so a comparable baseline exists by design; the paper notes that its threshold depends on the sampling rate. What we add concerns the step before diagnosis: an adaptive tracer decides what is recorded, and when that decision is conditioned on detection, the comparable baseline can disappear. Two measurements show this is an empirical effect, not a consequence of the definition:
1. *Beyond Oracle* [S: B-Q1]. We replayed our controller without scheduled sampling while removing 0–100% of its false escalations, keeping every fault-window decision identical. Fault-event recall stays exactly constant; diagnosability falls from 43.3% to 36.7% on Sock Shop (paired over incidents p = 0.028; 5 incidents lose their diagnosis, none gain one) and from 35.7% to 21.4% on Train Ticket (p = 0.010). Better triggering, with the same fault evidence, leaves fewer incidents diagnosable.
2. *How much a small budget repairs* (C2). With 5% scheduled matched sampling, Oracle reaches 72.2% of an 80.0% ceiling (Sock Shop) and 48.8% of 58.3% (Train Ticket), for 2–3 points of bytes; with 5% sampling, removing all false alarms costs our controller 4 and 7 points instead of 7 and 14.

The definition fixes what "comparable" means; it does not fix which policies keep comparable data, or how much it costs to keep it. That is what we measure.

**B-Q2. Is the 15M-parameter model needed?** We replaced the model by a simple per-feature detector on the same 373 features (robust z-scores against the same fault-free training windows; score = mean of the 10 largest), keeping everything downstream unchanged: conformal p-values, CUSUM calibration, collective trigger, lookback, sampling [S: B-Q2]. At the same α it spends fewer bytes, so we swept α to compare at equal cost:

| | bytes | fault-event recall | diagnosable | targeting |
|---|---|---|---|---|
| Sock Shop, model | 51.2 | 67.6 | 43.3 | 55.8 |
| Sock Shop, simple (α = 0.05) | 57.1 | 51.5 | 25.6 | 42.7 |
| Train Ticket, model | 39.3 | 50.2 | 35.7 | 53.4 |
| Train Ticket, simple (α = 0.1) | 40.3 | 41.3 | 20.2 | 46.2 |

At equal or higher cost the simple detector keeps 9–16 points fewer fault events and leaves 15–18 points fewer incidents diagnosable, and its targeting is at or below the no-decision level (44% and 48%). (Its cost is not monotone in α on Sock Shop: 59.8% of bytes at α = 0.1, 52.6% at α = 0.2; we report all points.)

**B-D3. Model details.** The model takes 373 features per (100 ms window, container) over 32 windows: an MLP cell encoder (373→768→384), then 4 axial layers (attention across containers, then causal attention across time; width 384, 8 heads); 14.95M parameters, 95% in attention. Five linear heads predict the next window: counts of the 192 most frequent event types and of 14 event buckets (Poisson), 6×16 duration histograms (multinomial), 71 outcome and scheduler features (Poisson), and container presence (Bernoulli, training only). Surprise is the sum of the four count/histogram negative log-likelihoods. Full specification and per-head targets: [S: C-Q2]; it will go into §4.2.

**B-D2. Is the strongest contrast fragile?** Partly. Selecting the contrast on half of the time blocks and testing it on the held-out half, it keeps its direction and ≥ 80% of its size in 50% (Sock Shop) and 45% (Train Ticket) of incidents [S: A-Q1]. Re-scoring every policy with a contrast that passed this check leaves every comparison in the paper unchanged (e.g. our controller 43.3% → 41.1%, LMAT 50.0% → 48.9%, Oracle + 5% 72.2% → 71.1%). The RCA check is in A-Q1: it does not support the criterion, and we say so.

**B-W2. The "where" claim.** We agree it was stated too strongly. Replaying our controller's own escalations with the whole host recorded instead of the selected containers [S: B-W2]: scoping saves 16 (Sock Shop) and 18 (Train Ticket) points of bytes, and costs 9–18 points of fault-event recall and, on Sock Shop, diagnosability (53.3% → 43.3%). Only a quarter to a third of our controller's high-fidelity time is per-container; the rest is host-wide (collective trigger and lookback), and its extra bytes land on the target container no more often than LMAT's (0.6–2.2%). Spending the saved bytes on a longer lookback (10 s), the scoped controller is level with host-wide recording on Sock Shop (diagnosable 56.7% vs 53.3%) and ahead on Train Ticket (46.4% vs 36.9%), but at 1–5 points more bytes and with a lookback that the buffer limits 0.8–0.9 times per run, so this is weak support. We will remove the claim that deciding "where" is what helps, describe scoping as a cost mechanism, and keep the LMAT comparison as a tie.

---

## Reviewer C

**C-Q1. A per-container metric-triggered baseline.** See A-Q2: METRIC_LOCAL is cheap but keeps 16–22% of fault events and leaves 10–14% of incidents diagnosable, against 50–68% and 36–43% for our controller. Kernel sensing finds faults that container metrics miss.

**C-Q2. Architecture, head targets, losses; per-family counts.** Architecture, heads and losses: see B-D3. Counts [S: C-Q2]: 304 runs = Sock Shop 170 (134 fault incidents in 22 families, 25 runs of 5 excluded code-defect families, 10 fault-free, 1 stray run) + Train Ticket 134 (124 incidents in 20 families, 10 fault-free). The supplement lists every family with its run count, scope and test counts per seed; it will go into the paper.

**C-Q3. Live runtime impact.** Measured; see A-Q5. In short: always-on kernel tracing has no measurable latency or throughput cost; 100 ms aggregation plus inference costs 1.2–1.6 cores in our Python prototype and adds 8 ms (+14%) to p95 on the full event set, with throughput unchanged.

**C-D1. Positioning and overview.** Agreed. The revision will state one main contribution in the abstract (what an adaptive tracer must keep for diagnosis, and how to measure it), introduce SUFFICE in §1, and open §3 with an overview figure: what evidence is kept, when to escalate, which container.

**C-D2. Novelty and Eq. 2.** We agree Eq. 2 measures timing only. We now also report container targeting (the share of extra bytes landing on the target container during the fault) for the main policies [S: B-W2]; for our controller it is as low as for LMAT, which is one reason we narrow the "where" claim. We will state plainly that the controller combines established components and does not model call paths; the contribution is the measurement (diagnostic sufficiency, replay with a byte ledger) and what it reveals, not a new model.

**C-D3. Scoping needs precise localisation.** Agreed, and the scope ablation quantifies it: scoping the same escalations costs 9–18 points of fault-event recall. Lookback and host-wide escalation limit the loss, and Finding 2 shows where they leave gaps.

**C-D4. Other limits.** The 6.8-point targeting drop on the 7 metric-missed runs (§8.3) is reported as a negative result and we make no claim there. The five excluded code-defect families are listed with their run counts in the supplement; three show no measurable effect in the dataset's own verification and two are intra-container stalls.

---

## What the revision will contain

1. The corrections C1–C6, with all tables recomputed, and the per-run metric exports added to the package.
2. The new experiments and their tables: metric-localising and corrected metric baselines, scope ablation, false-alarm suppression, simple-detector ablation, RCA agreement, contrast stability, historical reference under other conditions, three-seed transfer.
3. Model specification, per-family table and the 304-run family table.
4. Spectroscope positioning; claims narrowed: scoping as a cost mechanism, the corrected comparison with metric escalation, transfer, and sufficiency as an unvalidated proxy.
5. An expert study on a sample of retained traces (A-Q1), and the injector proxy removed from attribution (A-Q3).
6. The live overhead measurement (A-Q5, C-Q3), extended: an aggregator that keeps up, larger hosts, Train Ticket, and more than one load level.
7. Presentation changes (C-D1) and the design recommendation on scheduled sampling (A-D5).
