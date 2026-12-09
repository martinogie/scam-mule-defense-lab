# Phase 2 correction checks

`uv run python -m scamsim.correction_checks --size full --months 12`: 200,000 customers, seed 20261129. All figures come from the **calibrated simulation**.

## 1. Victims vs non-victims before the scam

Each victim's 30 days before the scam block vs never-victimised customers of the same age band and channel in the same 30 days (ratio of the victim's value to the peers' average; 1.00 = the same).

| measure | victims | average ratio | 95% interval | digital | branch |
|---|---|---|---|---|---|
| payments (all) | 2,672 | 1.00 | 0.98 - 1.01 | 0.99 | 1.01 |
| payments (not card) | 2,672 | 1.00 | 0.99 - 1.02 | 1.00 | 1.01 |
| dollars sent | 2,672 | 0.97 | 0.94 - 1.00 | 0.97 | 0.97 |
| distinct payees (not card) | 2,672 | 1.00 | 0.99 - 1.02 | 1.00 | 1.01 |

By scam type (average ratio):

| scam type | victims | payments (all) | payments (not card) | dollars sent | distinct payees (not card) |
|---|---|---|---|---|---|
| investment | 524 | 0.99 | 1.00 | 0.99 | 0.99 |
| romance | 141 | 0.98 | 0.98 | 1.00 | 0.99 |
| impersonation_government | 225 | 0.99 | 1.00 | 1.00 | 1.02 |
| impersonation_bank | 212 | 1.00 | 1.03 | 1.00 | 1.03 |
| impersonation_business | 427 | 1.00 | 1.01 | 0.93 | 1.03 |
| tech_support | 314 | 1.01 | 1.02 | 0.92 | 1.00 |
| job | 161 | 1.03 | 1.04 | 0.99 | 1.02 |
| purchase_non_delivery | 668 | 0.99 | 0.98 | 0.96 | 0.99 |

Age bands: 18-29, 30-39, 40-49, 50-59, 60-69, 70-79, 80+; channel = digital or branch (scamsim.population).

## 2. Escalation within a case

Victims' planned payments, cases with 3 or more (after any test payment):

| scam type | cases | later payment bigger | the same | smaller | gaps of 7+ days |
|---|---|---|---|---|---|
| investment | 422 | 59% | 20% | 22% | 72% |
| romance | 60 | 50% | 23% | 27% | 81% |
| impersonation_government | 85 | 32% | 17% | 51% | 0% |
| tech_support | 111 | 51% | 17% | 32% | 65% |

## 3. Scam rails by size

Victims' planned non-card payments, rail mix by size:

| size | payments | ACH | WIRE | P2P | RTP | FEDNOW |
|---|---|---|---|---|---|---|
| under $500 | 3,132 | 11% | 2% | 48% | 38% | 1% |
| $500-2,000 | 1,402 | 19% | 6% | 39% | 34% | 1% |
| $2,000-10,000 | 991 | 17% | 29% | 16% | 36% | 2% |
| $10,000+ | 1,021 | 20% | 42% | 8% | 29% | 1% |
