# Phase 2 step 5: money mule review

Output of `uv run python -m scamsim.mule_report --size full --months 2` (seed 20261129, 1 Dec 2026).
All figures come from the **calibrated simulation**; the three targets are approved assumptions.
"Forwarded by mules" counts every hop, so money passed along a chain of mules is counted once per hop.

```text
Money mules in 'full' (seed 20261129, 2 months)

1. Who the mules are
  new account                   37 mules,    35 received scam money; 100% young accounts
  recruited customer            22 mules,    22 received scam money; 18% young accounts
  former job-scam victim        13 mules,    13 received scam money; 8% young accounts

2. Against the targets
  OK  Share of the bank's accounts used as money mules in a year             0.002063  target 0.002 [0.001, 0.005]
  OK  Median hours a mule holds scam money before passing it on                   6.1  target 6 [1, 48]
  OK  Share of mule accounts opened within the 12 months before their first    0.5714  target 0.6 [0.4, 0.8]

3. How long mules hold scam money (hours)
  10th / 25th / 50th / 75th / 90th percentile: 1.7 / 2.9 / 6.1 / 14.7 / 25.0

4. Money flow
  In from victims at other banks: 360 payments, $813,375
  In from this bank's own scam victims: 73 payments
  Forwarded by mules: 1,389 payments, $1,097,451 (272 of them to another mule here, a chain)
```
