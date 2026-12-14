# Trillium access — cached instructions

**Verified 2026-10-01.** Everything here was run and its output observed. Do not change
without re-verifying.

---

## How to get a shell

From Windows, the cluster is reached **through WSL**, because the SSH keys and the
ControlMaster sockets live there. The socket is already open (`ControlPersist 8h`), so no MFA
prompt appears while it lasts.

```bash
wsl -d Ubuntu -- bash -lc "ssh trillium '<command>'"
```

`~/.ssh/config` inside WSL (do not edit):

| Host alias | HostName | User | Notes |
|---|---|---|---|
| `trillium` | `trillium.alliancecan.ca` | `yuvraj17` | lands on `tri-login01` — **CPU side** |
| `nibi` | `nibi.alliancecan.ca` | `yuvraj17` | other Alliance cluster, not used by this project |
| `ssvm` | `35.227.108.56` | `17yuv` | the GCP collection VM — **deleted**, alias is dead |

ControlMaster path: `~/.ssh/sockets/%r@%h-%p`, `ControlPersist 8h`.
If the socket dies, the next `ssh trillium` needs an **interactive MFA** — Alliance requires a
second factor even with a CCDB-registered key. Batch-mode logins cannot authenticate. If that
happens, ask the user to run `! wsl -d Ubuntu` and log in once by hand.

---

## THE IMPORTANT PART: there are two Trilliums

`sinfo` on `tri-login01` reports `Gres=(null)` on every node. **That is not the whole cluster.**
The GPU half is a separate login node reachable only from inside:

```bash
wsl -d Ubuntu -- bash -lc "ssh trillium 'ssh trig-login01 \"<command>\"'"
```

`trig-login01` → `172.30.217.24` (`trig-login01.scinet.local`). It does **not** resolve from
outside the cluster, so you must hop through `trillium` first.

### CPU side (`trillium` / `tri-login01`)

| | |
|---|---|
| nodes | 1230 in `compute`, 192 cores each, **767 GB RAM**, no GPU |
| partitions | `debug` (1 h), `compute` (1 day), `compute_neptune`/`compute_s4h` (160 cores) |
| use it for | CTF decoding, feature extraction, anything embarrassingly parallel |

### GPU side (`trig-login01`)

| partition | nodes | CPUs | GPUs/node | max time | max nodes |
|---|---|---|---|---|---|
| `debug` | 61 | 96 | **4 × H100** | 2:00:00 | 2 |
| `compute` | 60 | 96 | **4 × H100** | 1-00:00:00 | unlimited |
| `compute_full_node` | 61 | 96 | 4 × H100 | 1 day | — |
| `compute_b200` | 52 | 96 | **8 × B200** | 1 day | unlimited |
| `compute_h200` | 1 | 96 | 4 × H200 | 1 day | — |
| `compute_s4h` | 4 | 24 | 1 × H100 | 1 day | — |

`TRESBillingWeights=GRES/gpu=1.0,CPU=0,Mem=0` on the H100 partitions — **CPU and memory are
free, only GPUs are billed.** Ask for all 96 cores and all the RAM; it costs nothing.
B200 and H200 bill `GRES/gpu=2.0`.

Account: **`def-naser2`** (RawShares 1, NormShares 0.5, QOS `normal`).

```bash
#SBATCH --account=def-naser2
#SBATCH --partition=compute        # on trig-login01
#SBATCH --gpus-per-node=4
#SBATCH --cpus-per-task=96
#SBATCH --mem=0                    # all of it, free
```

Use `--partition=debug` (2 h, max 2 nodes) for fast turnaround while iterating.

---

## Small tests go on the login nodes — no SLURM

Both login nodes can run work directly, which skips the queue entirely:

| node | reach it by | use for |
|---|---|---|
| `tri-login01` | `ssh trillium` | CPU tests: one-run extraction, parsing, analysis scripts |
| `trig-login01` | `ssh trillium` then `ssh trig-login01` | **GPU tests** — 4× H100 are attached and `torch.cuda.is_available()` is True |

This matters because the GPU partition is frequently full; a submitted job can sit in
`PENDING` with *"Nodes required for job are DOWN, DRAINED or reserved for jobs in
higher priority partitions"*, and for a two-minute smoke test that wait is the whole
cost. Every model/plumbing bug in this project was found on a login node in seconds.

**Where the line is.** Login node: smoke tests, single-run extraction, short
diagnostics, anything measured in minutes. `sbatch`: full extractions (170 concurrent
processes), multi-epoch training, anything that would saturate a shared node.

## Storage

```
diskusage_report (2026-10-01)
  /home     (user yuvraj17)      3512 MiB / 100 GiB      84K / 1000K files
  /scratch  (user yuvraj17)        14 TiB / 25 TiB     1968K / 10M files
  /project  (def-naser2)          349 GiB / 1024 GiB     46K / 2000K files
```

**Inodes are the binding constraint, not bytes.** The v2 extraction already spent ~1M of the
10M file quota (145,981 of those were per-run gzipped Prometheus JSON). Any pipeline we write
must emit **a few thousand large files, never millions of small ones.**

`/scratch` retention is confirmed safe for at least a year.

### Where things are

