# research-docs — start here

Written 2026-10-01 for the adaptive-tracing paper with a 33-hour deadline. These four files
exist so that a fresh session can pick the work up without being re-briefed.

| file | what it is | read it when |
|---|---|---|
| **`submission-plan.md`** | **The frozen plan.** Thesis, RQs, action space, model, replay simulator spec, metrics, timeline, risks. | **First, always.** It is the contract — if a decision contradicts it, the file wins unless amended in §12. |
| `microservice-trace-dataset.md` | What the StrataTrace v2 dataset actually contains, verified by opening files on Trillium — run structure, the 13 kernel event rules, what `meta/` holds, ground-truth schema, and the caveats that constrain design. | Before touching the data or assuming a field exists. |
| `adaptive_tracer.md` | The prior LMAT work: what it does, the JSS reviews we must answer, which code is reusable. | When implementing baselines or reusing model code. |
| `trillium-access.md` | How to reach the cluster, **both** login nodes, partitions, GPUs, quotas, where the data lives, which tools are installed. | Before any cluster command. |

## The three facts most likely to be mis-assumed

1. **Trillium has GPUs** — 4×H100 per node — but only via `ssh trig-login01` *from inside*
   `trillium`. `sinfo` on the default login node reports no GPUs and that is misleading.
2. **The namespace→container lookup table is not in the dataset.** `collect_trace.sh` intends
   to write it and a comment claims it does; the command failed silently. Container attribution
   must go through `top_*`/`ps_threads_*` instead. See `microservice-trace-dataset.md` §5.
3. **Every run is 60 s baseline / 120 s injection / 60 s recovery.** Every run is its own
   control, twice.
