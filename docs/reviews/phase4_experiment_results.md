# Phase 4 warning experiment: results

All figures come from the **calibrated simulation** (synthetic data). The analysis
follows docs/experiments/phase4_warning_experiment_plan.md exactly and was run once.
Main run: `data/live/full-seed20261217-27m`; replicates: `data/live/full-seed20261218-27m`, `data/live/full-seed20261219-27m`.

## Main outcome: victims who stopped the first warned payment

1042 scam cases were first warned in the experiment months (0 without a matched bank decision).
The plan needed 336 per arm; the smallest arm has 319.
At these sizes the planned test (18% -> 28%, Holm, 2.5% per comparison) has 77.8% power for B-A, 83.1% power for C-A (planned: 80%).

| Arm | Cases | Stopped | Stop rate (95% interval) |
|---|---|---|---|
| A | 362 | 48 | 13.3% (10.1% to 17.1%) |
| B | 319 | 56 | 17.6% (13.8% to 22.1%) |
| C | 361 | 86 | 23.8% (19.7% to 28.5%) |

| Comparison | Difference, points (95% interval) | p | Holm p | Strata check (MH) |
|---|---|---|---|---|
| B-A | +4.3 (-1.1 to +9.8) | 0.1200 | 0.1200 | +4.3 (-1.1 to +9.8) |
| C-A | +10.6 (+4.9 to +16.2) | 0.0003 | 0.0005 | +10.8 (+5.2 to +16.4) |
| C-B (secondary) | +6.3 (+0.1 to +12.3) | 0.0448 | | |

**Across the three seeds (range, not pooled):**

- B-A: +4.3 to +7.9 points
- C-A: +9.8 to +14.1 points
- C-B: +3.8 to +6.3 points
- Arm A stop rate: 12.3% to 13.5%
- Arm B stop rate: 17.6% to 21.4%
- Arm C stop rate: 22.2% to 27.6%

## Secondary outcomes

**Dollars lost in the 60 days after the first warning, per case:**

| Arm | Mean loss per case |
|---|---|
| A | $5,740 |
| B | $5,741 |
| C | $5,252 |

| Comparison | Difference in mean loss (95% bootstrap interval) |
|---|---|
| B-A | $1 ($-3,667 to $3,544) |
| C-A | $-488 ($-3,874 to $2,829) |
| C-B | $-489 ($-3,998 to $2,903) |

**Case ended at the first warning:** A 7.7%, B 12.2%, C 13.6%; B-A +4.5 (-0.0 to +9.2), C-A +5.8 (+1.3 to +10.4) points.

## Subgroups (Benjamini-Hochberg q-values)

**By predicted scam group (main subgroup analysis, bank-visible)**

| Subgroup | Contrast | Cases A/B/C | Difference, points | q |
|---|---|---|---|---|
| impersonation | B-A | 69/64/84 | +10.1 (-1.8 to +22.2) | 0.181 |
| impersonation | C-A | 69/64/84 | +12.7 (+1.1 to +23.7) | 0.093 |
| investment_romance | B-A | 40/44/45 | +5.7 (-10.5 to +21.2) | 0.473 |
| investment_romance | C-A | 40/44/45 | +7.5 (-8.9 to +23.0) | 0.473 |
| purchase_job_invoice | B-A | 253/211/232 | +2.4 (-4.2 to +9.3) | 0.473 |
| purchase_job_invoice | C-A | 253/211/232 | +10.8 (+3.7 to +17.9) | 0.017 |

**By true scam type (simulator only: a real bank could not do this)**

