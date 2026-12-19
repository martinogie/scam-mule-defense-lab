# Phase 4 step 4: the experiment run (counts only, no results)

*Run 18-19 Dec 2026 on Martins' PC. All figures come from the calibrated simulation (synthetic data).*

This report says what ran, how long it took, how big the output is and whether the arms came out
balanced. It shows **no outcomes**: whether warnings worked is step 5, run once on the plan in
[phase4_warning_experiment_plan.md](../experiments/phase4_warning_experiment_plan.md).

## What ran

- `python -m scamsim.live_run --size full --months 27 --seed S --experiment-from-day 31 --slim`
  for the main seed **20261217** and the two replicates **20261218** and **20261219**, as the plan says.
- Full size (210k customers and businesses), start 2025-01-01. Month 1 is the warm-up (everyone
  warned gets today's generic warning, nobody is assigned); months 2-25 are the experiment;
  months 26-27 are the 60-day follow-up.
- The frozen Phase 3 model scored every payment live; the bank held, warned or allowed by the risk
  bands in [scam_phase4_bands.json](../model_cards/scam_phase4_bands.json).
- A checkpoint was saved at every month end. Seed 20261218 was stopped after month 4 (see below)
  and resumed from that checkpoint. A resumed run gives exactly the same output as one that never
  stopped (tested in `scamsim/tests/test_live_bank.py`).

## Output

| Seed | Months | Output size | Fingerprint (first 16) |
|---|---|---|---|
| 20261217 (main) | 27 | 29 MB | `5d787470dc6c07c3` |
| 20261218 | 27 | 29 MB | `e17e334eecf59511` |
| 20261219 | 27 | 29 MB | `0ba33ccc1d2171f3` |

Each is far under the 1 GB limit. Rows per seed (main seed; the replicates are within 1-4%):

| Table | Rows |
|---|---|
| bank/accounts | 255,420 |
| bank/decisions (with the 25 model features) | 398,166 |
| bank/reports | 16,360 |
| truth/decision_sources | 398,166 |
| truth/scam_cases | 6,955 |
| truth/scam_outcomes | 10,952 |
| truth/scam_payments | 9,372 |
| truth/scam_adaptations | 1,611 |
| truth/mules | 1,087 |
| truth/fraud_cases | 3,782 |

## Balance: customers assigned per arm (A/B/C)

Customers are dealt to arms in shuffled blocks of three within each risk band x predicted scam group,
so every stratum is within one customer of even:

| Stratum (band, predicted group) | 20261217 | 20261218 | 20261219 |
|---|---|---|---|
| elevated, impersonation | 2485/2485/2486 | 2449/2449/2450 | 2480/2480/2480 |
| elevated, investment/romance | 4070/4070/4070 | 4148/4148/4148 | 4062/4062/4062 |
| elevated, purchase/job/invoice | 24756/24756/24755 | 24774/24774/24773 | 24705/24705/24705 |
| high, impersonation | 2940/2940/2939 | 2982/2982/2983 | 3033/3032/3033 |
| high, investment/romance | 2338/2337/2337 | 2343/2343/2344 | 2382/2382/2381 |
| high, purchase/job/invoice | 18326/18326/18326 | 18198/18198/18197 | 18209/18209/18210 |

Warned payments per arm (all 27 months; arm A includes the warm-up month):

| Seed | A | B | C |
|---|---|---|---|
| 20261217 | 118,863 | 105,560 | 105,596 |
| 20261218 | 119,743 | 105,810 | 105,442 |
| 20261219 | 119,500 | 105,647 | 105,689 |

## Sample size: warned scam cases per arm

Counts from the simulator's case list, months 2-25, summed month by month (a case warned in two
months counts twice, so step 5's distinct count can be a little lower). The plan needs **336 per arm**.

| Seed | A | B | C | Smallest arm vs 336 |
|---|---|---|---|---|
| 20261217 (main) | 388 | 339 | 388 | B: just above |
| 20261218 | 418 | 410 | 403 | above |
| 20261219 | 369 | 395 | 411 | above |

Arm B of the main seed is close to the target. Step 5 reports the exact distinct count and the
power that count gives; the plan is not changed and no extra months are added.

Bank decisions on the main seed: 65,991 holds (very high band), 330,019 warnings (high and elevated),
2,156 blocks of reported payees.

## Time taken, and what went wrong

| Seed | Wall-clock time | Notes |
|---|---|---|
| 20261217 | 9.6 h | months 1-4 slowed by running beside 20261218 |
| 20261218 | 1.2 h (months 1-4) + 8.1 h (months 5-27) | stopped at month 4, resumed after 20261219 |
| 20261219 | 9.7 h | ran alone |

My estimate before the run (about 5-5.5 h for all three) was wrong. It was based on one timed month,
but the bank's memory of past payments (pairs of payer and payee, payee histories, devices), which the
model's features need, grows every month. A month took 3-4 minutes early on and 45-80 minutes by
the end, because the run outgrew the PC's 7.7 GB of memory and Windows moved memory to disk.
Running two seeds side by side made this much worse, so they were run one at a time after month 4.
Lesson for later long runs: time the first, middle and last months, not just one.

Each run ended with exit code 0 (the engine stops with an error on any broken check, such as a
payment from an account that isn't open). Windows updates were paused for the run and
can resume.

## Still on disk

- The three output folders under `data/live/` (29 MB each): kept for step 5.
- Three end-of-run checkpoints under `data/live/checkpoints/` (about 1 GB each): needed only to
  continue a run. To be deleted after Martins agrees.
