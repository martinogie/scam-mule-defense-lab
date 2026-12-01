# Phase 2 step 5: money mule review

Output of `uv run python -m scamsim.mule_report --size full --months 2` (seed 20261129, 1 Dec 2026).
All figures come from the **calibrated simulation**; the three targets are approved assumptions.
"Forwarded by mules" counts every hop, so money passed along a chain of mules is counted once per hop.
Shared identifiers leave out phone-carrier addresses, which many strangers share.

```text
Money mules in 'full' (seed 20261129, 2 months)

1. Who the mules are
  new account                   37 mules,    35 received scam money; 100% young accounts
  recruited customer            22 mules,    21 received scam money; 18% young accounts
  former job-scam victim        13 mules,    13 received scam money; 8% young accounts

2. Against the targets
  OK  Share of the bank's accounts used as money mules in a year             0.002034  target 0.002 [0.001, 0.005]
  OK  Median hours a mule holds scam money before passing it on                 6.022  target 6 [1, 48]
  OK  Share of mule accounts opened within the 12 months before their first    0.5797  target 0.6 [0.4, 0.8]

3. How long mules hold scam money (hours)
  10th / 25th / 50th / 75th / 90th percentile: 1.5 / 2.9 / 6.0 / 14.9 / 25.7

4. Money flow
  In from victims at other banks: 364 payments, $814,136
  In from this bank's own scam victims: 73 payments
  Forwarded by mules: 1,459 payments, $1,113,684 (296 of them to another mule here, a chain)

5. Shared identifiers (from logins and registered phones)
  Share of accounts that share ... with another account   genuine customers   mules
  a phone number                                                     1.2%     18.8%
  a login device                                                     5.2%     97.1%
  a home internet address                                           16.7%     97.1%
  any of these                                                      17.3%     97.1%
  (in accounts)                                                    34,556        67

  Simple rule: money in (not by card, not salary or pension) from 5+ different senders:
    genuine accounts flagged: 16,265   real mules flagged: 60 of 69
    so 99.6% of the accounts the rule flags are honest
    honest ones flagged: small businesses 9,373
                         landlords 1,456
                         online sellers 3,949
                         event organisers 687
                         other customers (many friends paying them) 800
```