| Subgroup | Contrast | Cases A/B/C | Difference, points | q |
|---|---|---|---|---|
| impersonation_bank | B-A | 21/19/25 | -8.0 (-31.6 to +17.4) | 0.635 |
| impersonation_bank | C-A | 21/19/25 | +16.2 (-10.8 to +39.5) | 0.447 |
| impersonation_business | B-A | 31/27/34 | +22.7 (+4.5 to +41.6) | 0.179 |
| impersonation_business | C-A | 31/27/34 | +14.4 (-1.5 to +30.5) | 0.187 |
| impersonation_government | B-A | 28/19/24 | -10.9 (-30.5 to +12.8) | 0.497 |
| impersonation_government | C-A | 28/19/24 | -17.3 (-35.7 to +2.3) | 0.187 |
| investment | B-A | 111/106/117 | +8.0 (-1.1 to +17.2) | 0.187 |
| investment | C-A | 111/106/117 | +10.6 (+1.5 to +19.7) | 0.179 |
| invoice_redirection_bec | B-A | 2/2/2 | +0.0 (-65.8 to +65.8) | 1.000 |
| invoice_redirection_bec | C-A | 2/2/2 | +50.0 (-27.3 to +90.5) | 0.447 |
| job | B-A | 43/19/29 | +0.1 (-18.9 to +24.3) | 1.000 |
| job | C-A | 43/19/29 | +10.1 (-9.7 to +30.6) | 0.497 |
| purchase_non_delivery | B-A | 74/64/66 | +6.3 (-7.7 to +20.4) | 0.530 |
| purchase_non_delivery | C-A | 74/64/66 | +13.1 (-1.6 to +27.3) | 0.187 |
| romance | B-A | 32/31/34 | +3.3 (-10.1 to +17.8) | 0.635 |
| romance | C-A | 32/31/34 | +17.5 (+1.2 to +33.9) | 0.179 |
| tech_support | B-A | 20/32/30 | +4.4 (-15.2 to +19.8) | 0.635 |
| tech_support | C-A | 20/32/30 | +18.3 (-3.6 to +36.4) | 0.187 |

**By the type the victim later reported (descriptive only; no tests).** Victims who stop
and lose nothing never file a report, so this table leaves out many of the warnings that
worked.

| Reported type | Cases A/B/C |
|---|---|
| no scam report filed | 215/199/231 |
| investment | 34/38/40 |
| romance | 10/9/17 |
| impersonation_government | 17/9/7 |
| impersonation_bank | 9/8/13 |
| impersonation_business | 16/12/13 |
| tech_support | 6/12/8 |
| job | 19/7/9 |
| purchase_non_delivery | 33/22/22 |
| invoice_redirection_bec | 3/3/1 |

## Guardrails: genuine customers who gave up after a warning

Flags (plan, 17 Dec 2026): more than 1 point above arm A overall, or more than 2 points
in any age band (measured difference; the one-sided 97.5% upper bound beside it).

| Group | Warned A/B/C | Gave up A/B/C | B-A, pts (upper) | C-A, pts (upper) | Flag |
|---|---|---|---|---|---|
| overall | 94437/94838/94781 | 3.0% / 3.9% / 7.9% | +0.99 (+1.15) | +4.99 (+5.19) | FLAG C-A |
| 18-29 | 18398/18297/17998 | 3.0% / 4.0% / 8.2% | +1.01 (+1.39) | +5.20 (+5.68) | FLAG C-A |
| 30-39 | 16188/16239/16407 | 3.0% / 4.1% / 7.9% | +1.03 (+1.43) | +4.88 (+5.37) | FLAG C-A |
| 40-49 | 15054/15174/15300 | 3.0% / 3.8% / 8.2% | +0.76 (+1.17) | +5.20 (+5.72) | FLAG C-A |
| 50-59 | 14430/14654/14584 | 3.1% / 3.9% / 8.0% | +0.86 (+1.28) | +4.94 (+5.46) | FLAG C-A |
| 60-69 | 14712/14623/14725 | 2.9% / 4.0% / 7.6% | +1.09 (+1.51) | +4.70 (+5.21) | FLAG C-A |
| 70-79 | 10030/10332/10136 | 2.8% / 3.9% / 7.8% | +1.10 (+1.60) | +4.95 (+5.57) | FLAG C-A |
| 80+ | 5012/4980/5036 | 2.8% / 4.1% / 8.1% | +1.34 (+2.06) | +5.31 (+6.20) | FLAG C-A |

Arm C delayed 94,781 genuine payments by 30 minutes.
Complaints and calls are not simulated, so they are not measured (stated limitation).

## What the bank itself could see