| what | path |
|---|---|
| **working copy (use this)** | `/scratch/yuvraj17/stratatrace/data/stratatrace-v2/<app>/<recipe>/<run_id>/` |
| archives, original | `/scratch/yuvraj17/stratatrace/v2/{sockshop,trainticket}/` |
| archives, re-collected SS | `/scratch/yuvraj17/stratatrace/v2/sockshop-recollected-20260915/` |
| archives, re-collected TT | `/scratch/yuvraj17/stratatrace/v2/trainticket-recollected-20260917/` |
| retired — **do not read** | `/scratch/yuvraj17/stratatrace/superseded-20260917/` |
| v1 and older | `/scratch/yuvraj17/stratatrace/attic/v1-and-earlier/` |

`data/stratatrace-v2` is a symlink to `dataset/runs`. `data/l0`, `data/stratatrace-v1` and
`data/agentic-runs` are symlinks into `attic/`.

Fully extracted and decompressed — **0 `.gz` files remain**. ~8 TB total.

---

## Tooling already installed

| tool | path / fact |
|---|---|
| `babeltrace2` | `/scratch/yuvraj17/local/bin/babeltrace2`, **version 2.0.4 "Amqui"** |
| **`bt2` Python bindings** | `/scratch/yuvraj17/local/lib/python3.11/site-packages/bt2/__init__.py` — **they work** |
| `python3` | 3.11.4 |
| modules | EasyBuild stack (`module avail`); `arrow`, `mlflow`, `nodejs`, etc. No `cuda` by default — `module spider cuda` on the GPU side |

`import bt2` succeeding is the single most important tooling fact: the CTF extractor can be
pure Python with no subprocess text parsing.

Build artefacts in `$HOME` from earlier work: `babeltrace2-2.0.5/`, `swig-4.1.1/`,
`agentv2venv/`, `q2venv/`.

---

## Scheduler habits that were learned the hard way

- **Right-size the wall clock — it is a two-sided error.** Too long and the job waits
  (a bigger `--time` is harder to backfill, and on a busy GPU partition it sits in
  `PENDING`). Too short and SLURM kills it and *all* progress is lost — job 2481114 hit
  its 90-minute limit with 57 of 170 extractions still running and every one of them had
  to start from zero.

  **The rule, after getting this wrong twice: pad generously. The two errors are not
  symmetric.** An over-long request costs minutes of extra queue. An under-long one
  costs the entire run, and on this cluster you cannot extend a running job —
  `scontrol update TimeLimit` returns *"Access/permission denied"* for a normal user.

  | measured runtime | request |
  |---|---|
  | short / exploratory, < 15 min | **measured × 3** |
  | mid-size, 15–60 min | **measured + 1–2 h** |
  | long, > 1 h | **measured × 2** |

  **And re-measure after changing the model.** The transfer job was given a 1:45 wall
  from a rate observed on a 5.2M-parameter model; the frozen config is 14.95M, per-run
  scoring went from ~30 s to 56.7 s, and the job would have been killed at run 110 of
  134 with nothing written. A wall clock carried over from a superseded configuration is
  a guess wearing a measurement's clothes.

  Measured on this project (requests shown are the old tight ones, kept for the record):

  | work | measured | requested |
  |---|---|---|
  | 170-run concurrent CTF extraction | ~83 min/run | 3 h |
  | training, 30 epochs, d=256 L=3, Sock Shop pack | **17:31** and 18:5x | 2 h |
  | training, 30 epochs, Train Ticket pack (2× rows) | ~45 min | 2 h |
  | capacity sweep, 15 epochs, d=192 L=2 | ~5 min est. | 20 min |
  | capacity sweep, 15 epochs, d=256 L=3 | ~9 min est. | 25 min |
  | capacity sweep, 15 epochs, d=384 L=4 | ~27 min est. | 1 h |

  Scaling rule that held: FLOPs ≈ (d/d₀)² × (layers/layers₀), so d=384 L=4 is ~3× d=256 L=3.

- **Make long jobs resumable before you need it.** The extraction writes one `.npz` per run
  and skips any that already exists, with an atomic claim file carrying the job id. A
  follow-on job clears claims whose job has left the queue. That turned a wall-clock kill
  from "lose everything" into "redo the 57 that were in flight".

- **`--mem` is rejected outright on Trillium.** Memory comes with the GPU (186 GiB per GPU,
  745 GiB for a whole node). `#SBATCH --mem=0` fails submission with an error, not a warning.
- **Keep cheap work off SLURM.** Listings, `stat`, reading JSON, `squeue`/`sacct` and small
  greps belong on the login node. Only multi-GB decompression and whole-trace scans need a job.
- **Use job arrays, not loops.** Verifying archives with one node per archive finished in
  ~3 minutes; three earlier single-node loop attempts were killed at their wall clocks. The
  work is bound by how fast one node pulls off `/scratch`, so N tasks on one node just split
  one pipe N ways.
- Existing sbatch scripts to crib from live in `$HOME`: `extract_recollected_array.sbatch`,
  `verify_archives_array.sbatch`, `decompress_v2_job.sbatch`.

---

## Quick health check (copy-paste)

```bash
wsl -d Ubuntu -- bash -lc "ssh trillium 'hostname; diskusage_report | head -5; \
  ssh trig-login01 \"sinfo -o %P:%D:%G | sort -u | head\"'"
```
