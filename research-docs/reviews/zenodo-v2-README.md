# Author-response supplement: FSE 2027 submission 3253

This page is the detailed response to the reviewers. Version 2 of this record adds it, together with the results and code behind every number (`rebuttal-supplement.zip`). The files of the first version are unchanged.

## Detailed response to reviewers

The questions come first, followed by the remaining concerns. Paired responses retain both reviewer identifiers. Reviewer excerpts are reproduced as supplied, with wording from the author-response notes where the full review was unavailable.

Unless otherwise stated, results are reported in Sock Shop and Train Ticket order. The replay comparisons retain the paper’s corpus, simulator, folds, and three seeds. Sufficiency percentages use fault incidents only. The default SUFFICE replay configuration uses a 2 s lookback and 5% scheduled healthy sampling. We identify variants explicitly.

## Evaluation updates

The evaluated SUFFICE replay controller used features derived from the full event set, although the paper describes it as using L1-only inputs. Below, SUFFICE refers to that implementation unless stated otherwise. We will correct the description and repeat the decision-dependent experiments with verified L1-only features before drawing conclusions about the intended controller. In our replay, the LMAT baseline applies LMAT's host-wide threshold and linger to the same detector's scores, so its results are also decision-dependent and will be rerun. The standalone Oracle sampling experiment uses prescribed decisions.

### Denominator and fidelity matching

To answer A-Q3 about the full-fidelity ceiling, we revisited the scoring denominator and attribution. The fidelity-matching fix below also sets the Oracle values used in B-Q1. Sufficiency measures the proportion of fault incidents that retain the diagnostic contrast. The submitted calculation included two fault-free runs per seed. Restricting the denominator to fault incidents rescales Sock Shop by 32/30 and Train Ticket by 30/28. For scoped recording, we also applied the paper’s criterion that fault and healthy windows use compatible fidelity levels. The intermediate column for each application corrects the denominator alone.

| Policy | Sock Shop submitted | Sock Shop denominator only | Sock Shop both fixes | Train Ticket submitted | Train Ticket denominator only | Train Ticket both fixes |
|---|---:|---:|---:|---:|---:|---:|
| Oracle + 5% scheduled sampling | 41.7% | 44.4% | 72.2% | 28.9% | 31.0% | 48.8% |
| Oracle without scheduled sampling | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| SUFFICE | 44.8% | 47.8% | 43.3% | 32.2% | 34.5% | 35.7% |
| LMAT | 46.9% | 50.0% | 50.0% | 25.6% | 27.4% | 26.2% |
| Full fidelity | 75.0% | 80.0% | 80.0% | 54.4% | 58.3% | 58.3% |

The Train Ticket change for LMAT after fidelity matching concerns one incident, where the revised code compares a container at the fidelity of most of its fault-period rows. LMAT does not scope by container.

### Global metric-trigger calibration

For the metric-baseline comparison in A-Q2 / C-Q1, we used the calibration protocol in Section 6.3, which calibrates on disjoint fault-free runs. The implementation originally calibrated on the first 60 seconds of each run, about 12 samples. In that implementation α had no effect, and the trigger recorded 71–76% of fault-free time. The corrected comparison uses the stated disjoint calibration protocol. The SUFFICE row below is the variant **without lookback (K = 0)**.

| Application | Policy | Full-trace bytes | Sufficiency |
|---|---|---:|---:|
| Sock Shop | SUFFICE, K = 0 | 41.5% | 36.7% |
| Sock Shop | Corrected global metric trigger | 42.3% | 22.2% |
| Train Ticket | SUFFICE, K = 0 | 25.5% | 29.8% |
| Train Ticket | Corrected global metric trigger | 43.6% | 27.4% |

We will replace the original 1.9–3.1× storage claim with this comparison, rerun with L1-only inputs, and add the per-run metric exports to the replication package. After recalibration, the global trigger still fires on nearly every sample in two of six held-out fault-free runs per application.

### False escalation and transfer

The reported 0.96–0.98% false-escalation rate is the fraction of windows in which CUSUM fires. With lookback and linger, SUFFICE records at raised fidelity during 41% and 65% of fault-free time, compared with 32% and 35% for LMAT. We will report both rates. These false escalations are what keep healthy data at matched fidelity for SUFFICE (A-D5, B-Q1).

