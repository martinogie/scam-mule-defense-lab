# Phase 3 step 6: tuning months and the frozen choice

All figures come from the **calibrated simulation** (full size, seed 20261129, 24 months).

Tune months 15-18: 6,434,528 scored payments; 719 reported within 60 days; 2,536 scam victims' payments (truth).

| model | budget | alerts | value caught: reported | scam (truth) | fraud (truth) | precision: reported | truth | alerts per reported caught | scam cases caught | genuine alerts per case |
|---|---|---|---|---|---|---|---|---|---|---|
| logistic regression | 0.1% | 6,435 | 73.3% | 31.9% | n/a | 5.3% | 14.3% | 18.8 | 552 of 966 | 10.0 |
| logistic regression | 0.5% | 32,173 | 76.5% | 36.6% | n/a | 1.5% | 4.1% | 66.7 | 710 of 966 | 43.5 |
| logistic regression | 1.0% | 64,346 | 84.3% | 42.6% | n/a | 0.8% | 2.3% | 119.8 | 766 of 966 | 82.1 |
| LightGBM | 0.1% | 6,435 | 97.2% | 86.0% | n/a | 9.4% | 29.9% | 10.6 | 798 of 966 | 5.6 |
| LightGBM | 0.5% | 32,173 | 98.6% | 95.6% | n/a | 2.1% | 6.9% | 47.8 | 900 of 966 | 33.1 |
| LightGBM | 1.0% | 64,346 | 99.5% | 98.4% | n/a | 1.1% | 3.6% | 92.3 | 933 of 966 | 66.2 |

| model | AUC (reported) | PR-AUC (reported) | AUC (truth scam) | PR-AUC (truth scam) |
|---|---|---|---|---|
| logistic regression | 0.9808 | 0.098 | 0.9579 | 0.198 |
| LightGBM | 0.9988 | 0.304 | 0.9973 | 0.671 |

**Precision and recall at the committed budgets** (tune months 15-18; alerts = top share of all scored payments):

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

**Chosen by the rule: LightGBM** (higher bank-visible value detection at the 0.5% budget: logistic 76.5%, LightGBM 98.6%).
Calibrated on the tune months (isotonic). Frozen: model sha256 226c76c8b8cd, calibrated sha256 109a91712282, baseline sha256 7fb177e24356.
