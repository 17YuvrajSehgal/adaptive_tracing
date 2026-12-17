# Author response, FSE 2027 paper #3253 — full draft

DRAFT 2026-12-17. No word limit yet; the 1000-word HotCRP version is cut from this. Every number traces to `artifacts/results/rebuttal/` (see `supplement-draft.md`) or to the paper. `[S: x]` = section of the anonymous supplement. `[LINK]` = anonymous supplement URL (Q-006).

---

We thank the reviewers for careful and constructive reviews. To answer the questions, we ran the experiments the reviewers asked for on the same corpus, replay simulator, folds, calibration and three seeds as the paper. Full tables, scripts and per-run results are in an anonymous supplement: [LINK]. Every new number below is labelled with the question that asked for it. Unless stated otherwise, numbers are means over three seeds, and diagnosability is over fault incidents only (see C1).

## Corrections we found while preparing this response

Re-running everything exposed errors in the submitted paper. We report them first. None reverses the paper's main finding; C2 strengthens it; C3 and C5 narrow two claims. [S: Corrections]

**C1. Denominators.** The paper's diagnosability percentages also counted two fault-free runs per seed, which can never be diagnosable. Over fault incidents only, every value rises by the same factor and no ranking changes. Full fidelity is 80.0% (Sock Shop) and 58.3% (Train Ticket), not 75.0% and 54.4%.

**C2. Fidelity matching for scoped policies.** For policies that record only some containers (Oracle and our controller), the code compared containers outside the recording scope at mismatched fidelity, against the paper's own rule (§3.2). With the corrected rule, Oracle with 5% scheduled sampling goes from 44.4% to **72.2%** (Sock Shop; full fidelity 80.0%) and from 31.0% to **48.8%** (Train Ticket; full fidelity 58.3%). Oracle without sampling stays at 0%. Our controller changes from 47.8% to 43.3% and from 34.5% to 35.7%; LMAT and full fidelity do not scope and are unchanged. Finding 1 holds, and its remedy is stronger than the paper reported.

**C3. Metric-trigger calibration.** §6.3 says the metric baseline is calibrated on the disjoint fault-free calibration runs. The code calibrated each run on its own first 60 s (about 12 samples), so α had no effect and the trigger recorded 71–76% of fault-free time. We re-ran it with the protocol the paper describes (see A-Q2). Against the corrected baseline, the paper's "1.9 to 3.1 times fewer bytes" does not hold: our controller spends a similar amount (0.9 to 1.2 times) and leaves more incidents diagnosable (+21 points on Sock Shop, +8 on Train Ticket). We will replace the claim accordingly.

**C4. Two meanings of "false escalation".** The 0.0096–0.0098 the paper reports is the per-window rate at which the CUSUM test fires. Each firing is followed by a lookback and a linger, so the share of fault-free time actually recorded at raised fidelity is larger: 38% (Sock Shop) and 63% (Train Ticket) for our controller, 32% and 35% for LMAT. We will report both quantities.

**C5. Transfer (RQ5) rested on one favourable seed.** With the two additional seeds Reviewer A asked for, targeting on the unseen application is 57.7%, 45.1% and 45.3% (mean 49.4%), against a no-decision level of 48.4%. Transfer without retraining therefore does not reliably beat the no-decision level; we will narrow RQ5 to say so.

**C6. Smaller items.** The model has five output heads; four form the surprise score (a fifth, container presence, is trained but not scored). Train Ticket has 20 retained families, not 22. Table 3's "SUFFICE K=2s" row is the variant with 5% sampling.

---

## Reviewer A

**A-Q1. Does sufficiency track engineer judgement?** We have not run a study with engineers; it is the first item of our revision plan, on a sample of full and retained traces. As an independent check, we ran two published root-cause methods (BARO, FSE 2024, and N-Sigma, both from RCAEval) on the same incidents, on full and retained traces [S: A-Q1]. Three results:
1. These metric RCA methods localise poorly on kernel features even on full traces: BARO names the injected service in 22% (Sock Shop) and 33% (Train Ticket) of incidents, N-Sigma in 64% and 36%.
2. On adaptively retained traces they can be right for the wrong reason. On Oracle's retained trace, N-Sigma is correct in 100% of Sock Shop incidents, more than on the full trace (64%), because the target is the only container recorded at full fidelity during the fault. The tool reads the recording decision, not the fault. This is the fidelity mismatch of Finding 1 seen through an independent tool, and it is why sufficiency compares only fidelity-matched data.
3. Where an RCA method works on the full trace, its top-ranked service survives retention more often than our criterion predicts (e.g. N-Sigma with LMAT: 83% when our criterion says insufficient, 71% when it says sufficient). Our criterion is stricter than "the same service still ranks first", because it also requires the effect's direction and size to survive.

