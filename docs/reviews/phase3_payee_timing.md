# Phase 3: is the new-payee timing realistic? (training and tuning months only)

`uv run python -m models.scam.payee_timing --features data/features/full-seed20261129-24m-correction`. Months 1-18 only; the test months 19-24 were not read. All figures come from the **calibrated simulation** (full size, seed 20261129). Truth-side analysis; nothing here feeds the model. Genuine = personal customers' payments that are not scams, fraud or mule forwards.

## 1. Payments to a payee added in the last 24 hours (all scored payments)

| payments | count | payee added in the last 24 h |
|---|---|---|
| genuine (personal customers) | 21,675,936 | 4% |
| genuine (personal customers), $1,000+ | 2,950,629 | 8% |
| scam victims | 10,734 | 60% |
| scam victims, $1,000+ | 3,417 | 45% |

## 2. Payee added -> first payment to that payee

Gap from the latest time the customer added the payee to the payment (capped at 30 days). "Never added" = paid without adding the payee first (e.g. a check, or a payee set up before the run started).

| first payments | count | payee never added (paid directly) | under 15 minutes | 15 minutes - 1 hour | 1 - 24 hours | 1 - 7 days | 7 days or more | added more than 24 h before |
|---|---|---|---|---|---|---|---|---|
| genuine (personal customers) | 4,539,531 | 76% | 10% | 2% | 7% | 5% | 0% | 5% |
| genuine (personal customers), $1,000+ | 493,746 | 34% | 19% | 4% | 23% | 19% | 0% | 19% |
| scam victims | 4,679 | 3% | 64% | 15% | 12% | 6% | 0% | 6% |
| scam victims, $1,000+ | 1,291 | 4% | 59% | 16% | 11% | 9% | 0% | 9% |

**Genuine first payments by payee** (personal customers):

| first payments | count | payee never added (paid directly) | under 15 minutes | 15 minutes - 1 hour | 1 - 24 hours | 1 - 7 days | 7 days or more | added more than 24 h before |
|---|---|---|---|---|---|---|---|---|
| genuine: person at another bank | 1,578,039 | 38% | 27% | 6% | 17% | 13% | 0% | 13% |
| genuine: person at another bank, $1,000+ | 301,524 | 22% | 24% | 5% | 27% | 23% | 0% | 23% |
| genuine: another customer here | 458,501 | 100% | 0% | 0% | 0% | 0% | 0% | 0% |
| genuine: another customer here, $1,000+ | 3,009 | 100% | 0% | 0% | 0% | 0% | 0% | 0% |
| genuine: small business here | 727,920 | 100% | 0% | 0% | 0% | 0% | 0% | 0% |
| genuine: small business here, $1,000+ | 513 | 100% | 0% | 0% | 0% | 0% | 0% | 0% |
| genuine: business elsewhere | 97,497 | 0% | 29% | 6% | 35% | 30% | 0% | 30% |
| genuine: business elsewhere, $1,000+ | 89,109 | 0% | 27% | 6% | 35% | 31% | 0% | 31% |
| genuine: biller | 1,677,574 | 100% | 0% | 0% | 0% | 0% | 0% | 0% |
| genuine: biller, $1,000+ | 99,591 | 100% | 0% | 0% | 0% | 0% | 0% | 0% |

**Scam first payments by scam type:**

| first payments | count | payee never added (paid directly) | under 15 minutes | 15 minutes - 1 hour | 1 - 24 hours | 1 - 7 days | 7 days or more | added more than 24 h before |
|---|---|---|---|---|---|---|---|---|
| scam: impersonation_bank | 323 | 9% | 66% | 21% | 4% | 1% | 0% | 1% |
| scam: impersonation_government | 362 | 12% | 62% | 12% | 14% | 1% | 0% | 1% |
| scam: impersonation_business | 531 | 6% | 64% | 12% | 13% | 4% | 0% | 4% |
| scam: tech_support | 494 | 1% | 72% | 15% | 11% | 1% | 0% | 1% |
| scam: purchase_non_delivery | 633 | 0% | 66% | 15% | 14% | 6% | 0% | 6% |
| scam: investment | 1,560 | 2% | 62% | 14% | 12% | 10% | 0% | 10% |
| scam: job | 233 | 1% | 68% | 12% | 10% | 8% | 0% | 8% |
| scam: invoice_redirection_bec | 218 | 1% | 58% | 16% | 11% | 14% | 0% | 14% |
| scam: romance | 325 | 1% | 63% | 18% | 10% | 9% | 0% | 9% |

**First payments by rail** (genuine = personal customers):

| first payments | count | payee never added (paid directly) | under 15 minutes | 15 minutes - 1 hour | 1 - 24 hours | 1 - 7 days | 7 days or more | added more than 24 h before |
|---|---|---|---|---|---|---|---|---|
| rail: genuine, P2P | 2,292,820 | 72% | 14% | 3% | 6% | 4% | 0% | 4% |
| rail: genuine, RTP | 163,786 | 31% | 35% | 8% | 16% | 11% | 0% | 11% |
| rail: scam, RTP | 1,451 | 6% | 63% | 14% | 11% | 6% | 0% | 6% |
| rail: genuine, FEDNOW | 53,768 | 48% | 27% | 6% | 12% | 8% | 0% | 8% |
| rail: genuine, ACH | 758,259 | 74% | 5% | 1% | 11% | 10% | 0% | 10% |
| rail: genuine, WIRE | 25,630 | 0% | 18% | 5% | 39% | 38% | 0% | 38% |
| rail: scam, P2P | 1,909 | 2% | 64% | 16% | 13% | 6% | 0% | 6% |
| rail: genuine, CHECK | 1,245,268 | 94% | 1% | 0% | 2% | 2% | 0% | 2% |
| rail: scam, FEDNOW | 55 | 9% | 65% | 22% | 4% | 0% | 0% | 0% |
| rail: scam, WIRE | 557 | 2% | 69% | 12% | 9% | 7% | 0% | 7% |
| rail: scam, ACH | 707 | 2% | 65% | 14% | 10% | 9% | 0% | 9% |
