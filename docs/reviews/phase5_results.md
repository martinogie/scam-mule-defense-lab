# Phase 5 results: finding money mules (STOP 3)

*All figures come from the **calibrated simulation** (synthetic data), not a real bank. Full size, 24 months; the main seed is 20261129, with two fresh replicate seeds (20261130, 20261131) for the one-time test, reported as ranges. Dated 22 December 2026.*

## In one paragraph

The committed rule chose **LightGBM** on the tune months (fewest dollars forwarded before the freeze among those finding at least as many mules per review day as the rules). On the one-time test (months 19-24, three seeds), mules forwarded $939,359 to $1,125,474 before their accounts were frozen, against $2,525,237 to $2,730,123 with the rules and $2,965,076 to $3,250,393 with today's process alone (freeze only when a report or another bank's notice arrives). The cost: LightGBM wrongly froze 28 to 37 honest accounts over the six months (the rules: 28 to 30).

## Limits (read these first)

- Simulated bank: the mules, their networks and the honest lookalikes are built from public figures and approved assumptions, not real accounts. Real mule rings adapt to detection; these do not yet (Phase 8).
- The review team's accuracy (90% of real mules confirmed, 2% of honest accounts wrongly frozen) and size (10 a day) are approved assumptions, not measurements.
- Labels are the bank's own known-mule list: late, incomplete and sometimes wrong. Models learn what the bank eventually finds, which is not the same as every mule.
- The 90-day warm-up means no account is scored in the first three months of a run.
- Three seeds give a range, not a confidence interval.
- Each model was trained once with settings fixed in advance (no search). A tuned GraphSAGE might do better; it was not tried, so the comparison is of these two settings.
- False alarms fall on different honest groups: the model's more on online sellers, the rules' more on event organisers (table below). Any live use needs a check of who is reviewed, and fair treatment of honest look-alike customers.

## What was built (steps 1-7)

