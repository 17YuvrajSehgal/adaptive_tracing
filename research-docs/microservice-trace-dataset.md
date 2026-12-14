# StrataTrace v2 — cached reference

Everything below was **verified by opening the files on Trillium on 2026-10-01**, not read off
a README. Where a claim comes from a repo doc rather than direct observation it says so.

Source repo: `C:\workplace\microservice-trace-dataset\`
Data: `/scratch/yuvraj17/stratatrace/data/stratatrace-v2/<app>/<recipe>/<run_id>/`

---

## 1. Shape of the dataset

| | Sock Shop | Train Ticket | total |
|---|---|---|---|
| runs | **170** | **134** | **304** |
| of which fault runs (have `ground_truth.json`) | 160 | 124 | 284 |
| of which fault-free `normal` | 10 | 10 | 20 |
| kernel traces with **zero** event loss | 170/170 | 133/134 | 303/304 |
| fault families | 27 + normal | 20 + normal | — |

Counted directly: `find sockshop -mindepth 3 -maxdepth 3 -name ground_truth.json`.

The one lossy run is `tt_anomaly_disk_aggressive_steady_r4` (0.25% discarded), kept deliberately.

### Per-family run counts, Sock Shop (verified)

| family | n | | family | n |
|---|---|---|---|---|
| `normal` | 10 | | `error_storm` | 8 |
| `anomaly_cpu` | 5 | | `fd_exhaustion` | 5 |
| `anomaly_disk` | 5 | | `fork_storm` | 5 |
| `anomaly_mem` | 8 | | `lock_contention` | 5 |
| `anomaly_net` | 8 | | `nagle_delayed_ack` | 5 |
| `code_event_loop_block` | 5 | | `noisy_neighbor` | 8 |
| `code_lock_across_io` | 5 | | `priority_inversion` | 5 |
| `code_n_plus_one` | 6 | | `queue_backlog` | 5 |
| `code_serial_awaits` | 5 | | `resource_abuse` | 5 |
| `code_unbounded_cache` | 5 | | `slow_db` | 11 |
| `conn_pool_exhaustion` | 5 | | `svc_cpu_cap` | 8 |
| `data_exfiltration` | 5 | | `svc_mem_cap` | 8 |
| `deadlock` | 5 | | `svc_net` | 5 |
| `dependency_outage` | 5 | | | |
| `dns_delay` | 5 | | **TOTAL** | **170** |

Train Ticket is the same minus `queue_backlog` (no broker), `dns_delay` (sends zero DNS —
Nacos discovery over HTTP) and the 5 `code_*` families (they patch Sock Shop's own source).

---

## 2. THE RUN STRUCTURE — the single most useful fact

From `run_scenario.sh`:

```
BASELINE_S=60   INJECTION_S=120   RECOVERY_S=60    DURATION=240
```

**Every run is 240 s: 60 s clean baseline → 120 s fault injected → 60 s recovery.**
Tracing is continuous across all three. So every single run carries its own in-run control,
twice. 170 SS runs × 60 s of baseline = 2.8 hours of labelled normal behaviour on the fault
runs alone, before touching the 10 `normal` runs.

`ARM_SETTLE_S=20` — some recipes "arm" (e.g. restart a container) 20 s before tracing starts,
which is the fix for the v1 contaminated-baseline bug.

---

## 3. What a run bundle contains

```
<run_id>/
  kernel/kernel/           CTF 2 trace — channel0_0 … channel0_N, metadata, index/
  otlp/spans.jsonl         OTLP JSON, one resourceSpans object per line (~1.2 GB)
  otlp/slice_info.txt      byte offsets used to slice this run out of the stream
  logs/                    docker-compose_<svc>_1.log, one per container (14 on SS)
  ust/                     LTTng-UST python-domain relay (OTel span events)
  meta/                    see §5
  ground_truth.json        what was injected, when, where
  verification.json        current verdict + the PromQL that was checked
  verification.as-collected.json
  verification.png
  MANIFEST.json            checksums, sizes
