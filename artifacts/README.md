# artifacts/ — everything the paper needs, off the cluster

Pulled from Trillium with `pull.sh`. Re-run it any time; it is resumable and skips
what is already here.

The 8 TB of raw kernel traces stay on Trillium. Everything in this directory is
*derived* from them, and it is enough to reproduce every number in the paper without
touching the cluster.

---

## What is here

| directory | size | what it is | in git? |
|---|---|---|---|
| `results/` | 9 MB | **14 results CSVs.** Every table and figure comes from these. One row per (run × policy) with ~45 columns. | **yes** |
| `models/*/train_summary.json` | small | per-run training history, splits, val loss, achieved conformal α | **yes** |
| `models/*/metrics.csv` | small | per-epoch training curves | **yes** |
| `models/*/conformal.npz` | ~2 MB | the conformal reference distributions — needed to turn a surprise into a p-value | **yes** |
| `models/*/best.pt` | 522 MB | trained weights, 6 final + 3 capacity-sweep | no |
| `metrics/` | 2.0 GB | per-run Prometheus exports (~440 series each). The `METRIC_TRIGGER` baseline reads these. | no |
| `extracted/` | 22 GB | per-run `.npz`, 170 Sock Shop + 134 Train Ticket. The replay simulator's input. | no |

**Not pulled: the training packs (16 GB).** They are a pure function of `extracted/`
via `pack/build_pack.py`, so copying both would waste 16 GB for nothing. Run
`rebuild_packs.sh` if you need to train locally.

Total on disk: **~25 GB.**

---

## What you can do with which subset

| goal | needs | size |
|---|---|---|
| regenerate every table | `results/` + `../suffice/` | **9 MB** |
| re-score a policy without retraining | + `models/`, `extracted/`, `metrics/` | ~25 GB |
| retrain from scratch | + `rebuild_packs.sh` output | ~41 GB |

### Regenerate the paper's tables

```bash
cd ../suffice
PYTHONPATH=. python analysis/final_tables.py \
    ../artifacts/results/final-ss-s0.csv \
    ../artifacts/results/final-ss-s1.csv \
    ../artifacts/results/final-ss-s2.csv
```

Needs only numpy. Runs in seconds.

### Retrain locally

An RTX 5060 is enough for the Sock Shop model: 15M parameters, peak GPU memory
under 8 GB. Expect **1–2 hours for 30 epochs** against ~14 minutes on an H100 —
fine overnight, not for iterating.

```bash
bash rebuild_packs.sh                       # ~15 min, writes packs/
cd ../suffice
PYTHONPATH=. python model/train.py \
    --pack ../artifacts/packs/pack-v3-sockshop \
    --out /tmp/train-local --epochs 30 --d-model 384 --layers 4 --seed 0
```

`X.npy` is 5.9 GB for Sock Shop and 10 GB for Train Ticket, loaded as a memmap.
32 GB of RAM handles either comfortably; both at once plus a dataloader would be tight.

---

## The results CSVs

| file | what |
|---|---|
| `final-ss-s{0,1,2}.csv` | Sock Shop, 3 seeds of the frozen 384/4 config. **The headline.** |
| `final-tt-s{0,1,2}.csv` | Train Ticket, same 3 seeds |
| `final-transfer-s0.csv` | SS→TT cross-application transfer, container names blanked. Single seed. |
| `results-v3-*.csv`, `results-v4-*.csv` | earlier model generations, kept for the record |
| `results-smoke.csv`, `separability.csv` | development artefacts |

40 policies per file: the 8 from `submission-plan.md` §4 plus the sensing-tier (S0–S3),
SNAP(K) {0,1,2,5,10}s, linger {0,1,2,5}s and baseline-budget sweeps.

**Read `../research-docs/STATUS.md` before trusting any single number** — it records which
results are final, which are superseded, and the two bugs that invalidated earlier runs
(the `PERIODIC` duty-cycle bug and the fault-injector evaluation leak).
