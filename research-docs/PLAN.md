# Plan: What Should an Adaptive Tracer Optimize? Measuring Diagnostic Sufficiency Under a Byte Budget

Version 1 (2026-12-17: major change after the F3 audit; changes marked **[v1]**. Version 0: final rebuttal plan of 2026-12-16). This file is locked after G2. To change it later, the user types `unlock plan`; the change then goes back to the supervisor.

The plan of the submitted study (RQ1 to RQ5, amendments A1 to A7) is in `submission-plan.md`. This file plans the **FSE 2027 author response** and prepares a **major revision**.

Sources: `reviews/fse2027-reviews.txt` (the three reviews), `reviews/mahsa-doc.txt` (the supervisor's suggested experiments and draft answers for B and C; colour code in the .docx: red = Reviewer B, green = Reviewer C, white = supervisor), `reviews/supervisor-comments-before-rebuttal-start.txt` (strategy chat).

## 1. Problem and motivation

FSE 2027 paper #3253 got three reviews: A weak accept (knowledgeable), B weak reject (some familiarity), C weak reject (knowledgeable). The response decides whether the discussion moves to accept or major revision. It is due **2026-12-18 AOE**, 1000 words in HotCRP, text only, anonymous links allowed.

All three reviewers praise the replay simulator and corpus. The doubts fall into five groups:

1. **Novelty of Finding 1** (B, C): comparing problem and normal periods is established (Sambasivan et al., NSDI 2011, not cited); Oracle's 0% looks fixed by definition.
2. **Validity of diagnostic sufficiency** (A, B): no human or RCA-tool check; one maximum out of thousands may be noisy; full fidelity only 75.0% / 54.4%.
3. **Value of "where" and of kernel sensing** (A, B, C): tie with LMAT; no per-container metric baseline; Eq. 2 targeting is only temporal; no simpler detector than the 15M model.
4. **Missing details** (B, C): architecture, four heads and losses, per-family counts and results.
5. **Deployment and scope** (A, C): no live overhead; two apps, one host; transfer one seed.

## 2. Objective

Make the response as strong and complete as possible: **every reviewer question and concern gets a new result, a fact from existing data, or a concrete revision commitment**. Nothing is left unanswered. A major revision after reviewers see the new results is a good outcome.

Deliverables, by 2026-12-18 AOE:

1. **Full response** (no length limit while drafting), organised by reviewer, questions first. It starts from the supervisor's draft answers for B and C (`mahsa-doc.txt`) and adds A.
2. **Anonymous supplement** (link in the response): one section per reviewer-question ID, e.g. "(A-Q2, C-Q1)", the quoted question, one captioned table, minimal prose, weak results shown openly, pointers to CSVs and scripts. Format of the ICSE example the supervisor shared (Zenodo 22969865).
3. **The 1000-word HotCRP version**, cut from the full response on the last day. The full response and all tables stay in the supplement.

## 3. Research questions for the rebuttal

- **RQ-R1 (validity):** does diagnostic sufficiency agree with an independent diagnosis (RCA methods), and is the selected contrast stable on held-out time? (A-Q1, B-D2)
- **RQ-R2 (where vs how):** what does recording scope contribute when escalation timing is fixed, and does the advantage survive against a metric baseline that also scopes? (A-Q2, B-W2, C-Q1, C-D2)
- **RQ-R3 (novelty mechanism):** beyond Oracle, does reducing false escalations reduce diagnosability for the same tracer while fault evidence stays fixed? (B-Q1)
- **RQ-R4 (model need):** does a simple per-feature detector with the same calibration and CUSUM do as well as the 15M model? (B-Q2)
- **RQ-R5 (deployment):** what is the live overhead of always-on L1 tracing, 100 ms aggregation and inference? (A-Q5, C-Q3; only if a host exists, Q-007)

Decisions:

- 2026-12-14: strict response, no new results (Q-002). **Superseded 2026-12-16** (journal 0009): run the requested experiments before the deadline; new numbers go in the response, details in the supplement. Risk accepted: the FSE letter asks authors to refrain from new results. Mitigation: label each new number "requested by Rx-Qy", make no new contribution claim, keep the response readable without the link.
- 2026-12-16: length is not a constraint while drafting; completeness first; cut to 1000 words last.
- Supervisor's priority: experiments that answer reviewer **questions** first, then **concerns**. Anything not finished becomes a revision commitment, using the fallback wording already in `mahsa-doc.txt`.

## 4. Position against prior work (gap)

Unchanged from the paper: LMAT (darvishi2026lmat) for kernel adaptive tracing; TraStrainer, UniSage, Sieve, Hindsight, Mint for trace retention. New: **Sambasivan et al., NSDI 2011 (Spectroscope)**, which diagnoses by comparing request flows from problem and non-problem periods (notes file: F6).

Position (the supervisor's framing in `mahsa-doc.txt`): comparison with healthy behaviour is the established **premise**. Our contribution is showing that a detection-driven tracing policy removes that baseline, so better triggering can leave less usable evidence, and **measuring when and by how much** this happens: Oracle goes from 0% to 41.7% / 28.9% with 5% sampling, at +2.4 / +2.6 points of bytes. E3 tests the same effect beyond Oracle. If E3 supports it, it strengthens the fourth contribution.

## 5. Reviewer comments and how each is answered

ID scheme: A/B/C = reviewer; Q = question for author response; W = weakness; D = detailed comment. "New" = new experiment (section 6, Track E); "Fact" = from existing data (Track F); "Commit" = revision promise.

### Reviewer A (weak accept)

| id | comment | sev. | answer | task |
|---|---|---|---|---|
| A-Q1, W1, D1 | Sufficiency unvalidated; does it track engineer judgement? | critical | New: RCA agreement (E5) and contrast stability (E6). Commit: expert study on a sample. | E5, E6 |
| A-Q2, W3, D3 | Metric controller that localises the service first; does the kernel advantage survive? Or say the saving may come from scoping. | critical | New: METRIC_LOCAL baseline (E1) and scope ablation (E2). | E1, E2 |
| A-Q3, D2 | Why full fidelity is only 75.0% / 54.4%. | major | Fact: full fidelity keeps sign and size in 100% of runs; attribution fails in 20.0% / 41.7%; the threshold plays no part. Show which services take the blame. | F2 |
| A-Q4 | Stability of the historical reference under drift. | minor | New (proxy): reference from runs with a different workload or intensity than the incident (E7). Commit: weeks-long drift study. | E7 |
| A-Q5, W5 | Live latency/throughput with the controller running, even on other hardware. | major | New if a host exists (E9), else Commit with the exact protocol. | E9 |
| A-Q6, W2 | Sample size to tell a real difference from equivalence vs LMAT. | major | Fact: TOST sample-size estimate from the per-seed spreads. | F5 |
| A-W4 | Absolute diagnosability low. | major | Fact: relative to the ceiling, 44.8/75.0 and 32.2/54.4, about 60%. | F2 |
| A-W6 | Narrow scope; transfer one seed. | minor | New: transfer seeds 1 and 2 (E8). Commit: wider corpus (the supervisor now has thousands of traces). | E8 |
| A-W7 | Sensing floor dominates on the small app. | minor | Fact: RQ4 tier sweep; Eq. 2 already removes the floor. | F7 |
| A-D4 | Per-family results; coverage 71/134, 70/124. | major | Fact: per-family table in the supplement. | F4 |
| A-D5 | Cost of 5% sampling on our own controller; say false escalations do that work. | minor | Fact (checked 2026-12-16): +1.8 / +2.1 points of bytes; sufficiency 45.8 to 44.8 (SS), 31.1 to 32.2 (TT). Commit: state it as a design recommendation. E3 measures the mechanism directly. | F7, E3 |
| A-D6 | Ring-buffer model optimistic; bound how much it flatters K=10 s. | minor | New if per-CPU counts exist in the npz (E10), else Commit. The headline K=2 s is never capped. | E10 |

### Reviewer B (weak reject)

| id | comment | sev. | answer | task |
|---|---|---|---|---|
| B-Q1, W1, D1 | Novelty vs Sambasivan 2011; Oracle 0% fixed by definition; historical reference nearly matches full fidelity. | critical | Agree it is the premise. Our contribution: adaptive tracing removes it, and we measure how much a small budget recovers. New: false-alarm suppression (E3) shows the effect for the same tracer beyond Oracle. Commit: cite and position Spectroscope. | F6, E3 |
| B-D2, W1 | Sufficiency fragile (one maximum); does an existing RCA method blame the same service on full and retained traces? | critical | New: RCA agreement with the supervisor's design (E5) and held-out-block contrast stability (E6). | E5, E6 |
| B-W2 | "Where" claim not supported; tie; setting small and artificial. | critical | New: scope ablation with the same escalations (E2). Keep the LMAT tie explicit as the end-to-end result. Setting: the only kernel-level incident corpus, 304 runs, 22 families. | E2 |
| B-Q2, D3 | Is the 15M model needed vs a simple per-feature detector with the same CUSUM? | major | New: simple detector (E4). Fallback: Commit to the ablation and give the capacity-sweep facts. | E4, F1 |
| B-D3 | Number of layers; what each head predicts. | major | Fact: full spec (F1). | F1 |

### Reviewer C (weak reject)

| id | comment | sev. | answer | task |
|---|---|---|---|---|
| C-Q1, W3, D4 | Per-container metric-triggered baseline. | critical | New: METRIC_LOCAL (E1); scope ablation (E2). | E1, E2 |
| C-Q2, W4, D5 | Exact architecture, head targets, losses; per-family counts for all 304 runs. | major | Fact: spec and a 304-run family table (22 kept, 5 excluded, fault-free). Commit: add both to the paper. | F1 |
| C-Q3, W3, D4 | Live impact of L1 tracing, aggregation, inference. | major | Same as A-Q5. | E9 |
| C-D1, W1 | Unclear positioning; SUFFICE not introduced; no method overview. | major | Commit: one main contribution in the abstract, SUFFICE named in the intro, an overview figure (what / when / which container). | W2 |
| C-D2, W2 | No causal or topology modelling; univariate d; Eq. 2 only temporal; standard components. | major | Agree Eq. 2 is temporal. New: container-targeting (share of extra bytes in the target container during the fault) for every policy, plus the scope ablation (E2). Commit: say plainly that the controller uses established components and no call-path model. | E2 |
| C-D3 | Per-container scoping needs high localisation precision. | major | Fact: recall 67.6% / 50.2%, sufficiency 44.8% / 32.2%; safeguards (lookback, collective trigger); mechanism boundary (Finding 2). New: E2 shows what scoping loses vs host-wide. | E2, F4 |
| C-D4 | Ties LMAT; 6.8-point drop on metric-missed runs; excluded code-defect families. | minor | Fact: narrow the claim to the observed results; 7 of 71 runs; exclusion reasons. Commit: supplement table with the excluded families included. | F1, F4 |

## 6. Tasks

Stage 2 (`/scope-rq`) turns these into contracts. The data (packs, npz, Prometheus exports, about 25 GB) lives only on Trillium `/scratch`.

### Track E: new experiments

**[v1] One driver pass does FIX-SUFF, E2, E3, E6 and the E5 dump; E1 runs in a second pass when Trillium's metrics are reachable.** A `--rebuttal` flag in `suffice/experiments/run_policies.py` appends the new policies and analyses. It runs on **fir** (Trillium is down; fir `def-naser2_gpu` LevelFS 2.08 on 2026-12-16), with packs rebuilt from the Zenodo `.npz` archives (`artifacts/rebuild_packs.sh`). The consistency check: the existing rows (SUFFICE, LMAT, ORACLE, ALWAYS_L3) are compared with `final-*.csv`; an exact match is expected for model-free policies, and for model-scored ones the size of any difference is reported (torch version and hardware may differ from Trillium). One job per (app, seed): 6 jobs, plus 2 transfer jobs (E8), 1 H100 each. Rough estimate: 2 to 3 h per job, about 20 GPU-hours. `sbatch --test-only` first; resumable per run.

- **E1 Metric baselines, recalibrated (A-Q2, C-Q1). [v1]** (1) New policy METRIC_LOCAL in `replay/policies.py`: group the cAdvisor `container_*` series by container label, map them to pack slots, score each container per 5 s sample with max |z|, escalate L2 only for the firing containers (top-k as in SUFFICE); node series firing or more than `hostwide_frac` of containers firing gives host-wide L3. (2) **Both METRIC_LOCAL and the global METRIC_TRIGGER are calibrated with the protocol the paper states** (Q-010): z-score reference and (1-α) threshold from the pooled disjoint fault-free calibration runs of the fold, the same runs SUFFICE uses; the measured false-alarm rate on held-out fault-free runs is reported against α. The submitted per-run version of METRIC_TRIGGER is kept as a row for comparison. (3) Includes F3(a)'s check: recompute the submitted per-run threshold for one run from its Prometheus export and confirm the stored decisions. Needs the Prometheus exports, which are only on Trillium. If Trillium is not back by Dec 18 noon local, E1 becomes a disclosed limitation plus a revision commitment (Q-010 fallback B). Report bytes, targeting, container-targeting, fault-event recall and sufficiency next to SUFFICE, also per mechanism group.
- **FIX-SUFF Scope-aware sufficiency (all reviewers; Q-009). [v1]** Add `sufficiency_scoped()` next to the unchanged `sufficiency()` in `suffice/analysis/sufficiency.py`: each row's fidelity is its window level, except that rows outside the L2 scope count as L1; each container's fault-period fidelity is taken from its own fault-period rows; everything else (feature view, Cohen's d, 0.80, attribution against ground truth, host-scope rule) is identical. Both verdicts are written as columns for every policy. Every new experiment (E2, E3, E5, E6, E7) uses the fixed metric; the response shows fixed and submitted side by side and states the bug.
- **E2 Scope ablation (B-W2, C-D2).** Take the decisions of `SUFFICE(snap=2s)+base0.05` and replay them twice: as decided (selected containers), and widened to the whole host in every escalated window, with the same fidelity, lookback, linger and baseline sampling. Report bytes, fault-event recall, sufficiency and container-targeting for both apps. A matched-budget comparison, from the bytes-vs-sufficiency curve of the threshold sweep, is reported separately. The LMAT tie stays explicit.
- **E3 False-alarm suppression (B-Q1).** Mark every SUFFICE escalation episode with no overlap with the injection window as false. Remove 0/25/50/75/100% of them at random, with 5 fixed draws per level. Removal also drops their lookback windows. Every fault-overlapping decision stays exactly the same. Run it without and with the 5% baseline sampling. Report sufficiency, fault-event recall (must stay constant), bytes and matched healthy rows. The expectation is tested, not assumed: sufficiency falls as false alarms fall, and the 5% sampling stops the fall. We report the result either way.
- **E4 Simple per-feature detector (B-Q2).** Per container name and per feature, a robust z (median, MAD) from the fold's fault-free training windows. Per container, combine them as the mean of the top-m |z|, with m = 10 fixed in advance. Conformal p-values from the same calibration runs, then the unchanged `suffice()`: same calibrated CUSUM, collective trigger, K = 2 s, linger, +5% baseline. Report the same columns as the 15M model, plus the false-escalation rate. CPU only.
- **E5 RCA agreement (A-Q1, B-D2), the supervisor's design.** The driver dumps per-container feature tables of the full trace and of each main policy's retained trace, for **service-targeted faults only**. Run the RCA methods (Q-005; default BARO + ε-Diagnosis via RCAEval) on both. Per policy, report: (a) top-1 on retained = top-1 on full; (b) top-1 = injected target, on full and on retained; (c) the key test: among incidents the method localises correctly on the full trace, is it still correct more often on traces our metric scores as sufficient than on traces it scores as insufficient? Report the rates, the gap and Cohen's kappa. CPU, after the jobs.
- **E6 Contrast stability (B-D2).** Split the full trace into alternating temporal blocks (e.g. 10 s), with fault and healthy windows in both halves. Select the top (service, feature) contrast on the selection blocks. On the held-out blocks, check that it keeps the same sign and at least the threshold strength, and report how often it does. Then recompute sufficiency with the held-out-checked contrast. Report whether the main policy comparisons still hold: the Table 3 order, Oracle vs Oracle+5%, and SUFFICE vs LMAT.
- **E7 Drift proxy for the historical reference (A-Q4).** Rerun the historical analysis (`--historical`) with the reference restricted to runs whose workload or intensity differs from the incident's. Compare with the unrestricted reference.
- **E8 Transfer seeds 1 and 2 (A-W6).** The same transfer protocol (`--eval-pack`) with the seed-1 and seed-2 Sock Shop models.
- **E9 Live overhead (A-Q5, C-Q3), only if a root Linux host is available (Q-007).** The supervisor's protocol: the same workload with and without the always-on pipeline (L1 LTTng kernel tracing, 100 ms aggregation, model inference), with L2 escalation disabled in both. Report median and p95 request latency and throughput, with % change, over 5 runs each. Otherwise: Commit with this exact protocol.
- **E10 Per-CPU ring-buffer bound (A-D6).** Only if per-CPU event counts exist in the npz: recompute the lookback cap with per-CPU buffers of the same total size, and report how K = 5 s and K = 10 s change. Otherwise: Commit.

### Track F: facts from existing data (laptop, no runs)

- **F1 Fact sheet (B-D3, C-Q2):** the exact architecture from `suffice/model/net.py` and the frozen checkpoint args (layers, d_model, heads, parameters per part); what each of the four heads predicts, its output distribution and NLL; how the four NLLs combine into surprise; the 373 features by group; run and test counts by family and app for all 304 runs (22 kept, 5 excluded, fault-free); capacity-sweep facts; which of these are already in the Zenodo package.
- **F2 Ceiling decomposition (A-Q3, A-W4):** confirm sign 100 / size 100 / attribution 80.0 / 58.3 at full fidelity, explain the leftover ~5 points on Sock Shop, and show which services take the blame (the injected service vs its caller or a neighbour). Diagnosability relative to the ceiling.
- **F3 Audits:** (a) paper §6.3 says the metric trigger is calibrated on the disjoint calibration set, but `policies.py:458-469` uses each run's own first 60 s. Settle this before E1 and fix the wording. (b) Is the 0.30 to 0.90 threshold invariance reproducible from the package? The paper states only 60/70/90%. (c) Every number in `mahsa-doc.txt` against the CSVs. Checked so far, all correct: 41.7 / 28.9, +2.4 / +2.6, recall 67.6 / 50.2.
- **F4 Per-family table (A-D4, C-D3, C-D4):** all main policies, 3 seeds, test counts per family, both apps, with the excluded code-defect families shown separately; top-1 / top-3 localisation if computable from existing columns.
- **F5 Equivalence sample size (A-Q6):** TOST at a 3-point margin from per-seed and per-incident spreads.
- **F6 Read Sambasivan et al., NSDI 2011 (B-Q1)**, write its notes file, and draft one positioning paragraph.
- **F7 Cost of 5% sampling on our controller, and the sensing floor (A-D5, A-W7):** bytes and sufficiency with and without sampling; the floor's share vs the decisions' share.

### Track W: writing

- **W1 Supplement:** README by reviewer-question ID (ICSE format), one table per section, CSVs and scripts, anonymity sweep; hosted per Q-006.
- **W2 Full response:** start from `mahsa-doc.txt` for B and C, fill the bracketed numbers from E1 to E9, add the A section, and add the list of revision commitments (including the C-D1 presentation changes). Cut a 1000-word HotCRP version on Dec 18.
- **W3 Check:** `/verify-claims` on every number in the response and supplement against the CSVs, then supervisor review.

### 6.1 Task contracts

Goal and method for each task are in the lists above. Common rules for every E task:
- The new code runs inside the existing pipeline: same folds (`train_summary.json` per model), same calibration, injector blinding, means over 3 seeds with std across seeds, and code-defect families excluded (shown separately where noted).
- Outputs go to `artifacts/results/rebuttal/` with the git commit hash in a `.meta.json` next to each CSV. **[v1] Diagnosability is reported over fault incidents only (Q-008), with a paper-comparable column (all held-out runs) next to it.**
- Shared driver scope (E1, E2, E3, E5-dump, E6, E7, E8, T-RUN): `suffice/experiments/run_policies.py`, `suffice/replay/policies.py`, `suffice/analysis/rebuttal_*.py`, `suffice/slurm/rebuttal*`, `suffice/bin/rebuttal*`, `artifacts/results/rebuttal/*`.

| task | evidence (output) | done when (anyone can check) | extra scope |
|---|---|---|---|
| F3 audits [v1: part (a)'s one-run recompute moved to E1] | `research-docs/docs/f3-audit.md` | (a) states which calibration METRIC_TRIGGER uses, citing code lines and a recomputed threshold for 1 run; (b) threshold table 0.30 to 0.90 regenerated from package CSVs or marked "not reproducible"; (c) every number in `mahsa-doc.txt` marked correct / wrong with its source row | `suffice/analysis/rebuttal_facts/*` |
| T-RUN driver + jobs [v1] | `--rebuttal` flag; 8 CSVs `rebuttal-{ss,tt}-s{0,1,2}.csv`, `rebuttal-transfer-s{1,2}.csv`; packs rebuilt on fir | smoke on 2 runs on fir: model-free policy rows equal `final-*.csv` (abs diff < 1e-9); model-scored rows' differences reported (CUSUM bound, bytes, verdicts changed); all 8 jobs finished with row counts = test runs x policies; `sbatch --test-only` and fair-share numbers in RUNLOG.md | shared |
| FIX-SUFF [v1] | columns `sufficiency_ok` (submitted) and `suff_scoped_ok` (+ its sign/size/rank parts) for every policy row; `fixsuff_compare.csv` per policy x app: submitted vs fixed, incidents-only and paper-comparable | ALWAYS_L3, LMAT and METRIC rows: fixed = submitted for every run (asserted, they never scope); the scratch result (Oracle+5% 9/15 on SS seed-0 service faults) reproduces; unit check on 1 run that out-of-scope L2 rows are counted as L1 | shared + `suffice/analysis/sufficiency.py` |
| E1 metric baselines [v1] | rows `METRIC_LOCAL(cal)`, `METRIC_TRIGGER(cal)` next to the submitted `METRIC_TRIGGER(a=0.01)`; table `e1_metric.csv` | false-alarm rate of both recalibrated baselines on held-out fault-free runs reported and within [0.5, 2] x alpha; the submitted per-run threshold for 1 run recomputed from its Prometheus export (F3(a)); table regenerates with one script; or, if Trillium stays down, the disclosure text is written | shared |
| E2 scope ablation | rows `SUFFICE-HOST` vs `SUFFICE(snap=2s)+base0.05`; table `e2_scope.csv` | the escalation windows of both variants are identical (asserted in code); table lists bytes, recall, sufficiency, container-targeting for both apps; matched-budget comparison as a separate table | shared |
| E3 false-alarm suppression | rows `SUFFICE-FA{0,25,50,75,100}[+base]`; table `e3_false_alarms.csv` (mean over 5 draws and 3 seeds) | assert: fault-overlapping decisions identical to the unsuppressed run, critical-event recall constant across levels (within 1e-9); table shows sufficiency, recall, bytes, matched rows per level, with and without +5% | shared |
| E4 simple detector | rows `SIMPLE-Z(top10)+base0.05`; table `e4_simple.csv` next to the 15M model | false-escalation rate on held-out fault-free runs reported; m=10 fixed in code before any test run is scored; same columns as SUFFICE | shared + `suffice/model/simple_detector.py` |
| E5 RCA agreement | `e5_rca.csv` per policy x method: (a) same-top1, (b) top1=target on full and retained, (c) P(correct retained given correct full) split by sufficient / insufficient, gap, Cohen's kappa | service-targeted faults only (filter asserted); both methods run on full traces of all such test incidents; one script regenerates the table from the dumps | shared + `suffice/analysis/rca_agreement.py`, `requirements-rebuttal.txt` |
| E6 contrast stability | `e6_stability.csv`: share of incidents whose selected contrast holds on held-out blocks; sufficiency per policy with the checked contrast; whether the 3 main comparisons keep their order | block split fixed in code (10 s alternating), both halves contain fault and healthy windows (asserted) | shared |
| E7 drift proxy | `e7_drift.csv`: Oracle, Oracle+5%, SUFFICE, full fidelity under restricted vs unrestricted historical reference | restricted reference contains no run with the incident's workload and intensity (asserted) | shared |
| E8 transfer seeds | `rebuttal-transfer-s{1,2}.csv`; transfer table mean +- std over 3 seeds | seed-0 row reproduces `final-transfer-s0.csv` | shared |
| E9 live overhead | `e9_overhead.csv`: median, p95 latency, throughput, with / without, 5 runs each | only if Q-007 = host available; else a commit paragraph with the protocol in the response | `suffice/live/*` |
| E10 per-CPU buffer | `e10_buffer.csv`: cap binds per run at K = 5, 10 s, shared vs per-CPU | only if per-CPU counts exist (checked and stated); else a commit paragraph | shared |
| F1 fact sheet | `research-docs/docs/f1-model-and-dataset.md` + `f1_family_counts.csv` | layer, width, head, parameter counts match `best.pt` args and a recount of parameters; family counts sum to 304 per the dataset manifest; says which items are already in the Zenodo package | `suffice/analysis/rebuttal_facts/*` |
| F2 ceiling | `f2_ceiling.csv` + paragraph in `f1`-style doc | sign / size / attribution rates per app; every failing incident classified (attribution, other) with counts summing to the total | `suffice/analysis/rebuttal_facts/*` |
| F4 per-family | `f4_per_family.csv` (and a code-defect table) | one row per family x app x policy, with n test incidents; numbers regenerate from `final-*.csv` | `suffice/analysis/rebuttal_facts/*` |
| F5 equivalence | paragraph + `f5_tost.csv` | margin, alpha, power, spreads and resulting n stated; formula cited | `suffice/analysis/rebuttal_facts/*` |
| F6 Sambasivan | `research-docs/notes/sambasivan2011spectroscope.md` | notes file from the template, read in full; one positioning paragraph | — |
| F7 sampling cost | `f7_sampling.csv` | bytes and sufficiency with / without +5% for SUFFICE and Oracle; floor share | `suffice/analysis/rebuttal_facts/*` |
| W1 supplement | `rebuttal-supplement/README.md` + tables + scripts | every reviewer question ID has a section; anonymity grep (names, cluster, username, institution) returns nothing; all links relative | `rebuttal-supplement/*` |
| W2 response | `research-docs/docs/fse-response-full.md` and `fse-response-1000.md` | every row of section 5 is answered or committed; 1000-word version counted by `wc -w` <= 1000 | — |
| W3 check | `/verify-claims` report | every number in W1 and W2 traced to a CSV row or the paper; supervisor sign-off recorded | — |

### Revision commitments (whatever is not finished, plus these)

Expert study on a sample (A-D1); Spectroscope citation and positioning (B-Q1); overview figure, an abstract with one main contribution, SUFFICE introduced in the intro (C-D1); model spec and 304-run family table in the paper (C-Q2); design recommendation on false escalations (A-D5); weeks-long drift study (A-Q4); a wider corpus from the supervisor's new traces (A-W6); live overhead if not done (E9); per-CPU buffer bound if not done (E10); simple-detector ablation if not done (E4).

## 7. Venue and timeline

- **Target venue:** FSE 2027 research track, paper #3253 (acmsmall, heavy double-anonymous).
- **Deadline:** 2026-12-18 AOE (2026-12-19 12:00 UTC).

| when (local) | what |
|---|---|
| Dec 16 day | Trillium login (Duo, user). F3(a) first. Implement E1, E2, E3, E6, E4 and the E5 dump behind `--rebuttal`; smoke test on 2 runs on trig-login01 and check that the existing rows reproduce. On the laptop: F1, F2, F5, F7. |
| Dec 16 night | 8 jobs on trillium-gpu (6 + 2 transfer) after the fair-share check and `--test-only`. E7 on CPU. F4, F6. |
| Dec 17 morning | Collect results; E5 RCA on the dumps; results summary to the supervisor. |
| Dec 17 day | W1 supplement; W2 full response; E9 / E10 if possible. Full draft to the supervisor by evening. |
| Dec 18 | Supervisor comments, W3 check, 1000-word cut, submit with buffer. |

Fallback: a job that fails or runs late becomes a Commit in the response, with the supervisor's fallback wording, and the supplement labels partial results as preliminary.