1. **Data and label timeline** (docs/reviews/phase5_step1_data.md): the bank learns about mules late and not always: median 16.7 days after the first scam money; 48 mules never learned during the run.
2. **Daily features with no look into the future** (models/mule/features.py): 33 features per candidate account per day, from the bank's records before that day only; known mules count only from the day after the bank learned. Leakage tests: dropping later events, removing later mule learn-events, shuffling time.
3. **Labels, split, review queue, baselines and the selection rule**, committed before training (docs/model_cards/mule_selection_rule.md).
4. **LightGBM** with Phase 3's fixed settings.
5. **GraphSAGE** on weekly 30-day snapshots, link age as an input (torch, CPU only).
6. **Selection on months 15-18, freeze, one-time test on months 19-24** for three seeds.
7. **Payee mule risk fed to the Phase 3 scam model** as a challenger (monthly refits, previous day's score).

## The one-time test (months 19-24), 10 reviews a day

| | seed 20261129 | seed 20261130 | seed 20261131 | Range |
|---|---|---|---|---|
| today's process: dollars forwarded before freeze | $3,215,978 | $2,965,076 | $3,250,393 | $2,965,076 to $3,250,393 |
| today's process: share of mule dollars stopped | 31.9% | 33.5% | 39.0% | 31.9% to 39.0% |
| today's process: time to detect, median days | 15.9 | 16.3 | 16.3 | 15.9 to 16.3 |
| today's process: time to detect, 90th percentile | 31.6 | 30.8 | 31.2 | 30.8 to 31.6 |
| the rules: dollars forwarded before freeze | $2,730,123 | $2,525,237 | $2,711,480 | $2,525,237 to $2,730,123 |
| the rules: share of mule dollars stopped | 42.2% | 43.3% | 49.1% | 42.2% to 49.1% |
| the rules: mules found per review day | 0.38 | 0.30 | 0.42 | 0.30 to 0.42 |
| the rules: honest accounts wrongly frozen | 28 | 29 | 30 | 28 to 30 |
| the rules: time to detect, median days | 13.8 | 14.3 | 13.5 | 13.5 to 14.3 |
| the rules: time to detect, 90th percentile | 29.3 | 30.4 | 28.5 | 28.5 to 30.4 |
| LightGBM: dollars forwarded before freeze | $1,125,474 | $976,908 | $939,359 | $939,359 to $1,125,474 |
| LightGBM: share of mule dollars stopped | 76.2% | 78.1% | 82.4% | 76.2% to 82.4% |
| LightGBM: mules found per review day | 1.21 | 1.22 | 1.22 | 1.21 to 1.22 |
| LightGBM: honest accounts wrongly frozen | 37 | 28 | 36 | 28 to 37 |
| LightGBM: time to detect, median days | 1.1 | 1.1 | 1.0 | 1.0 to 1.1 |
| LightGBM: time to detect, 90th percentile | 15.9 | 16.5 | 16.4 | 15.9 to 16.5 |
| With no freezes at all (for scale) | $4,724,449 | $4,456,019 | $5,327,027 | $4,456,019 to $5,327,027 |

| False alarms (honest accounts reviewed), summed over the three seeds | the rules | LightGBM |
|---|---|---|
| landlord | 10 | 30 |
| online seller | 57 | 526 |
| event organiser | 543 | 37 |
| partner sharing a device or phone | 0 | 54 |
| other | 4,596 | 4,020 |

## Tune months (15-18, seed 20261129): how the choice was made

- today's process: $1,807,920 forwarded before freeze, 0.00 mules per review day.
- the rules: $1,424,493 forwarded before freeze, 0.33 mules per review day.
- LightGBM: $611,283 forwarded before freeze, 1.14 mules per review day.
- GraphSAGE: $708,981 forwarded before freeze, 1.16 mules per review day.

Rule SHA-256 at the freeze: `847d34e7a61a4b7155f558d8bf3b4c6514e06122c8e92cc62a663a75391354ba`.

## Step 7: the payee's mule risk as an input to the scam model

- Trained on the same 454,555 rows as the frozen Phase 3 model; 13,777 of them had a payee mule score.
- Mule scores from 19 monthly refits (each trained only on labels known before its month); a payment uses the payee's score from the day before or earlier.

**Tune months 15-18, seed 20261129** (6,434,528 scored payments)

| | 0.1% budget | 0.5% budget | 1% budget | AUC (bank) |
|---|---|---|---|---|
| frozen Phase 3 model: value detection (bank-visible) | 97.2% | 98.6% | 99.5% | 0.9988 |
| frozen Phase 3 model: value detection (truth, scams) | 86.0% | 95.6% | 98.4% | |
| with payee mule risk: value detection (bank-visible) | 96.1% | 98.5% | 99.8% | 0.9988 |
| with payee mule risk: value detection (truth, scams) | 81.3% | 95.5% | 98.9% | |

**Fresh seed 20261220, all 6 months (run once)** (9,643,053 scored payments)

| | 0.1% budget | 0.5% budget | 1% budget | AUC (bank) |
|---|---|---|---|---|
| frozen Phase 3 model: value detection (bank-visible) | 95.9% | 99.5% | 99.7% | 0.9980 |
| frozen Phase 3 model: value detection (truth, scams) | 91.0% | 97.6% | 98.3% | |
| with payee mule risk: value detection (bank-visible) | 84.8% | 90.4% | 90.8% | 0.9983 |
| with payee mule risk: value detection (truth, scams) | 89.1% | 96.0% | 98.0% | |

**Fresh seed 20261220, months 4-6 (when payee scores exist)** (4,834,662 scored payments)

| | 0.1% budget | 0.5% budget | 1% budget | AUC (bank) |
|---|---|---|---|---|
| frozen Phase 3 model: value detection (bank-visible) | 96.4% | 99.2% | 99.3% | 0.9986 |
| frozen Phase 3 model: value detection (truth, scams) | 86.7% | 96.2% | 97.3% | |
| with payee mule risk: value detection (bank-visible) | 93.7% | 99.2% | 99.6% | 0.9986 |
| with payee mule risk: value detection (truth, scams) | 86.3% | 96.0% | 99.4% | |

Change in bank-visible value detection at the 0.5% budget (percentage points; tune months, then fresh seed): -0.1, -9.1.

**Decision (Martins, 22 December 2026): tested and rejected.** The payee's mule score is not added to the scam model; the frozen Phase 3 model stays. Why: it did worse on the fresh seed 20261220 (-9.1 points at the 0.5% budget), and most scam money goes to accounts at other banks, where the score does not exist. On seed 20261129 only 5.8% of victims' scam dollars went to accounts at this bank (4.9% in months 19-24). Only 3% of the training rows had a payee mule score at all.

## What Martins needs to decide

1. Sign off Phase 5 (or ask for changes). The step 7 challenger is already decided: tested and rejected (above).
