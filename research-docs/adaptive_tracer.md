# `adaptive_tracer` (LMAT) — cached reference

The prior work. Repo: `C:\workplace\adaptive_tracing\adaptive_tracer\`

This is **the baseline we must beat and the code we can reuse**, not the paper we are writing.

---

## 1. What LMAT is

**LMAT — Language Model–based Adaptive Tracing.** Submitted to *Journal of Systems & Software*
(`JSSOFTWARE-D-25-01126R1`), currently in **major revision**.

Authors: Kasra Darvishi, Morteza Noferesti, **Yuvraj Sehgal** (equal contribution), Naser
Ezzati-Jivan — Brock University.

Method, in one paragraph: tokenize kernel syscall events as
`(sysname, entry/exit, procname, pid, tid, delay, retstat)`; train an LSTM or Transformer
multi-task to (a) predict the next event and (b) classify the event's duration into 6–7 ordinal
bins; score a sequence by cross-entropy, normalise event and duration losses by Median Absolute
Deviation and sum them; threshold that score to decide "novel"; build an **error vector**
(count of mispredictions per event type), cluster labelled error vectors with HDBSCAN, and
assign a root cause by nearest centroid under cosine similarity. Escalate tracing when the
proportion of abnormal sequences in a rolling window crosses a threshold, with a linger period.

Headline claims: **97.7%** anomaly detection + root-cause accuracy on Apache; **70.6%** trace
volume reduction; asynchronous inference costs **13.0% P95 latency / 1.3% throughput** relative
to tracing alone.

Sequence unit: a complete request on Apache; **fixed 100 ms per-thread windows** on Sock Shop.

---

## 2. The reviews — what the field already told us is wrong with it

From `research-docs/reviewer_comments.txt`. The meta-review asked for two things:

> - Either validate the approach on distributed systems or revise the paper to explicitly state
>   that it targets monolithic systems.
> - Provide experimental results quantifying the impact of LMAT on the monitored application
>   performance.

**Reviewer #3 (the hard one), verbatim concerns:**

1. *Generalizability not addressed.* "Replicating the experiment on a second machine only
   validates hardware portability, not architectural generalizability." Demanded a workload
   architecturally distinct from a web server — "a Redis/Kafka streaming setup, or a
   microservice benchmark like TrainTicket or Google Hipster Shop." "Relegating this to future
   work is not acceptable."
2. *Overhead analysis is "fundamentally incomplete and misleading."* Table 12 reports the
   **model's own** inference latency (~19.28 ms), not the penalty on the target system.
   "What is the P95/P99 latency and maximum throughput of the Apache server without LMAT vs
   with LMAT enabled?" "Proving that the model runs in 19ms is irrelevant if deploying it
   causes the web server's response time to degrade significantly."
3. *Cost-benefit analysis rests on the model keeping up*, which §5.6 admits it does not at
   1000 req/s.

Reviewers #1 and #2 were positive but both independently flagged the single-host limitation.

**These are the acceptance criteria for the new paper. Any design that cannot answer all three
is not worth building.**

---

## 3. Weaknesses the reviewers did *not* name (and which matter more at FSE)

1. **It is anomaly detection wearing a tracing-control costume.** The "adaptive tracer" is a
   threshold on a reconstruction loss driving a global on/off switch. No cost model, no budget,
   no choice of *what* to trace.
2. **It measures the wrong outcome.** Volume reduction + detection accuracy say nothing about
   whether what was *kept* suffices to diagnose the incident. That is the only property an
   adaptive tracer must guarantee.
3. **Trivial action space.** Binary, global, un-targeted. Cannot say *which* container.
4. **Thresholds tuned on validation to maximise F1** — the paper's own Threats section concedes
   this. No calibration guarantee.
5. **No systems baselines.** Nothing is compared against metric-triggered escalation, which is
   what every real deployment actually does.

---

## 4. Code inventory — what is reusable

```
adaptive_tracer/
  main.py                      434 lines — CLI entry, Apache pipeline
  functions.py                3679 lines — train/eval/ngram/OOD/adaptive-eval
  models/
    LSTM.py                    forward(call, entry, time, proc, pid, tid, ret, ...)
    Transformer.py             custom encoder, T-Fixup, SwiGLU, grad checkpointing
    Embedding.py               multi-field embedding (sys/entry/ret/proc/pid/tid/order/time)
    MyMultiheadAttention.py    SwiGLU.py    LabelSmoothingCrossEntropy.py
  dataset/
    Dictionary.py   IterableDataset.py
  microservice/                ← the Sock Shop (v1) pipeline, 6501 lines
    preprocess_sockshop.py    1534  CTF → NPZ shards; --seg_mode {ust,time}
    preprocess_lmat_kernel.py 1010
    train_sockshop.py         1286  multi-task training loop, AMP/compile/ckpt
    adaptive_trace_replay.py   756  ← REPLAY PROTOTYPE, read this first
    root_cause_vectors.py      707  error vectors + HDBSCAN prototypes
    run_root_cause_eval.py     446
    NpzDataset.py              220   ood_metrics.py 86   validate_*.py
  tools/                       table/plot generators for the JSS paper
  research-paper/main paper.tex          1187 lines (elsarticle)
  research-docs/final/                  end-to-end experiment reference, inference eval, env setup
  compute-canada-new-trillium/ compute-canada-new-nibi/   cluster scripts
  micro-service-trace-data/    ← v1 Sock Shop results: 5 scenarios × 5 runs, load CSV +
                                 metrics + run.log per run. NOT the v2 dataset.
