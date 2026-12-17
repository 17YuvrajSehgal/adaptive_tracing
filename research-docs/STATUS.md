# STATUS — what is done, what is next, and in what ORDER

Companion to `submission-plan.md`. `submission-plan.md` is the frozen contract; this file is the live ledger.
Updated 2026-10-02 ~12:00 UTC. Roughly **21 hours to the deadline.**

---

## 1. Done

| plan.md ref | item | evidence |
|---|---|---|
| §6 | replay simulator + exact byte ledger | **+4.4%** vs real on-disk file sizes; `ALWAYS_L3` identity checks exact |
| §6 | LTTng ring-buffer model for SNAP | buffer holds ~36 s of history at measured rates |
| §4 D1 | fidelity levels L0–L3 | `replay/policies.py` |
| §4 D2 | container scope for L2 | `suffice()`, top-k + host-wide rule |
| §4 | all 8 baselines, identically calibrated | `METRIC_TRIGGER` reads the real 508-series Prometheus export |
| §5 | encoder (MLP cell → set transformer → causal temporal) | 5.2M params |
| §5 | conformal p-values + CUSUM, both calibrated | nominal α 0.01 → achieved **0.0098** |
| §5 | by-run split | 113 train / 19 cal / 38 test |
| §3 | **P1** effect-size preservation | `analysis/sufficiency.py` |
| §3 | **P3** critical-event recall | `analysis/control.py` |
| §8 | one-pass extraction | 170 SS + 134 TT, schema v3, **zero failures** |
| RQ5 | per-family failure table | both applications |

Findings that stand on their own, independent of our detector's quality:

1. **Adaptive tracing destroys its own baseline.** ORACLE keeps 100% of fault events and is
   0% diagnosable, because it retains no fidelity-matched fault-free data. 5% scheduled
   baseline costs 2.4 points of bytes and fixes it.
2. **Fault-injector leak.** Most faults run from a purpose-built container
   (`anomaly-cpu-stress`). Detecting *that* is trivial and inflated our first results by
   ~19 points of targeting. Any kernel detector on any injection dataset must be blinded to it.
3. **Measured-invisible families.** `code_lock_across_io` and friends are invisible in the
   dataset's own metrics too. Losing there is a result, not a failure.

---

## 2. Not done

| plan.md ref | item | cost |
|---|---|---|
| — | **the paper — zero words** | 8–10 h |
| RQ2 | metric-blind subset never isolated | 30 min |
| §7 | budget-matched family table | 30 min |
| §7 | figures (none exist) | 2 h |
| RQ4 | sensing-tier sweep S0–S3 | 30 min |
| §4 D4 | SNAP(K) full sweep (have 0/2/10 of 5) | 20 min |
| §4 D5 | linger sweep | 20 min |
| §7B | AUROC / Top-1 / Top-3 localisation | 1 h |
| §5 | **3 seeds** (have 1) | 1 h |
| §3 | P2 frozen classifier | 2 h |
| §3 | validity cross-check vs 4 known signatures | 1 h |
| §5 | leave-one-family-out, 27 folds | 8 h |
| §4 D3 | event-class knapsack | 3 h |
| §5 | aux heads (cross-modal distillation) | 4 h |
| §7D | inference latency | 30 min |

---

## 3. THE ORDERING RULE — read before running anything

**Anything that changes the model invalidates every results CSV downstream.** Model capacity
and seeds are model changes. Run them FIRST, in this order, or the headline numbers get
regenerated three times and the last one silently disagrees with the figures.

### Step A — model capacity, chosen on VALIDATION ONLY

Sweep `d_model` / `layers`, pick the winner by **`best_val_loss` in `train_summary.json`**,
which is computed on the 19 calibration runs. **Never open `results-*.csv` while deciding.**

This is not pedantry. If capacity is chosen because the bigger model scored better on the test
families, every number afterwards is contaminated and the paper's central comparison is worth
nothing. The calibration runs exist precisely so this choice has a legitimate signal.

Three configs is enough — this is a capacity check, not a architecture search:

| config | d_model | layers | params |
|---|---|---|---|
| small | 192 | 2 | ~2M |
| **current** | 256 | 3 | 5.2M |
| large | 384 | 4 | ~15M |

~18 min each on Sock Shop, and they can run concurrently on separate GPUs. Budget **1 h**.

### Step B — freeze

Write the winner into `submission-plan.md` §12 as an amendment. From here the architecture does not change.

### Step C — 3 seeds of the frozen config

`--seed 0 1 2`, concurrent. Budget **1 h**. This is what `submission-plan.md` §5 calls non-negotiable and
it is what makes the result reproducible rather than anecdotal.

### Step D — every experiment, ONCE, over the 3 seeds

Headline table, per-family table, tier sweep, SNAP sweep, linger sweep, transfer. All report
**mean ± std across seeds**. Budget **1–2 h**.

### Step E — figures and writing

Nothing after Step D changes a number, so writing can begin the moment D starts.

---

## 4. What gets reported

**Report everything, but label what each table is for.** Three tables, three jobs:

1. **Capacity sweep — validation loss only.** Small table, 3 rows. Its presence is the proof
   that capacity was not chosen on test. Belongs in the setup section or an appendix.
