# Paper structure — decisions and evidence map

Written before any prose, so the claims and the evidence are pinned to each other and
we cannot drift into writing something the data does not support.

Companion to `research-docs/submission-plan.md` (frozen plan) and `research-docs/STATUS.md` (live ledger).

---

## 1. The framing decision

**This is a measurement-and-methodology paper, not a method-beats-method paper.**

The original thesis in `submission-plan.md` §0 was:

> *"...the metric-triggered escalation that real deployments use is provably blind to
> a measurable fraction of real faults, while a kernel-level model is not."*

**That is falsified on our own data.** On the 14 held-out runs the dataset labels as
having no usable metric signature, the metric trigger's targeting *rose* (54.8 → 59.3)
and ours *fell* (54.7 → 44.3). The subset turned out to mean "weak or inert fault",
not "kernel-visible fault". It cannot go in the paper.

What the evidence does support:

> **An adaptive tracer should be judged by whether the trace it keeps can still
> diagnose the incident, per byte spent. Measured that way, a kernel-level controller
> aims as well as the alternatives at a third to a half of their cost — and the act of
> tracing adaptively introduces a failure mode nobody has reported: it destroys its own
> point of comparison.**

Contributions, in the order a reviewer should value them:

1. **Diagnostic sufficiency** as an outcome metric, with two independent instruments
   (effect-size preservation; critical-event recall) rather than detection F1.
2. **A trace replay simulator with an exact byte ledger** (validated at +4.4% against
   real on-disk CTF size), so arbitrary tracing policies are comparable on identical
   recorded incidents. Reusable beyond this paper.
3. **The baseline-destruction finding.** A perfect oracle controller keeps 100% of
   fault events and leaves 0% of incidents diagnosable. 5% scheduled full-fidelity
   sampling costs 2.4 points of bytes and recovers it.
4. **A mechanism-level account of what kernel-level adaptive tracing can and cannot
   target**, including two honest negative results.
5. **An evaluation hazard** that affects every fault-injection dataset: the injector
   container is trivially detectable and inflates results by ~19 points of targeting.

---

## 2. Scope decisions — FROZEN here

| decision | value | why |
|---|---|---|
| `code_*` families | **EXCLUDED from all results** | the dataset itself measures 3 of 5 as inert (injection == recovery); including them tests nothing and drags every aggregate |
| applications | Sock Shop (22 families) + Train Ticket (20) | |
| seeds | 3, mean ± std, never the best seed | `submission-plan.md` §5 |
| capacity | frozen 384/4 on validation loss before any test number was read | `submission-plan.md` A7/A8 |
| budget matching | every per-family comparison pinned to a common byte budget | an unmatched table let the metric trigger "win" 15 families on spend alone |
| fold coverage | 5-fold tiling, all runs tested exactly once | **IN PROGRESS** — folds 1–4 running; until they land, aggregate numbers cover 58 of 160 runs |

---

## 3. Research questions, and whether the evidence is in hand

| RQ | question | instrument | status |
|---|---|---|---|
| **RQ1** | What does it cost to keep an incident diagnosable, and what does adaptive tracing buy over fixed sampling? | sufficiency + critical-event recall vs bytes, 8 policies | **supported** |
| **RQ2** | Does a kernel-level controller aim its bytes better than metric-triggered or prior model-based control? | targeting efficiency at matched and at lower budget | **supported — as a COST claim, not a quality claim** |
| **RQ3** | Which fault mechanisms can per-container kernel sensing target, and which can it not? | mechanism grouping, budget-matched | **supported, incl. 2 negative results** |
| **RQ4** | What do the controller's knobs cost and buy? | sensing tier S0–S3, SNAP(K), linger sweeps | **supported** |
| **RQ5** | Does it transfer to an unseen application? | SS→TT, container identities blanked | **supported, single seed — label it** |

Dropped: the metric-blindness RQ. Falsified; it becomes a negative result in §7.

---

## 4. Section-by-section, with the evidence pinned

### §1 Introduction
Lead with the cost asymmetry: full kernel tracing is ~20 GB per 240 s run per host.
Then the gap: adaptive tracers are evaluated on detection accuracy, which does not
imply the retained trace can still be used. Then the five contributions above.

