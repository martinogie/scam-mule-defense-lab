# Model card: mule account model (Phase 5) — DRAFT

Draft written 22 December 2026, after the one-time test, for Martins' review (Phase 5 STOP 3). Every figure
comes from the **calibrated simulation** (full size, 24 months; main seed 20261129, replicates 20261130 and
20261131), not from a real bank. The full results are in `docs/reviews/phase5_results.md`; the figures below
are taken from it.

## Limits first

**A simulated bank almost certainly flatters this model. Real-world performance would very likely be lower.**

1. **The world is the project's own.** The simulator's mules, their networks (shared devices, phones, a
   controller's login addresses) and the honest lookalikes (landlords, online sellers, event organisers,
   partners sharing a device or phone) were written by the same project that built the model. Real mule
   rings are messier and change faster.
2. **Mules don't adapt yet.** Nobody in the simulation notices the bank's freezes and changes behaviour (Phase 8).
3. **Labels are the bank's own known-mule list:** late (median 17 days after the first scam money), incomplete
   (some mules are never learned) and sometimes wrong (honest accounts named in mistaken reports). The model
   learns what the bank eventually finds.
4. **The review team is assumed, not measured:** 10 accounts a day, 90% of real mules confirmed, 2% of honest
   accounts reviewed wrongly frozen (approved assumptions, `scamsim/calibration_targets.yaml`).
5. **No age band.** In the simulator, an account's missing age band gives new mule accounts away almost
   perfectly, so it was left out; a real bank's data would have its own giveaways to look for.
6. **Three seeds** give a range, not a confidence interval.
7. **Warm-up:** accounts are scored only from day 90 of a run (the features need history).

## What it is for

Each day, rank the bank's own accounts that received money from a first-time sender in the last 7 days (and
are not already known mules), so that a small review team looks at the most mule-like ones first. A confirmed
mule's account is frozen, which stops the money it would have forwarded. It never freezes anyone by itself.

## Data

- Bank-visible records only (`bank/` tree): payments, logins with device and address, phone numbers, account
  open and close days, and the bank's known-mule list with the time the bank learned. The simulator's truth is
  used only to score results (`models/mule/review.py`); the feature and model code never read it (a test scans
  the source).
- 33 daily features (`models/mule/features.py`): money in and out over 7 and 30 days, how fast money is sent
  on, devices, addresses and phones shared with other accounts and with known mules, payment links one and two
  steps from known mules, and the account's community (Louvain, weekly).
- **No look into the future:** each day's features use only events before that day; a known mule counts only
  from the day after the bank learned. Tests: dropping later events, removing later mule learn-events, shuffling
  time (`models/mule/tests/test_features.py`).
- **Label:** the account joined the known-mule list within 60 days after the row's day. **Split:** build on
  months 1-14 (labels at least 60 days old), tune on 15-18, test once on 19-24.

## Candidates and how one was chosen

Fixed in advance, before any training (`docs/model_cards/mule_selection_rule.md`): today's process (reference),
four simple rules, LightGBM (Phase 3's settings) and GraphSAGE (weekly 30-day snapshots, link age as an input,
plain torch on the CPU). The rule: fewest dollars forwarded before the freeze on the tune months at 10 reviews a
day, among models finding at least as many mules per review day as the rules; within 5%, the simpler wins.
The choice and the model file's SHA-256 were frozen before the test (`docs/experiments/phase5_frozen.json`).

## Results

See `docs/reviews/phase5_results.md` (one-time test, months 19-24, three seeds, as ranges; false alarms by
lookalike type; time to detect).

**Headline:** over the six test months, mules got $0.94M to $1.13M out before LightGBM froze them, against
$2.53M to $2.73M with the rules, **while LightGBM wrongly froze 28 to 37 honest accounts** (the rules: 28 to 30).
Ranges across the three seeds, 10 reviews a day:

| | Today's process | Rules | LightGBM |
|---|---|---|---|
| Dollars forwarded before freeze | $2.97M to $3.25M | $2.53M to $2.73M | $0.94M to $1.13M |
| Honest accounts wrongly frozen (6 months) | - | 28 to 30 | 28 to 37 |
| Mules found per review day | - | 0.30 to 0.42 | 1.21 to 1.22 |
| Median days to detect | 15.9 to 16.3 | 13.5 to 14.3 | 1.0 to 1.1 |

## Feeding the sending side (step 7)

The payee's mule score (from the day before, from monthly refits) was tried as an extra input to the Phase 3
scam model. It did not beat the frozen model at the 0.5% alert budget (-0.1 points on the tune months, -9.1 on
the fresh seed). **Decision (Martins, 22 December 2026): tested and rejected;** the frozen Phase 3 model stays.
Why: it did worse on fresh seed 20261220, and most scam money goes to accounts at other banks, where no mule
score exists (on seed 20261129 only 5.8% of victims' scam dollars went to accounts at this bank). Details:
`docs/reviews/phase5_results.md`.

## Monitoring (Phase 8-9)

Watch the share of reviews that confirm a mule, false alarms by lookalike type, the time from first scam money
to freeze, and drift in the features; refit monthly on an expanding window, as step 7 does.
