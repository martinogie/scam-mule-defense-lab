# Phase 4 warning experiment: analysis plan and power calculation

**Status: FINAL.** Approved by Martins at review stop 1 (17 Dec 2026). It was committed BEFORE
any experiment run (Phase 4 step 3). Nothing in it may change after the run starts, except by a
dated amendment that says why. All figures come from the **calibrated simulation** (synthetic data).

## 1. The question

Do scam-specific warnings (arm B) and scam-specific warnings plus a 30-minute delay (arm C) make
more scam victims stop than today's generic warning (arm A)? And what do they cost genuine
customers in friction?

## 2. Design (already decided; see docs/experiments/README.md)

- **Who is in it:** payments the live policy (`scamsim/live_bank.py`) puts in the *elevated* or
  *high* risk band, on wire, P2P, RTP or FedNow.
  - Very-high-risk payments are always held and called. They are never randomised and are not in
    the experiment.
- **Arms:** A generic warning (control), B scam-specific warning, C scam-specific warning plus a
  30-minute delay.
  - The specific warning is written for the bank's *predicted* scam group.
- **Randomisation:**
  - The unit is the customer, at their first warned payment in the experiment, and the arm is
    sticky.
  - Arms are dealt in shuffled blocks of three within each stratum of risk band (elevated, high)
    x predicted scam group (3 groups), giving 6 strata.
- **Period:** a separate simulated deployment, main seed **20261217**, used for nothing else.
  - **Replicates:** the same run on seeds **20261218** and **20261219**. They give ranges and are
    never pooled into the main estimate.
  - **Month 1, warm-up:** the bank's memory fills up. Everyone gets arm A, nobody is assigned, and
    nothing is analysed.
  - **Months 2 to 1+E, experiment:** arms are randomised.
  - **Then 2 months of follow-up:** this is the 60-day window. The policy carries on unchanged.
    Only cases first warned inside the experiment months are analysed.
- **Settings stay fixed for the whole run:**
  - the frozen Phase 3 model;
  - the Phase 4 calibration;
  - the risk-band cut-offs (section 6);
  - the type rule;
  - the hidden truth settings.

## 3. Outcomes

### Main outcome (decides the result)

- **What is measured:** for each scam case, whether the victim **stopped the first payment that
  was warned during the experiment**. A stop means the payment did not go ahead.
- **One row per case:** later warnings in the same case don't add rows.
- **Arm:** the victim's arm (intention to treat: the arm assigned, whatever happened after).
- **Source:** the simulation's own record of which payments were scams.
  - The bank decisions are linked to the truth by `truth/decision_sources` and
    `truth/scam_outcomes.ts`.
  - A real bank would not see this directly. The next-but-one section lists the measures a real
    bank could see.

### Secondary outcomes

1. **Scam dollars prevented:** dollars lost per warned case from the first warning until the
   case ends or the 60 days end, by arm. Measured from the truth.
2. **Case ended:** the share of warned cases where the victim stopped and the case ended (no
   later payments).
3. **Comparison C vs B:** the delay's own effect.

### What the bank itself could see (reported beside the truth-based results)

1. Share of warned payments that did not go ahead, by arm (genuine and scam mixed).
2. Reported scam dollars within 60 days per warned customer, by arm.

### Guardrails (friction on genuine customers)

- **Genuine give-up rate:** the share of warned *genuine* payments that did not go ahead, by arm.
  - Shown overall and by age band (18-29 ... 80+, 7 bands).
- **Delay:** every arm C warning delays the payment by 30 minutes. The count of delayed genuine
  payments is reported.
- **Not simulated, so not measured:** complaints and calls.
  - Calls happen only on holds, which are not randomised.
  - This is a stated limitation, not a result.
- **Guardrail flags (Martins, 17 Dec 2026).** Arm B or C is flagged if, against arm A:
  - **overall:** its genuine give-up rate is more than **1 percentage point** higher; or
  - **in any single age band:** its genuine give-up rate is more than **2 percentage points**
    higher.

  How the flags are read:
  - The flag uses the measured difference (the point estimate), so it errs on the side of
    protecting customers.
  - The one-sided 97.5% upper confidence bound is reported beside it, so a flag can be read as
    clear or uncertain.
  - The 14 age-band checks (2 arms x 7 bands) are not corrected for multiple testing, for the same
    reason: a false flag only prompts a closer look.

