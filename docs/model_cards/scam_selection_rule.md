# Scam model: selection rule and test plan (written before any model was trained)

Dated 4 December 2026, Phase 3 step 3. Committed before training (step 5), tuning (step 6) and the
one-time test (step 7), so the choice can't be bent to fit the test. All data comes from the
**calibrated simulation** (full size, seed 20261129, 24 months), built with `features.build`.

## Data and labels
- **Scored payments:** every outgoing non-card payment (ACH, wire, check, P2P, RTP, FedNow) by the bank's own
  customers and businesses.
- **Features:** the 25 features in `features/definitions.py`, using only bank-visible facts from before each
  payment. The customer's age is not a feature.
- **Label (bank-visible):** the customer reported that payment as a scam or as unauthorised fraud within 60 days.
  Unreported scams count as unlabelled, as at a real bank. The hidden truth is used only to evaluate.
- **Maturity:** a payment is used only once its 60 days have passed. Bank-visible test figures therefore use
  months 19-22; truth figures use months 19-24.
- **Split:** train on months 1-14, tune on months 15-18, test once on months 19-24.

## Candidates (fixed in advance, no hyperparameter search)
1. **Baseline:** logistic regression (scikit-learn), on standardised features with one-hot rail and log-scaled
   counts and times.
2. **Challenger:** LightGBM with 500 trees, learning rate 0.05, 31 leaves, at least 200 rows per leaf, 80% row
   and 80% column sampling, L2 penalty 1.0, seed 0.

**Training sample:** every reported payment from months 1-14, plus 2% of the other payments, weighted 50 to undo
the sampling.

## The rule
- **Primary measure:** on the tune months (15-18), the **bank-visible value detection rate at the 0.5% alert
  budget**. That is the share of reported dollars among the 0.5% of scored payments with the highest scores.
- **The higher one wins.**
- **Tie-break:** if the two are within 1 percentage point, the one with fewer alerts per reported payment caught
  wins.
- **Calibration:** the winner is calibrated on the tune months (isotonic regression, weighted sample) so its
  scores read as probabilities. Phase 4's cost-based policy needs that.
- **Freeze:** the model, its calibration and this choice are frozen (file hashes recorded) before the test.

## The one-time test (months 19-24)
- **How often:** run once, after the freeze. Nothing is changed afterwards.
- **Budgets:** 0.1%, 0.5% and 1% of scored payments (Martins, 2 Dec 2026). The threshold is set by the budget
  within the test window.
- **Reported for the chosen model, with the baseline alongside for reference:**
  - value detection rate (share of dollars caught): bank-visible (reported), truth scams, truth unauthorised
    fraud;
  - alerts per real case: false alerts per truth scam case caught;
  - precision at budget: bank-visible and truth;
  - friction rate by age group: the share of genuine payments flagged, per age band, and for businesses;
  - AUC, for reference only;
  - SHAP reasons for alerts, and the most important features overall.

The figures are from one seed's run; ranges across seeds come in later phases.
