# Phase 3: is the new-payee timing realistic? (training and tuning months only)

`uv run python -m models.scam.payee_timing --features data/features/full-seed20261129-24m-timing`. Months 1-18 only; the test months 19-24 were not read. All figures come from the **calibrated simulation** (full size, seed 20261129). Truth-side analysis; nothing here feeds the model. Genuine = personal customers' payments that are not scams, fraud or mule forwards.

## 1. Payments to a payee added in the last 24 hours (all scored payments)

| payments | count | payee added in the last 24 h |
|---|---|---|
| genuine (personal customers) | 21,677,901 | 6% |
| genuine (personal customers), $1,000+ | 2,952,136 | 7% |
| scam victims | 10,641 | 59% |
| scam victims, $1,000+ | 3,363 | 44% |

## 2. Payee added -> first payment to that payee

Gap from the latest time the customer added the payee to the payment (capped at 30 days). "Never added" = paid without adding the payee first (e.g. a check, or a payee set up before the run started).

| first payments | count | payee never added (paid directly) | under 15 minutes | 15 minutes - 1 hour | 1 - 24 hours | 1 - 7 days | 7 days or more | added more than 24 h before |
|---|---|---|---|---|---|---|---|---|
| genuine (personal customers) | 4,322,242 | 39% | 14% | 8% | 6% | 5% | 27% | 33% |
| genuine (personal customers), $1,000+ | 493,621 | 20% | 17% | 4% | 20% | 19% | 20% | 39% |
| scam victims | 4,671 | 4% | 62% | 15% | 11% | 6% | 2% | 8% |
| scam victims, $1,000+ | 1,283 | 5% | 55% | 17% | 11% | 10% | 2% | 12% |

**Genuine first payments by payee** (personal customers):

| first payments | count | payee never added (paid directly) | under 15 minutes | 15 minutes - 1 hour | 1 - 24 hours | 1 - 7 days | 7 days or more | added more than 24 h before |
|---|---|---|---|---|---|---|---|---|
| genuine: person at another bank | 1,574,705 | 0% | 24% | 7% | 15% | 13% | 40% | 53% |
| genuine: person at another bank, $1,000+ | 301,565 | 0% | 21% | 6% | 23% | 22% | 28% | 50% |
| genuine: another customer here | 458,596 | 0% | 11% | 12% | 0% | 0% | 76% | 76% |
| genuine: another customer here, $1,000+ | 3,006 | 0% | 1% | 1% | 0% | 0% | 98% | 98% |
| genuine: small business here | 513,682 | 0% | 30% | 32% | 0% | 0% | 38% | 38% |
| genuine: small business here, $1,000+ | 345 | 0% | 29% | 32% | 0% | 0% | 39% | 39% |
| genuine: business elsewhere | 97,093 | 0% | 24% | 5% | 30% | 29% | 11% | 41% |
| genuine: business elsewhere, $1,000+ | 88,936 | 0% | 23% | 5% | 31% | 30% | 11% | 41% |
| genuine: biller | 1,678,166 | 100% | 0% | 0% | 0% | 0% | 0% | 0% |
| genuine: biller, $1,000+ | 99,769 | 100% | 0% | 0% | 0% | 0% | 0% | 0% |

**Scam first payments by scam type:**

| first payments | count | payee never added (paid directly) | under 15 minutes | 15 minutes - 1 hour | 1 - 24 hours | 1 - 7 days | 7 days or more | added more than 24 h before |
|---|---|---|---|---|---|---|---|---|
| scam: impersonation_bank | 319 | 9% | 65% | 22% | 3% | 2% | 0% | 2% |
| scam: impersonation_government | 367 | 11% | 59% | 15% | 14% | 1% | 0% | 1% |
| scam: impersonation_business | 530 | 9% | 60% | 15% | 11% | 5% | 0% | 5% |
| scam: tech_support | 503 | 1% | 70% | 17% | 10% | 2% | 0% | 2% |
| scam: purchase_non_delivery | 596 | 0% | 66% | 14% | 13% | 6% | 0% | 6% |
| scam: job | 233 | 3% | 60% | 15% | 10% | 13% | 0% | 13% |
| scam: invoice_redirection_bec | 238 | 2% | 53% | 15% | 13% | 15% | 3% | 18% |
| scam: investment | 1,541 | 2% | 59% | 14% | 12% | 8% | 5% | 14% |
| scam: romance | 344 | 1% | 65% | 15% | 10% | 6% | 3% | 9% |

**First payments by rail** (genuine = personal customers):

| first payments | count | payee never added (paid directly) | under 15 minutes | 15 minutes - 1 hour | 1 - 24 hours | 1 - 7 days | 7 days or more | added more than 24 h before |
|---|---|---|---|---|---|---|---|---|
| rail: genuine, P2P | 2,077,254 | 0% | 24% | 15% | 7% | 5% | 49% | 55% |
| rail: genuine, RTP | 163,441 | 0% | 31% | 8% | 15% | 12% | 35% | 46% |
| rail: scam, RTP | 1,450 | 5% | 60% | 17% | 11% | 5% | 2% | 7% |
| rail: genuine, FEDNOW | 53,028 | 0% | 24% | 8% | 11% | 9% | 49% | 57% |
| rail: genuine, ACH | 757,373 | 67% | 4% | 1% | 9% | 9% | 9% | 18% |
| rail: genuine, WIRE | 25,450 | 0% | 15% | 4% | 33% | 36% | 12% | 48% |
| rail: scam, WIRE | 534 | 4% | 66% | 9% | 9% | 9% | 2% | 12% |
| rail: scam, P2P | 1,892 | 3% | 63% | 16% | 11% | 6% | 1% | 7% |
| rail: scam, FEDNOW | 65 | 11% | 71% | 15% | 3% | 0% | 0% | 0% |
| rail: genuine, CHECK | 1,245,696 | 94% | 1% | 0% | 2% | 2% | 1% | 3% |
| rail: scam, ACH | 730 | 2% | 57% | 13% | 14% | 9% | 5% | 14% |
