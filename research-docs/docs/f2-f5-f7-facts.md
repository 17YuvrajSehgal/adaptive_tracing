# F2, F5, F7: facts from the submitted results (no new runs)

Date: 2026-12-17. Script: `suffice/analysis/rebuttal_facts.py`. Outputs: `artifacts/results/rebuttal/f2_ceiling.csv`, `f2_blamed_{ss,tt}.csv`, `f5_tost.csv`, `f7_sampling.csv`. Population: `final-{ss,tt}-s{0,1,2}.csv`, code-defect families excluded, **fault incidents only** (Q-008; paper-denominator values in brackets where they differ). Sufficiency here is the **submitted** metric; FIX-SUFF re-scores scoped policies (Oracle, SUFFICE) later, which does not affect F2 (full fidelity never scopes).

Status: computed while FIX-SUFF was the active engine task (user asked to start the laptop tasks); registered formally once FIX-SUFF closes.

## F2: why full fidelity is 80.0% / 58.3% diagnosable (A-Q3, A-W4)

Full fidelity over 90 (SS) and 84 (TT) test incidents (3 seeds):

| | Sock Shop | Train Ticket |
|---|---|---|
| sign kept | 100% | 100% |
| ≥ 80% of size kept | 100% | 100% |
| attribution correct | 80.0% | 58.3% |
| sufficient | **80.0%** (paper 75.0) | **58.3%** (paper 54.4) |
| host-scope faults sufficient | 45 / 45 | 45 / 45 |
| service-scope faults sufficient | 27 / 45 (60.0%) | 4 / 39 (10.3%) |

Where attribution fails (service-scope faults only):

