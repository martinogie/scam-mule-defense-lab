# Phase 4 step 7: uplift model plan (written before any model is fitted)

Status: **committed before fitting or scoring any uplift model**, 19 Dec 2026. The settings and
the decision rule below are fixed. Anything changed after seeing results will be listed in the
results file as a change, with its reason.

All data come from the calibrated simulation (synthetic). The model sees only what the bank saw
when it warned the payment. The hidden truth is used once, at the end, by
`scamsim/experiment_truth.py`, as in step 5.

## The question

The experiment showed that, on average, warning C (scam-specific warning plus a 30-minute delay)
stops more scams than A, at the price of more genuine customers giving up (review stop 2).
Decision 2 at stop 2: *step 7's uplift model should target C*, i.e. use it only where it pays.

**Uplift** means the *extra* chance that a warning changes the outcome compared with another
warning, for one particular payment. An uplift model estimates that extra chance from the
payment's details, so the bank can pick the warning that works best for each payment.

## Data

- The three experiment runs (seeds 20261217, 20261218, 20261219), experiment months only (the
  same window as step 5).
- **Scam units:** each scam case's first warned payment (the step 5 unit): 1,042 / 1,137 / 1,079
  cases. Outcome: the victim stopped (the step 5 outcome).
- **Genuine units:** every warned payment by a genuine customer or business: about 284,000 per
  seed. Outcome: the customer gave up (did not go ahead).
- **What the model may use (bank-visible, at decision time):** the 25 live features
  (`features.definitions.NAMES`), the model score, the risk band, the predicted scam group and
  the payer's age band. Never the true scam type, coaching or anything else from `truth/`.

## Models (settings fixed now, no tuning)

1. **Two-model baseline.** For each arm, a LightGBM classifier of the outcome on the arm's
   units: 300 trees, learning rate 0.03, 15 leaves, at least 40 units per leaf, 80% row and
   column sampling, fixed seed. Uplift of C over A = predicted stop chance under C minus under A
   (likewise B over A).
2. **Causal forest** (EconML 0.17.1 `CausalForestDML`): treatment = arm (A is the control),
   1,000 trees, at least 20 cases per leaf, honest splitting, 3-fold cross-fitting, the
   outcome model a small LightGBM (as above, 100 trees). The propensity model is the arm share
   (the arms were randomised). It estimates the B-A and C-A uplift directly.
3. **Genuine give-up model:** for each arm, a LightGBM classifier on the genuine units (same
   settings as 1). Both targeted policies use it for the cost of giving up.

## Validation: leave one seed out

Each model is trained on two seeds and scores the third, three times, so every unit gets a
prediction from a model that never saw its seed. Every result is shown per held-out seed (a
range of three) and pooled.

## Qini curves

Rank the held-out scam cases by predicted uplift of C over A (primary) and B over A. Go down the
list: at each point, the Qini curve is the extra stops among the cases so far that got C,
minus those that got A, scaled to the same number of cases. A model that ranks well rises
above the straight line of random targeting. The **Qini coefficient** is the area between the
two, as a share of the cases; 0 means no better than random. It is reported per held-out seed
and pooled, with a 95% bootstrap interval (2,000 resamples of cases, fixed seed).

## The targeted policy

For each warned payment, choose A, B or C to minimise the expected cost to everyone, with
step 6's approved costs:

    cost(arm) = q x (1 - stop chance(arm)) x (amount + case handling)
              + (1 - q) x (warning friction + delay if C + give-up chance(arm) x give-up cost)

- q = min(1, 2.0 x score) (the approved scale-up).
- Stop chance: from the two-model baseline, or for the causal forest: arm A's predicted stop
  chance (baseline model) plus the forest's uplift.
- Give-up chance: the genuine give-up model.

**Compared with:** all A (today), all B (step 6's choice for warned payments), all C, and the
same cost rule with each arm's *average* effects (no per-payment uplift). The last one tells
us whether the per-payment model adds anything beyond the averages.

**How a policy is scored (held-out seeds):** because the arms were randomised, the cost of any
policy can be estimated from the units whose random arm matches what the policy would have
chosen, re-weighted by the arm shares within each stratum (risk band x predicted group).
Realised costs: a scam unit costs (amount + case handling) if the victim did not stop, else 0;
a genuine unit costs the warning friction, the delay if C, and the give-up cost if they gave up.
Money per month (24 experiment months per seed). A second version uses each scam case's dollars
lost in the 60 days after the warning in place of the payment amount.

## Decision rule (fixed now)

The targeted policy **beats** a comparator if it costs less on all three held-out seeds **and**
the pooled 95% bootstrap interval of the difference (resampling payers, 2,000 times) is below
zero. Otherwise the report says it was not shown to beat it.

**Guardrail:** the genuine give-up rate under each policy against all A, overall and by age
band, flagged with the stop 1 rule (more than 1 point overall, or 2 points in any age band).

## Truth check (after the results, separately)

`scamsim/experiment_truth.py --uplift` compares the held-out predictions with each case's hidden
true stop chance under each arm: the correlation of predicted and true C-A uplift, and the true
average uplift among the 25% of cases each model ranks highest, against all cases and against
the best possible 25%.

## Known limits, stated in advance

- About 1,100 scam cases per arm (pooled). That is enough to measure an average effect, but thin
  for finding *which* cases respond. Uplift models need much more data than average effects, so
  a flat Qini curve is a likely and honest outcome.
- B's average lift over A is not statistically significant on the main seed (step 5).
- The policy picks only which warning to show on payments the live bank already warned. Holds
  and blocks are step 6's subject.
- Expected-cost scoring with randomised arms. Criminals adapting to a targeted policy are not
  modelled.
