# Phase 3: why is the AUC so high? (training and tuning months only)

Months 1-18 only; the test months 19-24 were not read. All figures come from the **calibrated simulation**
(full size, seed 20261129). This is truth-side analysis; nothing here feeds the model.

## 1. The new-payee signal

**By payment number within a scam case** (scam victims' scored payments, months 1-18):

| payment number | payments | payee added in last 24 h | first payment to that payee | labelled (reported within 60 days, of mature) |
|---|---|---|---|---|
| 1st | 3,747 | 89% | 100% | 38% |
| 2nd | 2,359 | 57% | 5% | 30% |
| 3rd | 1,465 | 49% | 10% | 23% |
| 4th or later | 3,070 | 30% | 21% | 11% |

**By scam type:**

| scam type | payments | per case | payee added in last 24 h | labelled (of mature) |
|---|---|---|---|---|
| investment | 4,658 | 5.9 | 36% | 11% |
| romance | 980 | 4.6 | 43% | 12% |
| impersonation_government | 847 | 2.3 | 87% | 47% |
| impersonation_bank | 564 | 1.9 | 93% | 46% |
| impersonation_business | 951 | 1.8 | 91% | 47% |
| tech_support | 961 | 2.0 | 73% | 34% |
| job | 428 | 1.8 | 79% | 49% |
| purchase_non_delivery | 846 | 1.4 | 96% | 51% |
| invoice_redirection_bec | 406 | 1.8 | 62% | 33% |

**What the bank-visible labels are** (mature labelled payments, months 1-18):

| truth | labelled payments | payee added in last 24 h |
|---|---|---|
| scam victims | 2,829 (98%) | 78% |
| unauthorised fraud (account takeover) | 47 (2%) | 100% |

Within the 1,554 scam cases with at least one labelled payment, 86% of their mature scored payments are labelled (a report names every payment made before it; payments after the report, or reported after 60 days, are not).

## 2. Payee fan-in

**Earlier distinct payers of the payee** (`payee_distinct_payers`; payments into the payee from anyone, before this one):

| payments to | payments | median | none | 2 or fewer | 10 or more |
|---|---|---|---|---|---|
| scam payees (all scam victims' payments) | 10,641 | 1 | 20% | 74% | 3% |
| scam payees, victim's first payment to them | 4,671 | 1 | 46% | 82% | 2% |
| genuine first payments to a payee (25% sample), all | 1,669,244 | 123 | 10% | 25% | 68% |
| genuine first payments: person at another bank (friends, family, sellers) | 413,117 | 1 | 33% | 77% | 6% |
| genuine first payments: another customer here (friends, landlords, sellers) | 120,998 | 2 | 18% | 66% | 11% |
| genuine first payments: small business here | 130,617 | 26 | 2% | 6% | 81% |
| genuine first payments: business elsewhere (title companies, dealers, suppliers) | 581,604 | 231 | 0% | 1% | 98% |
| genuine first payments: biller | 420,492 | 1682 | 0% | 0% | 100% |
| genuine first payments: government | 2,416 | 5032 | 0% | 0% | 100% |

## 3. Rail mix

**Rail mix by size: scam payments against genuine first payments to a payee** (share of payments in each row):

| size | who | payments | ACH | WIRE | CHECK | P2P | RTP | FEDNOW |
|---|---|---|---|---|---|---|---|---|
| under $500 | scam | 6,005 | 12% | 9% | 0% | 44% | 33% | 1% |
| under $500 | genuine new payee | 934,835 | 13% | 0% | 31% | 52% | 3% | 1% |
| $500-2,000 | scam | 2,121 | 21% | 9% | 0% | 36% | 33% | 1% |
| $500-2,000 | genuine new payee | 323,948 | 17% | 0% | 64% | 8% | 8% | 2% |
| $2,000-10,000 | scam | 1,484 | 19% | 29% | 0% | 19% | 31% | 1% |
| $2,000-10,000 | genuine new payee | 348,097 | 12% | 1% | 73% | 1% | 10% | 3% |
| $10,000+ | scam | 1,031 | 28% | 37% | 0% | 11% | 23% | 1% |
| $10,000+ | genuine new payee | 62,364 | 16% | 5% | 63% | 0% | 12% | 4% |

## 4. Precision at the committed budgets, and PR-AUC

Tune months 15-18 (6,434,528 scored payments; 719 reported within 60 days among the mature ones; 2,536 scam victims' payments in 966 cases). Not a model choice: nothing is frozen.

| model | budget | alerts | precision (reported) | precision (truth scam or fraud) | genuine alerted per reported payment caught | genuine alerted per scam case caught | scam cases caught |
|---|---|---|---|---|---|---|---|
| logistic regression | 0.1% | 6,435 | 5.3% | 14.3% | 16.1 | 10.0 | 552 of 966 |
| logistic regression | 0.5% | 32,173 | 1.5% | 4.1% | 64.0 | 43.5 | 710 of 966 |
| logistic regression | 1.0% | 64,346 | 0.8% | 2.3% | 117.1 | 82.1 | 766 of 966 |
| LightGBM | 0.1% | 6,435 | 9.4% | 29.9% | 7.3 | 5.6 | 798 of 966 |
| LightGBM | 0.5% | 32,173 | 2.1% | 6.9% | 44.3 | 33.1 | 900 of 966 |
| LightGBM | 1.0% | 64,346 | 1.1% | 3.6% | 88.6 | 66.2 | 933 of 966 |

| model | AUC (reported) | PR-AUC (reported) | AUC (truth scam) | PR-AUC (truth scam) | base rate (reported) | base rate (truth scam) |
|---|---|---|---|---|---|---|
| logistic regression | 0.9808 | 0.098 | 0.9579 | 0.198 | 0.0112% | 0.0394% |
| LightGBM | 0.9988 | 0.304 | 0.9973 | 0.671 | 0.0112% | 0.0394% |

PR-AUC means the average precision across all alert levels; it starts at the base rate for a random model, unlike AUC which starts at 0.5.

**Precision and recall at the committed budgets** (tune months; alerts = top share of all scored payments):

| model | budget | payments by | alerts | precision (reported) | precision (truth scam or fraud) | recall: reported payments | recall: scam payments | recall: scam dollars | recall: scam cases | genuine alerted per scam case caught |
|---|---|---|---|---|---|---|---|---|---|---|
| logistic regression | 0.1% | everyone | 6,435 | 5.3% | 14.3% | 48% | 36% | 32% | 57% | 10.0 |
| logistic regression | 0.1% | personal customers | 5,531 | 5.9% | 15.9% | 49% | 37% | 34% | 58% | 8.9 |
| logistic regression | 0.5% | everyone | 32,173 | 1.5% | 4.1% | 67% | 51% | 37% | 73% | 43.5 |
| logistic regression | 0.5% | personal customers | 27,299 | 1.7% | 4.6% | 69% | 52% | 38% | 75% | 38.8 |
| logistic regression | 1.0% | everyone | 64,346 | 0.8% | 2.3% | 75% | 57% | 43% | 79% | 82.1 |
| logistic regression | 1.0% | personal customers | 52,033 | 1.0% | 2.7% | 76% | 57% | 40% | 79% | 70.7 |
| LightGBM | 0.1% | everyone | 6,435 | 9.4% | 29.9% | 84% | 76% | 86% | 83% | 5.6 |
| LightGBM | 0.1% | personal customers | 6,294 | 8.9% | 28.7% | 84% | 75% | 81% | 82% | 6.0 |
| LightGBM | 0.5% | everyone | 32,173 | 2.1% | 6.9% | 94% | 88% | 96% | 93% | 33.1 |
| LightGBM | 0.5% | personal customers | 31,916 | 2.0% | 6.6% | 93% | 87% | 94% | 93% | 35.5 |
| LightGBM | 1.0% | everyone | 64,346 | 1.1% | 3.6% | 97% | 92% | 98% | 97% | 66.2 |
| LightGBM | 1.0% | personal customers | 63,865 | 1.0% | 3.5% | 97% | 92% | 98% | 96% | 70.8 |

## 5. Which features carry the signal (LightGBM retrained without each group)

| features | PR-AUC (truth scam) | precision (truth) at 0.1% | scam cases caught at 0.1% | genuine alerted per case caught at 0.5% |
|---|---|---|---|---|
| all features | 0.671 | 29.9% | 798 of 966 | 33.1 |
| no payee fan-in | 0.598 | 28.1% | 766 of 966 | 33.6 |
| no payer history count | 0.678 | 30.2% | 809 of 966 | 32.6 |
| no rail | 0.652 | 29.3% | 791 of 966 | 33.4 |
| no new-payee timing | 0.529 | 25.2% | 769 of 966 | 34.0 |
| no session signals | 0.628 | 28.0% | 742 of 966 | 35.2 |
| no fan-in and no rail | 0.613 | 28.4% | 766 of 966 | 34.0 |