We therefore present sufficiency as a conservative criterion, not as a proxy validated against engineers, and we will soften the wording accordingly.

**A-Q2. A metric controller that localises the service first.** We added METRIC_LOCAL: per-container cAdvisor metrics, calibrated like our controller (one threshold so that any container fires on α of fault-free samples), escalating full tracing only for the firing containers, host-wide when node metrics or many containers fire [S: A-Q2]. It reproduces our data path exactly: the submitted metric trigger is recomputed identically on all 201 held-out runs.

| (fault incidents) | Sock Shop bytes / recall / diagnosable | Train Ticket bytes / recall / diagnosable |
|---|---|---|
| METRIC_LOCAL | 21.3 / 22.0 / 10.0 | 6.0 / 15.6 / 14.3 |
| metric trigger, corrected (C3) | 42.3 / 49.6 / 22.2 | 43.6 / 48.0 / 27.4 |
| our controller (K=2 s, 5%) | 51.2 / 67.6 / 43.3 | 39.3 / 50.2 / 35.7 |
| LMAT | 54.9 / 67.8 / 50.0 | 34.6 / 39.5 / 26.2 |

Metric localisation does pick containers (13–16% of its extra bytes land on the target container, against about 2% for our controller), but it misses most faults: it keeps 16–22% of fault events and leaves 10–14% of incidents diagnosable. Kernel sensing keeps 50–68% and leaves 36–43% diagnosable. The comparison is not at matched cost, and we say so. We also tested the other half of the question directly: replaying our controller's own escalations with the whole host recorded instead of the selected containers [S: B-W2]. Scoping saves 16 (Sock Shop) and 18 (Train Ticket) points of bytes, and costs 9–18 points of fault-event recall. So the advantage over global metric escalation comes from both kernel sensing (which finds the faults) and scoping (which saves bytes); we will state this split instead of attributing it to scoping alone.

**A-Q3. Why is full fidelity only 80.0% / 58.3% diagnosable (C1)?** At full fidelity the direction and size of the strongest contrast are kept in 100% of incidents; the 80% threshold plays no part (the value is identical at every threshold from 0.30 to 0.90). Every failure is attribution on a service-targeted fault: the strongest contrast lands on the target's dependency or caller (e.g. catalogue-db, rabbitmq, mysql, the configuration registry nacos) [S: A-Q3]. Host-scope faults pass 45/45 on both applications; service-scope faults pass 27/45 on Sock Shop and 4/39 on Train Ticket. So it is neither missing kernel data nor a strict threshold: "the single strongest contrast names the faulty service" is a weak localiser when faults propagate, weakest on the 49-service application. Relative to this ceiling our controller keeps about 54% (Sock Shop) and 61% (Train Ticket).

**A-Q4. Is the historical reference stable under drift?** We cannot measure weeks of software drift with this corpus, and say so. As a proxy, we rebuilt the reference for each incident only from runs with a *different* workload or intensity [S: A-Q4]. Oracle's sufficiency changes from 71.1% to 72.2% (Sock Shop) and from 60.7% to 59.5% (Train Ticket), within seed noise, even though the reference shrinks to 18–20 runs. Oracle stays equal to full fidelity under every reference on Sock Shop.

**A-Q5. Live overhead.** We could not measure it before the deadline: the original machines are gone and LTTng kernel tracing needs a host where we have root. The paper's claim stays limited to replay plus measured inference cost (3.2 ms on H100, 22.7 ms CPU-only per 100 ms decision). The revision will measure, on available hardware, the same workload with and without the always-on pipeline (L1 tracing, 100 ms aggregation, inference; L2 off): median and p95 latency and throughput, five runs each.