### §2 Related work
- **Adaptive / sampling-based tracing** — Sieve, TraStrainer, tail-based sampling.
  Position: they optimise representativeness or anomaly recall, not downstream
  diagnosability.
- **Kernel-level behaviour modelling** — Fournier et al.; our own LMAT. LMAT is the
  closest baseline and is reimplemented faithfully here, including its linger.
- **Microservice RCA datasets** — RCAEval, LEMMA-RCA, OpenRCA, Nezha. None carries a
  kernel layer; §5 of this paper is the reason that matters.
- **Conformal prediction for systems** — justifies the calibrated trigger over an
  F1-tuned threshold.

### §3 Problem formulation
Define the action space as *real LTTng operations* (this is what makes the simulator
honest): levels L0–L3, container scope, event-class mask, retroactive snapshot
SNAP(K), linger. Define **diagnostic sufficiency** and **targeting efficiency**
formally. State the budget constraint.

> Table 1: the action space, each row with its `lttng` equivalent.

### §4 Approach
- 4.1 Per-(100 ms window, container) representation; `pid_ns` → container via
  `docker top` PIDs (note the intended ns-inode table does not exist in the data).
- 4.2 Three-level encoder: cell MLP → set transformer across containers → causal
  transformer across time. Heads: class histogram (Poisson), duration (multinomial
  over 16 log bins), syscall outcome, presence.
- 4.3 Conformal p-values per container, per-container reference. CUSUM with **both**
  bound and drift calibrated on fault-free data.
- 4.4 The collective (system-level) trigger, for faults that move every container a
  little.
- 4.5 **Scheduled baseline sampling** — motivated by the §7 finding, not bolted on.

### §5 The replay simulator
This section is a contribution, so it gets its own.
- byte cost from CTF 2 metadata, per event class
- what it filters: class mask, container scope, temporal gate, SNAP, ring buffer
- **validation: +4.4% against real on-disk size**, and the identity check (ALWAYS_L3
  retains exactly 100%)
- the ring-buffer model, and that it is optimistic (global pool, not per-CPU)

> Figure 1: policy → retained trace → the two sufficiency instruments.

### §6 Evaluation setup
Dataset (304 runs, 60/120/60 phase structure, `code_*` excluded and why), splits,
capacity selection on validation, 3 seeds, 5-fold tiling, baselines and how each is
calibrated at the same α.

> Table 2: families, counts, scope, mechanism group.

### §7 Results

**7.1 RQ1 — the cost of staying diagnosable.**
> Table 3: headline, both applications, mean ± std.
Key rows: ours at 25.0% bytes / 55.0 targeting on TT vs LMAT 34.9% / 50.7;
metric trigger 77.0% / 60.3. Full tracing 100% / 44.1 (it cannot aim at all).

**7.2 The baseline-destruction finding.** ORACLE: 100% fault-event recall, **0%**
diagnosable. +5% scheduled sampling → 41.7% diagnosable for 2.4 points of bytes.
This is the paper's most transferable result and should not be buried.
> Figure 2: diagnosability vs baseline duty cycle.

**7.3 RQ2 — targeting per byte.**
Ours 61.5 targeting at 40.7% bytes (Sock Shop) vs metric trigger 57.0 at 78.1%.
State plainly: **at matched budget LMAT ties us**; our gain is cost, not quality.
> Figure 3: targeting vs bytes, Pareto, both applications.

**7.4 RQ3 — what the controller can and cannot target.**
> Table 4: mechanism groups, budget-matched.
WIN: per-service cgroup limits (`svc_mem_cap` 80.7 vs 66.4), net/dependency on
Train Ticket (+10.3). LOSE: host-wide resource (`noisy_neighbor` 36.5 vs 48.3).
The rule: **we win when the fault changes WHICH container misbehaves; we lose when it
changes HOW one container behaves internally, or changes everything at once.**

