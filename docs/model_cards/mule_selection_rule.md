# Mule model: selection rule and test plan (written before any model was trained)

Dated 22 December 2026, Phase 5 step 3. Committed before LightGBM is trained (step 4), before any
GraphSAGE work (step 5, only if Martins approves torch at Stop 2), and before the one-time test (step 6),
so the choice can't be bent to fit the results. All data comes from the **calibrated simulation** (full
size, seed 20261129, 24 months: the Phase 3 seed and split).

## Data and labels
- **Who is scored each day:** the bank's own open accounts that received money from a first-time sender in
  the last 7 days and that the bank does not already know are mules (`models/mule/features.py`).
- **Features:** the 33 in `models/mule/features.py`, from the bank's own records only and only from before
  the day. Known mules count only if the bank knew by the end of the previous day. No age band.
- **Label (bank-visible):** the account appears on the bank's known-mule list within 60 days after the
  row's day. Late, incomplete and sometimes wrong, as at a real bank. The truth only scores.
- **Maturity:** training uses only rows whose 60 days have passed by the end of month 14.
- **Split:** build on months 1-14 (rows start on day 90, after the warm-up), tune on months 15-18, test once
  on months 19-24.

## The review queue (the same for every candidate)
10 accounts reviewed a day; a review confirms 90% of real mules; 2% of honest accounts reviewed are wrongly
frozen (approved assumptions, 22 Dec 2026). Today's process (freeze when the bank learns from a report or a
notice) keeps running alongside. Details: `models/mule/review.py`.

## Candidates (fixed in advance, no hyperparameter search)
1. **Today's process** (reference only, not selectable): no review queue.
2. **Rules:** review first the accounts meeting the most of four rules: opened less than 90 days ago; 5 or
   more first-time senders in 7 days; most of the money in sent on within 24 hours; a device or phone shared
   with a known mule. Among equals, more first-time senders first.
3. **LightGBM** on the features: 500 trees, learning rate 0.05, 31 leaves, at least 200 rows per leaf, 80%
   row and 80% column sampling, L2 penalty 1.0, seed 0 (the Phase 3 settings). Trained on every positive row
   of the mature build days plus 5% of the others, weighted 20.
4. **GraphSAGE** (only if torch and torch-geometric are approved at Stop 2): weekly 30-day snapshots, link age
   as an input. Its fixed settings will be added to this file, dated, before it is trained.

   *Added 22 December 2026, before GraphSAGE was trained (Martins approved torch, CPU only, that day; the
   layer is plain torch, so torch-geometric is not needed):* `models/mule/graphsage.py`. One snapshot a week
   (the days communities are refreshed) of the last 30 days of payments without busy hubs; each link carries
   payments, dollars, link age (days since its first payment in the 30 days), brand-new link, and direction.
   Two GraphSAGE layers of 32 (mean of neighbours' messages plus the account's own), then a small head on the
   candidate's features that day plus its embedding from the latest snapshot on or before that day. Inputs
   are log(1 + x), centred and scaled on the build snapshot days' rows. Adam, learning rate 0.005, weight decay 0.0001,
   8 passes over the snapshot days of the mature build months (one snapshot per step, every candidate row
   that day, unweighted), seed 0. Same bank-visible labels as LightGBM. No search over these settings.

## The rule
- **Primary measure:** on the tune months (15-18), at 10 reviews a day, the **dollars mules forwarded before
  their account was frozen**. Fewer is better.
- **Floor:** a model is chosen only if it finds at least as many mules per review day as the rules do on the
  same months.
- **Simpler wins when close:** if two candidates are within 5% of each other on the primary measure, the
  simpler one wins, in this order: rules, then LightGBM, then GraphSAGE.
- **Freeze:** the chosen model and this choice are frozen (file hashes recorded) before the test.

## The one-time test (months 19-24)
- Run once, after the freeze, on seed 20261129 and on two fresh replicate runs (seeds 20261130 and
  20261131), reported as ranges. Nothing is changed afterwards.
- Reported for the chosen model, with today's process and the rules alongside:
  - dollars forwarded before the freeze (and with no freezes at all, for scale);
  - mules found per review day;
  - time to detect (median and 90th percentile, first scam money in to freeze);
  - false alarms by lookalike type: landlord, online seller, event organiser, partner sharing a device or
    phone, other; and honest accounts wrongly frozen.
