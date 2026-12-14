# FROZEN PLAN — adaptive tracing paper

**Frozen 2026-10-01. Deadline: T0 + 33 h.**
This file is the contract. If a later decision contradicts this document, this document wins
unless we deliberately amend it here with a dated note. No hallucinating a different plan.

Working name: **SUFFICE** — *Sufficiency-Driven Adaptive Tracing*.
(Alternatives if the name is disliked: ENOUGH, FRUGALTRACE, PARSIMONY. Checked and **rejected**:
KAIROS — collides with an S&P'24 provenance-based APT detector in exactly this domain;
PARSIMON — collides with NSDI'23 network simulation.)

---

## 0. The one-sentence thesis

> An adaptive tracer should be optimised for **downstream diagnostic sufficiency under a byte
> budget**, not for anomaly-detection accuracy — and once you measure it that way, the
> metric-triggered escalation that real deployments use is provably blind to a measurable
> fraction of real faults, while a kernel-level model is not.

Two things make this publishable rather than incremental:

1. **A new, checkable outcome metric** (diagnostic sufficiency) that the field has not been
   measuring, with three independent ways to establish it.
2. **A trace replay simulator** that makes every tracing policy comparable on identical
   recorded incidents, with exact byte accounting, so the Pareto curve is measured and not
   simulated hand-wavingly.

---

## 1. Scope decisions — FROZEN

| decision | value | why |
|---|---|---|
| Primary application | **Sock Shop, 170 runs** | all 27 families incl. the 5 `code_*`, `dns_delay`, `queue_backlog`; complete load CSVs |
| Secondary | **Train Ticket, 134 runs** — for RQ3 cross-app transfer only | 103/134 lack load CSV; 3 families not comparable |
| Window | **100 ms** | matches LMAT's Sock Shop unit, divides the 240 s run into 2400 |
| Attribution unit | **container** | `target_service` in ground truth is a container name |
| Modalities used at **deployment** | **kernel only** | that is the claim |
| Modalities used at **training** | kernel + metrics + logs + spans (auxiliary heads) | distillation, not input |
| Blueprints track | **not used.** Independent paper. | it is WIP; results from here feed it later |
| Live overhead re-measurement | **NO** — every collection VM is deleted | use the existing measured harness numbers + replay cost model, and say so |

**Cut order if we fall behind** (cut from the bottom, in this order):
1. Train Ticket entirely → RQ3 becomes leave-one-family-out on Sock Shop only.
2. The learned/CMDP controller → keep the calibrated threshold policy only.
3. The SNAP(K) sweep → report a single K = 2 s.
4. The cross-modal auxiliary heads → kernel-only self-supervision.

**Never cut:** the replay simulator, the sufficiency metric, the metric-trigger baseline.

---

## 2. Research questions

| | question | what proves it |
|---|---|---|
| **RQ1** | Does an adaptively retained trace remain **sufficient to diagnose** the incident, and at what byte cost? | sufficiency-vs-bytes Pareto curve per family, vs 7 baselines |
| **RQ2** | Does a kernel-level model trigger on faults that **metric-triggered escalation cannot see**? | the `no_metric_signature` subset, pre-registered |
| **RQ3** | Does it generalise to **unseen fault families** and a **different application**? | leave-one-family-out (27 folds); SS→TT and TT→SS transfer |
| **RQ4** | What does the sensing tier **cost**, and how is detection latency traded against retroactive capture? | replay cost model; SNAP(K) sweep |
| **RQ5** | **Where does it fail, and why?** | failure taxonomy; the Go-vs-Node `code_*` split |

RQ2 and RQ5 are the two that make this interesting rather than merely competent. RQ5 is a
*feature*: we have measured families where no amount of kernel tracing helps, and saying so is
worth more than another two points of F1.

---

## 3. §4 of the user's brief: proving we do not lose RCA-critical context

Three independent proofs, all computable from the preprocessed pack, **none requiring an LLM
agent or the blueprints work**. Report all three; they fail differently.

### P1 — Effect-size preservation (primary, automatic for all 27 families)

For family *f*, using **full-trace** features, fit a sparse separator between injection windows
and baseline windows (regularised logistic regression on the per-(container, window) feature
vector; the top-|Cohen's d| features are the interpretable version). This defines the family's
**diagnostic statistic** `D_f` and its effect size on full data.

Recompute `D_f` on the **retained** trace. Retention is *sufficient* for that run iff:

- (a) the **sign** of the effect is preserved,
- (b) at least **80%** of the full-data effect size (Cohen's d) survives, and
- (c) the **top-1 container ranking** under `D_f` is unchanged.

Report the fraction of runs passing (a)∧(b)∧(c), per family, per byte budget. Threshold 80%
is pre-registered here and not tuned.

### P2 — Downstream-task sufficiency

Train a 27-way fault-family classifier **on full-trace features only**. Evaluate it, frozen, on
**retained-trace features**. Accuracy retained / accuracy full, per budget. A frozen classifier
means the retained trace must carry the information in the same representation — a harder and
more honest test than retraining.

### P3 — Critical-event recall (the information-loss audit)

Ground truth gives `injection_start_utc`, `injection_end_utc` and `target_service`. Define
critical events = events in the injection window attributable to the target container. Report
the fraction retained. For host-scope faults (`target_service: "host"`) use all containers.

This is the one a reviewer will check first, and it is the one that can be computed with no
modelling assumptions at all.

### Validity cross-check (do this, it is cheap and it is what sells P1)

For four families the dataset already pre-registers a *mechanism-level* signature. Confirm
`D_f` agrees with domain knowledge rather than with an artefact:

| family | known signature | source |
|---|---|---|
| `svc_net` | TCP retransmission 51.9–61.8% vs 0% baseline | CAMPAIGN-ISSUES 25 |
| `noisy_neighbor` | runqueue delay inflation | blueprint `cpu-contention-co-tenant` |
| `slow_db` | socket-wait syscall inflation ≈36.8× on SS | blueprint `db-latency-dependency-wait` |
| `fd_exhaustion` | front-end restart-loops exactly 9× per injection | CAMPAIGN-ISSUES 22 |

If `D_f` does not recover these, the generic statistic is measuring the window rather than the
fault — which is the exact failure mode that killed the `slow_db` replacement target
(`container_fs_writes_total` read 0.48 in **every** family). **Run the specificity check across
families before believing any `D_f`.**

---

## 4. §7 of the brief: the controller's action space

Every dimension below maps to a real LTTng operation. Nothing here is hypothetical — the
mapping is the reason the replay simulator is honest.

### Dimension 1 — Fidelity level (per 100 ms window)

| level | what is recorded | real LTTng equivalent |
|---|---|---|
| **L0 — OFF** | nothing written | `lttng stop` / all rules disabled |
| **L1 — SKELETON** *(always on; the sensing tier)* | `sched_switch`, `sched_wakeup`, `sched_process_{fork,exec,exit}` + a 12-syscall I/O boundary set (`read, write, sendto, recvfrom, sendmsg, recvmsg, epoll_wait, poll, futex, openat, close, accept4`), entry+exit, all containers | `enable-event -k --syscall read,write,…` + named tracepoints |
| **L2 — TARGETED** | the full curated profile, **restricted to a chosen container set** | full rules + `lttng track --kernel --pid=<set>` |
| **L3 — FULL** | all 13 rules, all containers — *exactly what the dataset recorded* | the campaign's own configuration |

L1 is what the model consumes at all times. Its byte cost is measured, not assumed, and it is
the denominator of the "overhead we always pay" claim.

### Dimension 2 — Scope

`S ⊆ containers` for L2, chosen by per-container anomaly score. 14 containers on Sock Shop.
Realisable via LTTng PID tracking. **This is the dimension LMAT does not have, and it is what
turns detection into localisation.**

### Dimension 3 — Event-class mask

Subset of {12 tracepoint families} ∪ {6 syscall buckets: file-I/O, net-I/O, sync/futex,
process, memory-mapping, misc}. Used for the information-per-byte knapsack. Realisable via
`enable-event` / `disable-event`.

### Dimension 4 — Retroactive snapshot `SNAP(K)`

Ring buffer always running at L3; on escalation, flush the preceding **K ∈ {0, 1, 2, 5, 10} s**.
Realisable via LTTng **snapshot mode** (`lttng snapshot record`). This is the differentiator:
every adaptive tracer's structural weakness is that it starts recording *after* the interesting
part, and the dataset lets us measure exactly what the pre-trigger seconds are worth.

### Dimension 5 — Linger `L`

After the score falls below threshold, keep recording for `L ∈ {0, 1, 2, 5} s`. Suppresses
oscillation. LMAT has this; we sweep it rather than fixing it.

### The policy

```
π(window t) → (level_t, S_t, mask_t, snap_t)
    given  per-container conformal p-values from the model
           remaining byte budget
           hysteresis state (linger timer, last level)
```

Implementation: **calibrated threshold policy**, not RL. Escalate container *c* when its
sequential CUSUM over conformal p-values crosses a bound chosen for a nominal false-escalation
rate α. Within the budget, allocate event classes by measured information-per-byte (knapsack).
A learned policy is explicitly out of scope — it will cost more rebuttal than it earns.

### Baselines, all evaluated in the same action space

| baseline | description |
|---|---|
| `ALWAYS-L3` | record everything — upper bound on cost and on sufficiency |
| `ALWAYS-L1` | skeleton only — lower bound |
| `PERIODIC(d)` | L3 on a duty cycle *d*, matched byte budget |
| `RANDOM(d)` | L3 on random windows, matched byte budget |
| `METRIC-TRIGGER` | escalate on 3σ deviation of any Prometheus series — **what real deployments do.** Note its 5 s metric step is a genuine, reportable handicap |
| `LMAT` | our own prior work: global on/off from MAD-normalised event+duration CE, no localisation |
| `ORACLE` | knows `injection_start_utc` and `target_service` — upper bound on triggering |
| **`SUFFICE`** | ours |

---

## 5. The model

### Input representation — per (run, 100 ms window, container)

Container key = **`pid_ns` inode** from the event context, resolved to a container name via
`top_*`/`ps_threads_*` snapshots + the PPID tree. (**The ns-inode→name table that
`collect_trace.sh` intends to write does NOT exist in the data — see
`microservice-trace-dataset.md` §5.** This indirect route is the verified one.)

### Three levels

- **L1 — event encoder.** Causal Transformer over the event token sequence within one
  (container, window). Token = sum of embeddings over
  `(event_class, syscall_id, entry|exit, retstat, log-duration bin, log-delay bin, tid-role)`.
  Reuse `models/Transformer.py` + `models/Embedding.py`. Max 512 tokens (reservoir-sample
  beyond that, keeping the full histogram separately so nothing is lost for counting).
- **L2 — system encoder.** **Set Transformer over the containers present in that window**, with
  learned container-identity embeddings. **No explicit edge inference** — inferring exact
  container→container edges from `sock_*`/`tcp_*` in the time available is the single highest-risk
  component and attention over the set gets most of the benefit. *(Decision recorded so we do
  not relitigate it at hour 20.)*
- **L3 — temporal encoder.** Transformer over a rolling 60-window (6 s) sequence of system
  states, predicting the next window.

### Heads

| head | target | role |
|---|---|---|
| next-event | event-type distribution | LMAT's objective, kept for comparability |
| duration | ordinal log-duration bins (6) | LMAT's second objective, kept |
| **class-histogram** | next window's per-class event counts (Poisson NLL) | the scalable replacement for token-level prediction |
| **aux: metrics** | next window's cAdvisor/node deltas for this container | cross-modal distillation |
| **aux: logs** | next window's log-line rate + error-line rate | cross-modal distillation |
| **aux: spans** | next window's span count + latency quantiles | cross-modal distillation (partial coverage) |

Aux heads are **training-only**. At deployment the model sees kernel alone. Losses weighted;
report an ablation with them off.

### Scoring and calibration

Per (container, window) surprise = weighted sum of head NLLs. Convert to a **conformal p-value**
against held-out *baseline* windows (the 60 s pre-injection phase of training runs + the 10
`normal` runs). Aggregate per container with a CUSUM sequential test.

This replaces LMAT's F1-tuned threshold and yields an operator-facing guarantee: *"at nominal
α = 0.01, measured false-escalation rate on fault-free time is X."* Report nominal vs achieved —
if conformal coverage holds, that alone answers the JSS Threats-to-Validity concession.

### Splits — FROZEN, and they must not leak

- **Train**: baseline-phase windows (first 60 s) of runs in the training fold + 7 of the 10
  `normal` runs. **The model never sees an injection window during training.** It is a
  density model of normal, not a classifier.
- **Calibrate**: baseline windows of held-out runs + 1 `normal` run → conformal quantiles,
  CUSUM bound, linger.
- **Test**: injection + recovery windows of held-out runs + 2 `normal` runs (pure false-alarm
  measurement).
- **Fold structure**: (i) by-run 5-fold for the headline; (ii) **leave-one-family-out, 27 folds**
  for RQ3; (iii) SS↔TT for cross-application.

Seeds: 3 per configuration (`{0,1,2}`), report mean ± std. Non-negotiable — the JSS paper did
3 seeds and a reviewer will expect no less.

---

## 6. The replay simulator — specification

**This is the methodological backbone. Build it second, right after extraction, not last.**

```
replay(trace_pack, policy) → (retained_pack, byte_ledger, event_ledger)
```

### Cost model (exact, not estimated)

Per-event byte cost is computed **once per trace from the CTF metadata**: event header +
declared context fields (`pid, tid, procname, cgroup_ns, pid_ns, net_ns, mnt_ns, ipc_ns,
user_ns`) + the event's own payload field sizes. Packet headers amortised per
(CPU, channel, packet). Extraction dumps this per-event-type size table so the ledger is
reproducible. **Validate once** against the real on-disk `channel0_*` byte count for one run:
`Σ (count × size) + packet overhead` must land within a few percent of the actual file size.
*If this check fails, the cost model is wrong and must be fixed before any Pareto curve is
plotted.*

### What it filters

1. event-class mask (13 rules → 18 buckets)
2. container scope (via resolved `pid_ns`)
3. temporal gate (per 100 ms window, from the policy)
4. retroactive flush `SNAP(K)` — on a 0→escalated transition, retroactively mark the previous
   `K` seconds as retained at L3
5. a **ring-buffer model** for `SNAP`: the buffer holds at most `32 × 8 MiB` per CPU on Sock
   Shop (96 on TT), so `K` is capped by what the buffer could actually have held at that
   moment's event rate. **Report when K is buffer-limited** — a reviewer who knows LTTng will
   look for exactly this, and getting it right is cheap.

### What it outputs

- `bytes_retained` total and per (family, run, container, window)
- `events_retained` per class
- the retained feature pack, in the **same schema** as the full pack, so P1/P2/P3 run unchanged
- a decision trace (window → level, scope, why) for qualitative figures

---

## 7. §6 of the brief: every metric we collect

Collect all of it. Choose what to report later. Everything goes to one tidy CSV per run plus
W&B (already wired in `train_sockshop.py`).

### A. ML training health — per step / per epoch, train / val / test

- next-event: CE, **perplexity**, top-1, top-5 accuracy
- duration: ordinal BCE, exact-bin accuracy, ±1-bin accuracy, Spearman ρ vs true duration
- class-histogram head: Poisson NLL, MAE, R² per class
- aux heads: metric MSE + R²; log-rate Poisson NLL; span-latency KL
- optimisation: grad-norm (pre/post clip), LR, AMP loss scale, per-head loss weights, **step
  time, tokens/s, GPU util, peak GPU memory**, epoch wall-clock
- generalisation: train−val gap per head, early-stop epoch, best-checkpoint step
- **calibration**: ECE on next-event; **conformal coverage nominal vs achieved** on held-out
  baseline; reliability-diagram data
- breakdowns: val loss per container, per family, per intensity (`aggressive`/`subtle`), per
  workload (`steady`/`burst`)

### B. Detection and localisation

- window-level: AUROC, AUPRC, F1 @ calibrated α, precision, recall
- run-level: detection rate; **time-to-detect** = seconds after `injection_start_utc`;
  **false-alarm rate per fault-free hour** (measured on `normal` runs *and* on baseline phases)
- localisation: **Top-1 / Top-3 / MRR on `target_service`**, over the runs where
  `target_service != "host"`
- breakdowns: per family; **the `no_metric_signature` subset separately (this is RQ2)**;
  `aggressive` vs `subtle`; `steady` vs `burst`; SS vs TT

### C. Tracing / controller — the core table

- `bytes_retained` absolute and as % of `ALWAYS-L3`
- **P3 critical-event recall**
- **P1 sufficiency pass-rate** (sign ∧ ≥80% effect ∧ top-1 rank), per family
- **P2 frozen-classifier accuracy** on retained vs full
- escalations per run, mean escalation duration, **level transitions per run** (oscillation)
- the **sufficiency-vs-bytes Pareto curve** and its AUC, per policy
- `SNAP(K)` sweep: sufficiency gain per K, and how often K was buffer-limited
- linger `L` sweep
- per-family byte cost — *which faults are expensive to catch* is a genuinely useful finding

### D. Cost / overhead (model-side; no live re-measurement possible)

- inference latency per window (ms) on H100 and on CPU, p50/p95/p99
- windows/s throughput vs. the 10 windows/s real-time requirement at 100 ms
- parameters, FLOPs/window, model size on disk
- projected always-on sensing cost: L1 bytes/s vs L3 bytes/s from the replay ledger
- cite the existing measured harness numbers (baseline / lttng_only / lmat_sync / lmat_async)
  and **state plainly that the VMs are deleted and these are not re-measured**

---

## 8. §8 of the brief: making data loading not the bottleneck

### The one-pass extraction contract

There is time for **exactly one** full pass over 8 TB. The extractor must emit, in that single
pass, everything needed by the model **and** the replay simulator **and** the byte ledger.
Anything forgotten cannot be recovered without another pass we cannot afford.

Per `(run, window_idx, container)` emit:

| group | fields |
|---|---|
| keys | run_id, app, family, intensity, workload, repeat, window_idx, t_start_monotonic_ns, t_start_utc_ns, container_id, pid_ns, cgroup_ns, net_ns |
| labels | phase ∈ {baseline, injection, recovery}, is_target_container, verdict |
| counts | per-event-type counts over the full vocabulary (sparse) — **this is the byte ledger's input** |
| durations | per syscall: count, Σ, Σ², and a 16-bin log-duration histogram (entry→exit matched per tid) |
| scheduler | sched_switch count, sched_wakeup count, **runqueue delay** (wakeup→switch) mean/p95, involuntary-switch count, migrations |
| network | tcp retransmit count, skb tx/rx counts and bytes, socket syscall counts, distinct peer count |
| block | block_rq_issue/complete counts, bytes, service-time histogram |
| process | fork/exec/exit counts, distinct tids, **max tid lifetime** (catches restart loops) |
| tokens | up to 512 event-type ids in order (+ reservoir sample beyond), for the L1 encoder |
| cost | per-event-type byte size table (once per run, from CTF metadata) |

Plus per run: the resolved `pid_ns → container` map, the clock anchors, and the metrics / logs /
spans summaries aligned to the same 100 ms grid (for the auxiliary heads).

### Sizing — why this is not a bottleneck

170 runs × 2400 windows × ~14 containers ≈ **5.7 M rows**. Dense feature vector ≈ 512 fp16 =
1 KB → **~6 GB**. Token array ≈ 5.7 M × 512 × int16 ≈ 5.8 GB (sparse in practice: most
(container, window) cells are far below 512 events). **Total pack ≤ 25 GB for Sock Shop,
≤ 50 GB for both applications.**

That fits in RAM on any node (767 GB on CPU nodes, and the GPU partitions bill CPU and memory
at **zero**, so request all 96 cores and `--mem=0`).

### Storage layout — RAM-resident, zero-copy

- **One `.npy` memmap per array per split**, plus one Parquet index. **Never one file per
  sample** — inode quota is at 1.97 M of 10 M.
- Stage the pack to `$SLURM_TMPDIR` (node-local) or `/dev/shm` at job start, then `np.memmap`.
  After first touch it is page-cache resident and the DataLoader does zero real I/O.
- `num_workers=8`, `pin_memory=True`, `persistent_workers=True`, batch assembled by fancy
  indexing into the memmap — no per-sample file opens.
- BF16 throughout, `torch.compile`, gradient checkpointing only if memory demands it.

**Extra space on Trillium: not needed.** The pack is ~50 GB against 11 TB free. The existing
8 TB stays as-is; we read it once and never write near it. *(If the extraction turns out to need
scratch space for intermediates, that is the moment to take up the offer — not before.)*

### Extraction compute budget

Pure-Python `bt2` iteration, ~200 k events/s/core (**verify in hour 1 and re-plan if wrong**).
At ~300 M events per 20 GB run → ~25 min/run single-core. 170 runs on **one 192-core node in
parallel ≈ 30–45 min wall clock**; I/O ≈ 3.4 TB / 30 min ≈ 1.9 GB/s, within VAST's reach.
Request **4 nodes** on the CPU partition for headroom and to pick up Train Ticket in the same
window. Job array, one task per run, resumable (skip a run whose output already exists).

---

## 9. Timeline — 33 hours

| window | work | gate |
|---|---|---|
| **T+0 → T+2** | write the extractor; run it on **one** run; validate: container resolution, phase labels, duration matching, **byte-ledger vs real file size** | ⛔ do not launch the array until the byte check passes |
| **T+2 → T+3** | launch SS job array (170); launch TT (134) behind it | |
| **T+2 → T+5** | *in parallel*: build the replay simulator against the single validated run | |
| **T+3 → T+4** | validate array output: row counts per family, no empty containers, no NaNs | ⛔ gate on this |
| **T+4 → T+6** | assemble the pack; implement the model; smoke-train on one fold | |
| **T+6 → T+12** | full training: 5-fold by-run, 3 seeds, on 4×H100 (`compute`, 24 h limit) | |
| **T+8 → T+14** | *in parallel on CPU*: baselines + P1/P2/P3 harness on full traces | |
| **T+12 → T+18** | replay all policies × budgets; produce the Pareto curves | |
| **T+14 → T+20** | leave-one-family-out (27 folds — cheap, the model is small) and SS↔TT | |
| **T+18 → T+22** | tables, figures, ablations | |
| **T+20 → T+31** | write the paper | |
| **T+31 → T+33** | buffer. **Reserved. Do not plan work here.** | |

Parallelism is the point: extraction, replay-simulator development, and baseline implementation
do not depend on each other.

---

## 10. Risk register

| risk | likelihood | mitigation | tripwire |
|---|---|---|---|
| `bt2` Python iteration slower than 200 k ev/s | **medium** | fall back to `babeltrace2 --output-format=ctf` field filtering, or sample 1-in-N events for the token stream while keeping exact counts | measured in hour 1; if < 80 k ev/s, cut to 60 runs stratified across all 27 families |
| Container attribution fails for some events | medium | three-tier fallback: `pid_ns` → pid→container map → procname heuristic → `__unattributed__` bucket (reported, not hidden) | > 5% unattributed on the validation run |
| Byte cost model disagrees with on-disk size | medium | it is a one-run check; fix before the array | > 10% error |
| The conformal false-alarm rate is useless (too many alarms) | medium | report it honestly; it is a *finding* about kernel-level novelty detection, and the Pareto curve does not depend on calibration being flattering | — |
| 8 TB read saturates `/scratch` | low | stagger the array (`%64`), `nice`/`ionice` | job runtimes blow out |
| Train Ticket does not finish | medium | **planned for** — cut #1 | T+14 |

---

## 11. What is explicitly NOT in this paper

- The blueprints / agentic-RCA track. Independent. Results here may inform it later.
- Any LLM agent in the evaluation loop.
- New data collection. Every collection VM is deleted; Trillium holds the only copy.
- Live overhead re-measurement. We cite the existing measured harness and say so plainly.
- Distributed / multi-host tracing. Single host, two applications, and we say that in the
  Threats section rather than overclaiming — the JSS reviewers punished overclaiming once.
- A learned RL controller.

---

## 12. Amendment log

*(Append dated entries here if the plan changes. Do not silently edit the sections above.)*

- **2026-10-01, frozen.** Initial version.

- **2026-10-02 — A1. Trillium DOES have GPUs.** §8/§9 assumed training would leave the
  cluster. Wrong: `ssh trig-login01` *from inside* `trillium` reaches 61 nodes of 4×H100 plus
  52 nodes of 8×B200. `sinfo` on the default login node reports `Gres=(null)`, which is what
  misled me. CPU and memory bill at **zero** on the H100 partitions. Full detail in
  `trillium-access.md`. No plan content changes — training just stays on Trillium.

- **2026-10-02 — A2. babeltrace had to be rebuilt.** The dataset's metadata is **CTF 2**
  (JSON fragments, `"version":2`). The installed `/scratch/yuvraj17/local` babeltrace is 2.0.4
  and cannot read it (`Invalid metadata version found in plain text signature`). A 2.1.3 tree
  existed in `~/.local/babeltrace` but was configured without Python bindings. Rebuilt in-tree
  at `/scratch/yuvraj17/bt213-src` → `/scratch/yuvraj17/bt213` with
  `--enable-python-bindings`; `bin/bt213_env.sh` must be sourced first or the 2.0.4 shared
  library wins and the binary dies on an undefined symbol.

- **2026-10-02 — A3. The token-level L1 encoder is DROPPED.** §5 specified a causal
  Transformer over the event tokens inside each (container, window). Measurement killed it:
  a run carries **~269M events over 240 s**, i.e. ~112k events per 100 ms window across all
  containers, and thousands per container-window. Autoregression over that is neither
  trainable in the time available nor the right abstraction.
  **Replacement:** the per-(window, container) representation is the exact sparse event-class
  count vector + per-group log-duration histograms + scalars, embedded by an MLP. The L2 set
  transformer over containers and the L3 temporal transformer are unchanged, and the
  class-histogram head (already in §5) becomes the primary objective. A 64-token sample is
  still extracted per cell so the "does ordering help" ablation remains available for free.

- **2026-10-02 — A4. The always-on tier is a swept parameter, not a constant.** §4 defined one
  L1 "skeleton". Measured on a real run it costs **47% of full-fidelity bytes**, because
  `read`/`write`/`futex`/`epoll` are the hottest classes in the trace — "skeleton" was a
  misnomer. Rather than quietly shrink it, the tier becomes the RQ4 variable:
  **S0** `sched_switch` only · **S1** + `sched_waking/wakeup` + `sched_process_*` (measured
  **22%**) · **S2** + socket syscalls + `tcp_*`/`net_dev_queue` · **S3** + `read/write/futex/
  epoll/openat/close` (the original, 47%). Detection-vs-cost is reported per tier. All four
  are precomputed by the replay simulator from the stored per-class counts, so **the one-pass
  extraction contract is not violated.**

- **2026-10-02 — A5. The metric-trigger baseline is calibrated, not 3σ.** With 508 exported
  series, "any series exceeds 3σ" fires on essentially every window (P(none exceeds) ≈ 0.25%),
  which would be a straw man. It now reduces to one score per 5 s sample (max |z| across
  series) thresholded at the (1−α) quantile of that run's own 60 s fault-free baseline — the
  same calibration protocol SUFFICE gets. The 5 s step is retained, because that is the real
  resolution of a Prometheus pipeline.

- **2026-10-02 — A8. Capacity FROZEN at d_model 384, 4 layers (14.95M params).**
  Step A of A7 ran: three configs, 15 epochs each, identical budget, ranked on
  `best_val_loss` over the 19 calibration runs. No `results-*.csv` was opened.

  | config | params | **val loss** | train | alpha achieved | minutes |
  |---|---|---|---|---|---|
  | **large 384/4** | **14.95M** | **0.2353** | 0.2298 | 0.0097 | 13.5 |
  | medium 256/3 | 5.17M | 0.2613 | 0.2750 | 0.0097 | 8.2 |
  | small 192/2 | 2.08M | 0.2978 | 0.3225 | 0.0097 | 7.9 |

  Monotone in capacity, no overfitting at 15 epochs (train−val gap 0.0055 on the winner;
  medium's val is *below* its train because dropout is active during training only).
  Conformal coverage is unaffected by capacity — all three achieve 0.0097 against a nominal
  0.01, which is itself worth one line in the paper.

  **From here the architecture does not change.** 3 seeds of 384/4 at 30 epochs are running
  on both applications; every reported number is mean ± std over those seeds.

  Timing note: large needed 13.5 min for 15 epochs, not the ~27 min predicted from a FLOPs
  ratio. At this size an H100 is not compute-bound, so capacity is cheaper than it looks —
  estimate wall clocks from a measured run of the same shape, never from parameter counts.

- **2026-10-02 — A7. Model capacity is chosen on VALIDATION, before seeds, before everything.**
  §5 fixes the architecture and demands 3 seeds but does not say *when* capacity is settled.
  Stating it, because getting the order wrong invalidates the paper's central comparison:

  **A → capacity sweep (3 configs: d_model/layers 192/2, 256/3, 384/4), chosen by
  `best_val_loss` on the 19 calibration runs and NOTHING else. B → freeze the winner here.
  C → 3 seeds of the frozen config. D → every experiment once, reporting mean ± std. E →
  figures and writing.**

  The rule that matters: **never open a `results-*.csv` while choosing capacity.** If the
  bigger model is adopted because it scored better on the test families, every downstream
  number is test-tuned and the comparison against LMAT and the metric trigger is worthless.
  The calibration split exists so this choice has a legitimate signal.

  Anything that changes the model invalidates every results CSV, so A–C must precede D or the
  headline numbers get regenerated repeatedly and the figures silently disagree with the tables.

  **Reporting:** the capacity sweep is published as a validation-only table — its presence is
  the evidence that capacity was not chosen on test. The headline table is the frozen config
  at mean ± std over 3 seeds. Never report the best seed. If the large model wins on
  validation and then loses on test, that is reported as-is.

  Live ledger of done/not-done and the cut list: `research-docs/STATUS.md`.

- **2026-10-02 — A6. Container attribution uses `docker top` PIDs, not TIDs.**
  `docker top <c> -eo pid,tid,…` runs `ps` without `-L`, so it lists a container's *processes*,
  not its threads — a Java service shows two rows while running hundreds of threads. Matching
  the kernel event's `tid` against that named **6 of 21** namespaces; matching `pid` names
  **16 of 21**, which is every Sock Shop app container. The five that remain are infra
  (prometheus, grafana, cadvisor, otel-collector, toxiproxy, alertmanager), which
  `collect_trace.sh` deliberately excludes from `container_list` and which are never a fault
  target. Multiple `pid_ns` values legitimately map to one container when it restarts — that
  is kept, not merged, because `fd_exhaustion` restart-loops the front-end exactly 9 times and
  the namespace count is itself the signal.
