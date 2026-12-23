# Phase 5 step 7 plan: the payee's mule risk as an input to the scam model

Written 22 December 2026, before anything below was fitted or scored. All data comes from the **calibrated
simulation** (synthetic). Code: `models/mule/payee_risk.py`.

## The question
When a customer pays someone who banks with us, does knowing how mule-like the receiving account looks help
the sending-side scam model (Phase 3) catch scam payments?

## The new input
`payee_mule_risk`: the payee's latest mule score from **the day before the payment or earlier**, at most 30
days old. Payees at other banks, and accounts with no recent score, have no value (LightGBM's "missing").

## Where the mule scores come from (no look into the future)
- A mule LightGBM with the fixed Phase 3 settings (the same as the mule candidate in
  `docs/model_cards/mule_selection_rule.md`), **refitted every month on an expanding window**: month m's
  scores come from a model trained only on mule rows whose 60-day labels were known by month m's first day.
- LightGBM is used for the refits whichever mule model wins step 6: about 20 refits are quick with it; the
  graph model would take hours on this PC.
- A month is skipped (no scores, so the input is missing) until at least 20 labelled mule rows exist.

## Champion and challenger
- **Champion:** the frozen Phase 3 model (`chosen.joblib`, LightGBM), untouched. Its file hashes are checked
  against `docs/model_cards/scam_freeze.json` before and after every run.
- **Challenger:** the same LightGBM settings and **exactly the same training rows** (months 1-14, every
  reported payment plus 2% of the rest with the same random draws, weighted 50), plus the one new input.

## How they are compared
1. **Tune months 15-18 of seed 20261129** (the Phase 3 tune period): bank-visible value detection rate at the
   0.5% alert budget (Phase 3's primary measure), and at 0.1% and 1%, with the truth figures, alerts per case
   and AUC alongside.
2. **Once, on Phase 4's fresh seed 20261220** (6 months, used for nothing else in Phase 5): the challenger is
   frozen first (its hash is checked); the payee scores come from the last monthly refit on seed 20261129 (no
   refit on the fresh seed). Reported for all 6 months and for months 4-6 (the mule features need 90 days of
   history, so months 1-3 have no payee scores).

## What happens next
Nothing goes live automatically. **Going live is Martins' decision**, with these results in front of him.