**7.5 RQ4 — the knobs.**
> Table 5: sensing tier. Targeting flat 55.4–55.8 while the floor goes 11%→51%.
> Table 6: SNAP(K) with ring-buffer truncation (K≤2 s always reachable; K=10 s
> truncated 0.90×/run).
> Table 7: linger — **non-monotone in bytes**, because each re-escalation fires a
> fresh snapshot. 0 s costs 55.8%, 2 s costs 49.0%.

**7.6 RQ5 — transfer.** SS→TT, names blanked: 52.9 targeting vs 48.4 floor, more
conservative (12.1% bytes), recovers less (15.8% fault events). Single seed, labelled.

### §8 Discussion
- **Negative result 1: metric-blindness is not where kernel sensing wins.** Report the
  numbers. Explain why the subset is mostly inert faults.
- **Negative result 2: diagnosability tops out at ~45%** for us against 75% for full
  tracing. Less than half of incidents stay diagnosable. Say it.
- **Evaluation hazard: the injector container.** ~19 points of targeting, and the
  blinding rule we used.
- Operational guardrails: spend ~5% on scheduled baseline; K=2 s is the knee;
  linger ≥2 s is free; pick the sensing tier on budget, not on expected accuracy.

### §9 Threats to validity
Single-host; two applications; replay is counterfactual not live (and we cannot
re-measure overhead — the collection VMs are deleted, state it); the ring-buffer model
is optimistic; `code_*` excluded and why; fold coverage; transfer is one seed.

### §10 Conclusion and future work

---

## 5. Figures and tables — the full list

| id | content | source |
|---|---|---|
| T1 | action space ↔ LTTng operations | `replay/policies.py` |
| T2 | dataset: families, counts, scope, mechanism | `verdicts.csv` |
| T3 | headline, both apps, mean ± std | `final_tables.py` table 1 |
| T4 | mechanism groups, budget-matched | `where_we_win.py` |
| T5 | sensing tier S0–S3 | `final_tables.py` table 2 |
| T6 | SNAP(K) + ring-buffer truncation | `final_tables.py` table 3 |
| T7 | linger + oscillation | `final_tables.py` table 4 |
| T8 | capacity sweep, **validation loss only** | `submission-plan.md` A8 |
| F1 | DONE `figures/fig1_replay.pdf` — also authored as `figures/F1drawio.drawio` | `analysis/figures.py f1` or draw.io export |
| F2 | DONE `figures/fig2_duty.pdf` | `analysis/figures.py f2` |
| F3 | DONE `figures/fig3_pareto.pdf` - targeting AND diagnosability vs bytes, both apps | `analysis/figures.py f3` |
| F4 | DONE `figures/fig4_timeline.pdf` — TWO incidents, one handled one missed | `analysis/figures.py f4` |

All four are drawn and referenced from the prose. F1 exists twice: a matplotlib
version for a toolchain-free build, and `F1drawio.drawio` for hand editing -- exporting
the latter over `fig1_replay.pdf` needs no change to the LaTeX. F1 is still the one to
drop first if the page budget bites.

F4 draws TWO runs, not one: `slow_db_aggressive_steady_r2` (service-scoped, the
controller locks on) and `fork_storm_aggressive_steady_r5` (host-wide, it never
does). Both were chosen before drawing -- the first is the median run of its
family by targeting, the second is the family's only run. Showing only the
success would be a demonstration; showing both is evidence.

---

## 6. What must not appear in the paper

- "provably blind" / any claim that metrics miss faults kernels catch — **falsified**
- any `code_*` number
- the best seed, or any capacity choice justified by a test number
- an unmatched-budget per-family comparison
- live overhead figures presented as newly measured — the VMs are deleted

---

## 7. FSE 2027 Research Track compliance

From the CFP. The first three are **desk-reject** conditions, not style notes.

| requirement | status |
|---|---|
| `\documentclass[acmsmall,screen,review,anonymous]{acmart}` — single column, NOT `sigconf` | **fixed** in `main.tex` |
| 18 pages text+figures, +4 references (major revision: 20+4) | watch as we write |
| Heavy double-anonymous, maintained through all reviewing *and* any revision response | authors anonymised; real block in `AUTHORS.txt` |
| `Data Availability` section after Conclusion, not counted in the page limit | **added** |
| ORCID for every author before camera-ready | Yuvraj needs one |