| Unseen-application policy, K = 0 | Seed 1 | Seed 2 | Seed 3 |
|---|---:|---:|---:|
| SUFFICE | 57.7% | 45.1% | 45.3% |
| LMAT | 51.2% | 39.7% | 50.0% |

SUFFICE averages 49.4% temporal targeting versus 48.4% without targeted decisions. With the two additional seeds, the data do not establish reliable transfer without retraining.

## Questions

### A-Q1 · Does diagnostic sufficiency track engineer judgment?

**Reviewer A · Question as recorded**

> How closely does diagnostic sufficiency track engineer judgement? Have you checked any retained traces against human diagnosis?

**Reviewer B · Concern and RCA question**

> My second concern is whether diagnostic sufficiency measures what it claims. The score finds the single largest normal-vs-fault difference in the full trace and checks whether it survives in the retained trace. Picking one maximum out of thousands of candidates can give noisy results. Have the authors checked whether an existing root-cause method blames the same service on full and retained traces?

We have not compared retained traces with engineer judgments. We ran BARO and N-Sigma on full and retained traces for service-targeted faults. On full traces, BARO found the injected service in 22% and 33% of incidents and N-Sigma in 64% and 36%, respectively. On Sock Shop, N-Sigma's accuracy rose to 100% on Oracle traces, where the choice of which container to record at full fidelity can reveal the injected target. Sufficiency did not predict whether a correct RCA answer survived retention (Cohen’s κ from −0.45 to −0.09 on Sock Shop). With LMAT and N-Sigma, for example, the method was correct in 83% of traces rated insufficient and 71% rated sufficient, on small samples. Train Ticket had too few cases with correct full-trace localization for a stronger comparison. The contrast-stability experiment is in B-D2. We will describe sufficiency as a proxy for preserving a diagnostic contrast and evaluate retained traces with engineers.

### A-Q2 / C-Q1 · A metric-based tracer that picks the service first

**Reviewer A · Question as recorded**

> What happens against a metric-based controller that localises the service before scoping tracing? Does the kernel-sensing advantage survive?

**Reviewer C · Question**

> How does SUFFICE compare against a per-container metric-triggered baseline that escalates L2 tracing only for services with anomalous container metrics?

We added METRIC_LOCAL. It uses per-container cAdvisor metrics and a threshold calibrated on fault-free samples. It raises L2 for flagged containers, with a host-wide fallback when node metrics or many containers fire. Calibration sets one threshold such that any container fires on α of the fault-free samples. The metric replay path reproduced the submitted global trigger on all 201 held-out runs. Values below are percentages. Bytes are relative to full recording, and sufficiency is computed over fault incidents.

| Policy | Sock Shop bytes / recall / sufficiency | Train Ticket bytes / recall / sufficiency |
|---|---|---|
| METRIC_LOCAL | 21.3 / 22.0 / 10.0 | 6.0 / 15.6 / 14.3 |
| Corrected global metric trigger | 42.3 / 49.6 / 22.2 | 43.6 / 48.0 / 27.4 |
| SUFFICE (2 s lookback, 5% scheduled sampling) | 51.2 / 67.6 / 43.3 | 39.3 / 50.2 / 35.7 |
| LMAT | 54.9 / 67.8 / 50.0 | 34.6 / 39.5 / 26.2 |

METRIC_LOCAL used substantially fewer bytes and retained less fault evidence at the tested operating points. About 13–16% of its discretionary bytes went to the target container during the fault, versus 0.6–2.2% for SUFFICE and LMAT. The policies differ in budget and sensing inputs. We limit our conclusion to the observed policy-level trade-off.

### A-Q3 · Why is full fidelity below 100% diagnosable?

**Reviewer A · Question as recorded**

> Why is full fidelity only 75.0% / 54.4% diagnosable? Is the statistic too strict, or are those incidents undiagnosable from kernel data at all?