## 4. Analysis

- **Main comparisons:** B vs A and C vs A on the main outcome.
  - **Effect:** the difference in stop rates.
  - **Confidence:** 95% Newcombe (Wilson-score) intervals.
  - **Test:** a two-sided two-proportion z-test. Holm's method keeps the family-wise false-alarm
    rate at 5% across the two comparisons.
- **Stratum check:** a Cochran-Mantel-Haenszel estimate stratified by the 6 strata. This matches
  how the arms were dealt. The result should agree with the main estimate; if it doesn't, both are
  reported.
- **Per-arm stop rates:** reported with 95% Wilson intervals.
- **Dollars prevented:** the difference in mean loss per case, with a 95% bootstrap interval
  (10,000 resamples of customers, seed fixed in the code).
- **Subgroups:** the B-A and C-A differences by subgroup, with Benjamini-Hochberg corrections at
  5% across the subgroup tests of each outcome.
  - **By predicted scam group (main subgroup analysis, bank-visible):** the group is chosen before
    the warning, so it is fair.
  - **By the true scam type (simulator only):** a check against the truth. A real bank could not
    do this, and every table using it says so.
  - **By the type the victim later reports (descriptive only, no tests):** victims who stop and
    lose nothing never file a report. So this table leaves out many of the warnings that worked,
    and it is shown with that caveat.
  - **Guardrails:** each arm vs A within each of the 7 age bands (flags above).
- **Three estimates side by side** (the blueprint's check):
  1. **Experimental:** the randomised B-A and C-A differences above.
  2. **Naive:** what a bank without an experiment might claim. The scam loss rate of warned
     payments is compared with unwarned scam payments in the low band, in the same months. This
     comparison is not randomised, so it is biased: the riskiest payments are the ones warned.
  3. **Hidden truth:** each arm's true average stop chance for the cases actually warned. The
     final check computes it from `scamsim/truth/warning_effects.yaml` *after* the experimental
     estimates are written down. The analysis code never reads that file (test_truth.py enforces
     this).
- **Recovered:** the experiment counts as recovering the truth if each true difference lies
  inside its 95% interval.
- **Ranges:** the main estimates come from the main seed. The same analysis on the two replicate
  seeds is shown as a range beside them, not pooled.
- **No peeking:**
  - The run length is fixed below, before the run.
  - While it runs, the runner prints only counts of warned cases per arm per month, never
    outcomes.
  - The analysis is run once, after the follow-up ends. There is no stopping early and no
    extension.

## 5. Power calculation

`models/policy/power.py`. The planning effect is 18% stopping under arm A and 28% under a better
warning. This is the blueprint's planning assumption, not the hidden settings.

| Plan | Level per comparison | Power | Cases per arm |
|---|---|---|---|
| one comparison (blueprint) | 5% | 80% | 277 |
| **two main comparisons, Holm (planned)** | **2.5%** | **80%** | **336** |
| two main comparisons, Holm | 2.5% | 90% | 438 |

- **Clustering:** the unit randomised is the customer and the analysis unit is the case. A victim
  almost always has one case, so no design effect is applied.
- **Diluted warning:** arm B's real effect is diluted when the scam group is guessed wrong (60%
  right on the tune months). The 18% -> 28% target is the effect *as delivered*, wrong guesses
  included.

**Cases per month (pilot).** A 5-month full-size pilot with a separate seed (20261201, never
analysed) counted warned scam cases per arm per month, with no outcomes:

| Month | Arm A | Arm B | Arm C | Note |
|---|---|---|---|---|
| 1 | 34 | - | - | warm-up: everyone arm A |
| 2 | 16 | 12 | 12 | |
| 3 | 23 | 21 | 20 | |
| 4 | 14 | 17 | 26 | |
| 5 | 31 | 25 | 20 | |
| **Distinct cases, whole pilot** | **114*** | **67** | **69** | B and C: months 2-5 only |

\* Arm A's total includes month 1, when every warning was arm A.

- **Counting a case once:** a case can be warned in two months. Counted once per arm, months 2-5
  give 67 (B) and 69 (C), about **16.75 cases per arm per month** for the smallest arm.