<run_id>_metrics/          440 Prometheus query_range JSON files
<run_id>_load.csv          client-side per-request CSV  (SS: all 170; TT: only 31/134)
<run_id>_load.log
```

Measured sizes on `sockshop/anomaly_cpu/..._r1`: **kernel 20 GB, otlp 1.2 GB, logs 385 MB.**
Whole dataset ≈ 8 TB.

---

## 4. KERNEL TRACE — exactly what is in it

From `collect_trace.sh` and confirmed against `meta/lttng_enabled_kernel.txt` in a real run.
One channel, `channel0`. **13 event rules**, identical in every run:

| | enabled |
|---|---|
| **syscalls** | `*` — **all syscalls, entry and exit** |
| **tracepoint families (12)** | `block_*` `irq_*` `napi_*` `net_*` `netif_*` `power_*` `sched_*` `skb_*` `sock_*` `softirq_*` `tcp_*` `udp_*` |

**Memory tracepoints are NOT enabled** (`KERNEL_MEM` defaulted to 0). No `kmem_*`, `mm_*`,
`vmscan_*`, `writeback_*`, `compaction_*`, `migrate_*`. The code comments argue for turning
them on; the campaign did not. Do not design anything that needs reclaim/paging tracepoints.

`power_*` **is** on (new in v2) — `power_cpu_idle`, `power_cpu_frequency`.

### Contexts attached to every event

`pid`, `tid`, `procname`, and the namespace set: `cgroup_ns`, `pid_ns`, `net_ns`, `mnt_ns`,
`ipc_ns`, `user_ns` (each added best-effort; the run log records which succeeded).

### Ring buffers

8 MiB sub-buffers. Sock Shop 32/CPU (256 MB), Train Ticket 96/CPU (768 MB) — TT needed it
because one hot CPU exhausted 256 MB while fifteen sat idle, losing 27M events per run.
Recorded per run in the meta snapshot. Loss mode: discard-newest.

---

## 5. `meta/` — snapshots every 10 s (21 tags: start, 19 ticks, end)

| file | content | verified |
|---|---|---|
| `runinfo_<tag>.txt` | **`clock_realtime_ns` + `clock_monotonic_ns` + `clock_boottime_ns` read back-to-back**, plus hostname, kernel, chrony NTP stats | ✅ |
| `ps_threads_<tag>.txt` | `ps -eLo pid,tid,ppid,psr,cls,pri,stat,comm,cmd` — **the whole host process/thread table** | ✅ |
| `top_<container>_<tag>.txt` | `docker top <c> -eo pid,tid,ppid,psr,stat,comm,args` — **host PIDs/TIDs belonging to that container** | ✅ |
| `container_list_<tag>.txt` | names of the app containers (14 on SS) | ✅ |
| `docker_ps_<tag>.txt` | name / image / status | ✅ |
| `inspect_<container>_<tag>.json` | full `docker inspect` | ✅ |
| `cgroup_<container>_<tag>.txt` | **cgroup v2 counters**: `cpu.stat` (incl. `nr_throttled`, `throttled_usec`), `cpu.max`, `memory.events` (low/high/max/oom), `memory.max/current`, `memory.stat`, `io.stat`, `pids.current` | ✅ |
| `proc_<container>_<tag>.txt` | `container=`, `host_pid=`, `/proc/<pid>/cgroup` | ✅ |
| `lttng_enabled_kernel.txt` | the 13 event rules + ring buffer config + discarded count | ✅ |
| `event_loss.json` | `{"discarded_events":0,"lost_packets":0,"clean":true}` | ✅ |

### ⚠️ TRAP — the namespace lookup table does **not** exist

`collect_trace.sh` intends `proc_<container>_<tag>.txt` to contain `ls -l /proc/<pid>/ns`, and
a comment in the script calls it "the lookup table that turns an event into a container name".
**It is not there.** The command was run with `2>/dev/null` and failed (permissions), so the
file ends after the cgroup line. Verified by `cat` on a real run.

**Do not build container attribution on an ns-inode→name table from `meta/`.** The working
route, which costs nothing extra:

1. `top_<container>_<tag>.txt` → host PIDs/TIDs per container, refreshed 21× per run.
2. `ps_threads_<tag>.txt` → PPID tree, so a child process inherits its parent's container.
3. Events carry `pid_ns`/`cgroup_ns`. Learn `ns_inode → container` from the pids resolved in
   (1)+(2), then apply that map to **every** event — this also catches short-lived processes
   that no 10 s snapshot ever saw.

Docker always gives a container a private PID namespace, so `pid_ns` is the reliable key.

---

## 6. `ground_truth.json` — the oracle

Verified example (`sockshop/anomaly_cpu/anomaly_cpu_aggressive_steady_r1`):

```json
{"fault": {
  "family": "A_host_resource", "name": "anomaly_cpu", "scope": "host",
  "intensity": "aggressive",
  "parameters": {"workers":24,"cpu_load":100,"method":"matrixprod","container":"anomaly-cpu-stress"},
  "target_service": "host",
  "expected_blast_radius": ["host","all services"],
  "expected_winning_modality": "kernel",
  "target_trace_visibility": "n/a",
  "injection_start_utc": "2026-09-05T08:14:06Z",
  "injection_end_utc":   "2026-09-05T08:16:07Z"},
 "remediation": {...}, "recipe": {"script":"anomaly_cpu.sh"}}