After correcting the denominator, full-fidelity sufficiency is 80.0% and 58.3%. At full fidelity the selected contrast retains its direction and magnitude. Varying the threshold from 30% to 90% leaves both results unchanged. The remaining failures occur at attribution. Host-scope incidents pass by construction (45/45 on each application), while service-targeted incidents pass in 27/45 and 4/39 cases. A caller or dependency often shows the strongest contrast. In seven cases, the highest contrast is on the injector proxy, which we will remove from attribution scoring. These results explain failures under the criterion. Whether engineers could diagnose those incidents remains open.

### A-Q4 · Is the historical reference stable over time?

**Reviewer A · Question as recorded**

> How stable is the historical healthy reference under workload or software drift over weeks, rather than across disjoint runs in the same corpus?

Using a healthy reference from a different workload pattern (steady versus burst) yields 72.2% versus 71.1% on Sock Shop and 59.5% versus 60.7% on Train Ticket. The restricted reference contains 18–20 runs. A second restriction that allows runs differing in workload pattern or intensity (45 runs) yields 74.4% on Sock Shop and 59.5% on Train Ticket. These comparisons measure sensitivity to the available workload changes. The corpus cannot evaluate weeks of drift or software changes.

### A-Q5 / C-Q3 · Live runtime impact on application latency and throughput

**Reviewer A · Question as recorded**

> Can you measure, even on different hardware, the application's latency/throughput with the controller running, or is the deployment claim limited to replay?

**Reviewer C · Question**

> What is the live runtime impact on application latency and throughput when running always-on L1 kernel tracing, 100 ms aggregation, and model inference?

We ran the Sock Shop workload live on a 4-vCPU, 8-GB VM with 50 closed-loop users, 100 seconds per run, five runs per condition in rotated order, and L2 disabled. The pipeline used 1 s LTTng rotation, 100 ms feature aggregation, CPU model inference, conformal p-values, and CUSUM. The means below give application request latency and throughput. Welch tests compare conditions against no tracing, with runs as the unit.

| Monitoring condition | p50 (ms) | p95 (ms) | p95 change | Welch p | Throughput (req/s) | Monitoring CPU | Reported memory |
|---|---:|---:|---:|---:|---:|---|---:|
| No tracing | 44.1 | 57.9 | — | — | 47.6 | — | — |
| L1 tracing only | 40.8 | 58.0 | +0.1% | .98 | 48.3 | 2.4% of a core | — |
| Full-event tracing only | 44.3 | 59.8 | +3.2% | .55 | 48.3 | 6.1% of a core | — |
| L1 + 100 ms aggregation + inference | 44.5 | 60.5 | +4.5% | .27 | 47.9 | 1.6 cores | 394 MB |
| Full events + 100 ms aggregation + inference | 44.5 | 66.2 | +14.3% | .002 | 48.1 | 1.2 cores | 403 MB |

Against no tracing, the observed p95 increases were 4.5% for the L1 pipeline (Welch p = .27) and 14.3% for the full-event pipeline (p = .002). Throughput was similar across conditions, no requests failed, and the tracer discarded no events. Some runs showed roughly 4 s stalls even without tracing, so we report p50 and p95. Processing took 1.3 seconds per second of L1 tracing and 3.2 seconds per second of full-event tracing, so both pipelines fell behind on this VM. The L1 row measures execution cost for that input configuration. The replay quality results above use full-event features. Live overhead on the second application, at other loads, and with a pipeline that keeps pace remains open.

### A-Q6 · What sample would distinguish SUFFICE from LMAT?

**Reviewer A · Question as recorded**

> With only three seeds and a null result against LMAT, what sample would distinguish a real difference from equivalence?

In the paired comparison over unique Sock Shop incidents, sufficiency is 43.3% versus 50.0% (p = .15), with p ≥ .43 for temporal targeting and recall. The equivalence analysis (TOST, α = .05, power .80) estimates about 53 seeds for a ±3-percentage-point sufficiency margin and 20 for ±5 points, under the observed variability. The ±3-point estimate corresponds to about 1,000 incident pairs under the analysis assumptions. For temporal targeting, the estimated requirement is six seeds for a ±3-point margin. On Train Ticket, recall is 50.2% versus 39.5% (Holm-adjusted p = .017). Sufficiency is 35.7% versus 26.2% (adjusted p = .07), and SUFFICE uses 4.7 percentage points more bytes.

