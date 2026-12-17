# F3 audit: paper vs code, threshold sensitivity, supervisor's numbers

Date: 2026-12-16. Data: submitted results `artifacts/results/final-{ss,tt}-s{0,1,2}.csv` (commit a33a5c1), code-defect families excluded, means over 3 seeds of per-seed percentages. Scripts: `suffice/analysis/rebuttal_facts/f3_threshold.py` (output `artifacts/results/rebuttal/f3_threshold.csv`).

## New finding: diagnosability denominators include fault-free runs

Every diagnosability % in the paper (Table 3, RQ1 to RQ3 text, the ceiling in §8.2) is computed over **all held-out runs**. That is 32 per seed on Sock Shop and 30 on Train Ticket. The count includes **2 fault-free ("normal") runs per seed**. These runs have no injection window, so they are always scored "not sufficient" (`reason = no injection window`).

The runs are `normal_none_{burst,steady}_r*`, 2 per seed per app (listed by the check below). The paper says each seed holds out 30 Sock Shop and 28 Train Ticket *fault incidents*, and that fault-free runs serve only for calibration and false-escalation measurement. So the denominator is wrong by 2 runs.

Effect: every diagnosability value is understated by the same factor (x 32/30 on Sock Shop, x 30/28 on Train Ticket), and so is its seed std. **No ranking changes**; absolute gaps grow by the same factor (e.g. the SS LMAT gap 2.1 becomes 2.2). Fault-event recall is not affected, because those runs have no fault events (NaN, skipped). Byte fractions move by at most 1.11 points (SS) and 1.58 (TT) across policies (recomputed 2026-12-17, all-runs mean vs incidents-only mean). Other per-run means are diluted too, e.g. "Oracle escalates 0.9 times per run" (paper l.876) is 0.94 over all runs and **1.0 per incident**.

Decision (Q-008 = A): the response states the correction; new experiments report incident-only numbers plus a paper-comparable column. Still to check: whether the 71 / 70 "unique incidents" (paper l.759) and other subsets (7 of 71, RQ3 groups) use the same denominator.

## New finding: the sufficiency code breaks the paper's fidelity-matching rule for scoped policies

`sufficiency.py:93` takes each row's fidelity from its **window** level. But in an L2 window, replay records containers outside the scope at the skeleton only (`core.py:346-352`). So out-of-scope containers compare skeleton fault rows with full-fidelity healthy rows (from baseline samples). That creates large artificial contrasts, which win the attribution check. Only policies that scope are affected (Oracle, SUFFICE); full fidelity, LMAT and the metric trigger record the whole host.

