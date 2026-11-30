# Scam-type classifier: results on Martins' labels

Run 2026-11-30 03:33 UTC. Labels: 200 hand-labelled CFPB stories (150 sure, 50 unsure); 50 for tuning, 150 for this one final test. Overall accuracy comes only from the 38 random test stories, the only ones that look like the data as a whole; the 112 balanced ones cover every scam type for the per-type scores.

Model: TF-IDF + logistic regression, trained on 44,642 stories the keyword rules could label (templates counted once, the 200 labelled stories left out, at most 10,000 per type). Regularisation C = 0.3 (picked on the tuning labels: {'0.3': 0.36, '1.0': 0.3, '3.0': 0.32}).

## Accuracy

| | Keyword rules | Text model |
|---|---|---|
| **Overall (38 random test stories)** | 42% (16/38; 95% range 28%-58%) | 53% (20/38; 95% range 37%-68%) |
| Random test, sure labels | 48% (13/27; 95% range 31%-66%) | 56% (15/27; 95% range 37%-72%) |
| Random test, unsure labels | 27% (3/11; 95% range 10%-57%) | 45% (5/11; 95% range 21%-72%) |
| All 150 test stories (balanced; not representative) | 30% (45/150; 95% range 23%-38%) | 37% (55/150; 95% range 29%-45%) |
| All test, sure labels | 32% (36/112; 95% range 24%-41%) | 38% (43/112; 95% range 30%-48%) |
| All test, unsure labels | 24% (9/38; 95% range 13%-39%) | 32% (12/38; 95% range 19%-47%) |
| Share of test stories given a type (not "unknown") | 83% | 100% |

## Per scam type (all 150 test stories)

| Scam type | Stories | Rules precision | Rules recall | Model precision | Model recall |
|---|---|---|---|---|---|
| `impersonation_bank` | 1 | 0.00 | 0.00 | 0.11 | 1.00 |
| `impersonation_business` | 4 | 0.20 | 0.50 | 0.20 | 0.50 |
| `impersonation_government` | 6 | 0.50 | 0.83 | 0.33 | 0.33 |
| `investment` | 5 | 0.27 | 0.60 | 0.21 | 0.60 |
| `invoice_redirection_bec` | 2 | 0.25 | 1.00 | 0.17 | 1.00 |
| `job` | 1 | 0.00 | 0.00 | 0.00 | 0.00 |
| `not_a_scam` | 72 | 0.86 | 0.17 | 0.95 | 0.29 |
| `other_scam` | 9 | 0.27 | 0.33 | 0.20 | 0.44 |
| `purchase_non_delivery` | 10 | 0.22 | 0.20 | 0.07 | 0.10 |
| `romance` | 4 | 0.50 | 1.00 | 0.75 | 0.75 |
| `tech_support` | 0 | 0.00 | 0.00 | 0.00 | 0.00 |
| `unauthorised_fraud` | 36 | 0.71 | 0.33 | 0.70 | 0.44 |

## Mule recruitment flag (keyword rules, test stories)

Labelled yes: 4; flagged by the rules: 0; correct flags: 0; precision None; recall 0.0.

## Model confusion table (all 150 test stories: rows = Martins' label, columns = model)

| label \ model | `impersonation_bank` | `impersonation_business` | `impersonation_government` | `investment` | `invoice_redirection_bec` | `job` | `not_a_scam` | `other_scam` | `purchase_non_delivery` | `romance` | `tech_support` | `unauthorised_fraud` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `impersonation_bank` | 1 |  |  |  |  |  |  |  |  |  |  |  |
| `impersonation_business` |  | 2 |  |  |  |  |  |  |  |  | 2 |  |
| `impersonation_government` | 1 |  | 2 |  | 1 |  |  | 1 |  |  |  | 1 |
| `investment` |  |  | 2 | 3 |  |  |  |  |  |  |  |  |
| `invoice_redirection_bec` |  |  |  |  | 2 |  |  |  |  |  |  |  |
| `job` |  |  |  |  |  |  |  | 1 |  |  |  |  |
| `not_a_scam` | 1 | 2 | 1 | 10 | 6 | 8 | 21 | 6 | 8 | 1 | 3 | 5 |
| `other_scam` | 1 |  | 1 |  | 1 |  |  | 4 | 1 |  |  | 1 |
| `purchase_non_delivery` |  | 2 |  |  | 2 |  | 1 | 4 | 1 |  |  |  |
| `romance` |  |  |  |  |  |  |  | 1 |  | 3 |  |  |
| `unauthorised_fraud` | 5 | 4 |  | 1 |  | 1 |  | 3 | 5 |  | 1 | 16 |

Limits: 150 test labels from one labeller; CFPB stories are complaints, not all scams (ADR 0005). The ranges above show how uncertain small counts are.