### B-Q1 · What is new beyond comparing problematic and healthy periods?

**Reviewer B · Question**

> What is new about the diagnostic-sufficiency finding beyond established baseline comparison, such as Sambasivan et al. (NSDI 2011)?

**Reviewer B · Concern**

> My first concern is novelty. The paper's main insight is that diagnosing an incident needs a comparison with normal behaviour. That idea is well established. Sambasivan et al. (NSDI 2011) explicitly describe comparing request flows from problematic and non-problematic execution periods. The measure scores any policy without matched fault-free data as insufficient by definition, so the oracle's 0% is fixed before any data is examined. Once a historical healthy reference is supplied, the oracle nearly matches full fidelity. So what do the authors see as new here beyond this established practice?

We agree the comparison is established and will cite Sambasivan et al. Our result concerns what an adaptive capture policy leaves available for that comparison. We agree that Oracle's 0% without comparable healthy windows follows from the criterion. With 5% scheduled healthy recording, Oracle reaches 72.2% and 48.8%, compared with 80.0% and 58.3% for full recording, at 2–3 additional percentage points of full-trace bytes. This recovers about 90% and 84% of full-fidelity sufficiency, respectively. In a separate replay of SUFFICE without scheduled sampling, we suppressed false escalations while holding fault-window recording fixed. Sufficiency declined from 43.3% to 36.7% on Sock Shop (paired over incidents, p = .028; five incidents lost their diagnosis and none gained one) and from 35.7% to 21.4% on Train Ticket (p = .010), while fault-event recall remained unchanged. The replay therefore tests the effect of removing healthy recordings while preserving fault evidence. A historical healthy reference is another option where compatible data are available.

### B-Q2 / C-Q2 · Would a simple detector perform as well? What are the model details and run counts?

**Reviewer B · Model concern and question**

> Regarding the model, the paper never discusses or shows that a 15M-parameter attention model is needed. there is no comparison with a simpler detector on the same features. The paper also leaves out key details, such as the number of layers and what each of the four output heads predicts. The authors should state these so the model can be understood and reproduced. Is the 15M-parameter model needed, or would a simple per-feature detector with the same CUSUM rule perform similarly? Would a simple per-feature detector with the same CUSUM rule perform as well as the 15M-parameter model?

**Reviewer C · Question**

> What are the exact architecture, four head targets, and loss functions of the model in Section 4.2, and what are the per-family run counts across all 304 runs?

**Reviewer C · Missing specifications and distributions**

> Missing model specifications and per-family incident distributions. Section 4.2 omits the exact architecture of the 14.95M-parameter model, the feature subsets predicted by each of the four heads across the 373 features, and the concrete negative log-likelihood loss functions. Section 1 and Table 2 also group the 258 incidents into four coarse buckets without reporting per-family counts across the 22 retained families, the five excluded families, and the remaining runs out of 304.

We replaced the learned model with robust per-feature z-scores against the same fault-free training windows and averaged the ten largest. Both detectors used the same 373 full-input features, conformal calibration, CUSUM rule, collective trigger, lookback, and sampling. At the same α the simpler detector used fewer bytes, so we swept α to compare operating points at similar or higher byte costs for the simpler detector.

| Application | Detector | Full-trace bytes | Fault-event recall | Sufficiency | Temporal targeting |
|---|---|---:|---:|---:|---:|
| Sock Shop | Learned model | 51.2% | 67.6% | 43.3% | 55.8% |
| Sock Shop | Per-feature, α = .05 | 57.1% | 51.5% | 25.6% | 42.7% |
| Train Ticket | Learned model | 39.3% | 50.2% | 35.7% | 53.4% |
| Train Ticket | Per-feature, α = .10 | 40.3% | 41.3% | 20.2% | 46.2% |

The simpler detector kept 9–16 points fewer fault events and scored 15–18 points lower on sufficiency while spending at least as many bytes. Its temporal targeting was at or below the no-decision levels (about 44% and 48%). On Sock Shop its byte cost was nonmonotonic in α (59.8% of full-trace bytes at α = .10 and 52.6% at α = .20). The result supports the learned model over this specific baseline in the full-input setup.

