# Phase 3: why is the AUC so high? (training and tuning months only)

Months 1-18 only; the test months 19-24 were not read. All figures come from the **calibrated simulation**
(full size, seed 20261129). This is truth-side analysis; nothing here feeds the model.

## 1. The new-payee signal

**By payment number within a scam case** (scam victims' scored payments, months 1-18):

| payment number | payments | payee added in last 24 h | first payment to that payee | labelled (reported within 60 days, of mature) |
|---|---|---|---|---|
| 1st | 3,734 | 91% | 100% | 38% |
| 2nd | 2,421 | 58% | 6% | 31% |
| 3rd | 1,563 | 48% | 9% | 25% |
| 4th or later | 3,400 | 33% | 22% | 17% |

**By scam type:**

| scam type | payments | per case | payee added in last 24 h | labelled (of mature) |
|---|---|---|---|---|
| investment | 5,057 | 6.4 | 37% | 13% |
| romance | 1,031 | 4.7 | 43% | 13% |
| impersonation_government | 863 | 2.4 | 85% | 49% |
| impersonation_bank | 578 | 1.8 | 93% | 46% |
| impersonation_business | 1,014 | 1.9 | 91% | 50% |
| tech_support | 892 | 2.0 | 78% | 45% |
| job | 453 | 2.0 | 82% | 51% |
| purchase_non_delivery | 842 | 1.4 | 96% | 44% |
| invoice_redirection_bec | 388 | 1.8 | 67% | 46% |

**What the bank-visible labels are** (mature labelled payments, months 1-18):

| truth | labelled payments | payee added in last 24 h |
|---|---|---|
| scam victims | 3,157 (99%) | 76% |
| unauthorised fraud (account takeover) | 47 (1%) | 100% |

Within the 1,594 scam cases with at least one labelled payment, 82% of their mature scored payments are labelled (a report names every payment made before it; payments after the report, or reported after 60 days, are not).

## 2. Payee fan-in

**Earlier distinct payers of the payee** (`payee_distinct_payers`; payments into the payee from anyone, before this one):

| payments to | payments | median | none | 2 or fewer | 10 or more |
|---|---|---|---|---|---|
| scam payees (all scam victims' payments) | 11,118 | 1 | 20% | 74% | 2% |
| scam payees, victim's first payment to them | 4,748 | 1 | 47% | 82% | 2% |
| genuine first payments to a payee (25% sample), all | 1,723,666 | 89 | 2% | 7% | 84% |
| genuine first payments: person at another bank (friends, family, sellers) | 439,598 | 17 | 3% | 9% | 72% |
| genuine first payments: another customer here (friends, landlords, sellers) | 121,130 | 2 | 18% | 66% | 11% |
| genuine first payments: small business here | 183,997 | 37 | 1% | 4% | 86% |
| genuine first payments: business elsewhere (title companies, dealers, suppliers) | 556,070 | 222 | 0% | 1% | 98% |
| genuine first payments: biller | 420,369 | 1681 | 0% | 0% | 100% |
| genuine first payments: government | 2,502 | 4936 | 0% | 0% | 100% |

## 3. Rail mix

**Rail mix by size: scam payments against genuine first payments to a payee** (share of payments in each row):

| size | who | payments | ACH | WIRE | CHECK | P2P | RTP | FEDNOW |
|---|---|---|---|---|---|---|---|---|
| under $500 | scam | 6,278 | 12% | 23% | 0% | 38% | 27% | 1% |
| under $500 | genuine new payee | 1,086,161 | 10% | 0% | 27% | 62% | 1% | 0% |
| $500-2,000 | scam | 2,218 | 17% | 26% | 0% | 29% | 27% | 2% |
| $500-2,000 | genuine new payee | 278,583 | 14% | 0% | 73% | 4% | 6% | 2% |
| $2,000-10,000 | scam | 1,590 | 19% | 28% | 0% | 24% | 27% | 1% |
| $2,000-10,000 | genuine new payee | 303,568 | 8% | 0% | 79% | 0% | 10% | 3% |
| $10,000+ | scam | 1,032 | 26% | 32% | 0% | 18% | 23% | 1% |
| $10,000+ | genuine new payee | 55,354 | 14% | 3% | 67% | 0% | 12% | 4% |

## 4. Precision at the committed budgets, and PR-AUC

Tune months 15-18 (6,434,192 scored payments; 779 reported within 60 days among the mature ones; 2,646 scam victims' payments in 965 cases). Not a model choice: nothing is frozen.

| model | budget | alerts | precision (reported) | precision (truth scam or fraud) | genuine alerted per reported payment caught | genuine alerted per scam case caught | scam cases caught |
|---|---|---|---|---|---|---|---|
| logistic regression | 0.1% | 6,435 | 10.4% | 34.3% | 6.3 | 4.8 | 877 of 965 |
| logistic regression | 0.5% | 32,171 | 2.3% | 7.6% | 40.8 | 32.1 | 926 of 965 |
| logistic regression | 1.0% | 64,342 | 1.2% | 3.9% | 82.3 | 65.6 | 942 of 965 |
| LightGBM | 0.1% | 6,435 | 11.9% | 39.8% | 5.0 | 4.0 | 957 of 965 |
| LightGBM | 0.5% | 32,171 | 2.4% | 8.0% | 38.1 | 30.6 | 959 of 965 |
| LightGBM | 1.0% | 64,342 | 1.2% | 4.0% | 79.4 | 63.9 | 962 of 965 |

| model | AUC (reported) | PR-AUC (reported) | AUC (truth scam) | PR-AUC (truth scam) | base rate (reported) | base rate (truth scam) |
|---|---|---|---|---|---|---|
| logistic regression | 0.9977 | 0.310 | 0.9962 | 0.773 | 0.0121% | 0.0411% |
| LightGBM | 0.9957 | 0.354 | 0.9892 | 0.950 | 0.0121% | 0.0411% |

PR-AUC means the average precision across all alert levels; it starts at the base rate for a random model, unlike AUC which starts at 0.5.

## 5. Which features carry the signal (LightGBM retrained without each group)

| features | PR-AUC (truth scam) | precision (truth) at 0.1% | scam cases caught at 0.1% | genuine alerted per case caught at 0.5% |
|---|---|---|---|---|
| all features | 0.950 | 39.8% | 957 of 965 | 30.6 |
| no payee fan-in | 0.828 | 37.9% | 889 of 965 | 31.6 |
| no payer history count | 0.826 | 36.8% | 895 of 965 | 32.5 |
| no rail | 0.984 | 40.7% | 962 of 965 | 30.5 |
| no new-payee timing | 0.963 | 40.9% | 964 of 965 | 30.0 |
| no session signals | 0.972 | 40.7% | 962 of 965 | 30.4 |
| no fan-in and no rail | 0.759 | 34.9% | 844 of 965 | 32.4 |