```

### Known-good defaults from `train_sockshop.py`

`--model transformer --n_head 8 --n_hidden 1024 --n_layer 6 --dropout 0.1 --activation gelu`
`--max_seq_len 512 --n_categories 6 --batch 256 --accum_steps 4 --lr 3e-4 --warmup_steps 2000`
`--clip 1.0 --amp` (BF16, H100) `--compile --chk`, `--multitask_lambda 0.5`,
`--label_smoothing`, early stopping, `--wandb_project` already wired.

### What to reuse vs. rewrite

| reuse as-is | rewrite |
|---|---|
| `models/Transformer.py`, `Embedding.py`, `SwiGLU.py` — solid, H100-ready | the preprocessor (v1 schema, no container key, no byte accounting) |
| AMP / compile / checkpointing / warmup / early-stop plumbing in `train_sockshop.py` | `root_cause_vectors.py` — `ANOMALY_TYPES = ("cpu","disk","mem","net")`, i.e. **4 classes**; v2 has 27 |
| `ood_metrics.py` threshold tuning | `adaptive_trace_replay.py` — right idea, but replays *scores*, not *bytes*; no cost model |
| the `--wandb` hooks | — |

**`adaptive_trace_replay.py` is the ancestor of the replay simulator but is not it.** It
replays LMAT anomaly scores to decide record/don't-record. It has no event-class filter, no
container scope, no CTF byte accounting, and no notion of what the retained trace can still
prove. Read it for the control-loop skeleton, then build the simulator properly.

---

## 5. Hard constraints inherited from this work

- **LMAT is a baseline in the new paper**, reimplemented faithfully on v2 windows. Being our
  own prior work, it must be reported honestly and favourably-configured.
- **Do not reuse the JSS Sock Shop results.** The new paper must be clearly separable from the
  revised LMAT manuscript or we create a self-overlap problem. The JSS paper already contains
  Sock Shop v1 (5 scenarios × 5 runs). The new paper uses **v2** (170 SS runs, 27 families) and
  a different research question.
- The `micro-service-trace-data/` directory in this repo is **v1** — 5 scenarios, 5 runs each,
  `load_results.csv` + `metrics/` + `run.log` per run. It is useful only as a record of what
  the earlier pipeline produced. The dataset for the new paper is on Trillium.
