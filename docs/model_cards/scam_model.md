# Model card: scam payment model (Phase 3)

Written 15 December 2026, after the one-time test; updated 16 December 2026 (account-takeover bug, Phase 4 calibration). Every figure comes from the **calibrated
simulation** (full size, seed 20261129, 24 months, 200,000 customers), not from a real bank.

## Limits first

**A simulated bank almost certainly flatters this model. Real-world performance would very likely be
lower, and possibly much lower.** The test figures below show how the model does in the world this
project built. They don't show how it would do at a real bank.

1. **The simulated world is cleaner than real life.** The same project wrote the simulator, chose
   the features and built the model. Even after two rounds of corrections (Phase 2 correction, #43;
   payee timing fix, #44), a few signals separate scams from genuine payments very sharply. The
   main ones are how many people have paid the payee before and how soon after adding the payee
   the customer pays. In real life genuine payments overlap with scams far more. An AUC of 0.997
   is far above what real scam models report.
2. **Scammers don't adapt here.** The scam behaviour was fixed before training. Real fraudsters
   change tactics when they are caught: new mule accounts, older "aged" payees, coached victims.
   The model has never seen that.
3. **One seed, one run.** All figures come from a single simulated world (seed 20261129). The spread
   across seeds has not been measured; that comes in later phases.
4. **No unauthorised fraud after month 7, because of a simulator bug (found and fixed 16 Dec 2026).**
   - **What happened:** the test window has no account-takeover payments, so "fraud (truth)" shows
     n/a. The approved rate (0.1% a year of customers who bank online) implies about 70 takeovers
     in six months, not zero.
   - **Why:** every takeover sent its money to one of only 20 shared drop accounts at other banks,
     always on a final rail. The stand-in bank blocks any payee named in a report. By about month 7
     all 20 drops were blocked, so every later takeover was stopped at its first payment and left
     no scored payment.
   - **Evidence:**
     - takeover payments by month: 15, 18, 10, 3, 3, 0, 1, then none;
     - on the old code, the share of takeovers stopped rose from 44% to 94% within three months
       (scamsim/tests/test_reactions_labels.py).
   - **Not a labelling or timing problem:** the cases were drawn evenly over the 24 months. They
     were stopped, not mislabelled.
   - **Fix:** each takeover now pays out to its own fresh drop account, as criminals rotate drop
     accounts, so one blocked drop no longer stops the next takeover.
   - **What this means for this model:** it was trained on a world where takeovers faded out
     early, and only 47 of its labelled payments (2%) were takeovers. Its performance on
     unauthorised fraud is unknown. The fix takes effect in the next simulated run, Phase 4's
     deployment period. The Phase 3 data, model and test were not rerun or changed.
5. **The labels are simulated reports.** A payment counts as bad only if the simulated customer
   reported it within 60 days. Real reporting is messier. It is late and incomplete, and some
   reports are disputes that turn out not to be scams.
6. **The hidden truth exists only in a simulator.** The "truth" columns can't be measured at a real
   bank. There, only the bank-visible ("reported") figures would be available, and they are much
   lower: precision 9.3% at the 0.1% budget, against 25.5% on the truth.
7. **Easy business payments lift the AUC.** Millions of payroll and supplier payments are easy to
   clear. That raises AUC without helping on the hard cases, so judge the model on precision and
   recall at the budgets, not on AUC.
8. **The frozen calibration's top probabilities are too high.** Above a predicted 0.2, the frozen
   calibration predicts 0.39 on average, but only 0.27 of those payments were reported in the test
   months. In the tune months, its top band (0.5-1) predicted 0.99 where 0.41 were reported. The
   cause is that it was fitted on a 2% weighted sample, which is thin at the top. Phase 4 uses a
   new calibration instead; see "Phase 4 calibration" below.
9. **The thresholds follow the window.** Each budget takes the top share of the payments in the
   window being scored. A live system would need a cut-off fixed in advance. The tune-month
   cut-offs are recorded in `scam_freeze.json`, but they were not used for the test.
10. **Out of scope:** card payments; payments into the bank; any real customer data.

## What it is for

- **Purpose:** rank each outgoing non-card payment (ACH, wire, check, P2P, RTP, FedNow) by how
  likely it is that the customer is paying a scammer, so the riskiest ones can be warned about or
  held. Phase 4 tests which warning works.
- **Users:** this project's later phases (warning experiment, mule work, monitoring). It's a portfolio
  and research model, not for use on real customers.
- **Not for:** decisions about real people, credit, or account closure. Age is never an input; it is
  used only to check friction across age groups.

## Data

- **Scored payments:** 38,693,664 over 24 months (`data/features/full-seed20261129-24m-timing`).
- **Features:** 25 bank-visible features computed only from facts known before the payment
  (`features/definitions.py`). The live and offline versions of each feature agree to within 1e-6.
- **Label:** reported as a scam or unauthorised fraud within 60 days. A payment is used only once
  those 60 days have passed.
- **Split:**

  | months | use | data |
  |---|---|---|
  | 1-14 | training | every reported payment + 2% of the rest, weighted 50 |
  | 15-18 | choosing the model and calibrating it | |
  | 19-24 | one-time test | bank-visible figures from months 19-22; truth figures from months 19-24 |

## Model and how it was chosen

- **Candidates, fixed in advance with no hyperparameter search:**
  - logistic regression (baseline);
  - LightGBM (500 trees, learning rate 0.05, 31 leaves, at least 200 rows per leaf, 80% row and
    column sampling, L2 penalty 1.0, seed 0).
- **The rule** was written on 4 December, before training (#38), and checked byte for byte
  unchanged before tuning. The model that catches the higher share of reported dollars at the 0.5%
  budget on months 15-18 wins.
  - **LightGBM won**, catching 98.6% of reported dollars against 76.5% for logistic regression.
- **Calibration:** isotonic regression on the tune months.
- **Freeze:** the model, its calibration, the baseline, their settings and the alert-budget rule
  were committed with file hashes (`docs/model_cards/scam_freeze.json`, commit ee00469). That was
  before months 19-24 were read.
- **The one-time test:** run once on months 19-24. Nothing was changed afterwards.

## Checks before the test

- **Label shuffle:** passed the bar set in advance.
  - Shuffled labels scored against shuffled labels: average AUC 0.501 (bar 0.45-0.55).
  - Shuffled labels scored against real labels: average AUC 0.645 (bar below 0.75).
- **Time shuffle:** the time-order features lose their power, as they should.
- **No leaks:** no future data, no truth and no identifiers in training
  (`docs/reviews/phase3_leakage_checks.md`).

## Test results (months 19-24)

All results are in `docs/reviews/phase3_test_results.md`.

- **Window:** 9,654,518 scored payments, with 688 reported payments among the mature ones and
  3,442 scam victims' payments in 1,260 cases (truth).
- **Alerts:** a budget's alerts are the top share of all scored payments in the window.

| model | budget | precision: reported | precision: truth | scam cases caught | scam dollars caught | genuine payments flagged per scam case caught |
|---|---|---|---|---|---|---|
| LightGBM | 0.1% | 9.3% | 25.5% | 84% | 89% | 6.7 |
| LightGBM | 0.5% | 2.1% | 6.0% | 92% | 97% | 38.9 |
| LightGBM | 1.0% | 1.1% | 3.2% | 96% | 98% | 76.8 |
| logistic regression | 0.1% | 4.8% | 13.7% | 58% | 38% | 11.4 |
| logistic regression | 0.5% | 1.3% | 3.7% | 75% | 49% | 49.2 |
| logistic regression | 1.0% | 0.7% | 2.0% | 81% | 54% | 92.7 |

- **Personal customers on their own** get figures close to everyone's. For LightGBM at 0.1%, they
  get 8.9% precision on reported payments, 83% of scam cases caught and 7.2 genuine payments flagged
  per case caught.
- **The test results match the tune months.** For LightGBM at 0.1%:

  | | tune months | test months |
  |---|---|---|
  | precision (truth) | 29.9% | 25.5% |
  | genuine flagged per case caught | 5.6 | 6.7 |

  The model didn't fall apart on new months, but limit 1 still applies.
- **AUC:** 0.9986 on reported labels and 0.9970 on the truth.
- **PR-AUC:**

  | model | reported labels | truth |
  |---|---|---|
  | LightGBM | 0.295 | 0.613 |
  | logistic regression | 0.085 | 0.229 |

## Friction across age groups

- **Genuine payments flagged:** at the 0.5% budget, 0.58-0.66% of genuine payments are flagged in
  every age band, from 18-29 to 80+. That is a narrow spread.
- **Business payments** are almost never flagged (0.01%).
- **The 80+ band** is flagged slightly less than people in their 50s and 60s. These figures come from
  the simulator's age bands; real friction must be measured on real data.

## What drives the score

The biggest drivers, by mean absolute SHAP contribution over 5,000 test payments:
1. how many people have paid the payee before;
2. how long ago the payee was added;
3. earlier payments to this payee;
4. how long the payee's account has been open;
5. the hour of day.

Removing the new-payee timing features costs the most: PR-AUC on the truth falls from 0.671 to
0.529 in the tune months.

## Phase 4 calibration (added 16 Dec 2026, after the test)

Phase 4's expected-cost policy multiplies probabilities by dollars, so they must be right. A new
calibration was fitted on the tune months only, and the frozen Phase 3 model and test results were
left unchanged.

- **Data:** months 15-18 only, every one of the 6,434,528 scored payments, with no sampling.
  Months 19-24 were not read again. The frozen files' hashes were checked before and after.
- **Method chosen by a rule fixed before fitting:**
  - isotonic regression and Platt scaling were each fitted on three tune months and scored on the
    fourth, four times over;
  - the lower average log loss wins;
  - the winner is refitted on all four months.
  - **Isotonic won:** log loss 0.00038 held out, against 0.00040 for Platt and 0.00076 for the
    frozen calibration.
- **Before and after:** the new fits are shown on months they did not see. Bands are set by the
  frozen calibration.

  | band | payments | frozen: predicted | new (isotonic): predicted | actually reported |
  |---|---|---|---|---|
  | 0.001-0.01 | 36,309 | 0.0024 | 0.0023 | 0.0023 |
  | 0.01-0.05 | 3,257 | 0.0181 | 0.0180 | 0.0178 |
  | 0.05-0.2 | 1,000 | 0.065 | 0.074 | 0.074 |
  | 0.2-0.5 | 1,336 | 0.227 | 0.255 | 0.261 |
  | 0.5-1 | 296 | 0.994 | 0.444 | 0.412 |

- **Files:**
  - the calibration: `phase4_calibrated.joblib`;
  - its record: `docs/model_cards/scam_phase4_calibration.json`, with the sha256 and the
    frozen base model's hash;
  - the full table: `docs/reviews/phase4_calibration.md`.
- **What the probability means:** the chance the payment is reported as a scam or unauthorised
  fraud within 60 days. Scams that are never reported don't count, so the chance that a payment is
  really a scam is higher. Phase 4 has to allow for that (see the cost proposal).
- **Not yet checked on new months:** the new calibration has been checked only on held-out tune
  months, never on the test months. Phase 4's own deployment period will show whether it holds.

## Monitoring (Phase 9)

- **Track:** each month, the score distribution and the share of payments at the frozen cut-offs,
  precision on reported payments once 60 days have passed, and friction by age band.
- **Retrain or review** if precision on reported payments at 0.1% falls below half its test value,
  or if any age band's friction drifts more than 50% from the others.