The model takes 32 windows of 373 features per container at 100 ms resolution. A 373→768→384 MLP feeds four axial layers, each with cross-container then causal temporal attention (width 384 and eight attention heads). The model has 14.95M parameters, about 95% in attention. Five linear outputs predict next-window targets.

| Output | Targets | Loss family |
|---|---|---|
| Event counts | 192 most frequent event types | Poisson negative log-likelihood |
| Event buckets | 14 buckets | Poisson negative log-likelihood |
| Duration histograms | Six histograms of 16 bins | Multinomial negative log-likelihood |
| Outcome and scheduler counts | 71 features | Poisson negative log-likelihood |
| Container presence | Presence in the next window | Bernoulli negative log-likelihood, training only |

Surprise sums the first four head losses. We will include the exact implementation-level loss reductions and the feature-to-head mapping in the revision.

Of 304 runs, Sock Shop contributes 170 (134 incidents across 22 retained families, 25 runs from five excluded code-defect families, 10 fault-free runs, and one stray run). Train Ticket contributes 134 (124 incidents across 20 retained families and 10 fault-free runs). The revision will include the full per-family counts, scope, and test counts by seed.

## Remaining concerns

### B-W2 / C-D3 · Does choosing “where” help, and what if it picks the wrong service?

**Reviewer B · Concern**

> The evaluation does not support the paper's central claim that deciding "where" is what helps. The comparison results in a tie, and the setting is small and seems artificial.

**Reviewer C · Concern**

> High localization precision required for per-container scoping. Scoping L2 tracing to selected containers demands high localization accuracy because choosing the wrong service permanently drops full-fidelity events from the true faulty container. In Table 3, SUFFICE reaches only 32.2%–44.8% diagnosability, ties host-level LMAT at a matched budget on Sock Shop at 44.8% versus 46.9%, and degrades on host-wide contention and intra-container stalls.

We replayed the same escalation times and compared selected-container recording with whole-host recording. Scoping saved 16 and 18 percentage points of full-trace bytes and cost 9–18 points of fault-event recall. On Sock Shop it lowered sufficiency from 53.3% to 43.3%. Roughly one quarter to one third of high-fidelity time was scoped. A 10 s lookback raised scoped sufficiency to 56.7% versus 53.3% for whole-host recording on Sock Shop, and to 46.4% versus 36.9% on Train Ticket. That variant used 1–5 additional percentage points of bytes, and the modeled buffer constrained 0.8–0.9 escalations per run. It does not establish a benefit at equal cost. The comparison with LMAT at comparable cost on Sock Shop leaves superiority unresolved. We will frame service scoping as a way to reduce bytes, with a risk of losing evidence when the wrong service is selected. Lookback can recover buffered events once a service is selected, and a collective trigger can record the whole host. These safeguards leave gaps for host-wide contention and intra-container stalls. The evaluation covers two benchmark applications with injected faults, and we will limit the claim to this setting.

### B-D2 · Is the “single largest normal-vs-fault difference” fragile?

**Reviewer B · Relevant excerpt**

> My second concern is whether diagnostic sufficiency measures what it claims. The score finds the single largest normal-vs-fault difference in the full trace and checks whether it survives in the retained trace. Picking one maximum out of thousands of candidates can give noisy results. Have the authors checked whether an existing root-cause method blames the same service on full and retained traces?

We selected the strongest contrast on half the temporal blocks and tested it on the remaining blocks. It preserved its direction and at least 80% of its magnitude in 50% of Sock Shop incidents and 45% of Train Ticket incidents. Rescoring policies with stable contrasts preserved the reported comparisons. On Sock Shop, for example, the rescored sufficiency values were 41.1% for SUFFICE (previously 43.3%), 48.9% for LMAT (50.0%), and 71.1% for Oracle with 5% scheduled sampling (72.2%). This supports the aggregate comparisons while exposing instability in individual contrasts. The independent RCA check under A1 did not validate the metric as a proxy for correct localization.

### C-D4 · Unproven value of kernel-level sensing

**Reviewer C · Concern**