- Warned payments that did not go ahead (genuine and scam mixed): A 3.0%, B 4.0%, C 8.0%
- Reported scam dollars within 60 days per warned customer: A $5.34, B $7.77, C $2.86

## The naive estimate (not randomised, so biased)

Loss per case for arm A's warned cases against scam cases on the same rails (wire, P2P,
RTP, FedNow) in the same months that the bank never warned, held or blocked.

- Loss per case, warned with arm A: $5,740
- Loss per case, never warned (145 cases): $755
- Naive 'dollars prevented by the generic warning': $-4,985 per case

The comparison with the hidden true effects is a separate section, added after these
estimates were written (scamsim/experiment_truth.py).

## Hidden truth: did the experiment recover the true effects?

Added after the estimates above were written (scamsim/experiment_truth.py). The true
effect is the average, over the same warned cases, of the hidden chance of stopping under
one arm minus another (simulator only).

| Run | Contrast | Experimental estimate (95% interval) | True effect | Recovered |
|---|---|---|---|---|
| full-seed20261217-27m | B-A | +4.3 (-1.1 to +9.8) | +2.8 | yes |
| full-seed20261217-27m | C-A | +10.6 (+4.9 to +16.2) | +8.3 | yes |
| full-seed20261217-27m | C-B | +6.3 (+0.1 to +12.3) | +5.5 | yes |
| full-seed20261218-27m | B-A | +7.9 (+2.5 to +13.3) | +2.9 | yes |
| full-seed20261218-27m | C-A | +14.1 (+8.4 to +19.7) | +8.3 | NO |
| full-seed20261218-27m | C-B | +6.2 (+0.0 to +12.3) | +5.4 | yes |
| full-seed20261219-27m | B-A | +6.1 (+0.7 to +11.4) | +3.0 | yes |
| full-seed20261219-27m | C-A | +9.8 (+4.3 to +15.3) | +8.4 | yes |
| full-seed20261219-27m | C-B | +3.8 (-2.0 to +9.5) | +5.5 | yes |

