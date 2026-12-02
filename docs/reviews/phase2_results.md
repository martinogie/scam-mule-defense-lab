# Phase 2 results: scamsim, the simulated bank

Dated 1 December 2026. Everything below comes from the **calibrated simulation** (synthetic people,
accounts and payments). The targets it is calibrated to come from real public data (FBI IC3, FTC,
Federal Reserve, Census) or are assumptions Martins approved.

## Done-when criteria (blueprint Phase 2)

| Criterion | Status | Evidence |
|---|---|---|
| All calibration tests pass | **Yes in CI**; 5-seed full run 70 of 71 (romance miss recorded); under the 2 Dec rule, all 18 tail-driven targets OK on 20 seeds | Every target is mapped to a CI check (`scamsim/tests/test_calibrate.py`); the full run is in `phase2_calibration_5seeds.md`. The one miss, romance share of losses, is tail noise in these five seeds (20 more seeds average 6.0% against 5.8%). |
| Stylised facts hold | Yes | Scams rare by count but large by dollars; long-tailed losses; scam and genuine payments overlap (new-payee timing, house deposits, lookalike mule patterns); labels late and incomplete; criminals adapt after blocks; mule money moves within hours (Step 4-6 reviews). |
| A 24-month run repeats exactly from a seed | Yes | Full size, 24 months: two runs, identical fingerprint over 248,796,374 events; another seed differs (PR #33). |
| Martins reviews 100 journeys | **Waiting for Martins** | `phase2_journeys.md` (50 ordinary, 50 scam victims across the types); verdicts go in `data/reviews/phase2_journeys_review.csv`. |

## Recorded miss: romance share of losses (5-seed full run)

Kept as a miss, as decided by Martins on 2 December 2026. The tolerance is not changed.
- **Result:** `ic3_loss_share_romance` averaged **8.15%** over seeds 20261129-20261133 (range 6.5%-9.6%), against a
  target of 5.84% and a tolerance of 3.84%-7.84%.
- **The settings give 5.8%:** 5.8% on a 6-million-case sample, and 5.5%-6.4% across 12 samples of 300,000. The planned
  cases of 20 further seeds average 6.0%.
- **Why the five seeds came out high:** a few losses near the $3 million cap drive the figure. Seed 20261129, for
  example, drew two capped romance losses where about 0.4 are expected.
- **Rule adopted after this miss (2 Dec 2026):** tail-driven targets are judged on the average of 20 seeds,
  all other targets on 5 seeds (docs/calibration.md). The 20-seed check of the 18 tail-driven targets is
  reported in `phase2_calibration_20seeds_tail.md`, beside the 5-seed table, which stays as it is.
- **20-seed result (2 Dec 2026):** all 18 tail-driven targets are within tolerance on the average. Romance share of
  losses is 6.66%, with seeds ranging 4.3%-10.4%.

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
has **303-328** across the five seeds, and **290-340** across all 20, against about 275 needed. Phase 4 will assign arms evenly within
strata and run in its own deployment period (decided 1 Dec 2026).

## Open items for Martins

1. Review the 100 journeys.
2. Done: the 20-seed check, 18 of 18 tail-driven targets OK (run on Martins' PC on 2 Dec).
3. Merge the 20-seed PR. #33 and #34 are merged.

## Limits (stated first in any write-up)

- **Bank rules:** they are a stand-in until Phase 4.
- **Fraud volumes:** unauthorised-fraud and wrong-dispute volumes are approved assumptions; the FTC figures are only a lower bound.
- **Tail figures:** tail-driven figures (dollar sums and averages) swing between seeds and are judged on the average.
- **Mule learning:** only notices and traced reports are modelled.
- **Disk space:** at most one full run's Parquet output (about 6 GB) is kept on Martins' PC at a time (his rule, 2 Dec 2026).