**A-Q6. What sample would separate SUFFICE from LMAT?** Both replay the same incidents, so we used paired tests over unique incidents [S: A-Q6]. On Sock Shop no measure differs (paired p between 0.16 and 1.0). An equivalence test (TOST, α = 0.05, power 0.8) within ±3 points of diagnosability would need about 57 seeds or 850 incident pairs; within ±5 points, 21 seeds. Diagnosability is binary per incident, so its variance is high; targeting equivalence is within reach (6 seeds at ±3 points). We keep the tie as a tie.

**Other points.**
- *(D4) Per-family results:* a full per-family table for every policy, both applications, with test counts per family, is in the supplement [S: A-D4]; it will go into the paper's appendix. It confirms the mechanism grouping (e.g. svc_mem_cap: 80.7% targeting vs 66.4% for LMAT).
- *(D5) Cost of 5% sampling on our controller:* +1.8 (Sock Shop) and +2.2 (Train Ticket) points of bytes, with no change in diagnosability beyond seed noise. The reviewer's reading is right: false escalations already leave 9 to 12 times more fidelity-matched healthy data than 5% sampling gives Oracle. A direct test confirms it [see B-Q1]. Design recommendation for the revision: a controller with few false escalations must add scheduled matched-fidelity sampling.
- *(D6) Ring buffer:* the released measurements are per window and container, not per CPU, so the per-CPU bound cannot be computed from them; the headline K = 2 s is never limited by the buffer. We will state the bias explicitly.
- *(W6) Transfer:* see C5. *(W7) Sensing floor:* agreed; it is 43–46% of our controller's bytes on Sock Shop. Targeting (Eq. 2) excludes it, and RQ4 shows the tier is a cost knob.

---

## Reviewer B

**B-Q1. What is new beyond comparing problem and non-problem periods (Sambasivan et al., NSDI 2011)?** We agree that comparing problematic and healthy executions is established; it is the premise of our paper, and we will cite Spectroscope. In Spectroscope, both periods come from one always-on tracer at one fixed sampling rate, so a comparable baseline exists by design; the paper even notes that its threshold depends on the sampling rate. What we add concerns the step before diagnosis: an *adaptive* tracer decides what is recorded, and when that decision is conditioned on detection, the comparable baseline disappears. Two measurements show this is an empirical effect, not a consequence of the definition:
1. *Beyond Oracle* [S: B-Q1]. We replayed our own controller while removing 0–100% of its false escalations, keeping every fault-window decision identical. Fault-event recall stays exactly constant; diagnosability falls from 43.3% to 36.7% (Sock Shop) and from 35.7% to 21.4% (Train Ticket). Better triggering, with the same fault evidence, leaves fewer incidents diagnosable.
2. *How much a small budget repairs* (C2). With 5% scheduled matched sampling, Oracle reaches 72.2% of an 80.0% ceiling (Sock Shop) and 48.8% of 58.3% (Train Ticket), for 2–3 points of bytes. With 5% sampling, removing all false alarms costs our controller only 4 and 7 points instead of 7 and 14.

The definition fixes what "comparable" means; it does not fix which policies keep comparable data, or how much it costs to keep it. That is what we measure.

**B-Q2. Is the 15M-parameter model needed?** We replaced the model by a simple per-feature detector on the same 373 features (robust z-scores against the same fault-free training windows; score = mean of the 10 largest), keeping everything downstream unchanged: conformal p-values, CUSUM calibration, collective trigger, lookback, sampling [S: B-Q2]. Because it is quieter at the same α, we swept α to compare at equal cost:

| | bytes | fault-event recall | diagnosable | targeting |
|---|---|---|---|---|
| Sock Shop, model | 51.2 | 67.6 | 43.3 | 55.8 |
| Sock Shop, simple (α = 0.05) | 57.1 | 51.5 | 25.6 | 42.7 |
| Train Ticket, model | 39.3 | 50.2 | 35.7 | 53.4 |
| Train Ticket, simple (α = 0.1) | 40.3 | 41.3 | 20.2 | 46.2 |

At equal or higher cost, the simple detector keeps 9–16 points fewer fault events and 15–18 points fewer diagnosable incidents, and its targeting stays at the no-decision level (about 44–48%). Per-container history matters.

