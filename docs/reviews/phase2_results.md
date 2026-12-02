# Phase 2 results: scamsim, the simulated bank

Dated 1 December 2026. Everything below comes from the **calibrated simulation** (synthetic people,
accounts and payments). The targets it is calibrated to come from real public data (FBI IC3, FTC,
Federal Reserve, Census) or are assumptions Martins approved.

## Done-when criteria (blueprint Phase 2)

| Criterion | Status | Evidence |
|---|---|---|
| All calibration tests pass | **Yes in CI**; 70 of 71 targets on the 5-seed full-run average | Every target is mapped to a CI check (`scamsim/tests/test_calibrate.py`); the full run is in `phase2_calibration_5seeds.md`. The one miss, romance share of losses, is tail noise in these five seeds (20 more seeds average 6.0% against 5.8%). |
| Stylised facts hold | Yes | Scams rare by count but large by dollars; long-tailed losses; scam and genuine payments overlap (new-payee timing, house deposits, lookalike mule patterns); labels late and incomplete; criminals adapt after blocks; mule money moves within hours (Step 4-6 reviews). |
| A 24-month run repeats exactly from a seed | Yes | Full size, 24 months: two runs, identical fingerprint over 248,796,374 events; another seed differs (PR #33). |
| Martins reviews 100 journeys | **Waiting for Martins** | `phase2_journeys.md` (50 ordinary, 50 scam victims across the types); verdicts go in `data/reviews/phase2_journeys_review.csv`. |

## What the simulated bank is (full size)

- **Size:** 200,000 retail customers and 10,000 small businesses at one mid-sized US bank, over 24 months.
- **Volume:** about 10.5 million events a month (7.2 million payments), on card, ACH, check, wire,
  P2P, RTP and FedNow.
- **Scams:** about 6,200 scam cases in 24 months across nine scam types, and about 950 money mules.
- **Unauthorised fraud:** about 3,500 cases (stolen cards and account takeover).
- **Bank-visible data:** events, the stand-in bank's decisions and known mules, all with neutral identifiers. Truth is kept apart.
- **Speed and size:** one full 24-month run takes 7-10 minutes, or about 13 minutes with Parquet output (about 6 GB).

## Phase 4 sample size (warning experiment)

With the stand-in policy, each full-size seed gives 969-1,027 eligible scam cases. The smallest arm
has **303-328** across the five seeds, against about 275 needed. Phase 4 will assign arms evenly within
strata and run in its own deployment period (decided 1 Dec 2026).

## Open items for Martins

1. Review the 100 journeys.
2. Romance share of losses: accept it as tail noise on the 5-seed average, or judge tail-driven
   figures on more seeds.
3. Merge #33 (Step 7) and the Step 8 PR.

## Limits (stated first in any write-up)

- **Bank rules:** they are a stand-in until Phase 4.
- **Fraud volumes:** unauthorised-fraud and wrong-dispute volumes are approved assumptions; the FTC figures are only a lower bound.
- **Tail figures:** tail-driven figures (dollar sums and averages) swing between seeds and are judged on the average.
- **Mule learning:** only notices and traced reports are modelled.
- **Disk space:** the PC has about 18 GB free, so the full run is written to disk once at most, never for every seed.
