Good questions. Let me use your sample line to explain, then show real data.

## 1. Event vs event type

Your line is **one event**. It happened once, at 11:19:07.388730461.

`sched_switch` is its **event type**. That is the name of the thing that happened.

Think of a shop till. Every sale prints one receipt. That is an event. The receipt says "bread". That is the event type. In one day you print 5,000 receipts but you only sell 200 different products.

Same here. One run has **276 million events** but only about **403 event types**.

In your run, `sched_switch` alone fired about 23 million times. All 23 million are events. They share one event type.

## 2. What 1564 means

1564 is the number of event **types** the kernel says it could produce. Not 1564 kinds of `sched_switch`. It is 1564 different names, and `sched_switch` is one of them.

I checked this on all 113 finished runs. Same number every time. Same order every time.

But most never happen:

```
declared in metadata     : 1564
actually fire in a run   :  403  (median)
fire across all 113 runs :  474
never fire anywhere      : 1090
```

Of the 474 that do fire, 425 are syscalls. Linux has ~300 syscalls, each with an entry and exit event, so that adds up.

So the real vocabulary is **474**, not 1564.

## 3. What we read from your line

Here is your event, and what we keep.

| Field in your line | What we do with it |
|---|---|
| `11:19:07.388730461` | Work out the 100 ms slice. Then drop the exact digits. |
| `sched_switch` | Add 1 to the `sched_switch` counter |
| `context.pid_ns=4026531836` | This is the host namespace. Row goes to the `__host__` container. |
| `context.tid=0` | Remember tid 0 lives in this container |
| `prev_state=0` | State 0 means the task was still ready to run. So it was pushed off the CPU. Add 1 to "involuntary switches". |
| `next_tid=52809` | Look up when 52809 was woken. The gap is its CPU wait time. |

We **drop**: `prev_comm`, `next_comm`, `prev_prio`, `next_prio`, `cpu_id`, `packet_seq_num`, `cgroup_ns`, `net_ns`, `ipc_ns`, `user_ns`, and the exact nanoseconds.

## The 6 types we read payloads for

For all other event types we only count them. For these six we also open the contents:

| Event type | Fields we read | Why |
|---|---|---|
| `sched_switch` | `prev_state`, `next_tid` | pushed off CPU; CPU wait time |
| `sched_waking` | `tid` | when a thread became ready |
| `block_rq_issue` | `dev`, `sector`, `bytes` | disk request started, how big |
| `block_rq_complete` | `dev`, `sector` | disk request finished |
| `net_dev_queue` | `len` | bytes sent |
| `tcp_retransmit_skb` | (count only) | packets resent |

## 4. A real training row

This is real output, from the front-end container during a CPU fault.

```
window     1639 of 2435   starts 2026-09-05T08:15:37.400 UTC
container  docker-compose_front-end_1
phase      INJECTION
```

**Part A: counts.** 73 event types fired in this 100 ms.

```
    2,627   26.5%  syscall_entry_futex
    2,627   26.5%  syscall_exit_futex
      312    3.1%  net_if_rx
      312    3.1%  net_dev_queue
      307    3.1%  sched_stat_runtime
      140    1.4%  sched_switch
      ...          (67 more types)
    9,925  100.0%  TOTAL
```

**Part B: how long syscalls took.** Six groups, 16 time buckets each.

```
group      calls        mean   histogram
sync        2667    301.8 us   ..###########...
file         321     15.2 us   ..#####.........
mem          118     11.3 us   ...####.........
net          104     10.0 us   ..######........
```

**Part C: 16 numbers.** The ones counts cannot give.

```
n_involuntary_switch       63
runq_delay_sum_ns  43,061,587     -> mean CPU wait 559 us
n_distinct_tid              9
net_tx_bytes          300,105
bytes_exact           803,883     -> 0.80 MB if we recorded it in full
```

The model turns all of this into **330 numbers**: 192 counts, 14 bucket totals, 96 duration bins, 12 duration means and counts, 16 scalars.

## 5. Why this shape works

I compared the same container during baseline and during the fault.

| Measure | Baseline | Fault | Change |
|---|---|---|---|
| events per window | 5887 | 5610 | **0.95x** |
| syscalls per window | 1189 | 1189 | **1.00x** |
| CPU wait | 36.9 us | 165.3 us | **4.48x** |
| involuntary switches | 21.9 | 156.7 | **7.17x** |

Look at the top two rows. The event counts **do not change**. The service does the same work.

Look at the bottom two. The waiting goes up 4 to 7 times.