### The anonymity trap specific to this paper

**LMAT is our own prior work and it is the closest baseline.** Every mention must be
third person — "the prior work of X", never "our prior work". This appears in the
abstract, related work, the baseline description, and §7.3. Easy to get wrong in four
places.

Also: no author-revealing URLs, so the replication package needs an anonymous archive
service at submission time. No acknowledgements section.

### What the CFP tells us to lean into

The call explicitly encourages *"submissions that facilitate reproducibility by using
available datasets or making the described tools and datasets publicly available"*.
Our replication story is unusually strong and should be visible in the abstract, not
buried in Data Availability: the replay simulator plus the 22 GB of derived
extractions let anyone re-run every policy comparison **without the 8 TB of raw
traces**, and the 9 MB of results CSVs regenerate every table with one script.

### Early rejection changes how we write the opening

The CFP allows rejection on consistently negative early reviews, *with fewer than three
reviews*. So the contribution has to land in the first two pages. The abstract and
introduction must state the reframing (sufficiency, not detection accuracy), the
simulator, and Finding 1 — before any reviewer reaches the results and sees that the
matched-budget comparison is a tie.

Evaluation criteria named in the CFP: originality, importance of contribution,
soundness, evaluation, presentation quality, comparison to related work. The soundness
and comparison axes are our strongest; "importance" is the one the framing has to earn.

---

## 8. Related work: what adversarial verification changed (2026-10-03)

A 112-agent verification pass over the literature found that **two framings in the
current draft do not survive contact with the published record**. Both must change
before submission; a reviewer who knows this literature will find them in minutes.

### 8.1 "Runtime-adaptive tracing is the gap" — FALSE, drop it

| work | what it already does |
|---|---|
| Dapper `sigelman2010dapper` | **Section 4.4 is literally titled "Adaptive sampling."** |
| Canopy `kaldor2017canopy` | multi-level trace detail, human-declared in a sampling policy; introduced *specifically* to curb overhead |
| TraStrainer `huang2024trastrainer` | adapts sampling from **live system runtime state**; FSE'24 Distinguished Paper |
| Hindsight `zhang2023hindsight` | **retroactive sampling** — always generate into memory, ingest only on symptom. This is the published relative of our SNAP(K) |

We cannot claim to be first to vary fidelity at runtime. What survives is narrower
and still defensible: **actuation on kernel trace fidelity at the source, per 100 ms
window and per container.** Everything above samples *application-level traces*, and
all of it decides what to *keep* rather than what to *record*.

### 8.2 UniSage is the closest related work, not background

`zhu2025unisage` (arXiv:2509.26336, arXiv-only) explicitly names our gap — that
sampling frameworks discard data before its diagnostic value is known — and
evaluates downstream RCA accuracy on what it retained. Two of three adversarial
verifiers **refuted** the claim that nobody measures this.

The distinction is real but must be stated precisely, not hand-waved:

- UniSage runs detection and RCA over the **full ingested stream**, then reduces
  storage. It is post-ingestion compression; the full-fidelity data must already
  have been collected and paid for.
- It operates on **application-level OpenTelemetry traces and logs**, in 20-minute
  blocks at service scope.
- It never raises or lowers instrumentation fidelity. There is no per-100 ms,
  per-container actuation.

**Action:** §2.1 must cite UniSage and say this in two sentences. Any sentence in
§1 or §8 of the form "nobody measures whether the kept trace is still usable" must
be narrowed to "nobody measures this for data that was never collected in the
first place."

### 8.3 What Dapper gives us for free

Dapper asserts that sampling as aggressive as 0.01% does not harm analyses, but
supports this **only with experience reports and case studies** — never a
controlled measurement of diagnostic outcome against fidelity. It also concedes
the argument fails for low-traffic and non-recurring events. That is the absence
this paper's evaluation fills, stated by the field's most-cited tracing paper.
Its Table 2 (1/1 sampling = 16.3% latency overhead, 1/16 = 2.12%, 1/1024 = -0.20%)
is the canonical overhead-vs-fidelity measurement to motivate §1.