**B-D3. Model details.** The model takes 373 features per (100 ms window, container) over 32 windows: an MLP cell encoder (373→768→384), then 4 axial layers (attention across containers, then causal attention across time; width 384, 8 heads), 14.95M parameters, 95% of them in attention. Five linear heads predict the next window: counts of the 192 most frequent event types and of 14 event buckets (Poisson), 6×16 duration histograms (multinomial), 71 outcome and scheduler features (Poisson), and container presence (Bernoulli, training only). Surprise is the sum of the four count/histogram negative log-likelihoods. Full specification and per-head targets: [S: C-Q2]; it will go into §4.2.

**B-D2. Is the strongest contrast fragile?** We tested it directly [S: A-Q1]: selecting the contrast on half of the time blocks and testing it on the held-out half, it keeps its direction and ≥ 80% of its size in 50% (Sock Shop) and 45% (Train Ticket) of incidents. Re-scoring every policy with a contrast that passed this check leaves every comparison in the paper unchanged (e.g. our controller 43.3% → 41.1%, LMAT 50.0% → 48.9%, Oracle + 5% 72.2% → 71.1%). The RCA check is in A-Q1.

**B-W2. The "where" claim.** We agree it was stated too strongly. Holding our controller's escalations fixed and recording the whole host instead of the selected containers [S: B-W2], scoping saves 16–18 points of bytes and costs fault events and, on Sock Shop, diagnosability (53.3% → 43.3%). Only about a third of our controller's high-fidelity time is per-container; the rest is host-wide (collective trigger and lookback). We will present scoping as a cost mechanism, keep the LMAT comparison as a tie, and state the corrected comparison with metric escalation (C3).

---

## Reviewer C

**C-Q1. A per-container metric-triggered baseline.** See A-Q2: METRIC_LOCAL is cheap but keeps 16–22% of fault events and leaves 10–14% of incidents diagnosable, against 50–68% and 36–43% for our controller. Kernel sensing finds faults that container metrics miss.

**C-Q2. Architecture, head targets, losses; per-family counts.** Architecture, heads and losses: see B-D3. Counts [S: C-Q2]: 304 runs = Sock Shop 170 (134 fault incidents in 22 families, 25 runs of 5 excluded code-defect families, 10 fault-free, 1 stray run) + Train Ticket 134 (124 incidents in 20 families, 10 fault-free). The supplement lists every family with its run count, scope and test counts per seed; it will go into the paper.

**C-Q3. Live runtime impact.** See A-Q5.

**C-D1. Positioning and overview.** Agreed. The revision will state one main contribution in the abstract (what an adaptive tracer must keep for diagnosis, and how to measure it), introduce SUFFICE in §1, and open §3 with an overview figure: what evidence is kept, when to escalate, which container.

**C-D2. Novelty and Eq. 2.** We agree Eq. 2 measures timing only. We now also report container targeting for every policy [S: B-W2]. We will state plainly that the controller combines established components and does not model call paths; our contribution is the measurement (diagnostic sufficiency, replay with a byte ledger) and what it reveals, not a new model architecture.

**C-D3. Scoping needs precise localisation.** Agreed, and the scope ablation quantifies it: scoping the same escalations costs 9–18 points of fault-event recall. Two safeguards limit the loss (lookback, and host-wide escalation when many containers react), and Finding 2 shows where they leave gaps.

**C-D4. Other limits.** The 6.8-point drop on the 7 metric-missed runs (§8.3) is reported as a negative result and we make no claim there. The five excluded code-defect families are listed with their run counts in the supplement; three show no measurable effect in the dataset's own verification and two are intra-container stalls.

---

## What the revision will contain

1. The corrections C1–C6, with all tables recomputed.
2. The new experiments and their tables: metric-localising and corrected metric baselines, scope ablation, false-alarm suppression, simple-detector ablation, RCA agreement, contrast stability, historical reference under other conditions, three-seed transfer.
3. Model specification, per-family table and the 304-run family table.
4. Spectroscope positioning; claims narrowed: scoping as a cost mechanism, the corrected comparison with metric escalation, transfer.
5. An expert study on a sample of retained traces (A-Q1).
6. Live overhead measurement on available hardware (A-Q5, C-Q3).
7. Presentation changes (C-D1) and the design recommendation on scheduled sampling (A-D5).