- **The rate rises after warm-up:** months 3-5 alone give about 21 per arm per month. The plan
  uses the lower figure.
- **Pilot speed:** 3.0, 3.7, 3.9, 4.3 and 4.2 minutes for months 1 to 5. Each month gets a little
  slower as the bank's memory grows.

**Experiment length:**
- **24 experiment months:** 336 x 1.15 / 16.75 = 23.1, rounded up. That gives 336 cases per arm
  with a 15% margin for slow months.
- **27 months in all:** 1 warm-up + 24 experiment + 2 follow-up.
- **Estimated run time:** about 4-6 minutes a month, so about 2-2.5 hours for one seed.
  - Three seeds, two at a time: about 5-6 hours.
  - Both finish well before 21 Dec if started by 19 Dec.

## 6. Risk-band cut-offs (decided: kept as proposed)

These are from `docs/model_cards/scam_phase4_bands.json`, fitted on the tune months: Phase 3's
alert budgets turned into fixed probability cut-offs.

| Band | Share of payments (tune months) | Cut-off (probability of a report within 60 days) |
|---|---|---|
| very high: held | top 0.1% | 0.00528 |
| high: warned | next 0.4% | 0.00135 |
| elevated: warned | next 0.5% | 0.00036 |

## 7. Decisions at stop 1 (Martins, 17 Dec 2026)

1. **Cut-offs:** kept as proposed. The run has 24 experiment months, 27 in all. The hold cut-off
   is not raised: nobody gets less protection than today.
2. **Seeds:** the main seed plus 2 replicate seeds, reported as ranges and not pooled.
3. **Subgroups:**
   - The tests are by predicted group (main, bank-visible) and by true type (simulator only,
     labelled so).
   - The reported type is a descriptive table only, with the caveat that stopped victims never
     file a report.
4. **What the run saves:** a slim output, under 1 GB. It holds the decisions with each decided
   payment's features, the reports and the truth tables. The Phase 3 feature folder stays.
5. **Guardrail flags:** more than 1 percentage point overall, or more than 2 percentage points in
   any single age band, against arm A (section 3).

### The options as they were put to Martins

1. **Risk-band cut-offs and run length.** The holds catch most scam cases, so few are warned.
   - **Recommended: keep the cut-offs and run longer:** 24 experiment months (section 5). This
     keeps protection at least where Phase 3 put it. One seed takes about 2-2.5 hours on the PC.
   - **Alternative: raise the hold cut-off** so more cases are warned. The run is shorter, but
     high-risk customers get a warning instead of a call.
2. **Replicate seeds for ranges.**
   - **Recommended:** the main seed, plus 2 replicate seeds of the same length. The replicates
     give ranges and are not pooled into the main estimate.
   - Run two at a time, this takes about 5-6 hours in total.
3. **Results by the type the victim later reports** (your decision 6).
   - **The problem:** a victim only reports after money has gone. A victim who stops at the
     first warning, with nothing paid before, never reports and has no reported type. Splitting
     results by reported type would drop many of the successes, which biases the result.
   - **Recommended:** keep the reported type as a *descriptive* table, with this caveat. Make the
     subgroup tests by the predicted group (chosen before the warning) and by the true type
     (truth, for checking).
4. **What the run saves.**
   - **Recommended:** a slim output: decisions with each decided payment's features, reports and
     the truth tables. This is enough for steps 5-7, and stays well under 1 GB.
   - **The alternative:** all events, about 250 MB a month.
   - With the slim output, the Phase 3 feature folder can stay, and the one-full-run rule is
     kept.
5. **The guardrail flag:** 1 percentage point more genuine give-ups than arm A (proposed).

## 8. Honest framing and disclosures

- Everything here is from the calibrated simulation. A real bank would see only the measures in
  section 3.3; the main outcome needs the simulation's truth.
- **Disclosure:** while checking which guardrails the simulator produces (17 Dec 2026), Claude
  saw two lines of the hidden settings file:
  - the age multipliers (1.05, 1.05, 1.0, 1.0, 0.95, 0.9, 0.85, youngest to oldest);
  - the list of coached scam types.

  In Phase 4 step 1, Claude also saw `genuine_released_after_call: 0.97` while appending
  settings to that file; that was disclosed at the time.

  No warning effect by arm was seen. None of these values is used anywhere in the analysis.
