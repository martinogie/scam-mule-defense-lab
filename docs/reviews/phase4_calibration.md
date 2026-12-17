# Phase 4 preparation: probability calibration on the tune months

All figures come from the **calibrated simulation** (full size, seed 20261129, 24 months).

Tune months 15-18: 6,434,528 scored payments, 719 reported within 60 days. The test months 19-24 were not read; the frozen Phase 3 files are unchanged (hashes checked).

**Reliability, before and after** (each new method is fitted on three tune months and shown on the fourth, so these are payments it did not see; bands are set by the frozen calibration):

| band (by the frozen calibration) | payments | frozen (Phase 3): mean predicted | isotonic (held out): mean predicted | Platt (held out): mean predicted | share reported |
|---|---|---|---|---|---|
| 0-0.001 | 6,392,330 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| 0.001-0.01 | 36,309 | 0.0024 | 0.0023 | 0.0029 | 0.0023 |
| 0.01-0.05 | 3,257 | 0.0181 | 0.0180 | 0.0164 | 0.0178 |
| 0.05-0.2 | 1,000 | 0.0649 | 0.0744 | 0.0430 | 0.0740 |
| 0.2-0.5 | 1,336 | 0.2265 | 0.2551 | 0.2118 | 0.2612 |
| 0.5-1 | 296 | 0.9941 | 0.4441 | 0.7326 | 0.4122 |

**Log loss** (lower is better): frozen calibration 0.00076; held out: isotonic 0.00038, Platt 0.00040.

**Chosen: isotonic** (lower held-out log loss, the rule set before fitting). Refitted on all four tune months and saved as phase4_calibrated.joblib (sha256 3f2af06e981a).

The probability is the chance the payment is reported as a scam or unauthorised fraud within 60 days. Unreported scams are not counted, so the true scam probability is higher.