2. **Headline comparison — mean ± std over 3 seeds.** The frozen config only. This is the
   paper's main result.
3. **Per-family breakdown — budget-matched.** Every policy pinned to the same byte budget,
   otherwise a baseline that spends 1.4× the bytes "wins" families it has not earned.

Do **not** report the best seed, and do not report a config that was picked after seeing test
numbers. If the large model wins on validation and then loses on test, that is the honest
result and it goes in as-is.

---

## 5. Cut list, and what to say instead

| cut | why | Threats-section wording |
|---|---|---|
| leave-one-family-out (8 h) | SS→TT transfer is the stronger claim and is what the JSS reviewers actually demanded | "generalisation is evaluated across applications rather than across held-out fault families" |
| aux heads | `submission-plan.md` §1 cut #4 | "cross-modal distillation is left to future work; the model is kernel-only throughout" |
| event-class knapsack | the level ladder already demonstrates the action space | "the event-class dimension is exercised via the tier ladder rather than a per-class allocator" |
| P2 frozen classifier | only if Step E is safely underway | "sufficiency is established by two independent measures (P1, P3)" |

---

## 6. Open and unexplained

`lock_contention`, `fork_storm`, `fd_exhaustion` lose on **both** applications. All three are
thread/process churn. One hypothesis — that the per-container scalars were model inputs but
never predicted — was implemented and **falsified**: the fix raised diagnosability from 5.4%
to 45.9% overall but moved those three families by less than 2 points.

Do not chase this further. `submission-plan.md` RQ5 says a measured failure is worth more than two more
points of F1. Report it with the evidence.

---

## Cross-hardware reproducibility: the calibrated bound is not bit-portable

Found while regenerating the F4 timelines locally (RTX 5060) from models trained and
scored on the cluster (H100).

Replaying the identical model, pack and protocol gives a **different calibrated CUSUM
bound**: 5.3821 locally against 5.2739 on the cluster, a 2.1% difference. Local runs
are bit-identical to each other, so this is not nondeterminism -- it is different
matmul kernels producing slightly different surprise scores, which shift the quantile
the bound is read off.

What it moves, measured on two runs:

| run | cluster | local |
|---|---|---|
| `slow_db_aggressive_steady_r2` targeting | 73.2 | 73.2 |
| `fork_storm_aggressive_steady_r5` targeting | 39.8 | 42.0 |

Immaterial to every claim in the paper (all of which are means over 3 seeds and ~70
runs), but it means **the artifact will not reproduce the tables digit-for-digit on
different hardware**. Say so in Data Availability rather than let a reviewer find it.

Do NOT try to "fix" this by passing `--cusum` to pin the bound: that branch skips
calibration entirely and leaves `--drift` and the system-statistic thresholds at None,
which silently disables the collective trigger -- precisely the mechanism host-wide
faults depend on.

### Also fixed while here
- `run_policies.py` now takes `--only RUN_ID` and `--dump-timeline DIR`, so one run can
  be replayed and its per-window series dumped without a second calibration path.
- The dataloader uses 0 workers on Windows: `spawn` cannot pickle the memmapped pack.
- `lint_tex.py` had two false positives -- `p{0.30\linewidth}` counted the `l` of
  `\linewidth` as a column, and `\`-terminated rows wrapping across physical lines
  counted as 1-column rows. It also only resolved labels from `tables/`, so every
  `\ref` into `figures/` read as undefined.

---

## Replication package and Zenodo deposition

Built by `build_package.py` at the repo root; output `zenodo-package/` plus
`replication-package-core.zip` (342 MB). Both are gitignored — rebuild rather than
commit.

**Zenodo deposition 23119620, state `unsubmitted` (draft).** NOT published: publishing
mints a permanent DOI and a Zenodo record cannot be deleted afterwards, so that step is
the account owner's.

| file | size | contents |
|---|---|---|
| `replication-package-core.zip` | 0.34 GB | code, results CSVs, models, paper tables/figures, audit scripts |
| `derived-sockshop.tar` | 9.28 GB | 170 runs of per-(window, container) measurements |
| `derived-trainticket.tar` | ~13 GB | 134 runs |

### De-identification is not optional here

The cluster username appears in **65 files** under `suffice/bin/`, and the paper
directory name carries an author's full name and is a hardcoded default in
`analysis/figures.py` and `analysis/representation.py`. `build_package.py` rewrites all
of it in the staging copy only — the working tree is never touched — and **fails the
build if any identifier survives**. Re-run the build, do not hand-edit the package.

### Verified properties

- `code/analysis/make_tables.py` run inside the package regenerates
  `tab_headline.tex` and `tab_dataset.tex` **byte-identically** to the submitted paper.
  That required rewriting the data paths, since the package flattens `artifacts/` one
  level; without it the package looks complete and fails on first use.
- Core zip MD5 matches Zenodo's recorded checksum.
- Independent anonymity sweep over the finished zip: no leaks, including in filenames.

### Still outstanding

- **Licence.** Placeholder `cc-by-4.0` on the whole record. Code and data usually want
  different terms; settle before publishing.
- **Reviewer access.** An unpublished draft is owner-only, so reviewers cannot see it.
  To satisfy the paper's "available to the programme committee through an anonymous
  archive", publish and then use Zenodo's *Share link* for a secret URL.