True average chance of stopping, by arm (main run's warned cases):

A 15.4%, B 18.1%, C 23.6%

## Diagnostic: why arm A's measured stop rate sits below its true chance

Asked for at review stop 2 (Martins, 19 Dec 2026). Diagnostic only: the estimates above
are unchanged. Simulator only. 'Gap in SEs' is (stopped - sum of chances) divided by the
spread expected from chance alone, so about 95% of gaps lie between -2 and +2.

**1. Each arm, all three seeds together: each case's first warned payment, and every
warned payment**

| Rows | Payments | Measured stop rate | Average hidden chance | Gap, pts | Gap in SEs |
|---|---|---|---|---|---|
| A, first warned payment | 1089 | 13.0% | 15.6% | -2.6 | -2.3 |
| A, every warned payment | 1227 | 13.0% | 15.1% | -2.2 | -2.1 |
| B, first warned payment | 1052 | 19.2% | 18.1% | +1.1 | +0.9 |
| B, every warned payment | 1210 | 18.9% | 17.7% | +1.2 | +1.1 |
| C, first warned payment | 1117 | 24.5% | 23.6% | +0.9 | +0.7 |
| C, every warned payment | 1253 | 23.8% | 23.3% | +0.5 | +0.4 |

**2. Arm A by seed (first warned payment)**

| Rows | Payments | Measured stop rate | Average hidden chance | Gap, pts | Gap in SEs |
|---|---|---|---|---|---|
| full-seed20261217-27m | 362 | 13.3% | 15.8% | -2.5 | -1.3 |
| full-seed20261218-27m | 386 | 13.5% | 15.4% | -1.9 | -1.1 |
| full-seed20261219-27m | 341 | 12.3% | 15.6% | -3.3 | -1.7 |

**3. Arm A, all seeds, first warned payment, split by kind of case**

| Rows | Payments | Measured stop rate | Average hidden chance | Gap, pts | Gap in SEs |
|---|---|---|---|---|---|
| coached by the scammer | 177 | 5.6% | 10.6% | -5.0 | -2.1 |
| not coached | 912 | 14.5% | 16.6% | -2.1 | -1.7 |
| true group: impersonation | 313 | 12.5% | 15.4% | -3.0 | -1.5 |
| true group: investment_romance | 438 | 9.1% | 11.4% | -2.2 | -1.5 |
| true group: purchase_job_invoice | 338 | 18.6% | 21.2% | -2.6 | -1.2 |
| warned before (warm-up month) | 2 | 0.0% | 15.9% | -15.9 | -0.6 |
| never warned before | 1087 | 13.1% | 15.6% | -2.5 | -2.3 |

**4. Mix of first warned payments vs every warned payment, arm A (all seeds)**

| Share | First warned payment | Every warned payment |
|---|---|---|
| coached | 16.3% | 14.8% |
| warned before | 0.2% | 11.4% |
| true group impersonation | 28.7% | 25.9% |
| true group investment_romance | 40.2% | 46.5% |
| true group purchase_job_invoice | 31.0% | 27.6% |

**5. How much each arm's own gap moves the lifts (first warned payment, per seed)**

Estimate minus truth = (B or C's gap) minus (A's gap).

| Seed | Gap A | Gap B | Gap C | B-A moved by | C-A moved by |
|---|---|---|---|---|---|
| full-seed20261217-27m | -2.5 | -0.4 | +0.5 | +2.1 | +3.1 |
| full-seed20261218-27m | -1.9 | +3.7 | +3.6 | +5.6 | +5.5 |
| full-seed20261219-27m | -3.3 | -0.3 | -1.5 | +3.0 | +1.8 |

**What this shows, in plain words**

- **It is not a mix difference.** The true chance is worked out for exactly the same cases as
  the measured rate, each with its own scam type, coaching, age band and whether the bank
  guessed its scam group right. So a different mix of victims among first warnings can't open
  a gap between the two. The check in table 4 agrees: first warnings hold a little less
  investment/romance than all warnings (40% vs 47%), but the gap is the same in both (table 1:
  -2.6 and -2.2 points).
- **It is not one kind of case.** Arm A falls short among coached and uncoached victims and in
  all three scam groups (table 3). Almost no case was warned in the warm-up month first, so that
  route doesn't explain it either.
- **The code agrees with itself.** The victims' decisions and this check use the same hidden
  chance, with the same inputs (arm, scam type, coaching, age band, matched group).
- **So the most likely cause is chance.** Every stop is a random draw against the victim's
  chance. Over the three seeds together, arm A's shortfall is 2.3 standard errors. Each seed on
  its own is within about 1.7, and B and C sit slightly above their chances. A gap this size in
  one of three arms happens roughly 1 time in 15 by chance alone: unusual, but not a sign of a
  fault. Only more seeds could tell for sure (about 10 hours of PC time each); none are run.
- **Two "arm A" figures:** the truth section's A 15.4% averages arm A's chance over all 1,042
  cases (all arms). Here it is 15.8%, over the 362 cases that were actually in arm A.
  Randomisation left arm A with slightly easier cases; the experimental comparison allows for
  that through its intervals.

**Does it inflate the B and C lifts?** Yes, in these samples. On the main seed the measured lifts
are about 2 points (B vs A) and 3 points (C vs A) above the truth. Most of that is arm A's
shortfall (table 5). This is ordinary sampling error, which the 95% intervals are built to
cover (8 of 9 do), not a bias in the method. The randomised comparison stays fair on average.
For step 6 it means the main seed's lifts are more likely a little high than low. The tornado
chart's wider ranges (below) cover this.

## Decisions at review stop 2 (Martins, 19 Dec 2026)

1. **Arm A gap:** investigated as a diagnostic only (above). All committed estimates are unchanged.
2. **Arm C stays an option in step 6.**
   - Every extra genuine customer who gives up is counted as a cost, at the approved give-up
     cost. So the policy uses C only where the risk justifies the friction.
   - The guardrail flag on C stays in this report.
   - Step 7's uplift model should target C to the cases where it pays off.
3. **Effects for step 6:**
   - The main seed's estimates are the starting values.
   - The tornado chart uses, for each effect, the wider of its 95% confidence interval and the
     3-seed range.
   - **B vs A is not statistically significant on the main seed**, and this is said wherever
     B's effect is used.
