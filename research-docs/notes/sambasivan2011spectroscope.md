# Spectroscope: diagnosing performance changes by comparing request flows

## Citation

- **APA:** Sambasivan, R. R., Zheng, A. X., De Rosa, M., Krevat, E., Whitman, S., Stroucken, M., Wang, W., Xu, L., & Ganger, G. R. (2011). Diagnosing performance changes by comparing request flows. In *Proceedings of the 8th USENIX Symposium on Networked Systems Design and Implementation (NSDI '11)*. USENIX Association. Pages: to verify.
- **In-text:** (Sambasivan et al., 2011)
- **PDF:** `research-docs/papers/Sambasivan.pdf`
- **Version:** The PDF has no USENIX proceedings banner or footer on page 1, and its pages are numbered 1 to 14 (p. 1, p. 14). It looks like an author copy of the NSDI 2011 paper, not the typeset proceedings file. The venue (NSDI 2011) is NOT printed anywhere in this PDF; the only hints are "We thank our shepherd ... the NSDI reviewers" (p. 14) and the latest reference being December 2010 (p. 14, ref [3]). All page numbers in these notes are the PDF's own 1-14. The proceedings page range will differ. To verify against the USENIX site before citing.
- **Cite key:** sambasivan2011spectroscope

```bibtex
@inproceedings{sambasivan2011spectroscope,
  author    = {Sambasivan, Raja R. and Zheng, Alice X. and De Rosa, Michael and Krevat, Elie and Whitman, Spencer and Stroucken, Michael and Wang, William and Xu, Lianghong and Ganger, Gregory R.},
  title     = {Diagnosing Performance Changes by Comparing Request Flows},
  booktitle = {Proceedings of the 8th USENIX Symposium on Networked Systems Design and Implementation (NSDI '11)},
  publisher = {USENIX Association},
  year      = {2011},
  pages     = {},
  note      = {pages, address, month: to verify; venue not printed in our PDF}
}
```

## Why it matters for our paper (2-4 lines)

Reviewer B (B-Q1/B-W1/B-D1) says this paper already establishes our core insight: diagnosis works by comparing a problem period against a non-problem period. That is true, and we must cite and concede it in the intro and related work. What it does not do is ask how the tracing policy produces (or destroys) the non-problem side. That is where our contribution lives. Used in: intro (premise), related work, discussion of the historical-reference repair.

## At a glance

| Item | Detail |
| --- | --- |
| Type | method + tool, evaluated by case studies |
| Data source | End-to-end request-flow traces from Stardust (Ursa Minor) and Dapper (Google) (p. 7) |
| Scope (country, system, domain) | Distributed storage (Ursa Minor, 5-machine setup) and some Google services incl. Bigtable (p. 6-7, 12) |
| Period | Benchmark runs of 10 to 90 minutes (p. 7); Google day-long periods (p. 3, 8, 12) |
| Sample size (N, unit) | 6 Ursa Minor case studies (5 real, 1 synthetic) + 2 Google experiences (p. 2, 8, 12); 131k-211k sampled requests per benchmark (Table 1, p. 9) |
| Main method | Group requests into categories by identical structure; KS two-sample test for timing changes; count threshold for path changes; heuristics to match mutations to precursors; rank by expected contribution; C4.5 tree for parameter differences (p. 3-6) |
| Evaluation (metric, baseline) | % of top-10 results relevant, % false-positive results, request coverage (p. 8). No competing tool as baseline. |
| Main finding (one line, with number) | Comparing a non-problem period with a problem period localised 5 real problems; e.g. 100% of top-10 relevant with 2% false positives for the config bug (Table 3, p. 10) |

## Section-by-section notes

### Abstract (p. 1)

The technique compares request flows "from two executions (e.g., of two system versions or time periods)" (p. 1). It identifies and ranks changes in the flow and/or timing. Six case studies on Ursa Minor plus "preliminary" Google experiences (p. 1).

### 1. Introduction (p. 1-2)

- The core idea is stated directly: comparison "allows one execution to serve as a model of acceptable performance; highlighting key differences from this model and understanding their performance costs allows for easier diagnosis than when only a single execution is used" (p. 1). This is the sentence that most supports Reviewer B.
- They admit a good baseline is not always available: "obtaining an execution of acceptable performance may not be possible in all cases—e.g., when a developer wants to understand why performance has always been poor" (p. 1). Note: the reason given is that no good period ever existed, not that the tracer failed to record it.
- Use cases: regression testing, component upgrades, changes over time in a deployed system (degradation, leaks, workload change) (p. 1).
- Claim: "more than half of the reported performance problems would benefit" from request-flow comparison, from their bug-tracking analysis (p. 1). No numbers, no method given.
- Terms: non-problem period ("before the change"), problem period ("after the change"), mutations (new flows in the problem period), precursors (how those requests were served in the non-problem period) (p. 1).
- Two mutation types: response-time mutations (same path, slower) and structural mutations (different path) (p. 1).

### 2. End-to-end request-flow tracing (p. 2)

- Activity records at trace points, stitched by a per-request ID into request-flow graphs (p. 2).
- Tracing "can be used continuously with low overhead, especially when request sampling is supported" (p. 2). Stardust adds "1% or less overhead" on benchmarks like SpecSFS (p. 2).
- Tracers that record thread synchronization (Magpie, Stardust, X-Trace) are a "natural fit" because they separate true structural differences from different interleavings (p. 2).
- Figure 1 (p. 2, seen as image): mocked example. Rank 1 structural mutation (7,000 requests; cache hit path becomes cache miss path with a 5,000 µs edge). Rank 2 response-time mutation (5,000 requests; same write structure, one edge goes from 10 µs to 2,000 µs, shown in red).

### 3. Behavioural changes vs. anomalies (p. 2)

- Comparison finds "distribution changes" between two sets; anomaly detection (Magpie, Pinpoint) finds rare elements within a single set (p. 2).
- Problems where the changed behaviour is common in the problem period, or where each request changes only slightly, are found by comparison but missed by many anomaly detectors (p. 2). This is the paper's argument for why a single-period view is not enough.

### 4. Spectroscope (p. 2-4)

**4.1 Categorizing request flows (p. 3).** Requests with identical structure (same string from a depth-first traversal) go into one category. Parallel branches are ordered alphabetically to avoid exponential cost (p. 3). Per category: request count, mean response time, variance, mean edge latencies and variances (p. 3). Off-the-shelf clustering was tried and dropped: groups were "too coarse-grained and unpredictable" and often merged mutations with precursors, "masking their existence" (p. 3). Figure 2 (p. 3, seen): a real striped READ graph with node labels machine__component__tracepoint and edge latencies (e.g. 3233.13 µs on one RPC branch).

**4.2 Comparing request flows (p. 3-4).** Input is "request-flow graphs from two periods of activity", non-problem and problem (p. 3). Categories hold requests from both periods. "The periods do not need to be aligned exactly with the performance change (e.g., at Google we often chose day-long periods based on historic average latencies)" (p. 3). Output: ranked list; response-time mutations show the responsible edges in red; structural mutations show a ranked list of candidate precursors (p. 3). A further step finds low-level parameters that separate a mutation from its precursors (p. 4). Figure 3 (p. 4, seen): workflow, two inputs (non-problem graphs, problem graphs) feed categorization, then two identification branches, ranking, ranked list, visualization and low-level difference tools.

Key assumption: requests that take the same path have similar response times and edge latencies (p. 4).

### 5. Algorithms for comparing request flows (p. 4-6)

Design goal: favour simplicity and limit false positives, "perhaps the worst failure mode due to developer effort wasted" (p. 4).

**5.1 Response-time mutations (p. 4).** Per category, the response-time distributions from the two periods go into a Kolmogorov-Smirnov two-sample test; reject at p < 0.05 ("almost always 5%") (p. 4). "The p-value increases with variance and decreases with the number of samples" (p. 4). Categories with "too few requests to run the test accurately are not marked" (p. 4). For flagged categories, the same test runs on each critical-path edge latency (p. 4). Non-parametric because response times "are not governed by well-known distributions" (p. 4).

**5.2 Structural mutations (p. 4-5).** Assumes "a similar workload was run in both" periods, so a rise in one path's count should match a fall in other paths (p. 4). A category with SM_THRESHOLD more problem-period requests is a mutation; SM_THRESHOLD fewer is a precursor (p. 4). The threshold "is sensitive to both the number of requests issued and the sampling rate" (p. 4). Too-small values give more false positives, but these get low rank (p. 5). A statistical test would be better but "would require obtaining many non-problem and problem-period datasets", so they did not do it; Google request structure "may change too quickly" for such models (p. 5).

**5.3 Mapping mutations to precursors (p. 5).** Three heuristics: (1) same root node (READ, WRITE...); (2) the "1:N" rule: drop precursors whose count dropped less than the mutation's count rose (optional); (3) rank remaining by string-edit distance, cost O(NM) (p. 5). Figure 4 (p. 5, seen): mutation READ NP 700 to P 1,000 (+300). Candidates: READ NP 300 to P 200 (drop 100 < 300, removed by 1:N); READ NP 650 to P 100 and READ NP 1,100 to P 600 (kept, shaded); LOOKUP and READDIR removed by root node.

**5.4 Ranking (p. 5-6).** Structural: (problem count minus non-problem count) times (difference in problem-period mean response time vs. precursors, weighted by structural similarity if several) (p. 5). Response-time: non-problem count times change in mean response time (p. 5-6). A category with both kinds is split into two virtual categories (p. 6). In plain terms: rank = how many requests changed times how much each one got slower.

**5.5 Low-level differences (p. 6).** Builds a table of requests (rows) by parameters (columns) for a chosen mutation and precursor category, labelled problem/non-problem, and fits C4.5 (p. 6). Only a sample of requests: "a minimum of 100 and a maximum of 10%" (p. 6). Interactive: the developer can drop the root parameter and rerun (p. 6). This needs the same parameters to be recorded in both periods.

**5.6 Current limitations (p. 6).** (a) Contention: mutations are found but cannot be attributed to the external process responsible (p. 6). (b) Large load differences between periods: the load change may itself be the cause; the developer must judge (p. 6).

### 6. Experimental apparatus (p. 6-7)

- Implementation: Perl and MATLAB for Ursa Minor, Prefuse for visuals; runtime dominated by edit distances and sensitive to SM_THRESHOLD (p. 6). Google version in C++, seconds of runtime, DOT visuals (p. 6).
- **6.1 Ursa Minor (p. 6-7).** About 230,000 lines of code, 20+ contributors since 2004 (p. 6). Experiments use 5 machines: one NFS server, one MDS, one trace server, two storage nodes (p. 7). Figure 5 (p. 7) is an architecture diagram (no results; I read it from the extracted text and did not render page 7).
- **Stardust sampling (p. 7):** "Request sampling is used to capture trace data for a subset of entire requests (10% by default), with a per-request decision made randomly when the request enters the system." About 200 trace points, 124 manual (p. 7). This is head-based sampling.
- **6.2 Benchmarks (p. 7).** linux-build 26 min, about 145,000 requests sampled; ursa minor-build 10 min, about 16,000 sampled; postmark-large 80 min; SFS97 90 min at 50-350 ops/s; IoZone 20 min on a 5 GB file (p. 7).
- **6.3 Dapper (p. 7).** Dapper samples "less than 0.1%" of requests (p. 7). Spectroscope was added to Dapper's aggregation pipeline, which compresses call graphs (merges identical children/siblings) (p. 7).

### 7. Dealing with high-variance categories (p. 7-8)

- High variance hurts response-time mutation detection (more false negatives via lower KS power, rarer false positives); for structural mutations only ranking is affected (p. 7-8).
- Measure: C² = (σ/µ)², C² < 1 is low variance (p. 8). Only "large" categories (more than 10 requests) are used; they are 15-45% of categories but hold more than 98% of requests (p. 8).
- Ursa Minor: at least 88% of large categories have low variance; postmark-large more than 99% (max C² 6.88); linux-build 96% (max 394); SFS97 88% (max 50.3) (p. 8). Tail partly from MDS lock contention (p. 8).
- Bigtable via Dapper: only 47-69% low variance, because Dapper's sparse instrumentation merges dissimilar paths (p. 8). More instrumentation "would serve to further disambiguate unique paths and considerably reduce C²" (p. 8). This is a direct statement that lower trace detail hurts the comparison.

### 8. Ursa Minor case studies (p. 8-12)

**8.1 Methodology (p. 8).** Three metrics: % of top-10 relevant, % false-positive results, request coverage (p. 8). Default SM_THRESHOLD 50, chosen for runtimes of 15-30 minutes on big benchmarks, lowered "when necessary" (p. 8). Most problems were diagnosed by the authors without prior knowledge of the root cause; one was re-injected (p. 8).

**8.2 MDS configuration change (p. 8-9).** postmark-large fell from 46 tps to 28 tps after a check-in (p. 8). Baseline: a run "from before the check-in" vs. one "from after" (p. 8). Structural mutations showed the MDS writing metadata to the data storage node; the regression tree pointed to data distribution parameters; root cause was deleted lines in a config file (p. 8-9).

**8.3 Read-modify-writes (p. 9-10).** Historic bug: IoZone 22 MB/s to 9 MB/s after a Linux kernel upgrade 2.4.22 to 2.6.16.11; one author had spent "several days manually mining Stardust traces" (p. 9). Re-injected: run with 16 KB client I/O vs. run with 4 KB (p. 10). All results were RMW mutations; the tree split perfectly on count ≤ 4 KB (p. 10).

**8.4 MDS prefetching (p. 10-11).** Feature gave no speedup; developers spent "a few weeks" without an answer (p. 10). Compared linux-build with prefetch off vs. on (p. 10). At SM_THRESHOLD 50, the top two results showed extra lock acquire/release in the MDS; at 10, many more results, most top ones showing extra locks (p. 10). Root cause: extra DB work by prefetching outweighed client cache gains (p. 10-11). Diagnosis was interactive (p. 11).

**8.5 Create behaviour (p. 11).** Compared the first 1,000 CREATEs with the last 1,000 in the same postmark-large run; SM_THRESHOLD 10 because of small counts (p. 11). Found an inter-component MDS/storage node loop executed more times later; root cause recursive B-tree page splits (p. 11). Figure 8 (p. 11, seen): two train-schedule plots, an early create about 4 ms and a later create about 13 ms; the later one shows many more B-C round trips during "metadata insertion". Important for us: here the "non-problem" side is simply an earlier part of the same trace.

**8.6 Slowdown due to code changes, synthetic (p. 11-12).** Spin loop added in the storage node WRITE path; normal edge latency 100 µs (p. 11). 500 µs and 1 ms delays found and localised; 6-7% false positives, 100% top-10 relevant, coverage 92% and 93% (p. 11). The 100 µs delay was not localised because of variance (p. 11-12).

**8.7 Periodic spikes (p. 12).** Copy phase rose from 111 s to 150 s, +35% (p. 12). Compared a spike run vs. a normal run; only one result (GETATTRs more frequent, not slower), judged an effect, not a cause (p. 12). KS test on intra-category variance distributions: p = 0.72, not rejected (p. 12). Conclusion: Ursa Minor did not change; Figure 9 (p. 12, seen) shows long idle gaps in request arrivals in the spike run (B) vs. dense arrivals in the normal run (A) over 5 s. Suspected client-side backup activity (p. 12). Value: "nothing changed" is itself useful.

### 9. Experiences at Google (p. 12-13)

- **9.1 Inter-cluster (p. 12).** Same load test in two clusters; many response-time mutations including in a shared Bigtable; Bigtable in the slow cluster was later found faulty (p. 12). The baseline here is a different cluster, not an earlier time.
- **9.2 Large service (p. 12).** Two day-long periods chosen from Google's per-day average latency records; many mutations but no root cause found, "due to our limited knowledge of the service" (p. 12).
- **9.3 Scale challenges (p. 12-13).** Many categories "each populated with too few requests for statistical rigor" (p. 12-13). Dapper's graph compression "affected the quality of Spectroscope's results by increasing variance, losing important structural differences" (p. 13). Clustering is inadequate; suggest semi-supervised merging and showing only the differing part of a mutation (p. 13).

### 10. Related work (p. 13)

Anomaly detection (Magpie, Pinpoint, WAP5, Xu) finds rare requests; this work finds distribution changes between two periods (p. 13). Pip compares traces to developer-written expectations; Spectroscope replaces those with "the observed non-problem period behaviour" (p. 13). IRONmodel detects model violations but did not develop diagnosis from them (p. 13). Black-box methods (Project 5, peer comparison) are "orthogonal" (p. 13). Single-process ancestors: Delta analysis (Triage) compares failing and non-failing runs; OptiScope; DARC (p. 13).

### 11. Conclusion (p. 13-14)

Request-flow comparison between "two time periods or system versions" is "a powerful new technique"; Spectroscope ranks mutations and finds precursors (p. 13-14). No future-work section beyond 9.3.

## Tables and figures explained

- **Figure 1 (p. 2):** mocked output. Shows the two mutation types and ranking. Rank 1 is structural with 7,000 requests, rank 2 response-time with 5,000. Illustrative only, not data.
- **Figure 2 (p. 3):** one real request-flow graph. Shows the level of detail Stardust records: machine, component, trace point, semantic label, per-edge latency, parallel branches.
- **Figure 3 (p. 4):** workflow. The point for us: the tool has two required inputs, and the non-problem input is as necessary as the problem input.
- **Figure 4 (p. 5):** worked example of precursor pruning with NP/P counts. Note the counts from both periods must be on the same scale for the 1:N rule to mean anything.
- **Figure 6 (p. 9):** CDF of C² for large categories on three benchmarks. x-axis is cut at C² = 1, so the high-variance tail (max 394 for linux-build, p. 8) is not visible. Linux-build jumps to about 0.9 near C² = 0, SFS97 rises slowest and is about 0.88 at C² = 1. Meaning: in a well-instrumented system, almost all categories satisfy "same path, similar cost", which is what makes the KS test work.
- **Figure 7 (p. 9):** same CDF for Bigtable in three datacenters; curves end around 0.69 (A), 0.54 (B) and 0.47 (C) at C² = 1 (read from the image). Meaning: with sparse, compressed traces, a third to a half of categories are high variance, so timing changes are harder to detect.
- **Table 1 (p. 9):** Ursa Minor. Categories 351 / 716 / 1602 (linux-build / postmark / SFS97). Large categories 25.3% / 29.9% / 14.7%. Sampled requests 145,167 / 131,113 / 210,669. In large categories 99.7% / 99.2% / 98.9%. Meaning: a small number of categories hold almost all requests; the many small categories are too small to test. (Caption says large categories are "15–29%" of categories; the body text says 15-45% because it also counts Table 2.)
- **Table 2 (p. 9):** Bigtable over 1 day. Categories 29 / 24 / 17; large 32.6% / 45.2% / 26.9%; sampled requests 7,088 / 5,556 / 2,079; in large 97.7% / 98.8% / 93.1%. Meaning: at <0.1% sampling, a full day yields only 2k-7k requests, roughly 20-100x fewer than a 26-90 minute Ursa Minor run at 10%. The authors connect the lower counts directly to sampling (caption, p. 9).
- **Table 3 (p. 10):** case-study quality. Rows (results / top-10 relevant % / FP % / coverage %):
  - MDS config: 128 / 100 / 2 / 70.
  - RMWs: 3 / 100 / 0 / 100.
  - MDS prefetch, threshold 50: 7 / 29 / 71 / 93. Threshold 10: 16 / 70 / 56 / 96.
  - Create behaviour: 11 / 40 / 64 / N/A.
  - 100 µs delay: 17 / 0 / 100 / 0. 500 µs: 166 / 100 / 6 / 92. 1 ms: 178 / 100 / 7 / 93.
  - Periodic spikes: N/A.
  Meaning: on clear changes (config, RMW, ≥500 µs delay) the top of the list is all relevant. On subtler or interactive cases (prefetch, create) more than half of results are false positives, partly because the authors count real but off-focus regressions as false positives (p. 11). A 100 µs delay on a 100 µs edge (a doubling of one edge) was missed completely.

## Key findings to cite (with page numbers)

- Comparison uses one execution "as a model of acceptable performance" and gives "easier diagnosis than when only a single execution is used" (p. 1).
- Input is request-flow graphs from a non-problem period and a problem period (p. 3, Figure 3 p. 4).
- Timing changes: per-category KS two-sample test, 5% level, also on critical-path edges (p. 4).
- Path changes: count difference above SM_THRESHOLD, default 50 (p. 4, p. 8); threshold "sensitive to both the number of requests issued and the sampling rate" (p. 4).
- Stardust overhead "1% or less" (p. 2); 10% random per-request sampling at entry (p. 7); Dapper samples "less than 0.1%" (p. 7).
- Periods "do not need to be aligned exactly"; at Google, day-long periods chosen from historic average latencies (p. 3).
- Sparse Dapper instrumentation: only 47-69% of Bigtable categories low variance, vs. at least 88% for Ursa Minor (p. 8).
- Config bug: 100% of top-10 relevant, 2% false positives, 70% coverage (Table 3, p. 10).
- Synthetic 500 µs / 1 ms delays found with 6-7% false positives and 92-93% coverage; 100 µs missed (p. 11-12, Table 3 p. 10).
- Periodic spikes: KS p = 0.72 on variance distributions; no change in the system (p. 12).

## Quotable sentences

> "Such comparison allows one execution to serve as a model of acceptable performance; highlighting key differences from this model and understanding their performance costs allows for easier diagnosis than when only a single execution is used." (p. 1)

> "Though obtaining an execution of acceptable performance may not be possible in all cases—e.g., when a developer wants to understand why performance has always been poor—there are many cases for which request-flow comparison is useful." (p. 1)

> "Note that the periods do not need to be aligned exactly with the performance change (e.g., at Google we often chose day-long periods based on historic average latencies)." (p. 3)

> "Choosing a good threshold for a workload may require some experimentation, as it is sensitive to both the number of requests issued and the sampling rate." (p. 4)

> "Request sampling is used to capture trace data for a subset of entire requests (10% by default), with a per-request decision made randomly when the request enters the system." (p. 7)

> "Additional instrumentation ... would serve to further disambiguate unique paths and considerably reduce C²." (p. 8)

## Methodology weaknesses and things glossed over

- **Same recording setup in both periods is assumed, never stated.** Count-based structural detection and the ranking formula compare raw counts across periods (p. 4-5). If the two periods were sampled at different rates, every category would look like a mutation or precursor. The paper only says the threshold depends on the sampling rate (p. 4); it never says the rate must be equal in both periods. This is the gap our paper fills.
- **No evaluation of sampling rate or trace detail on diagnosis accuracy.** They show indirectly that sparse Dapper traces raise variance (p. 8) and that compression hurts results (p. 13), but there is no controlled experiment.
- **Relevance is judged by the authors, with a different rule per case** (p. 9, 10, 11). No independent labelling, no baseline tool, no developer study.
- **Small testbed:** 5 machines (p. 7). Google results are anecdotal; one of two Google cases found no root cause (p. 12).
- **Threshold tuned interactively** (p. 8, 10-11), so Table 3 numbers depend on human choices.
- **"More than half" bug-tracker claim has no numbers or method** (p. 1).
- **Figure 6 x-axis is cut at 1**, hiding the tail the text reports (max C² 394) (p. 8-9).
- **Workload must be similar** in both periods (p. 4); large load differences are a stated limitation (p. 6). The paper does not say how to pick a matched baseline in production beyond "day-long periods based on historic average latencies" (p. 3).
- **IoZone stats sentence is unclear:** "average graph size and standard deviation is 6 nodes" (p. 7), one number for two quantities.

## Open questions the paper leaves

- How much non-problem data is enough? They avoided a statistical test because it would need "many non-problem and problem-period datasets" (p. 5). Our budget sweep (5% scheduled healthy sampling) gives one answer for kernel traces.
- What if the two periods were recorded at different fidelity (sampling rate, trace points enabled)? Not addressed. Our fidelity-matched baseline result answers this directly.
- What if the tracing policy itself only records the problem period (triggered or adaptive tracing)? Not addressed.
- Does a historical baseline from a different day work as well as a fresh one? They use day-long periods (p. 3, 12) but do not measure the effect of baseline age. Our historical-reference result and the planned drift study (A-Q4) speak to this.
- Does the method transfer to kernel event traces without request IDs? Not addressed; they rely on per-request IDs (p. 2).

## How we can use it

- **Related-work sentence (draft):** Diagnosis by comparison is well established: Spectroscope ranks differences in request-flow structure and timing between a non-problem and a problem period, using the first "as a model of acceptable performance" (Sambasivan et al., 2011). It assumes both periods were traced the same way, with the same per-request sampling, and does not ask how the tracing policy provides that baseline. Adaptive tracers that raise fidelity only on detection break exactly this assumption, which is what we measure.
- **Positioning paragraph (draft for F6):** We take the need for a healthy baseline as given; Sambasivan et al. (2011) showed that comparing problem and non-problem request flows localises performance changes, and their structural test compares raw per-category counts across periods, whose threshold they note is "sensitive to ... the sampling rate" (p. 4). Their setting records both periods continuously under one fixed sampling policy (10% in Stardust, p. 7), so the baseline exists by construction. Our question is the one their setting does not raise: when a byte-budgeted adaptive tracer decides what to record based on a detector, does a fidelity-matched baseline survive? We show it does not, even under a perfect detector, and quantify how much scheduled healthy sampling or a historical reference recovers.
- **Method to borrow:** per-category KS test with 5% level and a minimum count (p. 4); ranking by count change times latency change (p. 5) as a possible diagnosability scorer; C² as a check that kernel-trace categories are low variance (p. 8).
- **Compare with our results:** their Dapper case (<0.1% sampling, 2k-7k requests/day, high C²) is an external example of low-fidelity baselines weakening comparison (p. 7-9).
- **Weakness or reviewer comment of ours it helps fix:** B-Q1, B-W1, B-D1 (task F6).

## Relevance to FSE #3253 Reviewer B

**1. What it compares, at what granularity, with what statistics.** Two sets of request-flow graphs: a non-problem period and a problem period (p. 3; Figure 3, p. 4). Unit is the category: all requests with identical structure (p. 3). Timing: KS two-sample test per category on response times, reject at 5%, then on critical-path edge latencies (p. 4). Structure: per-category count change above SM_THRESHOLD (default 50, p. 8) (p. 4). Mutations matched to precursors by root node, the 1:N count rule, and edit distance (p. 5). Ranked by count change times latency change (p. 5-6). Low-level parameters separated with a C4.5 tree (p. 6).

**2. Where the non-problem data comes from, and whether collection must match.** The non-problem side is whatever earlier or comparable execution exists: a run before a check-in (p. 8), a run with a different client setting (p. 10), feature off vs. on (p. 10), the first 1,000 vs. last 1,000 creates of one run (p. 11), a normal night vs. a spike night (p. 12), another cluster (p. 12), an earlier day chosen from historic latency records (p. 3, 12). It requires "a similar workload" in both (p. 4) and lists large load differences as a limitation (p. 6). It never states that both sides must be traced with the same configuration or sampling rate. That is implicit: counts are compared raw (p. 4-5), the threshold "is sensitive to ... the sampling rate" (p. 4), and parameter comparison needs the same parameters in both (p. 6). In all their cases both periods come from the same always-on tracer with the same 10% sampling (p. 7).

**3. Overhead, sampling, and data amount.** Yes, but only as background. Tracing with sampling has low overhead; Stardust "1% or less" (p. 2). Head-based random per-request sampling, 10% default (p. 7); Dapper below 0.1% (p. 7), which gives fewer requests (Table 2 caption, p. 9). Categories with too few requests are not tested (p. 4); at Google many categories have "too few requests for statistical rigor" (p. 12-13). Sparse instrumentation and graph compression raise variance and lose structure, hurting results (p. 8, 13). A count test would need "many non-problem and problem-period datasets" (p. 5). There is no experiment varying sampling rate or fidelity, and no policy that removes non-problem data.

**4. Adaptive or triggered tracing, or only problem-period data.** Nothing on adaptive, triggered, or detection-conditioned tracing. The only nearby points: a good execution "may not be possible in all cases", with the example of performance that "has always been poor" (p. 1), and single-execution analysis is described as harder (p. 1) and as the domain of anomaly detection (p. 2). The paper never considers that the tracer itself could fail to record the baseline.

**5. What is established vs. not addressed.** We must concede: diagnosing a performance change by comparing problem-period data against a non-problem baseline is established here, with the explicit claim that comparison beats a single execution (p. 1) and that one execution serves as "a model of acceptable performance" (p. 1). Reviewer B is right that our premise is not new, and the paper also already uses day-long historical periods as baselines (p. 3), which is close to our historical-reference repair. What it does not address: how a tracing policy produces the baseline. In Spectroscope both periods are recorded continuously by one tracer at one fixed sampling rate (p. 7), so the baseline exists by construction. The paper does not study (a) adaptive or detection-triggered recording, (b) fidelity mismatch between periods, (c) a byte budget trade-off between fault evidence and baseline, or (d) how much healthy data is enough (it explicitly avoided this, p. 5). Our finding (a perfect oracle that records only the fault window keeps all fault events but makes 0% of incidents diagnosable, and 5% scheduled healthy sampling repairs it) is not anticipated. One caveat: their remark that the threshold depends on sampling rate (p. 4) shows they knew counts must be comparable, so a reader could argue the fidelity-matching requirement is implied. We should say we make that implicit requirement explicit and measure what adaptive tracing does to it.

## Connection to: M.Sc. thesis: performance analysis with kernel tracing (LTTng, eBPF), adaptive tracing

- Direct link to adaptive tracing: the paper shows comparison-based diagnosis depends on a recorded baseline from the same tracer at the same sampling. Any adaptive LTTng/eBPF policy that raises detail only on detection breaks this, which is the thesis argument.
- Their per-category KS test and C² check can be applied to kernel-trace "categories" (e.g. syscall or scheduling sequences per thread) to test if a healthy kernel trace is a usable baseline.
- Their Dapper experience (sparse, compressed traces raise variance, p. 8, 13) is the request-tracing analogue of low-fidelity kernel tracing modes (e.g. disabling events in LTTng to save bytes).
- Difference to keep in mind: Spectroscope relies on per-request IDs (p. 2); kernel traces usually do not have them, so categories would have to be built differently.

## To verify

- Proceedings page range, month, and address for NSDI '11 (not in the PDF).
- That this PDF matches the published NSDI version (no proceedings banner on p. 1).
- Figure 5 (p. 7) was not rendered as an image; it is an architecture diagram with no results, read from extracted text only.
- Figure 7 end values (about 0.69 / 0.54 / 0.47) are read by eye from the image.

## Terms

- End-to-end request-flow tracing: recording events at trace points across all components and joining them by a per-request ID, so each request's path and timing can be rebuilt.
- Request-flow graph: a graph for one request where nodes are trace points and edges carry the time between them.
- Category (Spectroscope): a group of requests whose request-flow graphs have exactly the same structure.
- Non-problem period / problem period: the baseline execution with acceptable performance, and the execution after the performance change.
- Mutation: a request in the problem period that was served differently (different path or slower) than before.
- Precursor: the way a mutated request would have been served in the non-problem period.
- Response-time mutation: same path as before, but slower.
- Structural mutation: the request took a different path through the system.
- Kolmogorov-Smirnov two-sample test: a non-parametric test that checks whether two samples come from the same distribution.
- SM_THRESHOLD: Spectroscope's minimum change in per-category request count for a category to count as a structural mutation or precursor.
- Critical path: the chain of events in a request that its total response time depends on.
- Squared coefficient of variation (C²): variance divided by the mean squared; below 1 means low variance.
- Head-based sampling: deciding at random, when a request enters the system, whether to trace it fully.
- Train-schedule (swim-lane) visualization: a time plot with one lane per component showing messages between them.
- C4.5 / regression tree: a decision-tree algorithm, used here to find which recorded parameters best separate problem-period from non-problem-period requests.
