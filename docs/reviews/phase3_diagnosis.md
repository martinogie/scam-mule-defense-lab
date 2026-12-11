# Phase 3: why is the AUC so high? (training and tuning months only)

Months 1-18 only; the test months 19-24 were not read. All figures come from the **calibrated simulation**
(full size, seed 20261129). This is truth-side analysis; nothing here feeds the model.

## 1. The new-payee signal

**By payment number within a scam case** (scam victims' scored payments, months 1-18):

| payment number | payments | payee added in last 24 h | first payment to that payee | labelled (reported within 60 days, of mature) |
|---|---|---|---|---|
| 1st | 3,743 | 91% | 100% | 38% |
| 2nd | 2,377 | 57% | 5% | 30% |
| 3rd | 1,491 | 47% | 9% | 24% |
| 4th or later | 3,123 | 32% | 22% | 14% |

**By scam type:**

| scam type | payments | per case | payee added in last 24 h | labelled (of mature) |
|---|---|---|---|---|
| investment | 4,764 | 6.0 | 37% | 10% |
| romance | 960 | 4.5 | 43% | 16% |
| impersonation_government | 854 | 2.4 | 85% | 48% |
| impersonation_bank | 576 | 1.9 | 94% | 47% |
| impersonation_business | 962 | 1.8 | 93% | 49% |
| tech_support | 936 | 2.0 | 76% | 40% |
| job | 434 | 1.9 | 84% | 47% |
| purchase_non_delivery | 886 | 1.4 | 96% | 48% |
| invoice_redirection_bec | 362 | 1.7 | 65% | 40% |

**What the bank-visible labels are** (mature labelled payments, months 1-18):

| truth | labelled payments | payee added in last 24 h |
|---|---|---|
| scam victims | 2,936 (98%) | 79% |
| unauthorised fraud (account takeover) | 47 (2%) | 100% |

Within the 1,578 scam cases with at least one labelled payment, 84% of their mature scored payments are labelled (a report names every payment made before it; payments after the report, or reported after 60 days, are not).

## 2. Payee fan-in

**Earlier distinct payers of the payee** (`payee_distinct_payers`; payments into the payee from anyone, before this one):

| payments to | payments | median | none | 2 or fewer | 10 or more |
|---|---|---|---|---|---|
| scam payees (all scam victims' payments) | 10,734 | 1 | 21% | 73% | 3% |
| scam payees, victim's first payment to them | 4,679 | 1 | 47% | 82% | 2% |
| genuine first payments to a payee (25% sample), all | 1,723,101 | 104 | 9% | 24% | 69% |
| genuine first payments: person at another bank (friends, family, sellers) | 413,676 | 1 | 33% | 77% | 6% |
| genuine first payments: another customer here (friends, landlords, sellers) | 120,840 | 2 | 18% | 65% | 11% |
| genuine first payments: small business here | 184,652 | 37 | 1% | 4% | 86% |
| genuine first payments: business elsewhere (title companies, dealers, suppliers) | 581,672 | 232 | 0% | 1% | 98% |
| genuine first payments: biller | 419,789 | 1677 | 0% | 0% | 100% |
| genuine first payments: government | 2,472 | 5056 | 0% | 0% | 100% |

## 3. Rail mix

**Rail mix by size: scam payments against genuine first payments to a payee** (share of payments in each row):

| size | who | payments | ACH | WIRE | CHECK | P2P | RTP | FEDNOW |
|---|---|---|---|---|---|---|---|---|
| under $500 | scam | 6,152 | 12% | 10% | 0% | 44% | 34% | 1% |
| under $500 | genuine new payee | 988,394 | 12% | 0% | 30% | 55% | 2% | 1% |
| $500-2,000 | scam | 2,049 | 20% | 10% | 0% | 37% | 32% | 1% |
| $500-2,000 | genuine new payee | 324,631 | 17% | 0% | 64% | 8% | 8% | 3% |
| $2,000-10,000 | scam | 1,535 | 21% | 28% | 0% | 19% | 30% | 2% |
| $2,000-10,000 | genuine new payee | 347,540 | 12% | 1% | 72% | 1% | 10% | 3% |
| $10,000+ | scam | 998 | 29% | 36% | 0% | 9% | 25% | 1% |
| $10,000+ | genuine new payee | 62,536 | 16% | 5% | 63% | 0% | 12% | 4% |

## 4. Precision at the committed budgets, and PR-AUC

Tune months 15-18 (6,435,618 scored payments; 767 reported within 60 days among the mature ones; 2,656 scam victims' payments in 975 cases). Not a model choice: nothing is frozen.

| model | budget | alerts | precision (reported) | precision (truth scam or fraud) | genuine alerted per reported payment caught | genuine alerted per scam case caught | scam cases caught |
|---|---|---|---|---|---|---|---|
| logistic regression | 0.1% | 6,436 | 6.2% | 20.0% | 13.0 | 7.7 | 672 of 975 |
| logistic regression | 0.5% | 32,179 | 1.7% | 5.7% | 54.8 | 36.5 | 832 of 975 |
| logistic regression | 1.0% | 64,357 | 1.0% | 3.3% | 100.0 | 71.1 | 875 of 975 |
| LightGBM | 0.1% | 6,436 | 10.3% | 35.6% | 6.2 | 4.8 | 867 of 975 |
| LightGBM | 0.5% | 32,179 | 2.2% | 7.8% | 41.2 | 31.9 | 929 of 975 |
| LightGBM | 1.0% | 64,357 | 1.1% | 4.0% | 83.6 | 65.4 | 945 of 975 |

| model | AUC (reported) | PR-AUC (reported) | AUC (truth scam) | PR-AUC (truth scam) | base rate (reported) | base rate (truth scam) |
|---|---|---|---|---|---|---|
| logistic regression | 0.9851 | 0.125 | 0.9851 | 0.327 | 0.0119% | 0.0413% |
| LightGBM | 0.9989 | 0.274 | 0.9991 | 0.820 | 0.0119% | 0.0413% |

PR-AUC means the average precision across all alert levels; it starts at the base rate for a random model, unlike AUC which starts at 0.5.

**Precision and recall at the committed budgets** (tune months; alerts = top share of all scored payments):

| model | budget | payments by | alerts | precision (reported) | precision (truth scam or fraud) | recall: reported payments | recall: scam payments | recall: scam dollars | recall: scam cases | genuine alerted per scam case caught |
|---|---|---|---|---|---|---|---|---|---|---|
| logistic regression | 0.1% | everyone | 6,436 | 6.2% | 20.0% | 52% | 48% | 52% | 69% | 7.7 |
| logistic regression | 0.1% | personal customers | 6,380 | 5.9% | 19.4% | 52% | 48% | 48% | 70% | 8.0 |
| logistic regression | 0.5% | everyone | 32,179 | 1.7% | 5.7% | 72% | 69% | 67% | 85% | 36.5 |
| logistic regression | 0.5% | personal customers | 31,841 | 1.6% | 5.5% | 73% | 69% | 65% | 85% | 38.3 |
| logistic regression | 1.0% | everyone | 64,357 | 1.0% | 3.3% | 81% | 80% | 78% | 90% | 71.1 |
| logistic regression | 1.0% | personal customers | 63,460 | 0.9% | 3.2% | 82% | 80% | 81% | 90% | 74.4 |
| LightGBM | 0.1% | everyone | 6,436 | 10.3% | 35.6% | 87% | 86% | 96% | 89% | 4.8 |
| LightGBM | 0.1% | personal customers | 6,331 | 9.8% | 34.6% | 86% | 86% | 94% | 88% | 5.1 |
| LightGBM | 0.5% | everyone | 32,179 | 2.2% | 7.8% | 94% | 95% | 99% | 95% | 31.9 |
| LightGBM | 0.5% | personal customers | 32,038 | 2.1% | 7.5% | 94% | 94% | 99% | 95% | 33.9 |
| LightGBM | 1.0% | everyone | 64,357 | 1.1% | 4.0% | 96% | 97% | 100% | 97% | 65.4 |
| LightGBM | 1.0% | personal customers | 64,158 | 1.1% | 3.9% | 96% | 97% | 99% | 97% | 69.4 |

## 5. Which features carry the signal (LightGBM retrained without each group)

| features | PR-AUC (truth scam) | precision (truth) at 0.1% | scam cases caught at 0.1% | genuine alerted per case caught at 0.5% |
|---|---|---|---|---|
| all features | 0.820 | 35.6% | 867 of 975 | 31.9 |
| no payee fan-in | 0.811 | 35.4% | 856 of 975 | 32.1 |
| no payer history count | 0.819 | 35.7% | 873 of 975 | 31.9 |
| no rail | 0.806 | 35.3% | 864 of 975 | 31.9 |
| no new-payee timing | 0.569 | 28.1% | 808 of 975 | 32.9 |
| no session signals | 0.793 | 33.8% | 807 of 975 | 33.5 |
| no fan-in and no rail | 0.803 | 35.0% | 851 of 975 | 32.4 |
