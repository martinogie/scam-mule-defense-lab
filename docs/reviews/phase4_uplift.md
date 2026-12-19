# Phase 4 step 7: which warning for which payment (uplift)

*All figures come from the calibrated simulation (synthetic data). The plan, settings and
decision rule were committed before any model was fitted:
[phase4_uplift_plan.md](../experiments/phase4_uplift_plan.md).*

> **Note on arm B.** Arm B's lift over arm A is not statistically significant on the main seed (+4.3 points, 95% interval -1.1 to +9.8).

## Headline

- **In plain words:** neither uplift model could tell which scam cases respond better to C; their rankings were no better than random (two-model slightly worse, a sign it learned noise). No targeted policy beat giving everyone B, so step 6's choice (B for warned payments, noting B is not significant) stands; C stays an option for the largest payments only if a bigger sample later shows who responds.
- **Finding the cases where C works best (Qini, C over A, held-out seeds):** two-model -5.5 (95% interval -10.5 to -0.9), causal forest -2.0 (-6.4 to +2.8) extra stops per 1,000 cases, against random targeting (0).
- **Targeted policy (two-model):** $71,549 a month, giving C to 1.2% of warned payments. Against all B (step 6's choice): +$4,358 a month (95% interval -$21,935 to $31,404; lower on every seed: no), not shown to beat it. Against the same cost rule with average effects: -$4,257 a month (95% interval -$22,054 to $10,762; lower on every seed: no), not shown to beat it.
- **Targeted policy (causal forest):** $79,040 a month, giving C to 0.9% of warned payments. Against all B (step 6's choice): +$11,849 a month (95% interval -$15,930 to $42,371; lower on every seed: no), not shown to beat it. Against the same cost rule with average effects: +$3,233 a month (95% interval -$1,999 to $8,876; lower on every seed: no), not shown to beat it.
- **The cost rule with average effects** costs $75,807 a month, against $83,152 for all A (today) and $67,191 for all B. It gives C to 0.6% of warned payments.

## What was done

- **Data:** the three experiment runs (seeds 20261217, 20261218, 20261219),
  experiment months. Scam units: each case's first warned payment (3,258 cases: A 1,089, B 1,052, C 1,117).
  Genuine units: every warned genuine payment (852,111).
- **Inputs:** only what the bank saw when it warned: the 25 live features, the score, the
  risk band, the predicted scam group and the payer's age band.
- **Models:** a two-model baseline (a LightGBM model of stopping for each warning; uplift
  = the difference) and a causal forest (EconML), which estimates the uplift directly.
  A LightGBM model per warning predicts genuine give-ups.
- **Held out by seed:** each model is trained on two seeds and scores the third.
- **Targeted policy:** for each warned payment, the warning with the lowest expected cost
  to everyone, with step 6's approved costs (scale-up 2.0, case handling $120, warning $0.25, delay $3, give-up $8).
- **Scored on the randomised data:** each policy's cost is estimated from the units whose
  random warning matches the policy's choice, re-weighted by the warning shares in each
  stratum. Intervals resample payers (2,000 times).

## Qini: does ranking by predicted uplift find the cases where a warning works?

![Qini curves](phase4_qini.svg)

Qini coefficient = extra stops per 1,000 cases compared, above random targeting.

| Comparison | Model | Qini (95% interval) | Qini by held-out seed | Measured lift, top 25% | Measured lift, other 75% | Measured lift, all |
|---|---|---|---|---|---|---|
| C over A | two-model | -5.5 (-10.5 to -0.9) | -4.8, -8.2, -3.5 | +7.3 pts | +12.9 pts | +11.5 pts |
| C over A | causal forest | -2.0 (-6.4 to +2.8) | -4.6, -0.0, +0.9 | +8.6 pts | +12.5 pts | +11.5 pts |
| B over A | two-model | -0.5 (-5.1 to +3.8) | -2.5, +2.0, -1.3 | +6.6 pts | +6.0 pts | +6.2 pts |
| B over A | causal forest | +0.4 (-4.1 to +4.8) | +1.5, +2.8, -2.6 | +7.7 pts | +5.7 pts | +6.2 pts |

## The policies compared (scam cost = payment amount)

| Policy | Cost per month (95% interval) | By held-out seed | Warned payments given A / B / C | Scam cases given C | Genuine give-up rate |
|---|---|---|---|---|---|
| all A | $83,152 ($63,832 to $105,581) | $76,261, $83,794, $89,400 | 100.0% / 0.0% / 0.0% | 0.0% | 3.0% |
| all B | $67,191 ($51,262 to $87,273) | $70,544, $61,610, $69,420 | 0.0% / 100.0% / 0.0% | 0.0% | 4.0% |
| all C | $116,682 ($95,595 to $143,885) | $144,039, $83,244, $122,762 | 0.0% / 0.0% / 100.0% | 100.0% | 8.0% |
| average effects | $75,807 ($55,087 to $102,501) | $101,412, $45,691, $80,317 | 67.2% / 32.2% / 0.6% | 2.1% | 3.3% |
| two-model | $71,549 ($51,812 to $95,418) | $92,493, $58,502, $63,653 | 59.9% / 38.9% / 1.2% | 2.8% | 3.4% |
| causal forest | $79,040 ($56,892 to $106,397) | $102,483, $50,964, $83,673 | 62.6% / 36.5% / 0.9% | 2.6% | 3.4% |

| Targeted policy | Against | Difference per month (95% interval) | Lower on every seed | Beats it (plan's rule) |
|---|---|---|---|---|
| two-model | all A | -$11,602 (-$38,388 to $16,217) | no | no |
| two-model | all B | $4,358 (-$21,935 to $31,404) | no | no |
| two-model | all C | -$45,133 (-$63,770 to -$28,798) | yes | **yes** |
| two-model | average effects | -$4,257 (-$22,054 to $10,762) | no | no |
| two-model | causal forest | -$7,491 (-$25,402 to $7,242) | no | no |
| causal forest | all A | -$4,112 (-$34,638 to $29,093) | no | no |
| causal forest | all B | $11,849 (-$15,930 to $42,371) | no | no |
| causal forest | all C | -$37,642 (-$45,411 to -$30,148) | yes | **yes** |
| causal forest | average effects | $3,233 (-$1,999 to $8,876) | no | no |
| causal forest | two-model | $7,491 (-$7,242 to $25,402) | no | no |

## The policies compared (scam cost = 60-day loss)

| Policy | Cost per month (95% interval) | By held-out seed | Warned payments given A / B / C | Scam cases given C | Genuine give-up rate |
|---|---|---|---|---|---|
| all A | $283,148 ($199,249 to $382,319) | $269,235, $207,403, $372,806 | 100.0% / 0.0% / 0.0% | 0.0% | 3.0% |
| all B | $251,703 ($175,029 to $339,815) | $249,452, $191,188, $314,467 | 0.0% / 100.0% / 0.0% | 0.0% | 4.0% |
| all C | $258,927 ($205,229 to $324,062) | $278,619, $253,838, $244,325 | 0.0% / 0.0% / 100.0% | 100.0% | 8.0% |
| average effects | $263,447 ($181,790 to $357,357) | $235,265, $136,888, $418,187 | 67.2% / 32.2% / 0.6% | 2.1% | 3.3% |
| two-model | $263,877 ($181,076 to $363,863) | $247,278, $195,539, $348,813 | 59.9% / 38.9% / 1.2% | 2.8% | 3.4% |
| causal forest | $289,696 ($200,488 to $398,009) | $214,806, $207,237, $447,045 | 62.6% / 36.5% / 0.9% | 2.6% | 3.4% |

| Targeted policy | Against | Difference per month (95% interval) | Lower on every seed | Beats it (plan's rule) |
|---|---|---|---|---|
| two-model | all A | -$19,271 (-$114,158 to $72,416) | yes | no |
| two-model | all B | $12,174 (-$72,126 to $101,796) | no | no |
| two-model | all C | $4,949 (-$94,063 to $111,373) | no | no |
| two-model | average effects | $430 (-$90,314 to $88,294) | no | no |
| two-model | causal forest | -$25,819 (-$97,294 to $41,166) | no | no |
| causal forest | all A | $6,548 (-$88,685 to $103,822) | no | no |
| causal forest | all B | $37,994 (-$47,989 to $133,533) | no | no |
| causal forest | all C | $30,769 (-$62,746 to $137,931) | no | no |
| causal forest | average effects | $26,249 (-$26,120 to $89,400) | no | no |
| causal forest | two-model | $25,819 (-$41,166 to $97,294) | no | no |

## Who gets warning C

Share of warned payments given C, by payment size:

| Policy | $0-1,000 | $1,000-5,000 | $5,000-25,000 | $25,000+ |
|---|---|---|---|---|
| average effects | 0.0% | 0.0% | 9.6% | 60.5% |
| two-model | 0.0% | 2.0% | 17.3% | 45.8% |
| causal forest | 0.0% | 0.0% | 14.4% | 66.6% |

## Guardrail: genuine customers giving up (against all A)

Flag rule from stop 1: more than 1 point overall, or 2 points in any age band.

| Policy | Change overall | Largest change in an age band | Flag |
|---|---|---|---|
| all A | +0.0 pts | +0.0 pts (18-29) | - |
| all B | +1.0 pts | +1.1 pts (80+) | - |
| all C | +5.0 pts | +5.5 pts (80+) | **FLAG** |
| average effects | +0.3 pts | +0.4 pts (60-69) | - |
| two-model | +0.4 pts | +0.5 pts (18-29) | - |
| causal forest | +0.3 pts | +0.4 pts (60-69) | - |

## Limitations

- **Small sample for uplift.** About 1,100 scam cases per warning (3 seeds pooled) is
  enough to measure average effects, but thin for telling cases apart. Wide Qini
  intervals are the expected result, and the plan said so in advance.
- **B's lift over A is not significant** on the main seed (step 5).
- **Scope:** the policy only chooses which warning to show on payments the live bank
  already warned. Holds and blocks are step 6's subject.
- **Scam units are first warned payments only.** Later payments in a case are not
  re-decided; the 60-day loss version counts what followed.
- **Expected costs on randomised data.** Criminals adapting to a targeted policy are not
  modelled.
- The bootstrap keeps the arm-share weights fixed and resamples payers, a standard
  approximation.

## Changes from the plan

- None.

## Hidden truth: did the uplift models find the right cases?

*Added by scamsim/experiment_truth.py --uplift after the results above were written.
The hidden truth gives each case's true chance of stopping under each warning; the
true uplift is the difference. The predictions are the held-out ones (each from models
that never saw the case's seed).*

| Comparison | Model | Correlation with true uplift | Rank correlation | True uplift, top 25% by model | True uplift, all cases | True uplift, best possible 25% |
|---|---|---|---|---|---|---|
| C over A | two-model | 0.04 | 0.04 | +8.7 pts | +8.3 pts | +13.6 pts |
| C over A | causal forest | 0.00 | -0.02 | +8.4 pts | +8.3 pts | +13.6 pts |
| B over A | two-model | 0.04 | 0.01 | +3.5 pts | +2.9 pts | +9.0 pts |
| B over A | causal forest | 0.02 | 0.00 | +3.0 pts | +2.9 pts | +9.0 pts |

The true C-over-A uplift varies from case to case: the middle half of cases lie between
+4.6 and +11.6 points (all 3,258 cases, 3 seeds). A model that ranks well puts more of the true
uplift in its top 25% than the average over all cases.