- Submitted results: Oracle+5% is sufficient on **0 of 45 (SS) and 0 of 39 (TT)** service-scope test incidents. All of its 41.7 / 28.9 comes from host-scope faults, where attribution is not scored (`sufficiency.py:165-166`).
- Scratch check (`scratch/sufficiency_perslot.py`, `scratch/scope_bug_check.py`): fidelity matched per container (each container's fault-period level, scope-aware), on the 15 service-scope SS seed-0 test runs: Oracle+5% goes **0/15 to 9/15**, equal to full fidelity (9/15). Oracle without sampling stays 0/15. Full fidelity is unchanged.
- Decision (Q-009 = A): fix it, re-score every policy (SUFFICE needs the model, so on fir), and show fixed and submitted numbers side by side.

| policy | SS paper | SS over incidents | TT paper | TT over incidents |
|---|---|---|---|---|
| Full fidelity (ALWAYS_L3) | 75.0 | **80.0** | 54.4 | **58.3** |
| Oracle | 0.0 | 0.0 | 0.0 | 0.0 |
| Oracle + 5% | 41.7 | 44.4 | 28.9 | 31.0 |
| SUFFICE K=0 | 36.5 | 38.9 | 26.7 | 28.6 |
| SUFFICE K=2s | 45.8 | 48.9 | 31.1 | 33.3 |
| SUFFICE K=2s + 5% | 44.8 | 47.8 | 32.2 | 34.5 |
| LMAT | 46.9 | 50.0 | 25.6 | 27.4 |
| Metric trigger | 32.3 | 34.4 | 13.3 | 14.3 |
| Periodic 25% | 5.2 | 5.6 | 10.0 | 10.7 |

This explains why an earlier internal note (`reviews/supervisor-comments.txt`, Oct 3) reported full fidelity at 80.0 / 58.3: that analysis counted incidents only.

Open check: the historical-reference numbers (66.7 / 56.7, and full fidelity 66.7 / 60.0) probably share the same denominator. To be checked in F2 or E7.

## (a) Metric-trigger calibration: paper vs code

- Paper §6.3: the score is thresholded "at the (1-α) quantile estimated from the same disjoint fault-free calibration set used for our controller".
- Code (`suffice/replay/policies.py:456-469`, unchanged since the submission commit): the threshold is the (1-α) quantile of the score over **the run's own first 60 s** (`baseline_s=60.0`), which is that run's fault-free phase.
- **The code is the truth for every reported number, so the paper sentence is wrong.** SUFFICE (CUSUM bound and drift) and LMAT (its bound) are both calibrated on the disjoint calibration runs (`run_policies.py:228-259`). The metric trigger is the only policy calibrated per run, so the code docstring's "exactly the calibration protocol SUFFICE gets" (`policies.py:432-434`) is also wrong.
- **The per-run protocol does not work (found by the Critic review, verified):**
  - 60 s at a 5 s step is about 12 samples, so the (1-α) quantile is about the maximum for every α.
  - On fault-free test runs the trigger records at L3 **71.1% (SS) and 75.7 to 76.5% (TT)** of the time, at every α from 0.0005 to 0.05 (`final-*.csv`, family `normal`, `duty_cycle`).
  - The paper's α framing and "matched nominal false-alarm rate" (§6.3) are not supported.
  - Also, the fault starts as early as 57.1 s in some runs, so the 60 s "baseline" contains up to 3 s of fault.
- **The fallback was not used:** `policies.py:459-461` falls back to the first quarter of the run only if fewer than 4 baseline samples exist. With ~12 samples, it never triggers.
- **Decision (Q-010 = A):** re-run the global metric trigger and METRIC_LOCAL with the protocol the paper states: threshold from the pooled disjoint fault-free calibration runs, false-alarm rate checked against α. Report both versions. This needs the Prometheus exports, which are only on Trillium (down). The derived Zenodo archives do not contain them (checked 2026-12-17).
- **The one-run threshold recompute is moved into E1** by plan change (see the major-change journal entry). The submitted CSVs store no `threshold_z` column (`run_policies.py:397` writes only `hostwide_windows` from `extra`), so the check must recompute from the metrics, not compare against a stored value.

## (b) Threshold sensitivity, 0.30 to 0.90

The rebuilt rule (`sign AND ratio >= t AND rank`) reproduces the stored verdict at t = 0.80 for every row (asserted in the script). Values use the paper's denominators.

| policy | SS 0.9 | 0.8 | 0.7 | 0.6 | 0.5 | 0.4 | 0.3 | TT 0.9 | 0.8 | 0.7 | 0.6 | 0.5 | 0.4 | 0.3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Full fidelity | 75.0 | 75.0 | 75.0 | 75.0 | 75.0 | 75.0 | 75.0 | 54.4 | 54.4 | 54.4 | 54.4 | 54.4 | 54.4 | 54.4 |
| Oracle | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| Oracle + 5% | 35.4 | 41.7 | 44.8 | 44.8 | 44.8 | 44.8 | 44.8 | 21.1 | 28.9 | 28.9 | 28.9 | 28.9 | 28.9 | 28.9 |
| SUFFICE K=2s + 5% | 39.6 | 44.8 | 44.8 | 44.8 | 44.8 | 44.8 | 44.8 | 28.9 | 32.2 | 32.2 | 32.2 | 33.3 | 33.3 | 33.3 |
| SUFFICE K=2s | 40.6 | 45.8 | 45.8 | 45.8 | 45.8 | 45.8 | 45.8 | 26.7 | 31.1 | 32.2 | 32.2 | 33.3 | 34.4 | 34.4 |
| LMAT | 40.6 | 46.9 | 46.9 | 46.9 | 46.9 | 46.9 | 46.9 | 21.1 | 25.6 | 25.6 | 25.6 | 26.7 | 26.7 | 26.7 |
| Metric trigger | 30.2 | 32.3 | 34.4 | 35.4 | 35.4 | 35.4 | 35.4 | 11.1 | 13.3 | 14.4 | 14.4 | 14.4 | 15.6 | 15.6 |
| Periodic 25% | 5.2 | 5.2 | 5.2 | 5.2 | 5.2 | 5.2 | 5.2 | 10.0 | 10.0 | 10.0 | 10.0 | 10.0 | 10.0 | 10.0 |

What it means:
- **Full fidelity and Oracle do not change at any threshold.** The ceiling is all attribution, and Oracle's 0% does not depend on how strict the bar is. Both answer A-Q3 and part of B's "fragile".
- Other policies change by up to 7.8 points over the whole range (TT Oracle+5% 21.1 to 28.9; TT SUFFICE K=2s 26.7 to 34.4). Most of the change is between 0.9 and 0.8. Below 0.8 some still move by up to 3.3 points (TT SUFFICE K=2s 31.1 to 34.4; SS metric trigger 32.3 to 35.4).
- On the **means**, the policy order holds at every threshold: SUFFICE > metric trigger > periodic on both apps, and SUFFICE > LMAT on TT. On SS, SUFFICE and LMAT stay within about 2 points (the tie). With 3 seeds and seed std of about 2.7 points, close pairs (e.g. TT metric trigger 11.1 vs periodic 10.0 at 0.9) are not separated.
- n per cell: 32 runs per seed on SS, 30 on TT (paper denominators); see the `n` column of the CSV.
- The paper's sentence ("60%, 70% and 90% leave the main conclusions unchanged") is supported. The internal Oct 3 claim that *all* policies are identical from 0.90 to 0.30 is **not** supported. Only full fidelity and Oracle are, so the response must not say "identical for all".

## (c) Numbers in the supervisor's draft (`reviews/mahsa-doc.txt`)

| number in the draft | check | source |
|---|---|---|
| Oracle + 5%: 41.7% SS, 28.9% TT | correct (paper denominator; 44.4 / 31.0 over incidents) | final CSVs, policy ORACLE+base0.05 |
| +2.4 / +2.6 points of bytes | correct: 39.7 - 37.3 = 2.4; 30.9 - 28.3 = 2.6 | same |
| SUFFICE K=2s fault-event recall 67.6% SS, 50.2% TT | correct (this is the +5% variant, as in Table 3) | SUFFICE(snap=2s)+base0.05 |
| SUFFICE sufficiency 44.8% / 32.2% | correct (paper denominator; 47.8 / 34.5 over incidents) | same |
| LMAT tie 44.8 vs 46.9 on SS | correct (paper denominator; 47.8 vs 50.0 over incidents) | LMAT |
| 6.8 targeting points on metric-missed runs; 7 runs | as stated in the paper §8.3; to recheck in F4 | paper |
| "collective trigger (§4.3)" | section reference to confirm against the compiled PDF | paper |
| "SUFFICE K=2s" row in Table 3 and "with a 2 s lookback" (l.27) | the row is the **+5% baseline** variant (`tab_headline.tex:28`); the draft and Table 3 should say so | tab_headline.tex |
| "the Oracle's 0%" | correct (0 of all runs, both apps) | final CSVs |
| "15M" / "14.95M" | the paper says 14.95M (l.525); use 14.95M | paper |
| "60-90%" threshold sensitivity | the paper tests 60/70/90 only; this audit extends it to 30-90 (table above) | f3_threshold.csv |
| "five code-defect families"; "two intra-container stalls" | 5 `code_` families in SS; TT has none. The stall count is checked in F1 | final CSVs |
| "258 incidents", "22 retained families", "304 runs", "46 other runs" | checked in F1 (family table) | F1 |
| Section refs "7.3", "8.3", "§4.3" | checked against the compiled PDF in W3 | paper |

Note on scope: under the scope-bug fix (Q-009), the draft's diagnosability numbers (44.8 / 32.2, 41.7 / 28.9, 46.9) will change for Oracle and SUFFICE. The response must use the re-scored values.