| strongest contrast lands on | SS | TT |
|---|---|---|
| another application service | 15 | 29 |
| unresolved sidecar or proxy (incl. the fault injector's `toxiproxy`) | 2 | 5 |
| host-level pseudo-container `__host__` | 1 | 1 |

Most frequent wrong blames (`f2_blamed_*.csv`): SS carts → catalogue-db (4), front-end → carts (4), queue-master → rabbitmq (2); TT ts-travel-service → nacos (6), mysql → ts-order-service (5), ts-order-service → mysql (5), mysql → nacos (4).

What it means:
- **The ceiling is entirely attribution.** No incident fails on direction or size at full fidelity, so the 80% threshold plays no part (F3 also shows the value is constant from 0.30 to 0.90).
- **Host-scope faults always pass**, because attribution is not scored for them (`sufficiency.py:165-166`). The real test is on service-scope faults: 60% on SS, only 10% on TT.
- The wrong blames are mostly **the target's direct dependency or caller** (a database, the message broker, the config registry `nacos`, the gateway). The fault shows most strongly where it propagates. On Train Ticket, shared infrastructure (mysql, nacos) collects the strongest univariate contrast.
- So the answer to A-Q3 is: it is neither the 80% threshold nor missing kernel data. It is that "the single strongest univariate contrast names the faulty service" is a weak localiser when faults propagate to dependencies, and it is weakest on the 49-service app. That is a limitation of our attribution rule, which we should state. It also explains why absolute diagnosability is low (A-W4): relative to this ceiling, SUFFICE keeps 47.8 / 80.0 = 60% (SS) and 34.5 / 58.3 = 59% (TT).
- **A leak to fix in the revision:** 2 + 5 failures blame `__unresolved__toxiproxy`, which is the fault injector's proxy. The controller is blinded to injector containers (§8.1), but the sufficiency attribution is not. We should state this and re-score with the injector excluded (cheap, model-free).

## F5: what sample would separate SUFFICE from LMAT (A-Q6)

SUFFICE = `SUFFICE(snap=2s)+base0.05` (Table 3's row). Paired by incident (both policies replay the identical incident). An incident appears in up to 3 seeds, so tests average each unique incident over its seeds first (71 SS, 70 TT unique incidents).

| app | metric | SUFFICE | LMAT | diff (pts) | paired t p | Wilcoxon p |
|---|---|---|---|---|---|---|
| SS | diagnosability | 47.8 | 50.0 | −2.2 | 0.84 | 1.00 |
| SS | targeting | 55.8 | 56.5 | −0.6 | 0.43 | 0.33 |
| SS | fault-event recall | 67.6 | 67.8 | −0.2 | 0.47 | 0.16 |
| TT | diagnosability | 34.5 | 27.4 | +7.1 | 0.09 | 0.07 |
| TT | targeting | 53.4 | 50.7 | +2.6 | 0.24 | 0.43 |
| TT | fault-event recall | 50.2 | 39.5 | **+10.7** | **0.003** | **0.013** |

Sample needed (TOST equivalence, α = 0.05 per side, power 0.8, true difference 0; per-seed SD 5.4 pts on diagnosability):

| metric (SS) | margin | seeds needed (we have 3) | incident pairs needed (we have 90) |
|---|---|---|---|
| diagnosability | ±3 pts | 57 | 851 |
| diagnosability | ±5 pts | 21 | 307 |
| targeting | ±3 pts | 6 | 180 |
| targeting | ±5 pts | 3 | 65 |
| fault-event recall | ±5 pts | 13 | 154 |

To *detect* the observed SS diagnosability gap of 2.2 points: about 1,400 incident pairs.

What it means:
- On SS the two are indistinguishable on every measure, and showing equivalence within ±3 points of diagnosability would take about 850 incident pairs (about 9 times our test set) or 57 seeds. With 3 seeds, the tie is weak evidence of equivalence, as the paper says. Targeting is the only measure where equivalence is within reach (6 seeds at ±3 pts, 3 seeds at ±5 pts).
- Diagnosability is binary per incident, so per-incident variance is high (SD of the difference 30 to 37 pts). That is why seeds alone cannot settle it.
- **On TT, SUFFICE retains significantly more fault events than LMAT (+10.7 pts, p = 0.003)**, with diagnosability +7.1 (p ≈ 0.08). Caveat: this TT comparison is **not byte-matched** (SUFFICE 39.3% vs LMAT 34.6% of bytes), so it supports "SUFFICE reaches a different operating point" and is not a matched-budget superiority claim. The matched-budget claim stays a tie.

## F7: cost of the 5% scheduled sampling on our controller; the sensing floor (A-D5, A-W7)

| app | policy | bytes % | diagnosable % (paper) | floor share of bytes | matched healthy rows / incident |
|---|---|---|---|---|---|
| SS | SUFFICE K=2s | 49.4 | 48.9 (45.8) | 46% | 5,406 |
| SS | SUFFICE K=2s + 5% | 51.2 | 47.8 (44.8) | 43% | 5,332 |
| SS | Oracle | 38.3 | 0.0 | 66% | 0 |
| SS | Oracle + 5% | 40.6 | 44.4 (41.7) | 60% | 580 |
| SS | sensing floor only (S1) | 19.8 | 6.7 | 100% | n/a |
| TT | SUFFICE K=2s | 37.1 | 33.3 (31.1) | 25% | 15,230 |
| TT | SUFFICE K=2s + 5% | 39.3 | 34.5 (32.2) | 18% | 15,010 |
| TT | Oracle | 29.8 | 0.0 | 49% | 0 |
| TT | Oracle + 5% | 32.3 | 31.0 (28.9) | 33% | 1,226 |
| TT | sensing floor only (S1) | 4.7 | 14.3 | 100% | n/a |

What it means:
- **A-D5:** for our controller, 5% scheduled sampling costs +1.8 (SS) and +2.2 (TT) points of bytes and changes diagnosability by −1.1 and +1.2 points, within the seed SD (6.9 and 7.4 pts). It barely matters because **false escalations already leave 5,406 (SS) and 15,230 (TT) fidelity-matched healthy rows per incident, about 9 to 12 times more than 5% sampling gives Oracle (580 and 1,226)**. The reviewer is right, and this is the design recommendation: a controller whose false-escalation rate is near zero must add scheduled matched-fidelity sampling. E3 tests it directly by removing false alarms.
- **A-W7:** the sensing floor is 43 to 46% of SUFFICE's bytes on SS and 18 to 25% on TT. The reviewer is right that on the smaller app the tier choice dominates cost. Targeting (Eq. 2) already excludes the floor, and RQ4 shows the tier is a cost knob (targeting 55.6 to 55.9 over a 4.6x cost range). The response should agree and point to RQ4.
- Note: the `escalations` column counts scheduled samples too (55 per incident for SUFFICE + 5%); the paper's "7.2 escalations per run" is the variant without sampling, which matches.