> Unproven value of kernel-level sensing. RQ2 compares 100 ms per-container SUFFICE only against 5-second global metric escalation, omitting a per-container metric-triggered baseline that scopes L2 tracing using anomalous container metrics. In addition, SUFFICE ties LMAT at matched budget, drops by 6.8 targeting points on the metric-missed runs in Section 8.3, excludes five code-defect families, and lacks live-deployment measurements of runtime interference.

RQ2 compares with both a 5-second global metric trigger and kernel-based LMAT. The former changes sensing, timing, and recording scope together. The latter ties at comparable cost on Sock Shop. The new METRIC_LOCAL comparison and fixed-timing scope ablation are reported above. Neither supplies a matched-cost comparison for the intended L1-only controller. Section 8.3's seven metric-missed runs remain a negative result, with a 6.8-point drop in SUFFICE temporal targeting. Of the five excluded code-defect families, three did not show a measurable effect in the dataset verification and two were intra-container stalls. The live measurements and their limits are given under A5 / C3.

### C-D1 · Unclear positioning and missing methodology overview

**Reviewer C · Concern**

> Unclear positioning and missing methodology overview. The abstract splits focus across baseline destruction, replay tools, and per-container control without clarifying the main contribution, while Section 1 leaves the methodology vague and never introduces the name SUFFICE before Table 3. Section 3 also jumps straight into LTTng levels and metric formulas without an overall design overview explaining how cheap sensing captures what evidence to keep, when to escalate, and which container to target.

We will center the abstract on what evidence adaptive tracing preserves under a byte budget, introduce SUFFICE in Section 1, and open Section 3 with an overview. It will show what the sensing tier records, when the controller escalates, which containers it selects, and how replay checks the retained evidence and byte cost.

### C-D2 · Limited trace- and container-specific novelty

**Reviewer C · Concern**

> Limited trace- and container-specific novelty. Neither Section 3 nor Section 4 models kernel-trace causal structure or microservice container topology such as inter-service call paths. Diagnostic sufficiency uses univariate Cohen's d over 100 ms bins, targeting efficiency in Equation 2 checks only whether bytes fall inside the fault time window rather than the faulty container, and the controller combines standard axial attention, conformal p-values, CUSUM, and periodic sampling.

We agree Equation 2 measures temporal concentration of discretionary bytes. The controller combines established components and captures statistical relationships across containers without explicitly modeling call paths or causal structure. The distinct contribution is the evidence-preservation experiment. In the replay without scheduled sampling, we suppressed false escalations while holding fault-window recording fixed (B-Q1). Fault-event recall stayed constant, but sufficiency fell on both applications. Two policies can therefore retain the same fault evidence and differ in the comparable healthy evidence they leave for diagnosis. Scheduled sampling in Oracle shows how much of that evidence can be recovered and at what byte cost.

We will foreground this empirical contribution and report spatial targeting separately. The share of discretionary bytes spent on the affected container during the fault was 0.6–2.2% for SUFFICE and LMAT. The fixed-timing scope ablation under B-W2 / C-D3 shows the byte–recall trade-off directly.

### A-D4 / A-D5 / A-D6 / A-W6 / A-W7 · Per-family results, scheduled sampling, ring buffer, transfer and sensing floor

**Reviewer A · Points recorded in the response notes**

> Per-family results (D4). Cost of 5% sampling (D5). Per-CPU ring buffer (D6). Transfer (W6). Sensing floor (W7).

**Per-family results (D4).** Each family has only 3–9 test incidents. The results are mixed. For example, SUFFICE leads LMAT on the service memory cap (80.7% vs. 66.4% temporal targeting), and LMAT leads on connection-pool exhaustion (73.8% vs. 63.8%). We will report the family-level results and counts by policy and application.

**Scheduled sampling (D5).** A 5% schedule adds 1.8 and 2.2 percentage points of full-trace bytes for SUFFICE, with sufficiency differences within seed variation. Without scheduled sampling, SUFFICE retained 6,141 and 17,650 compatible healthy rows per incident, compared with 5,217 and 10,934 for Oracle with 5% sampling. The B-Q1 replay shows why these healthy rows matter. Scheduled sampling is particularly relevant when a controller rarely escalates outside fault windows.

