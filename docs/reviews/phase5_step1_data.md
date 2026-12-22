# Phase 5 step 1: the data, and when the bank learns about mules

*All figures come from the calibrated simulation (synthetic data): one full-size run, seed 20261129, 24 months (the Phase 3 seed and split).*

## The run

- Output: `data/sim/full-seed20261129-24m`, 5.7 GB, fingerprint `976d295d0826fcb4`.
- New in the output (step 1): the bank's **account records** (`bank/accounts`: customer
  or business, day opened, day closed, registered phone) and the truth-only **roles**
  table (`truth/roles`: landlords, online sellers, event organisers, partners). They add
  files only: the same small run gives the same events on `main` and on this branch.
- The bank has 250,434 accounts (240,434 customer, 10,000 business); 40,343 were opened during the run.

## Mules (truth)

- 954 mule accounts, 952 of which received scam money. By kind: new account 461, recruited customer 267, former job-scam victim 226.
- They forwarded $18,419,239 in all.
- 149 mules also have an honest lookalike role (a
  recruited customer can also be a landlord or a seller).

## The bank's known-mule list (the training labels)

- 1,006 accounts on the list by the end of the run: 203 from a customer's report, traced, 803 from another bank's notice.
- **Late:** of the mules that received scam money, 904 were learned within the run, a median of 17 days after their first scam money (75% within 24 days, 90% within 34).
- **Incomplete:** 48 were never learned within the run.
- **Sometimes wrong:** 102 honest accounts are on the list (named in a mistaken report). They stay in the training labels as noise, as a real bank's would. By lookalike role: no lookalike role 102.
- **Today's process** (freeze only once the bank learns): mules forwarded $12,364,310 before the bank knew, out of $18,419,239 (67.1%).

| Month | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mules first receiving scam money | 21 | 30 | 36 | 41 | 30 | 47 | 35 | 36 | 38 | 49 | 41 | 50 | 54 | 30 | 47 | 44 | 34 | 31 | 41 | 39 | 46 | 52 | 24 | 56 |
| Mules learned by the bank | 7 | 24 | 35 | 29 | 38 | 39 | 37 | 36 | 42 | 39 | 37 | 45 | 59 | 44 | 27 | 47 | 43 | 29 | 31 | 51 | 38 | 50 | 32 | 45 |

## Honest lookalikes (truth, for false-alarm counts)

| Role | Accounts |
|---|---|
| landlord | 2,446 |
| online seller | 4,895 |
| event organiser | 7,930 |
| partner banking here | 59,250 |
| partner sharing a device | 15,194 |
| partner sharing a phone | 2,946 |

## A giveaway found and removed: the age band

On the Phase 4 experiment run, **100.0%** of the 519 accounts mules opened themselves have no age band, against 4.3% of all other accounts (mostly
businesses, which have no age).
The simulator keeps ages only for its ordinary customers, so the accounts mules open
have none. A real bank checks every customer's ID, so "no age on file" would never
point to a mule. A model given the age band would learn this shortcut instead of real
behaviour. **Phase 5 does not use the age band:** the new account table leaves it out,
and a test checks that the bank's account records hold nothing missing only for mules.
(Phase 4 used the age band only for the warned *payer*, never for mules.)

## Approved assumptions added (Martins, 22 Dec 2026)

In `scamsim/calibration_targets.yaml` as approved assumptions (not simulated figures):
10 accounts reviewed a day (5-25); a review confirms 90% of true mules (75-100%); 2% of
honest accounts reviewed are wrongly frozen (0-5%).

## Leakage safeguard added to the plan (Martins, 22 Dec 2026)

Every feature that uses known mules uses only the bank's known-mule list as of the end of
the previous day: never the truth, never mules learned later. A test removes all
mule learn-events after day d and checks that day d's features don't change (step 2).