```

`injection_start_utc` / `injection_end_utc` to the second, plus `target_service` and a
**pre-registered** `expected_winning_modality`. This is what makes oracle controllers,
time-to-detect and localization metrics computable.

`verification.json` carries the PromQL check, `baseline_mean`, `injection_mean`,
`recovery_mean`, `delta_sigma` and `passed`. Verdicts: `confirmed` / `no_metric_signature` /
`borderline` / `unconfirmed`(none left) / `n/a`.

---

## 7. The findings in this dataset that are worth a paper on their own

All of these are from `blueprints/docs/DATASET-v2-INVENTORY.md` and `CAMPAIGN-ISSUES.md` and
are *measured*, not assumed.

1. **35 runs have no metric signature at all** — TT `slow_db`, `error_storm`, `svc_net`
   (21 SS + 27 TT across the verdict table; 35 counted as fully usable
   `no_metric_signature`). The fault is present and was measured to leave metrics unmoved.
   For `svc_net` the evidence is **51.9–61.8% TCP retransmission in the kernel trace against a
   0% baseline**; for `error_storm` it is **462 "Communications link failure" + 1078
   SQLException log lines against 0 in a control**.
   → *A metrics-triggered adaptive tracer cannot fire on these. Ours can. This is the money.*

2. **Six verification targets were wrong, and in every case the fault was real.** The common
   flaw: targets that measure *consequences* (throughput, CPU, byte rates) which scale with
   offered load, instead of *mechanisms*, which do not. `svc_net`'s target asked for a
   *decrease* in transmitted bytes; packet loss causes retransmission and drives them *up*.

3. **Two of five code defects move a metric; three do not — and the split is Node vs Go.**
   `code_event_loop_block` and `code_serial_awaits` (Node front-end, single-threaded event
   loop) show up; `code_lock_across_io`, `code_n_plus_one`, `code_unbounded_cache` (Go
   catalogue, concurrency absorbs it) do not. Same bug class, opposite modality outcome.
   Trace volume agrees independently: 14–15 GB/family visible vs 26–33 GB invisible.

4. **Bounded metrics are blind to faults our own collection contends for.** LTTng writes
   ~53 MB/s on Sock Shop — exactly the measured baseline of `node_disk_written_bytes_total` —
   so disk-time metrics sit near saturation before any fault starts.

---

## 8. Caveats that constrain experiment design

- **Three families are not the same experiment on the two apps**: `anomaly_disk` (TT's own
  tracing eats 176 of 206 MB/s, so stress-ng adds +24 MB/s vs +80 on SS), `svc_cpu_cap`
  (TT's `ts-travel-service` idles at 0.0033 cores against a 0.2-core cap — the constraint is
  imposed but does not bite), `anomaly_net` (no metric signature on TT at all). **Do not pool
  these across applications without saying so.**
- **103/134 Train Ticket runs have no client-side load CSV.** Not recoverable. All four
  modalities are complete in all 304 runs — only the load generator's own record is missing.
  Anything needing a client-side view on TT is off the table.
- **Train Ticket runs 47 services, not 49.** `ts-voucher-service` and
  `ts-ticket-office-service` never start. Neither is on the load generator's journey.
- **`tt_slow_db_subtle_steady_r3` may be genuinely inert** — flagged for individual checking,
  never resolved. Exclude it or check it before using it as a positive.
- `dns_delay` reaches only external lookups (Docker's embedded resolver answers
  container-to-container inside the netns). On SS the effect is a tail effect: p50/p95 read
  *better* than baseline while wall-clock is 22× and 8% of requests fail.
- 11 runs carry a run-specific caveat; 293 are clean. `fd_exhaustion` ×5 inherit the previous
  run's restart loop in their baseline.

---

## 9. Other modalities, concretely

**Prometheus** — `<run_id>_metrics/` holds **440 JSON files**, one per metric name, each a
`query_range` matrix response at **5 s step** with `__name__` + labels + `[[unix_ts, "value"]]`.
Sources: cAdvisor (per-container), node-exporter (host), JVM/actuator on the Java services.
Full TSDBs also exist: `C:\workplace\stratatrace-v2-prometheus\` (SS 362 MB, TT 582 MB).

**Logs** — `logs/docker-compose_<svc>_1.log`, raw docker logs for the run window, 14 files on
SS, ~385 MB per run. Note 16 SS runs have ~140 MB logs because the OTel Java agent's `logging`
exporter wrote every span to stdout.

**Spans** — `otlp/spans.jsonl`, OTLP JSON (`resourceSpans` → `scopeSpans` → `spans`), sliced
to the run by byte offset. Java services carry the OTel agent; coverage is partial by design.

**Clock bridge** — LTTng stamps CLOCK_MONOTONIC; logs/spans/Prometheus use CLOCK_REALTIME.
The `runinfo_*.txt` pairs (21 per run) give the offset and bound its drift. A re-collected TT
run measured **0.002 ms** drift.

---

## 10. Repo map — where to look for what

`C:\workplace\microservice-trace-dataset\`

| path | what |
|---|---|
| `READING-ORDER.md` | which of the ~120 markdown files are current. **Read first if lost.** |
| `CLAUDE.md` | the map: current state, hard-won facts |
| `blueprints/docs/DATASET-v2-INVENTORY.md` | the authoritative inventory |
| `CAMPAIGN-ISSUES.md` | what is wrong with the data; read before trusting a run |
| `fault_catalog.md` | **pre-registered** per-family modality predictions (amendment log in §7) |
| `blueprints/docs/AUDIT-v2-full.md` | every run checked |
| `microservice-lttng-data-collection-scripts/collect_trace.sh` | **the tracing setup — the action space is defined here** |
| `…/run_scenario.sh` | the 60/120/60 phase structure |
| `…/verify_injection.py`, `rescore_runs.sh` | how verdicts are computed |
| `…/load_generator.py` | workload: 200 VUs, weighted journeys |
| `…/faults/` | the injection recipes |
| `blueprints/` | the **separate, work-in-progress** agentic-RCA track — not part of this paper |
| `research-agentic-rca.md` | current framing of that other track |
| `msr-research.md` | the MSR dataset-paper framing |

**Relationship to this paper:** independent. If this paper lands, its results feed suggestions
and references into the blueprints paper later. Nothing here depends on blueprints being done.