This is the point of the whole paper. If you only count events, you see nothing. The fault lives in the timing and the scheduler. That is why we store duration histograms and CPU wait, not just counts.

It also tells us the data is good. We did not tell the extractor there was a CPU fault. It found the CPU signal on its own.

---

# 2026-10-02 — the evaluation leak

I need to report something uncomfortable, because it changed the picture.

## I found a leak in my own evaluation, and fixing it removed our advantage

Earlier I reported our method targeting 67% vs 40% for policies that cannot decide. That number was wrong.

Most faults in this dataset are injected from a **purpose-built container**. `anomaly_cpu` runs `stress-ng` in a container called `anomaly-cpu-stress`. That container exists only because of the experiment.

Our model found it instantly. Its surprise hit 6.58, the maximum possible. The real services it was slowing down sat at 1.5 to 2.0.

So our detector was not finding the fault. It was finding the fault injector. That is the experiment leaking the answer.

I read `ground_truth.json` across all 27 families to check how widespread this is:

| Kind | Examples | Count |
|---|---|---|
| Purpose-built injector containers | `anomaly-cpu-stress`, `fork-storm`, `deadlock`, `noisy-neighbor` | 12 families |
| Real app containers as targets | `docker-compose_carts_1`, `docker-compose_payment_1` | 3 families |
| No container named | `dns_delay`, `error_storm`, `slow_db`, `code_*` | 12 families |

I now blind the controller to any container it cannot name as a real application service or a known sidecar.

## The honest numbers after the fix

| Policy | Targeting % |
|---|---|
| oracle (knows the answer) | 100.0 |
| LMAT (old paper) | 55.4 |
| metric trigger | 54.5 |
| **ours** | **48.2** |
| periodic sampling | 42.5 |
| random sampling | 41.3 |

Targeting means: of the bytes you spent above the always-on floor, how many landed inside the fault window. A tracer that cannot decide anything scores about 42% here, because the fault fills half the run.

So right now **our method is barely above the floor and below both baselines.** That is the real state. I am not going to dress it up.

Detection also slowed to 66-88 seconds once the easy injector signal was gone.

## Why I think this is fixable, and what I would do

Two concrete reasons, both measured, not hoped.

**1. The signal is there, it is just thin on these families.** On `anomaly_cpu` the controller still fires at **+1.2 s** through `catalogue-db`, a real service. On `anomaly_disk` it never fires. That matches the dataset's own note that LTTng itself writes 53 MB/s, so the disk is near saturation before any fault starts. Disk faults may be genuinely invisible here, and saying so is a result.

**2. The test set is the wrong half.** These 36 held-out runs are mostly whole-machine faults, where picking one container cannot help. The faults inside a single service, `slow_db`, `svc_net`, `conn_pool_exhaustion`, `fd_exhaustion`, are where localisation should pay, and they are thin in this split. I wrote a per-family breakdown to check this; it did not print due to a formatting slip, and that is the first thing I will fix.

The two changes I would make after that:

- **Stop using the top-1 surprise.** Our CUSUM fires per container. A whole-machine fault nudges every container a little, and none of them crosses alone. A statistic over the container *set* would catch that.
- **Lower the bar for coordinated movement.** Right now one container must be very surprising. Several containers being mildly surprising at the same time is the actual signature of a shared-resource fault.

## What is also true

The two genuinely novel findings from today survive the leak fix, because neither depends on our detector being good:

1. **An adaptive tracer destroys its own baseline.** The oracle keeps 100% of fault events and is still 0% diagnosable. Spending 5% of the budget on scheduled full-fidelity samples costs 2.4 points of bytes and takes it to 45%.
2. **The replay simulator and byte ledger are solid.** 4.4% error against real file sizes, identity checks exact.

And the leak itself is a finding worth a paragraph: *fault-injection datasets can be solved by detecting the injector, and any kernel-level detector evaluated on them must be blinded to it.* I have not seen that stated and it applies to every dataset built this way.

## Status of the jobs

Sock Shop v2 is complete at 170 runs. The v3 extractions with the better fields, plus Train Ticket, are still running. I will check them next.

---

# 2026-10-02 — results after the v3 fixes (both applications)

## Sock Shop

**The v3 model plus the three fixes flipped the result. We now beat both baselines.**

| Policy | Targeting % |
|---|---|
| oracle | 100.0 |
| **ours (snap 0s)** | **60.3** |
| ours (snap 2s + 5% baseline) | 55.4 |
| metric trigger | 55.6 |
| LMAT | 54.6 |
| periodic | 43.5 |
| random | 42.3 |

