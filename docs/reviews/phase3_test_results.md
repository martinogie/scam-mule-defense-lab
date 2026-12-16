# Phase 3 step 7: the one-time test (months 19-24)

All figures come from the **calibrated simulation** (full size, seed 20261129, 24 months).

Months 19-24: 9,654,518 scored payments; bank-visible figures use the 6,478,463 mature ones (months 19-22, 688 reported); truth: 3,442 scam victims' payments, 0 unauthorised-fraud payments.

| model | budget | alerts | value caught: reported | scam (truth) | fraud (truth) | precision: reported | truth | alerts per reported caught | scam cases caught | genuine alerts per case |
|---|---|---|---|---|---|---|---|---|---|---|
| LightGBM (chosen) | 0.1% | 9,655 | 95.9% | 88.5% | n/a | 9.3% | 25.5% | 10.7 | 1,057 of 1,260 | 6.7 |
| LightGBM (chosen) | 0.5% | 48,273 | 98.5% | 96.8% | n/a | 2.1% | 6.0% | 48.1 | 1,159 of 1,260 | 38.9 |
| LightGBM (chosen) | 1.0% | 96,546 | 99.7% | 98.2% | n/a | 1.1% | 3.2% | 93.1 | 1,211 of 1,260 | 76.8 |
| logistic regression (baseline) | 0.1% | 9,655 | 68.9% | 37.6% | n/a | 4.8% | 13.7% | 20.7 | 732 of 1,260 | 11.4 |
| logistic regression (baseline) | 0.5% | 48,273 | 74.8% | 48.6% | n/a | 1.3% | 3.7% | 76.8 | 945 of 1,260 | 49.2 |
| logistic regression (baseline) | 1.0% | 96,546 | 77.7% | 54.4% | n/a | 0.7% | 2.0% | 136.2 | 1,020 of 1,260 | 92.7 |

AUC and PR-AUC, for reference (PR-AUC starts at the base rate for a random model):

| model | AUC (reported) | PR-AUC (reported) | AUC (truth scam) | PR-AUC (truth scam) |
|---|---|---|---|---|
| LightGBM (chosen) | 0.9986 | 0.295 | 0.9970 | 0.613 |
| logistic regression (baseline) | 0.9718 | 0.085 | 0.9555 | 0.229 |

**Precision and recall at the committed budgets** (months 19-24; alerts = top share of all scored payments):

| model | budget | payments by | alerts | precision (reported) | precision (truth scam or fraud) | recall: reported payments | recall: scam payments | recall: scam dollars | recall: scam cases | genuine alerted per scam case caught |
|---|---|---|---|---|---|---|---|---|---|---|
| LightGBM (chosen) | 0.1% | everyone | 9,655 | 9.3% | 25.5% | 83% | 71% | 89% | 84% | 6.7 |
| LightGBM (chosen) | 0.1% | personal customers | 9,496 | 8.9% | 24.6% | 82% | 70% | 85% | 83% | 7.2 |
| LightGBM (chosen) | 0.5% | everyone | 48,273 | 2.1% | 6.0% | 91% | 84% | 97% | 92% | 38.9 |
| LightGBM (chosen) | 0.5% | personal customers | 47,936 | 2.0% | 5.8% | 91% | 84% | 96% | 91% | 41.4 |
| LightGBM (chosen) | 1.0% | everyone | 96,546 | 1.1% | 3.2% | 96% | 90% | 98% | 96% | 76.8 |
| LightGBM (chosen) | 1.0% | personal customers | 95,860 | 1.0% | 3.1% | 96% | 90% | 98% | 96% | 81.4 |
| logistic regression (baseline) | 0.1% | everyone | 9,655 | 4.8% | 13.7% | 46% | 39% | 38% | 58% | 11.4 |
| logistic regression (baseline) | 0.1% | personal customers | 8,334 | 5.4% | 15.5% | 46% | 39% | 34% | 59% | 10.1 |
| logistic regression (baseline) | 0.5% | everyone | 48,273 | 1.3% | 3.7% | 62% | 52% | 49% | 75% | 49.2 |
| logistic regression (baseline) | 0.5% | personal customers | 40,949 | 1.5% | 4.2% | 64% | 52% | 42% | 76% | 43.2 |
| logistic regression (baseline) | 1.0% | everyone | 96,546 | 0.7% | 2.0% | 70% | 57% | 54% | 81% | 92.7 |
| logistic regression (baseline) | 1.0% | personal customers | 78,511 | 0.9% | 2.4% | 71% | 58% | 48% | 82% | 78.5 |

**Friction by age group** (share of genuine payments alerted, LightGBM (chosen)):

| budget | 18-29 | 30-39 | 40-49 | 50-59 | 60-69 | 70-79 | 80+ | business |
|---|---|---|---|---|---|---|---|---|
| 0.1% | 0.09% | 0.10% | 0.10% | 0.11% | 0.11% | 0.10% | 0.09% | 0.00% |
| 0.5% | 0.58% | 0.63% | 0.64% | 0.66% | 0.66% | 0.62% | 0.58% | 0.01% |
| 1.0% | 1.26% | 1.30% | 1.31% | 1.31% | 1.32% | 1.29% | 1.22% | 0.02% |

**Calibration on the test months** (mature payments; calibrated on the tune months):

| predicted probability | payments | mean predicted | share reported |
|---|---|---|---|
| 0-0.001 | 6,426,427 | 0.0000 | 0.0000 |
| 0.001-0.01 | 44,944 | 0.0025 | 0.0016 |
| 0.01-0.05 | 4,305 | 0.0180 | 0.0144 |
| 0.05-0.2 | 1,167 | 0.0639 | 0.0686 |
| 0.2-1 | 1,620 | 0.3886 | 0.2691 |

**What drives the score overall** (mean absolute contribution, 5,000 random test payments):

1. how many different people have paid this payee before (payee_distinct_payers)
2. seconds since the payee was added (capped at 30 days; -1 never) (secs_since_payee_added)
3. earlier payments by this customer to this payee (prior_payments_to_payee)
4. days since the payee opened their account here (-1 elsewhere) (payee_account_age_days)
5. hour of the day it was sent (hour)
6. payments into this payee in the last 7 days (payee_payments_7d)
7. seconds on the confirm screen (-1 not recorded) (confirm_s)
8. how large the payment is (log of dollars) (log_amount)
9. earlier scored payments by this customer (payer_prior_payments)
10. the payment rail (ACH, wire, check, P2P, RTP, FedNow) (rail)

Alerts at the 0.5% budget: 48,273.

**Example reasons** (highest-scoring payments of month 19):

- score 1.000, $290: seconds since the payee was added (capped at 30 days; -1 never); the phone was on a call while paying (-1 not recorded); the payee was added in the last 24 hours
- score 1.000, $1,100: seconds since the payee was added (capped at 30 days; -1 never); the payee was added in the last 24 hours; how many different people have paid this payee before
- score 0.998, $1,100: the payee was added in the last 24 hours; the phone was on a call while paying (-1 not recorded); seconds since the payee was added (capped at 30 days; -1 never)
- score 0.994, $22,113: how many different people have paid this payee before; seconds since the payee was added (capped at 30 days; -1 never); how large the payment is (log of dollars)
- score 0.985, $2,800: seconds since the payee was added (capped at 30 days; -1 never); how many different people have paid this payee before; earlier payments by this customer to this payee