**Ring buffer (D6).** Per-window, per-container measurements cannot recover a per-CPU buffer bound. The modeled buffer never binds at 2 seconds and binds on 0.8–0.9 escalations per run at 10 seconds. We will describe the optimistic bias from the shared-buffer approximation.

**Transfer (W6) and sensing floor (W7).** The three-seed transfer result is in Evaluation updates. The sensing floor accounts for 43–46% of SUFFICE's bytes on Sock Shop. Equation 2 excludes this fixed cost, which is included in the total byte comparisons.


## Revision commitments

- Correct the controller input description and rerun decision-dependent evaluations, including the LMAT baseline, with verified L1-only inputs. Include the corrected scoring and metric calibration and release per-run metric exports.
- Add the model specification, per-family results, and per-family counts for the 304 runs, including scope and test counts by seed. Remove the injection proxy from attribution scoring.
- Cite Spectroscope, foreground evidence preservation, introduce SUFFICE earlier, and add a workflow overview. Present spatial targeting separately and narrow the scoping, storage, and transfer claims to the measured results.
- Evaluate a sample of full and retained traces with engineers. Extend live overhead measurements to a pipeline that keeps pace, larger hosts, Train Ticket, and more than one load level.


## Files in this record

This version of the replication package adds the material for the author response. The files of the
first version (`replication-package-core.zip`, `derived-sockshop.tar.gz`, `derived-trainticket.tar.gz`)
are unchanged.

- `SUPPLEMENT.pdf`: the detailed response to each reviewer question and concern, with all tables.
- `rebuttal-supplement.zip`: the results and code behind every number in it (this README is inside).

Note, as stated in the supplement: the SUFFICE replay controller (and the LMAT baseline, which applies
LMAT's threshold and linger to the same detector scores) used features derived from the full event set.
Results labelled SUFFICE or LMAT refer to that implementation.

## Contents of rebuttal-supplement.zip

| Folder | What | Supplement section |
|---|---|---|
| `results/tables/` | Summary tables, mean over three seeds ± std | all |
| `results/tables/fixsuff.csv` | Denominator and fidelity-matching corrections | Evaluation updates, A-Q3, B-Q1 |
| `results/tables/e1_metric.csv` | METRIC_LOCAL and corrected global metric trigger | A-Q2 / C-Q1, Evaluation updates |
| `results/tables/e2_scope.csv`, `e2_matched_budget.csv` | Scoped vs whole-host recording; longer lookback | B-W2 / C-D3, C-D2 |
| `results/tables/e3_false_alarms.csv` | False-escalation suppression with fault windows fixed | B-Q1, C-D2 |
| `results/tables/e4_simple.csv`, `e4_alpha_sweep.csv` | Per-feature detector vs learned model | B-Q2 |
| `results/tables/e6_*.csv` | Contrast stability on held-out time blocks | B-D2 |
| `results/tables/e8_transfer*.csv` | Three-seed transfer | Evaluation updates, A-W6 |
| `results/per-run/` | One row per (run, policy, seed); RCA (e5), drift (e7), facts (f1–f7) | A-Q1, A-Q3, A-Q4, A-Q6, A-D4–A-D6, C-Q2 |
| `results/live-overhead/` | Live Sock Shop benchmark: per run request logs, vmstat/mpstat/pidstat, pipeline timings; `e9_summary.csv` (per condition, 95% CI, Welch p) and `e9_runs.csv` | A-Q5 / C-Q3 |
| `code/` | Updated and new files; same layout as `code/` in `replication-package-core.zip` | |

## Reproducing

Unzip `replication-package-core.zip`, copy this `code/` over its `code/`, and follow its README for data
and models. The replay driver gains `--rebuttal` (policies for E2, E3, E6), `--detector simple` (B-Q2) and
`--feature-tier`; the analysis scripts are `code/analysis/rebuttal_*.py`, each with its command in the
header. The live benchmark (`code/live/`) needs a Linux host with root, LTTng 2.15, Docker and the Sock
Shop compose stack: `e9_overhead.sh` runs the five conditions with rotated order, `e9_analyse.py`
produces the tables.

Population and statistics, unless a table says otherwise: code-defect families excluded; sufficiency over
fault incidents only; mean over three seeds ± standard deviation across seeds.
