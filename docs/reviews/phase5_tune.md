# Phase 5: the baselines, LightGBM and GraphSAGE on the tune months

*All figures come from the calibrated simulation (synthetic data): seed 20261129, tune months 15-18. This is the tune period only; the one-time test (months 19-24) has not been run.*

## The daily features

- 9,076,618 candidate rows (account-days) from day 90 to day 730, built in 182 minutes, 374 MB on disk; 33 features.
- Leakage tests pass: dropping later events, removing mules learned from day d on, and shuffling time (models/mule/tests/test_features.py).

## LightGBM training (build months, labels at least 60 days old)

- 4,425,913 rows, 8,437 labelled mule (the bank learned of the account within 60 days); trained on 229,317 after keeping 5% of the rest.
- Features that mattered most (share of the model's total gain): comm_known_share 48%, fwd_6h_share_7 25%, age_days 4%, new_sender_usd_7 4%, km_2hop_30 3%, out_usd_7 3%, in_usd_30 2%, degree_30 1%.

## GraphSAGE training (weekly snapshots of the build months)

- 40 weekly snapshots, 647,602 candidate rows, 1,243 labelled mule; 2 layers of 32, 8 passes, 42 minutes on the PC's CPU.
- Loss by pass: 0.0943, 0.0088, 0.0051, 0.0048, 0.0046, 0.0045, 0.0044, 0.0044.
- Each link carries: log payments, log dollars, age share of 30 days, brand new, money in.

## The review queue on the tune months (10 reviews a day)

| | Today's process | rules | lightgbm | graphsage |
|---|---|---|---|---|
| Dollars forwarded before the freeze | $1,807,920 | $1,424,493 | $611,283 | $708,981 |
| Share of mule dollars stopped | 43.3% | 55.4% | 80.8% | 77.8% |
| Mules found per review day | 0.00 | 0.33 | 1.14 | 1.16 |
| Accounts reviewed | 0 | 1,220 | 1,220 | 1,220 |
| Time to detect, median days | 16.6 | 13.4 | 1.1 | 1.2 |
| Time to detect, 90th percentile | 31.4 | 31.0 | 16.2 | 15.5 |
| Mules caught within the period | 132 of 156 | 134 of 156 | 147 of 156 | 147 of 156 |
| False alarms: landlord | 0 | 2 | 3 | 4 |
| False alarms: online seller | 0 | 12 | 126 | 42 |
| False alarms: event organiser | 0 | 133 | 9 | 60 |
| False alarms: partner sharing a device or phone | 0 | 0 | 8 | 40 |
| False alarms: other | 0 | 1014 | 913 | 895 |
| Honest accounts wrongly frozen | 0 | 14 | 11 | 19 |

With no freezes at all, mules would have forwarded $3,190,639 in these four months.

## What the committed rule picks

**lightgbm**: fewest dollars forwarded before the freeze among those finding at least as many mules per review day as the rules.

The choice is then frozen (file hashes recorded, docs/experiments/phase5_frozen.json) before the one-time test on months 19-24.
