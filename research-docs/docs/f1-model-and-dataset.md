# F1 fact sheet: model specification and per-family counts (B-D3, C-Q2, A-D4)

Date: 2026-12-17. Sources: frozen checkpoints `models/final-{ss,tt}-s0/best.pt` from the Zenodo core zip (record 23119620), `suffice/model/net.py`, `suffice/model/train.py`, `suffice/extract/groups.py`, `artifacts/models/*/train_summary.json`, the derived archives (one `.npz` per recorded run), `artifacts/results/final-*.csv`. Script: `suffice/analysis/rebuttal_f1_counts.py`, output `artifacts/results/rebuttal/f1_family_counts.csv`.

Status: written while task FIX-SUFF was still the active task in the engine (the user asked to start F1 while waiting for fir). F1 is registered as started once FIX-SUFF closes. No result below depends on FIX-SUFF.

## 1. Architecture (frozen configuration, selected on validation loss only)

| item | value | source |
|---|---|---|
| input per (window, container) | 373 features | `cell.0.weight` shape (768, 373) |
| history | T = 32 windows of 100 ms (3.2 s) | ckpt args |
| cell encoder | MLP 373 → 768 → 384, GELU, dropout 0.1 | `net.py:93-96` |
| container identity | learned embedding of the container name (27 names SS, 53 TT incl. UNK), dropped with p = 0.15 in training | `net.py:97`, ckpt `cid_emb` |
| attention | axial: 4 layers, each = 1 block across containers (within a window) + 1 causal block across time (within a container); d_model 384, 8 heads, FFN 4 x d, pre-norm, dropout 0.1 | ckpt args; `net.py:39-65, 140-148` |
| output | embedding of each container at the last window → 5 linear heads predicting the NEXT window | `net.py:109-119` |
| parameters | 14,945,654 (SS) / 14,955,638 (TT; larger name table). Attention 14.20M (95%), cell MLP 0.58M, heads 0.14M | ckpt |
| training | AdamW, lr 3e-4, weight decay 0.01, batch 192, 30 epochs, best epoch by validation loss; fault-free windows of training runs only | ckpt args; `train.py` |

Capacity selection (validation loss on the calibration runs, before any test result): 2.08M → 0.2978; 5.17M → 0.2613; 14.95M → 0.2353 (`artifacts/models/cap-*/train_summary.json`; matches paper §4.2).

## 2. The five heads, their targets and losses

The 373 features are laid out as four blocks (`train.py:39-63`, `groups.py`):

| block | size | content |
|---|---|---|
| top events | 192 | counts of the 192 most frequent event types |
| buckets | 14 | counts per event bucket (event classes) |
| durations | 96 | log-duration histograms: 6 syscall groups (file, net, sync, proc, mem, other) x 16 bins |
| extra | 71 | duration mean and count per group (12), 16 scheduler/process scalars (e.g. distinct threads, involuntary switches, run-queue delay sum/count/max, block-I/O service, bytes, TCP retransmits), 24 syscall-outcome counts (failures per group, named errnos, bytes moved), 19 scheduler-state details |

| head | predicts | output distribution | loss (NLL) | weight in training | in surprise |
|---|---|---|---|---|---|
| `head_top` | top-event counts (192) | Poisson, log-rate | λ − y·log λ, per feature | 1.0 | yes (sum over features) |
| `head_bkt` | bucket counts (14) | Poisson, log-rate | same | 1.0 | yes |
| `head_dur` | duration histograms (6 x 16) | multinomial per group | cross-entropy of the observed bin shares | 1.0 | yes (sum over groups) |
| `head_ret` | the extra block (71) | Poisson, log-rate | same as Poisson | 1.0 | yes |
| `head_pres` | is the container alive next window | Bernoulli | binary cross-entropy | 0.1 | **no** |

- Training loss = weighted sum of the head losses, each a **mean** over features (`train.py:114-125`).
- **Surprise** (the anomaly score) = unweighted sum over the four count/histogram heads of the per-cell NLL **summed** over features (`net.py:206-221`). The presence head is trained but not part of surprise.
- The paper (§4.2) says "four heads ... summed negative log-likelihood defines surprise". This is correct about surprise, but it omits the fifth, presence head and the mean/sum difference. The response and the revision should state all five.
- Surprise becomes a per-container conformal p-value (reference set per container name from calibration runs), then CUSUM (`run_policies.py:89-102`, `policies.py:122-279`).

## 3. Runs by family (all 304)

Full table: `artifacts/results/rebuttal/f1_family_counts.csv` (runs, status, scope, test runs per seed, unique test runs over 3 seeds).

| | Sock Shop | Train Ticket | total |
|---|---|---|---|
| retained fault families | 22 | 20 | 22 distinct |
| retained fault incidents (runs) | 134 | 124 | **258** |
| excluded code-defect families / runs | 5 / 25 | 0 / 0 | 25 runs |
| fault-free runs | 10 | 10 | 20 |
| stray run (`proof_n_plus_one_r1`, no intensity/workload; skipped by the driver) | 1 | 0 | 1 |
| **total runs** | **170** | **134** | **304** |
| test incidents per seed | 30 | 28 | |
| unique test incidents over 3 seeds | 71 | 70 | |
| fault-free test runs per seed | 2 | 2 | |

- Train Ticket has **20** retained families: it has no `dns_delay` and no `queue_backlog` runs. "22 families" is true for Sock Shop and for the union; the paper and the supervisor's draft should say "22 families (20 on Train Ticket)".
- The 46 non-incident runs = 25 code-defect + 20 fault-free + 1 stray. The paper does not mention the stray run.
- The 71 / 70 unique test incidents contain only retained fault runs (no fault-free runs), so the paper's coverage statement is right.
- Scope: Sock Shop 12 host-scope and 10 service-scope families (36 / 35 unique test incidents; 45 / 45 test rows over the 3 seeds); Train Ticket 12 host and 8 service (39 / 31 unique; 45 / 39 rows).
- Excluded code-defect families: `code_event_loop_block`, `code_lock_across_io`, `code_n_plus_one`, `code_serial_awaits`, `code_unbounded_cache` (Sock Shop only). Which two are "intra-container stalls" (paper §6.1) is not stated in the data; it is a classification by the authors and should be named in the response.

## 4. What the submitted Zenodo package already contains

| item | in the package? |
|---|---|
| model code (`code/model/net.py`, `train.py`) and trained weights with their args (`best.pt`) | yes, but the architecture values are only inside `best.pt` and the code; no table |
| capacity sweep (`train_summary.json` of the three configs) | yes |
| per-family counts | derivable (run ids in the archives, test rows in `results/final-*.csv`); no table |
| Prometheus exports needed to rerun the metric baselines | **no** (found 2026-12-17; matters for C's "partially verifiable") |

So the response can point to the package for the code and weights, but should give the spec and the family table directly, and the revision adds both as tables.