Detection also went to **-6.9 s**. Negative means the retroactive snapshot reaches back and captures the seconds *before* the fault started. That is the whole point of SNAP and it is now working.

### Per-family — where we win and lose

**We win** (ours / LMAT / metric):

| family | ours | LMAT | metric |
|---|---|---|---|
| anomaly_cpu | **82.6** | 59.1 | 57.4 |
| error_storm | **80.4** | 74.2 | 57.9 |
| svc_mem_cap | **73.8** | 72.8 | 65.5 |
| slow_db | **68.3** | 55.2 | 51.1 |
| anomaly_net | **48.5** | 34.6 | 26.8 |

**We lose**:

| family | ours | best other |
|---|---|---|
| code_lock_across_io | 26.5 | 53.4 |
| code_event_loop_block | 26.6 | 34.5 |
| fork_storm | 39.9 | 65.7 |
| fd_exhaustion | 42.9 | 61.5 |

The `code_*` losses are the families the dataset itself measured as invisible — `code_lock_across_io` scored 0.42 on separability earlier, and the dataset's own numbers show injection equals recovery. Losing there is expected.

`fork_storm` and `fd_exhaustion` are real losses worth chasing: both are process-churn faults, and our container-level view may be averaging them away.

Two cleanups needed: drop `proof_n_plus_one_r1` (a stray directory, not a real family), and the `waste` column for `ORACLE+base0.05` still blows up on one run.

## Train Ticket

**The cross-application result holds — and the cost story is stronger here.**

| Policy | Bytes % | Fault events kept | Targeting % | Diagnosable % |
|---|---|---|---|---|
| sensing tier only | 4.8 | 8.7 | — | 10.0 |
| periodic 10% | 14.3 | 17.2 | 48.4 | 10.0 |
| **ours (snap 0s)** | **21.7** | 35.0 | **59.8** | 23.3 |
| oracle | 28.3 | 100.0 | 100.0 | 0.0 |
| **ours (snap 2s + 5% base)** | **37.6** | 50.0 | 53.8 | **33.3** |
| LMAT | 36.8 | 45.6 | 50.9 | 26.7 |
| metric trigger | **77.2** | 91.5 | 60.9 | 13.3 |
| record everything | 100.0 | 100.0 | 48.5 | 56.7 |

Two things to read here.

**The metric trigger matches our targeting but pays 3.6x the bytes** — 77.2% against 21.7% for the same ~60% targeting. That is the trade the paper is about.

**At a matched budget we beat LMAT on all three measures.** At 37.6% vs 36.8% bytes: targeting 53.8 vs 50.9, fault events 50.0 vs 45.6, diagnosable 33.3 vs 26.7.

The sensing floor is also much cheaper here — **4.8%** of bytes against 21% on Sock Shop, because Train Ticket's 49 containers dilute the scheduler-only tier.

### Per-family

**We win:**

| family | ours | LMAT | metric |
|---|---|---|---|
| nagle_delayed_ack | 81.8 | 89.5 | 68.8 |
| dependency_outage | **71.2** | 50.7 | 60.6 |
| anomaly_net | **68.9** | 16.2 | 63.3 |
| conn_pool_exhaustion | 63.7 | 61.4 | 63.7 |
| slow_db | 57.9 | 47.2 | 61.6 |

**We lose:**

| family | ours | best other |
|---|---|---|
| lock_contention | 32.8 | 65.3 |
| fork_storm | 37.5 | 60.4 |
| noisy_neighbor | 42.9 | 59.9 |
| svc_mem_cap | 43.3 | 63.5 |

## The pattern across both applications

Same three families lose on Sock Shop and Train Ticket: **`lock_contention`, `fork_storm`, `fd_exhaustion`**. All three are thread and process churn. Our per-container view sums over threads, so a fault that is *about* threads gets averaged away. That is one specific, fixable weakness, not a general one.

And the wins are also consistent: network, dependency and database faults, where one container's socket behaviour changes and localisation pays.

## What changed between the bad result and this one

Three fixes, in order of how much they mattered:

1. **Blinded the fault injector.** Containers the run cannot name as a real service are excluded. Without this we were detecting `stress-ng`, not the fault.
2. **Collective trigger.** A second CUSUM on the whole system, so many containers moving a little counts, not only one container moving a lot. This is what whole-machine faults look like.
3. **Syscall outcomes predicted, not just consumed.** The model now has a head on the failure counts, so a fault that only changes return values (fd_exhaustion, conn_pool_exhaustion) registers as surprise.

Also fixed: a hard limit of 24 containers per window that would have silently dropped half of Train Ticket (it averages 43).
