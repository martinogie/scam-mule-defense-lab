# Phase 2: 100 journeys to review

From `uv run python -m scamsim.journeys --size dev --months 9` (seed 20261129).
All of it comes from the **calibrated simulation**; the people are synthetic.

50 ordinary customers (N01-N50, two weeks each) and 50 scam victims
(S01-S50, from 3 days before the first scam event to 2 weeks after the last). Scam journeys
are spread across the scam types. **(scam)** marks the scammers' events (truth the bank never sees).
The bank column shows the stand-in rules' decision (warn / hold / block). Card spending is one line a day.

Record verdicts in `data/reviews/phase2_journeys_review.csv` (one row per journey).

## Ordinary customers

### N01: ordinary customer

age band 50-59, Dallas-Fort Worth-Arlington, TX, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sun 03 Aug | 18:30 | logs in | | |
| Mon 04 Aug | 07:34 | logs in | | |
| Mon 04 Aug | 13:22 | logs in | | |
| Wed 06 Aug | | card spending: 1 payment at shops | $31.06 | |
| Thu 07 Aug | 07:05 | sends ACH to a biller | $240.14 |  |
| Fri 08 Aug | | card spending: 2 payments at shops | $84.94 | |
| Sat 09 Aug | | card spending: 2 payments at shops | $144.39 | |
| Sun 10 Aug | | card spending: 1 payment at shops | $228.03 | |
| Tue 12 Aug | 10:39 | receives P2P from another customer here | $189.88 |  |
| Thu 14 Aug | | card spending: 1 payment at shops | $20.47 | |
| Fri 15 Aug | 07:47 | receives ACH from an employer | $5,527.38 |  |
| Fri 15 Aug | | card spending: 1 payment at shops | $306.39 | |
| Sat 16 Aug | | card spending: 2 payments at shops | $154.29 | |

Realistic? yes / no. Notes:

### N02: ordinary customer

age band 60-69, Chicago-Naperville-Elgin, IL-IN, banks mainly by branch and phone, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 17 Apr | | card spending: 1 payment at shops | $4.15 | |
| Fri 18 Apr | 07:29 | receives ACH from an employer | $1,007.46 |  |
| Sun 20 Apr | 20:20 | logs in | | |
| Sun 20 Apr | | card spending: 1 payment at shops | $13.13 | |
| Mon 21 Apr | | card spending: 1 payment at shops | $1.99 | |
| Tue 22 Apr | 20:24 | logs in | | |
| Tue 22 Apr | | card spending: 1 payment at shops | $60.63 | |
| Fri 25 Apr | 13:33 | sends P2P to a person at another bank | $465.41 |  |
| Fri 25 Apr | 20:17 | receives P2P from another customer here | $27.85 |  |
| Sat 26 Apr | | card spending: 1 payment at shops | $29.23 | |
| Sun 27 Apr | 16:46 | logs in | | |
| Tue 29 Apr | 22:47 | logs in | | |

Realistic? yes / no. Notes:

### N03: ordinary customer

age band 40-49, Washington-Arlington-Alexandria, DC-VA-MD-WV, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Mon 21 Jul | 08:34 | sends ACH to a biller | $76.75 |  |
| Tue 22 Jul | 05:52 | sends ACH to a biller | $244.22 |  |
| Tue 22 Jul | 13:24 | logs in | | |
| Tue 22 Jul | | card spending: 1 payment at shops | $16.17 | |
| Wed 23 Jul | 07:54 | logs in | | |
| Wed 23 Jul | 22:22 | logs in | | |
| Thu 24 Jul | 17:27 | receives P2P from another customer here | $108.05 |  |
| Fri 25 Jul | 15:47 | logs in | | |
| Sat 26 Jul | 21:12 | logs in | | |
| Mon 28 Jul | | card spending: 1 payment at shops | $118.81 | |
| Wed 30 Jul | 09:19 | sends P2P to another customer here | $28.89 |  |
| Wed 30 Jul | | card spending: 2 payments at shops | $92.54 | |
| Thu 31 Jul | | card spending: 1 payment at shops | $7.69 | |
| Fri 01 Aug | 05:00 | receives ACH from a small business here | $1,398.76 |  |
| Fri 01 Aug | 08:27 | sends ACH to a biller | $67.08 |  |
| Sat 02 Aug | | card spending: 1 payment at shops | $31.10 | |
| Sun 03 Aug | 04:39 | logs in | | |
| Sun 03 Aug | | card spending: 3 payments at shops | $170.78 | |

Realistic? yes / no. Notes:

### N04: ordinary customer

age band 70-79, Gainesville, GA, banks mainly by branch and phone, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Wed 16 Jul | 08:24 | receives ACH from a government payer | $1,921.77 |  |
| Wed 16 Jul | 11:37 | sends CHECK to a biller | $361.60 |  |
| Thu 17 Jul | | card spending: 1 payment at shops | $1.15 | |
| Fri 18 Jul | | card spending: 2 payments at shops | $232.36 | |
| Sun 20 Jul | | card spending: 1 payment at shops | $15.24 | |
| Wed 23 Jul | | card spending: 1 payment at shops | $60.36 | |
| Thu 24 Jul | | card spending: 1 payment at shops | $23.77 | |
| Fri 25 Jul | 10:50 | logs in | | |
| Fri 25 Jul | | card spending: 1 payment at shops | $3.03 | |
| Sat 26 Jul | | card spending: 1 payment at shops | $27.95 | |
| Sun 27 Jul | 13:31 | sends P2P to a small business here | $1.93 |  |
| Sun 27 Jul | | card spending: 3 payments at shops | $190.58 | |
| Tue 29 Jul | 08:06 | logs in | | |

Realistic? yes / no. Notes:

### N05: ordinary customer

age band 40-49, Lake City, FL, banks mainly by branch and phone, customer joined on day 77. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Wed 02 Jul | 08:44 | sends P2P to another customer here | $19.02 |  |
| Thu 03 Jul | 07:15 | receives ACH from an employer | $1,344.48 |  |
| Fri 04 Jul | | card spending: 2 payments at shops | $42.37 | |
| Mon 07 Jul | 09:30 | sends ACH to a biller | $1,212.68 |  |
| Mon 07 Jul | | card spending: 1 payment at shops | $59.55 | |
| Tue 08 Jul | | card spending: 2 payments at shops | $65.51 | |
| Wed 09 Jul | | card spending: 1 payment at shops | $10.97 | |
| Thu 10 Jul | | card spending: 2 payments at shops | $58.52 | |
| Fri 11 Jul | | card spending: 1 payment at shops | $50.38 | |
| Sun 13 Jul | | card spending: 2 payments at shops | $38.61 | |
| Tue 15 Jul | | card spending: 1 payment at shops | $37.55 | |

Realistic? yes / no. Notes:

### N06: ordinary customer

age band 30-39, Newport, OR, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 04 Jul | 19:06 | logs in | | |
| Fri 04 Jul | | card spending: 1 payment at shops | $20.51 | |
| Sat 05 Jul | 06:06 | logs in | | |
| Sat 05 Jul | | card spending: 3 payments at shops | $82.51 | |
| Sun 06 Jul | | card spending: 5 payments at shops | $189.49 | |
| Mon 07 Jul | 07:58 | sends ACH to a biller | $67.03 |  |
| Mon 07 Jul | | card spending: 2 payments at shops | $115.94 | |
| Tue 08 Jul | 12:30 | logs in | | |
| Tue 08 Jul | 19:29 | logs in | | |
| Tue 08 Jul | | card spending: 3 payments at shops | $121.02 | |
| Wed 09 Jul | 00:56 | logs in | | |
| Wed 09 Jul | 04:06 | sends ACH to a biller | $82.24 |  |
| Wed 09 Jul | | card spending: 1 payment at shops | $13.26 | |
| Thu 10 Jul | | card spending: 3 payments at shops | $85.09 | |
| Fri 11 Jul | 06:29 | receives ACH from an employer | $1,302.74 |  |
| Fri 11 Jul | | card spending: 2 payments at shops | $77.28 | |
| Sat 12 Jul | 10:29 | logs in | | |
| Sun 13 Jul | | card spending: 2 payments at shops | $68.68 | |
| Mon 14 Jul | 01:48 | logs in | | |
| Mon 14 Jul | 12:31 | logs in | | |
| Mon 14 Jul | 21:55 | logs in | | |
| Mon 14 Jul | | card spending: 3 payments at shops | $80.34 | |
| Tue 15 Jul | | card spending: 3 payments at shops | $86.01 | |
| Wed 16 Jul | | card spending: 4 payments at shops | $142.36 | |
| Thu 17 Jul | 16:24 | receives FEDNOW from another customer here | $79.06 |  |
| Thu 17 Jul | | card spending: 3 payments at shops | $142.11 | |

Realistic? yes / no. Notes:

### N07: ordinary customer

age band 18-29, Eau Claire, WI, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Mon 03 Mar | | card spending: 6 payments at shops | $226.96 | |
| Tue 04 Mar | | card spending: 1 payment at shops | $9.86 | |
| Wed 05 Mar | 07:54 | logs in | | |
| Wed 05 Mar | 12:12 | sends P2P to another customer here | $69.07 |  |
| Wed 05 Mar | | card spending: 1 payment at shops | $16.22 | |
| Thu 06 Mar | 15:37 | logs in | | |
| Thu 06 Mar | 15:41 | logs in | | |
| Fri 07 Mar | 20:05 | logs in | | |
| Fri 07 Mar | | card spending: 1 payment at shops | $32.05 | |
| Sat 08 Mar | 20:28 | logs in | | |
| Sat 08 Mar | | card spending: 2 payments at shops | $89.50 | |
| Sun 09 Mar | 15:15 | logs in | | |
| Sun 09 Mar | | card spending: 1 payment at shops | $47.17 | |
| Tue 11 Mar | | card spending: 1 payment at shops | $104.41 | |
| Wed 12 Mar | | card spending: 3 payments at shops | $87.86 | |
| Thu 13 Mar | 07:25 | sends ACH to a biller | $2,848.64 |  |
| Thu 13 Mar | 11:55 | logs in | | |
| Thu 13 Mar | | card spending: 1 payment at shops | $81.80 | |
| Fri 14 Mar | 09:06 | receives ACH from an employer | $937.52 |  |
| Sat 15 Mar | 04:49 | logs in | | |
| Sat 15 Mar | | card spending: 1 payment at shops | $5.75 | |
| Sun 16 Mar | 07:41 | logs in | | |
| Sun 16 Mar | | card spending: 1 payment at shops | $15.18 | |

Realistic? yes / no. Notes:

### N08: ordinary customer

age band 60-69, New York-Newark-Jersey City, NY-NJ, banks mainly by branch and phone, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 15 Aug | 18:53 | receives ACH from an employer | $3,260.70 |  |
| Sat 16 Aug | | card spending: 2 payments at shops | $448.53 | |
| Sun 17 Aug | 22:19 | sends P2P to another customer here | $48.76 |  |
| Sun 17 Aug | | card spending: 2 payments at shops | $265.55 | |
| Mon 18 Aug | | card spending: 1 payment at shops | $52.15 | |
| Tue 19 Aug | | card spending: 3 payments at shops | $256.95 | |
| Wed 20 Aug | | card spending: 2 payments at shops | $85.35 | |
| Fri 22 Aug | | card spending: 1 payment at shops | $130.04 | |
| Sat 23 Aug | | card spending: 2 payments at shops | $54.49 | |
| Sun 24 Aug | | card spending: 1 payment at shops | $12.44 | |
| Mon 25 Aug | 06:44 | sends ACH to a biller | $2,849.17 |  |
| Tue 26 Aug | | card spending: 2 payments at shops | $166.04 | |
| Wed 27 Aug | 09:28 | sends ACH to a biller | $59.63 |  |
| Wed 27 Aug | 15:22 | logs in | | |
| Wed 27 Aug | | card spending: 1 payment at shops | $116.55 | |

Realistic? yes / no. Notes:

### N09: ordinary customer

age band 80+, Oklahoma City, OK, banks mainly by branch and phone, customer joined on day 145. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Wed 13 Aug | 10:28 | sends P2P to a person at another bank | $303.31 |  |
| Thu 14 Aug | | card spending: 1 payment at shops | $170.24 | |
| Fri 15 Aug | | card spending: 2 payments at shops | $34.20 | |
| Sat 16 Aug | 13:00 | sends P2P to another customer here | $30.99 |  |
| Sat 16 Aug | | card spending: 1 payment at shops | $48.58 | |
| Wed 20 Aug | 07:33 | receives ACH from a government payer | $809.86 |  |
| Wed 20 Aug | | card spending: 1 payment at shops | $29.01 | |
| Thu 21 Aug | | card spending: 1 payment at shops | $4.97 | |
| Sat 23 Aug | | card spending: 1 payment at shops | $140.04 | |

Realistic? yes / no. Notes:

### N10: ordinary customer

age band 40-49, Portland-Vancouver-Hillsboro, OR-WA, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Wed 26 Mar | 10:19 | logs in | | |
| Thu 27 Mar | 23:14 | logs in | | |
| Fri 28 Mar | 05:20 | receives ACH from an employer | $1,079.16 |  |
| Fri 28 Mar | 18:51 | logs in | | |
| Fri 28 Mar | | card spending: 1 payment at shops | $31.52 | |
| Sat 29 Mar | | card spending: 1 payment at shops | $16.66 | |
| Sun 30 Mar | 22:20 | sends P2P to a person at another bank | $36.92 |  |
| Mon 31 Mar | 11:21 | logs in | | |
| Thu 03 Apr | 10:05 | logs in | | |

Realistic? yes / no. Notes:

### N11: ordinary customer

age band 60-69, Lebanon-Claremont, NH-VT, banks mainly by app or online, customer joined on day 35. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sat 05 Jul | | card spending: 1 payment at shops | $44.66 | |
| Sun 06 Jul | 16:33 | sends P2P to a person at another bank | $103.71 |  |
| Sun 06 Jul | 20:35 | logs in | | |
| Sun 06 Jul | | card spending: 2 payments at shops | $115.60 | |
| Mon 07 Jul | 10:23 | logs in | | |
| Mon 07 Jul | 17:40 | logs in | | |
| Mon 07 Jul | | card spending: 1 payment at shops | $38.95 | |
| Tue 08 Jul | 12:42 | sends P2P to a small business here | $12.57 |  |
| Tue 08 Jul | 20:03 | logs in | | |
| Tue 08 Jul | | card spending: 2 payments at shops | $29.26 | |
| Wed 09 Jul | 10:32 | logs in | | |
| Wed 09 Jul | 11:10 | logs in | | |
| Wed 09 Jul | 14:27 | logs in | | |
| Wed 09 Jul | | card spending: 2 payments at shops | $342.03 | |
| Thu 10 Jul | 11:12 | logs in | | |
| Thu 10 Jul | 16:24 | logs in | | |
| Thu 10 Jul | 18:57 | logs in | | |
| Thu 10 Jul | 19:08 | logs in | | |
| Thu 10 Jul | | card spending: 2 payments at shops | $176.69 | |
| Fri 11 Jul | 16:57 | logs in | | |
| Fri 11 Jul | 21:27 | logs in | | |
| Sat 12 Jul | 07:34 | logs in | | |
| Sat 12 Jul | 22:27 | logs in | | |
| Sun 13 Jul | | card spending: 4 payments at shops | $180.78 | |
| Mon 14 Jul | 16:32 | logs in | | |
| Mon 14 Jul | | card spending: 4 payments at shops | $189.95 | |
| Tue 15 Jul | 04:35 | logs in | | |
| Tue 15 Jul | 12:15 | logs in | | |
| Tue 15 Jul | 19:51 | sends P2P to a person at another bank | $38.62 |  |
| Tue 15 Jul | | card spending: 1 payment at shops | $17.17 | |
| Wed 16 Jul | 10:09 | logs in | | |
| Wed 16 Jul | 21:24 | logs in | | |
| Wed 16 Jul | | card spending: 8 payments at shops | $637.30 | |
| Thu 17 Jul | 19:22 | logs in | | |
| Thu 17 Jul | | card spending: 1 payment at shops | $119.96 | |
| Fri 18 Jul | 12:57 | logs in | | |
| Fri 18 Jul | 17:30 | logs in | | |
| Fri 18 Jul | | card spending: 2 payments at shops | $90.06 | |

Realistic? yes / no. Notes:

### N12: ordinary customer

age band 70-79, Douglas, GA, banks mainly by branch and phone, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sat 08 Feb | 15:31 | sends P2P to a person at another bank | $49.31 |  |
| Sat 08 Feb | | card spending: 1 payment at shops | $34.76 | |
| Mon 10 Feb | 12:55 | sends P2P to a person at another bank | $87.23 |  |
| Wed 12 Feb | 13:38 | logs in | | |
| Sun 16 Feb | 13:30 | logs in | | |
| Sun 16 Feb | | card spending: 1 payment at shops | $46.98 | |
| Mon 17 Feb | | card spending: 1 payment at shops | $17.88 | |
| Tue 18 Feb | 07:43 | sends CHECK to a biller | $33.65 |  |
| Tue 18 Feb | 09:10 | sends CHECK to a biller | $42.32 |  |
| Wed 19 Feb | 10:06 | receives ACH from a government payer | $2,604.45 |  |
| Fri 21 Feb | 06:16 | sends ACH to a biller | $1,976.61 |  |

Realistic? yes / no. Notes:

### N13: ordinary customer

age band 40-49, Oklahoma City, OK, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Mon 14 Jul | | card spending: 1 payment at shops | $13.19 | |
| Tue 15 Jul | 02:14 | receives ACH from an employer | $2,558.78 |  |
| Tue 15 Jul | | card spending: 1 payment at shops | $47.52 | |
| Wed 16 Jul | | card spending: 2 payments at shops | $59.81 | |
| Thu 17 Jul | 18:25 | logs in | | |
| Thu 17 Jul | | card spending: 1 payment at shops | $134.58 | |
| Fri 18 Jul | | card spending: 1 payment at shops | $51.62 | |
| Sat 19 Jul | | card spending: 1 payment at shops | $43.43 | |
| Sun 20 Jul | | card spending: 2 payments at shops | $135.05 | |
| Tue 22 Jul | 21:21 | logs in | | |
| Tue 22 Jul | | card spending: 1 payment at shops | $78.14 | |
| Wed 23 Jul | | card spending: 1 payment at shops | $57.70 | |
| Thu 24 Jul | 07:23 | sends CHECK to a biller | $1,155.28 |  |
| Thu 24 Jul | | card spending: 1 payment at shops | $50.11 | |
| Fri 25 Jul | 00:36 | logs in | | |
| Fri 25 Jul | | card spending: 2 payments at shops | $371.04 | |
| Sat 26 Jul | 19:51 | sends P2P to a person at another bank | $34.95 |  |
| Sun 27 Jul | 14:08 | sends P2P to a small business here | $83.49 |  |

Realistic? yes / no. Notes:

### N14: ordinary customer

age band 80+, Los Angeles-Long Beach-Anaheim, CA, banks mainly by branch and phone, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Tue 21 Jan | | card spending: 1 payment at shops | $108.38 | |
| Thu 23 Jan | | card spending: 1 payment at shops | $161.91 | |
| Tue 28 Jan | 08:24 | sends P2P to another customer here | $16.41 |  |
| Thu 30 Jan | | card spending: 1 payment at shops | $74.71 | |
| Fri 31 Jan | 06:30 | receives ACH from a small business here | $1,358.24 |  |
| Sat 01 Feb | | card spending: 2 payments at shops | $110.79 | |
| Sun 02 Feb | | card spending: 1 payment at shops | $78.94 | |
| Mon 03 Feb | 07:12 | sends ACH to a biller | $20.25 |  |
| Mon 03 Feb | | card spending: 2 payments at shops | $112.14 | |

Realistic? yes / no. Notes:

### N15: ordinary customer

age band 40-49, Louisville/Jefferson County, KY-IN, banks mainly by app or online, customer joined on day 41. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Tue 16 Sep | 19:42 | logs in | | |
| Wed 17 Sep | 08:37 | sends ACH to a person at another bank | $205.43 |  |
| Thu 18 Sep | 05:47 | sends ACH to a biller | $199.20 |  |
| Thu 18 Sep | | card spending: 1 payment at shops | $127.66 | |
| Fri 19 Sep | 07:38 | receives ACH from an employer | $3,977.73 |  |
| Sat 20 Sep | 09:30 | logs in | | |
| Sun 21 Sep | | card spending: 2 payments at shops | $554.59 | |
| Mon 22 Sep | 04:16 | sends ACH to a biller | $78.45 |  |
| Mon 22 Sep | 06:39 | sends ACH to a biller | $118.90 |  |
| Fri 26 Sep | | card spending: 1 payment at shops | $55.69 | |
| Sat 27 Sep | 19:40 | logs in | | |
| Sun 28 Sep | | card spending: 3 payments at shops | $437.51 | |
| Mon 29 Sep | | card spending: 1 payment at shops | $190.60 | |

Realistic? yes / no. Notes:

### N16: ordinary customer

age band 70-79, Charleston-North Charleston, SC, banks mainly by branch and phone, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sat 01 Mar | | card spending: 1 payment at shops | $1.40 | |
| Sun 02 Mar | 15:14 | logs in | | |
| Mon 03 Mar | 10:25 | logs in | | |
| Tue 04 Mar | | card spending: 2 payments at shops | $136.54 | |
| Wed 05 Mar | | card spending: 1 payment at shops | $56.01 | |
| Thu 06 Mar | | card spending: 1 payment at shops | $186.85 | |
| Fri 07 Mar | | card spending: 1 payment at shops | $38.18 | |
| Sat 08 Mar | 11:13 | receives P2P from another customer here | $24.55 |  |
| Sun 09 Mar | 16:22 | receives P2P from another customer here | $41.08 |  |
| Mon 10 Mar | 17:06 | sends P2P to another customer here | $113.06 |  |
| Mon 10 Mar | | card spending: 2 payments at shops | $50.72 | |
| Tue 11 Mar | | card spending: 1 payment at shops | $8.87 | |
| Thu 13 Mar | | card spending: 1 payment at shops | $19.64 | |

Realistic? yes / no. Notes:

### N17: ordinary customer

age band 60-69, New Haven, CT, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Wed 22 Jan | | card spending: 1 payment at shops | $4.93 | |
| Thu 23 Jan | 03:18 | logs in | | |
| Thu 23 Jan | 05:37 | logs in | | |
| Thu 23 Jan | 10:17 | logs in | | |
| Thu 23 Jan | 10:43 | logs in | | |
| Fri 24 Jan | 08:49 | logs in | | |
| Fri 24 Jan | 18:06 | logs in | | |
| Fri 24 Jan | | card spending: 1 payment at shops | $6.08 | |
| Sat 25 Jan | | card spending: 1 payment at shops | $17.60 | |
| Sun 26 Jan | | card spending: 2 payments at shops | $34.56 | |
| Mon 27 Jan | 10:59 | logs in | | |
| Tue 28 Jan | | card spending: 1 payment at shops | $19.29 | |
| Wed 29 Jan | 20:47 | logs in | | |
| Wed 29 Jan | | card spending: 2 payments at shops | $70.18 | |
| Thu 30 Jan | 10:01 | logs in | | |
| Thu 30 Jan | | card spending: 2 payments at shops | $31.52 | |
| Fri 31 Jan | 07:14 | logs in | | |
| Fri 31 Jan | 07:32 | receives ACH from a small business here | $2,697.58 |  |
| Fri 31 Jan | | card spending: 3 payments at shops | $147.13 | |
| Sat 01 Feb | | card spending: 1 payment at shops | $18.86 | |
| Mon 03 Feb | 10:03 | logs in | | |
| Mon 03 Feb | 22:52 | logs in | | |
| Tue 04 Feb | | card spending: 2 payments at shops | $30.77 | |

Realistic? yes / no. Notes:

### N18: ordinary customer

age band 30-39, Charlottesville, VA, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 02 Jan | | card spending: 2 payments at shops | $76.76 | |
| Fri 03 Jan | 05:37 | logs in | | |
| Fri 03 Jan | 12:39 | logs in | | |
| Sat 04 Jan | | card spending: 1 payment at shops | $7.95 | |
| Sun 05 Jan | 02:49 | logs in | | |
| Sun 05 Jan | | card spending: 2 payments at shops | $43.25 | |
| Tue 07 Jan | 09:20 | logs in | | |
| Wed 08 Jan | 14:34 | sends P2P to another customer here | $91.40 |  |
| Wed 08 Jan | | card spending: 2 payments at shops | $56.44 | |
| Thu 09 Jan | 19:45 | logs in | | |
| Thu 09 Jan | | card spending: 3 payments at shops | $62.80 | |
| Fri 10 Jan | 05:40 | sends ACH to a biller | $22.96 |  |
| Fri 10 Jan | 13:59 | logs in | | |
| Fri 10 Jan | 19:45 | receives ACH from a small business here | $1,619.44 |  |
| Fri 10 Jan | 20:45 | logs in | | |
| Sat 11 Jan | | card spending: 1 payment at shops | $71.22 | |
| Mon 13 Jan | 23:15 | logs in | | |
| Tue 14 Jan | 11:24 | logs in | | |
| Wed 15 Jan | 11:26 | logs in | | |
| Wed 15 Jan | 17:11 | receives P2P from another customer here | $41.85 |  |
| Wed 15 Jan | | card spending: 1 payment at shops | $13.17 | |

Realistic? yes / no. Notes:

### N19: ordinary customer

age band 18-29, Washington-Arlington-Alexandria, DC-VA-MD-WV, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Wed 29 Jan | 12:32 | logs in | | |
| Wed 29 Jan | | card spending: 1 payment at shops | $23.68 | |
| Thu 30 Jan | 15:09 | logs in | | |
| Thu 30 Jan | | card spending: 1 payment at shops | $446.57 | |
| Fri 31 Jan | 07:45 | receives ACH from an employer | $2,492.53 |  |
| Fri 31 Jan | 11:57 | receives P2P from another customer here | $76.34 |  |
| Fri 31 Jan | | card spending: 1 payment at shops | $39.20 | |
| Tue 04 Feb | | card spending: 1 payment at shops | $17.55 | |
| Wed 05 Feb | 17:23 | logs in | | |
| Wed 05 Feb | 19:50 | logs in | | |
| Thu 06 Feb | | card spending: 2 payments at shops | $70.43 | |
| Fri 07 Feb | 22:53 | logs in | | |
| Fri 07 Feb | | card spending: 1 payment at shops | $6.79 | |
| Sat 08 Feb | 09:16 | logs in | | |
| Sat 08 Feb | 09:52 | logs in | | |
| Sat 08 Feb | 13:29 | logs in | | |
| Sat 08 Feb | | card spending: 1 payment at shops | $21.25 | |
| Sun 09 Feb | 16:09 | logs in | | |
| Mon 10 Feb | 09:23 | logs in | | |
| Mon 10 Feb | 15:17 | logs in | | |
| Mon 10 Feb | 20:04 | logs in | | |
| Tue 11 Feb | 19:23 | sends P2P to another customer here | $80.03 |  |

Realistic? yes / no. Notes:

### N20: ordinary customer

age band 18-29, Spartanburg, SC, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Tue 15 Jul | 08:47 | logs in | | |
| Tue 15 Jul | 13:38 | logs in | | |
| Tue 15 Jul | 13:43 | logs in | | |
| Tue 15 Jul | 15:24 | logs in | | |
| Tue 15 Jul | 19:34 | logs in | | |
| Wed 16 Jul | 17:18 | logs in | | |
| Wed 16 Jul | | card spending: 1 payment at shops | $9.75 | |
| Thu 17 Jul | 17:24 | logs in | | |
| Thu 17 Jul | 19:38 | logs in | | |
| Fri 18 Jul | | card spending: 2 payments at shops | $11.69 | |
| Sun 20 Jul | 04:54 | logs in | | |
| Sun 20 Jul | 23:07 | logs in | | |
| Sun 20 Jul | | card spending: 4 payments at shops | $611.02 | |
| Mon 21 Jul | | card spending: 1 payment at shops | $25.50 | |
| Tue 22 Jul | 15:43 | logs in | | |
| Wed 23 Jul | 13:00 | logs in | | |
| Thu 24 Jul | 14:26 | logs in | | |
| Fri 25 Jul | 06:32 | receives ACH from an employer | $2,475.11 |  |
| Fri 25 Jul | | card spending: 1 payment at shops | $9.55 | |
| Sat 26 Jul | 05:38 | logs in | | |
| Sat 26 Jul | 10:57 | logs in | | |
| Sat 26 Jul | | card spending: 2 payments at shops | $22.68 | |
| Sun 27 Jul | 07:38 | logs in | | |
| Sun 27 Jul | 09:31 | logs in | | |
| Sun 27 Jul | 19:05 | logs in | | |
| Sun 27 Jul | 21:16 | logs in | | |
| Sun 27 Jul | | card spending: 3 payments at shops | $48.94 | |
| Mon 28 Jul | 09:18 | logs in | | |
| Mon 28 Jul | 09:25 | logs in | | |
| Mon 28 Jul | 15:18 | logs in | | |

Realistic? yes / no. Notes:

### N21: ordinary customer

age band 60-69, Boise City, ID, banks mainly by branch and phone, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 14 Mar | 18:33 | logs in | | |
| Sun 16 Mar | | card spending: 1 payment at shops | $31.17 | |
| Wed 19 Mar | 07:11 | receives ACH from a government payer | $1,214.26 |  |
| Fri 21 Mar | | card spending: 2 payments at shops | $152.04 | |
| Sat 22 Mar | | card spending: 2 payments at shops | $85.57 | |
| Mon 24 Mar | 10:45 | adds a new payee: a person at another bank | | |
| Mon 24 Mar | 10:58 | sends P2P to a person at another bank (new payee) | $38.09 |  |
| Tue 25 Mar | | card spending: 1 payment at shops | $23.37 | |

Realistic? yes / no. Notes:

### N22: ordinary customer

age band 60-69, Detroit-Warren-Dearborn, MI, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sat 15 Feb | 12:52 | logs in | | |
| Sat 15 Feb | 19:07 | logs in | | |
| Sun 16 Feb | 11:09 | logs in | | |
| Sun 16 Feb | 14:53 | logs in | | |
| Sun 16 Feb | | card spending: 1 payment at shops | $77.79 | |
| Mon 17 Feb | 09:13 | logs in | | |
| Tue 18 Feb | 07:32 | sends ACH to a biller | $92.27 |  |
| Tue 18 Feb | 08:03 | logs in | | |
| Tue 18 Feb | 15:10 | logs in | | |
| Thu 20 Feb | 20:49 | logs in | | |
| Fri 21 Feb | 08:13 | logs in | | |
| Fri 21 Feb | 08:46 | logs in | | |
| Fri 21 Feb | 17:20 | logs in | | |
| Fri 21 Feb | 23:13 | logs in | | |
| Fri 21 Feb | | card spending: 5 payments at shops | $548.22 | |
| Sat 22 Feb | 13:57 | logs in | | |
| Sat 22 Feb | 18:53 | logs in | | |
| Sun 23 Feb | 11:16 | logs in | | |
| Sun 23 Feb | | card spending: 2 payments at shops | $617.28 | |
| Mon 24 Feb | 10:28 | logs in | | |
| Mon 24 Feb | | card spending: 1 payment at shops | $273.55 | |
| Tue 25 Feb | 05:46 | logs in | | |
| Tue 25 Feb | 10:05 | logs in | | |
| Tue 25 Feb | 15:09 | logs in | | |
| Tue 25 Feb | 20:17 | logs in | | |
| Tue 25 Feb | 20:31 | logs in | | |
| Wed 26 Feb | 17:27 | logs in | | |
| Thu 27 Feb | 11:44 | logs in | | |
| Fri 28 Feb | | card spending: 2 payments at shops | $760.84 | |

Realistic? yes / no. Notes:

### N23: ordinary customer

age band 70-79, San Diego-Chula Vista-Carlsbad, CA, banks mainly by app or online, customer joined on day 4. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sun 26 Jan | | card spending: 1 payment at shops | $25.02 | |
| Mon 27 Jan | 20:28 | logs in | | |
| Mon 27 Jan | | card spending: 3 payments at shops | $124.50 | |
| Tue 28 Jan | | card spending: 3 payments at shops | $72.79 | |
| Wed 29 Jan | | card spending: 2 payments at shops | $126.85 | |
| Thu 30 Jan | 18:38 | sends P2P to a small business here | $53.92 |  |
| Thu 30 Jan | | card spending: 1 payment at shops | $92.76 | |
| Fri 31 Jan | 11:12 | receives ACH from an employer | $2,142.03 |  |
| Fri 31 Jan | | card spending: 1 payment at shops | $20.37 | |
| Sat 01 Feb | | card spending: 3 payments at shops | $104.45 | |
| Sun 02 Feb | 12:14 | logs in | | |
| Mon 03 Feb | | card spending: 1 payment at shops | $183.64 | |
| Tue 04 Feb | | card spending: 2 payments at shops | $76.73 | |
| Wed 05 Feb | 11:06 | logs in | | |
| Wed 05 Feb | | card spending: 3 payments at shops | $153.80 | |
| Thu 06 Feb | | card spending: 1 payment at shops | $49.15 | |
| Sat 08 Feb | | card spending: 2 payments at shops | $404.82 | |

Realistic? yes / no. Notes:

### N24: ordinary customer

age band 40-49, Lake Havasu City-Kingman, AZ, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 10 Jul | 14:15 | logs in | | |
| Fri 11 Jul | 20:46 | logs in | | |
| Fri 11 Jul | | card spending: 1 payment at shops | $681.38 | |
| Sat 12 Jul | 09:56 | logs in | | |
| Sun 13 Jul | 10:23 | logs in | | |
| Sun 13 Jul | 11:15 | logs in | | |
| Sun 13 Jul | 15:06 | logs in | | |
| Mon 14 Jul | 05:14 | sends ACH to a biller | $38.94 |  |
| Mon 14 Jul | 06:39 | sends ACH to a biller | $112.99 |  |
| Mon 14 Jul | 17:04 | logs in | | |
| Mon 14 Jul | 18:58 | logs in | | |
| Mon 14 Jul | 20:06 | logs in | | |
| Tue 15 Jul | 11:28 | logs in | | |
| Tue 15 Jul | | card spending: 1 payment at shops | $154.15 | |
| Wed 16 Jul | 13:36 | logs in | | |
| Wed 16 Jul | | card spending: 2 payments at shops | $163.78 | |
| Thu 17 Jul | | card spending: 1 payment at shops | $82.78 | |
| Fri 18 Jul | 01:18 | logs in | | |
| Fri 18 Jul | 17:34 | logs in | | |
| Fri 18 Jul | | card spending: 1 payment at shops | $44.86 | |
| Sat 19 Jul | | card spending: 3 payments at shops | $255.13 | |
| Sun 20 Jul | | card spending: 4 payments at shops | $440.88 | |
| Mon 21 Jul | 10:17 | logs in | | |
| Mon 21 Jul | 12:31 | sends P2P to a small business here | $150.08 |  |
| Mon 21 Jul | 20:49 | logs in | | |
| Mon 21 Jul | | card spending: 4 payments at shops | $350.74 | |
| Tue 22 Jul | 13:00 | logs in | | |
| Wed 23 Jul | | card spending: 4 payments at shops | $408.34 | |

Realistic? yes / no. Notes:

### N25: ordinary customer

age band 18-29, Raleigh-Cary, NC, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sat 18 Jan | 06:43 | logs in | | |
| Sat 18 Jan | | card spending: 1 payment at shops | $4.56 | |
| Sun 19 Jan | 11:11 | logs in | | |
| Sun 19 Jan | | card spending: 4 payments at shops | $49.75 | |
| Tue 21 Jan | | card spending: 1 payment at shops | $35.97 | |
| Wed 22 Jan | 06:24 | sends ACH to a biller | $72.75 |  |
| Wed 22 Jan | | card spending: 1 payment at shops | $15.72 | |
| Thu 23 Jan | 16:08 | sends P2P to a small business here | $28.51 |  |
| Thu 23 Jan | | card spending: 3 payments at shops | $67.26 | |
| Sun 26 Jan | 07:27 | sends P2P to a person at another bank | $230.78 |  |
| Sun 26 Jan | | card spending: 2 payments at shops | $21.91 | |
| Mon 27 Jan | | card spending: 1 payment at shops | $17.91 | |
| Tue 28 Jan | | card spending: 1 payment at shops | $24.60 | |
| Wed 29 Jan | 01:34 | logs in | | |
| Wed 29 Jan | 10:23 | sends P2P to another customer here | $24.18 |  |
| Thu 30 Jan | 13:32 | logs in | | |
| Thu 30 Jan | | card spending: 2 payments at shops | $88.64 | |
| Fri 31 Jan | 06:50 | receives ACH from an employer | $2,048.88 |  |
| Fri 31 Jan | | card spending: 2 payments at shops | $47.41 | |

Realistic? yes / no. Notes:

### N26: ordinary customer

age band 50-59, Bakersfield-Delano, CA, banks mainly by app or online, customer joined on day 69. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 27 Mar | 20:59 | logs in | | |
| Thu 27 Mar | 21:23 | logs in | | |
| Fri 28 Mar | 20:33 | logs in | | |
| Fri 28 Mar | | card spending: 2 payments at shops | $168.25 | |
| Sat 29 Mar | 20:04 | logs in | | |
| Sat 29 Mar | 22:20 | logs in | | |
| Sat 29 Mar | | card spending: 1 payment at shops | $8.84 | |
| Sun 30 Mar | 00:36 | logs in | | |
| Sun 30 Mar | 08:32 | logs in | | |
| Sun 30 Mar | 19:04 | logs in | | |
| Sun 30 Mar | | card spending: 1 payment at shops | $56.36 | |
| Mon 31 Mar | 10:04 | logs in | | |
| Mon 31 Mar | 19:04 | logs in | | |
| Mon 31 Mar | | card spending: 2 payments at shops | $78.55 | |
| Tue 01 Apr | 06:48 | logs in | | |
| Tue 01 Apr | 09:54 | logs in | | |
| Tue 01 Apr | 11:29 | logs in | | |
| Tue 01 Apr | | card spending: 3 payments at shops | $104.71 | |
| Wed 02 Apr | 07:57 | sends ACH to a biller | $151.72 |  |
| Thu 03 Apr | 21:58 | logs in | | |
| Thu 03 Apr | | card spending: 2 payments at shops | $100.94 | |
| Fri 04 Apr | 05:35 | logs in | | |
| Fri 04 Apr | 06:56 | receives ACH from an employer | $913.57 |  |
| Fri 04 Apr | | card spending: 1 payment at shops | $195.71 | |
| Sat 05 Apr | 18:12 | logs in | | |
| Sat 05 Apr | | card spending: 4 payments at shops | $473.66 | |
| Sun 06 Apr | 06:47 | logs in | | |
| Sun 06 Apr | 10:53 | logs in | | |
| Sun 06 Apr | 16:30 | logs in | | |
| Sun 06 Apr | | card spending: 2 payments at shops | $335.12 | |
| Mon 07 Apr | 05:22 | logs in | | |
| Mon 07 Apr | 19:40 | logs in | | |
| Mon 07 Apr | 21:55 | logs in | | |
| Mon 07 Apr | | card spending: 1 payment at shops | $15.81 | |
| Tue 08 Apr | 08:18 | logs in | | |
| Tue 08 Apr | | card spending: 2 payments at shops | $170.89 | |
| Wed 09 Apr | 14:03 | logs in | | |
| Wed 09 Apr | | card spending: 1 payment at shops | $12.88 | |

Realistic? yes / no. Notes:

### N27: ordinary customer

age band 80+, Tulsa, OK, banks mainly by branch and phone, customer joined on day 134. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 07 Aug | 16:03 | sends ACH to a person at another bank | $1,000.56 |  |
| Mon 11 Aug | 21:28 | logs in | | |
| Tue 12 Aug | 05:53 | sends CHECK to a biller | $22.22 |  |
| Thu 14 Aug | 13:02 | sends P2P to a person at another bank | $32.41 |  |
| Mon 18 Aug | 16:54 | sends P2P to another customer here | $23.99 |  |
| Tue 19 Aug | 08:54 | sends CHECK to a biller | $43.26 |  |
| Tue 19 Aug | | card spending: 1 payment at shops | $21.18 | |
| Wed 20 Aug | | card spending: 1 payment at shops | $6.11 | |

Realistic? yes / no. Notes:

### N28: ordinary customer

age band 50-59, Fresno, CA, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 21 Mar | 06:41 | logs in | | |
| Fri 21 Mar | 07:48 | logs in | | |
| Fri 21 Mar | | card spending: 2 payments at shops | $60.80 | |
| Sun 23 Mar | 23:03 | logs in | | |
| Mon 24 Mar | | card spending: 1 payment at shops | $11.87 | |
| Tue 25 Mar | 19:18 | logs in | | |
| Tue 25 Mar | | card spending: 1 payment at shops | $19.47 | |
| Wed 26 Mar | | card spending: 1 payment at shops | $35.74 | |
| Fri 28 Mar | 06:04 | sends ACH to a biller | $50.45 |  |
| Fri 28 Mar | 16:19 | logs in | | |
| Fri 28 Mar | 20:24 | sends P2P to a person at another bank | $101.21 |  |
| Sat 29 Mar | 03:41 | logs in | | |
| Sat 29 Mar | 11:38 | logs in | | |
| Sat 29 Mar | | card spending: 1 payment at shops | $75.80 | |
| Sun 30 Mar | | card spending: 1 payment at shops | $138.08 | |
| Mon 31 Mar | | card spending: 2 payments at shops | $73.69 | |
| Tue 01 Apr | 07:53 | sends CHECK to a biller | $167.15 |  |
| Tue 01 Apr | 17:31 | logs in | | |

Realistic? yes / no. Notes:

### N29: ordinary customer

age band 18-29, Atlanta-Sandy Springs-Roswell, GA, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 12 Sep | 16:59 | logs in | | |
| Fri 12 Sep | 19:02 | logs in | | |
| Sat 13 Sep | | card spending: 2 payments at shops | $428.56 | |
| Sun 14 Sep | 10:04 | logs in | | |
| Sun 14 Sep | 13:17 | logs in | | |
| Sun 14 Sep | 14:52 | logs in | | |
| Sun 14 Sep | | card spending: 1 payment at shops | $23.46 | |
| Mon 15 Sep | 04:09 | receives ACH from an employer | $3,597.19 |  |
| Mon 15 Sep | 12:39 | sends P2P to another customer here | $55.37 |  |
| Mon 15 Sep | 14:59 | sends P2P to another customer here | $98.09 |  |
| Mon 15 Sep | | card spending: 1 payment at shops | $24.41 | |
| Tue 16 Sep | 10:51 | logs in | | |
| Tue 16 Sep | 15:02 | logs in | | |
| Wed 17 Sep | 01:02 | logs in | | |
| Wed 17 Sep | 13:37 | logs in | | |
| Wed 17 Sep | | card spending: 3 payments at shops | $146.33 | |
| Thu 18 Sep | 01:40 | logs in | | |
| Thu 18 Sep | 10:18 | logs in | | |
| Thu 18 Sep | | card spending: 4 payments at shops | $120.63 | |
| Fri 19 Sep | 07:32 | logs in | | |
| Fri 19 Sep | 18:24 | logs in | | |
| Sat 20 Sep | | card spending: 1 payment at shops | $7.53 | |
| Sun 21 Sep | | card spending: 1 payment at shops | $27.11 | |
| Mon 22 Sep | 04:33 | logs in | | |
| Mon 22 Sep | 07:33 | logs in | | |
| Mon 22 Sep | 17:12 | logs in | | |
| Mon 22 Sep | | card spending: 2 payments at shops | $43.52 | |
| Tue 23 Sep | 11:07 | logs in | | |
| Tue 23 Sep | 14:46 | logs in | | |
| Tue 23 Sep | | card spending: 1 payment at shops | $42.36 | |
| Wed 24 Sep | 18:47 | logs in | | |
| Thu 25 Sep | | card spending: 1 payment at shops | $15.19 | |

Realistic? yes / no. Notes:

### N30: ordinary customer

age band 30-39, Los Angeles-Long Beach-Anaheim, CA, banks mainly by branch and phone, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 18 Jul | | card spending: 1 payment at shops | $15.84 | |
| Mon 21 Jul | 20:48 | sends RTP to another customer here | $81.27 |  |
| Mon 21 Jul | | card spending: 1 payment at shops | $6.89 | |
| Tue 22 Jul | 02:54 | logs in | | |
| Tue 22 Jul | | card spending: 2 payments at shops | $146.61 | |
| Wed 23 Jul | | card spending: 1 payment at shops | $9.89 | |
| Thu 24 Jul | 08:37 | sends ACH to a biller | $68.68 |  |
| Thu 24 Jul | | card spending: 1 payment at shops | $79.17 | |
| Fri 25 Jul | | card spending: 1 payment at shops | $12.17 | |
| Sat 26 Jul | 08:48 | sends P2P to another customer here | $331.14 |  |
| Sun 27 Jul | | card spending: 1 payment at shops | $8.14 | |
| Mon 28 Jul | | card spending: 2 payments at shops | $26.17 | |
| Tue 29 Jul | | card spending: 2 payments at shops | $33.06 | |
| Thu 31 Jul | 08:46 | receives ACH from an employer | $1,413.00 |  |
| Thu 31 Jul | | card spending: 1 payment at shops | $27.18 | |

Realistic? yes / no. Notes:

### N31: ordinary customer

age band 18-29, Bradford, PA, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 27 Feb | | card spending: 2 payments at shops | $262.84 | |
| Sat 01 Mar | 17:26 | logs in | | |
| Mon 03 Mar | 06:42 | sends ACH to a biller | $2,457.92 |  |
| Tue 04 Mar | 18:52 | logs in | | |
| Wed 05 Mar | 16:31 | logs in | | |
| Thu 06 Mar | 06:39 | sends ACH to a biller | $46.32 |  |
| Thu 06 Mar | 16:01 | logs in | | |
| Thu 06 Mar | 18:56 | logs in | | |
| Fri 07 Mar | 07:08 | receives ACH from a small business here | $1,202.65 |  |
| Fri 07 Mar | | card spending: 1 payment at shops | $46.35 | |
| Sat 08 Mar | 14:56 | logs in | | |
| Sun 09 Mar | | card spending: 1 payment at shops | $86.64 | |

Realistic? yes / no. Notes:

### N32: ordinary customer

age band 40-49, Pensacola-Ferry Pass-Brent, FL, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Mon 01 Sep | 16:50 | logs in | | |
| Fri 05 Sep | 16:27 | sends CHECK to a biller | $251.95 |  |
| Fri 05 Sep | 23:16 | logs in | | |
| Mon 08 Sep | 12:42 | logs in | | |
| Mon 08 Sep | 22:46 | logs in | | |
| Mon 08 Sep | | card spending: 1 payment at shops | $17.13 | |
| Tue 09 Sep | 15:16 | logs in | | |
| Tue 09 Sep | 23:30 | logs in | | |
| Wed 10 Sep | | card spending: 1 payment at shops | $92.83 | |
| Thu 11 Sep | 06:42 | sends ACH to a biller | $263.94 |  |
| Thu 11 Sep | 14:16 | logs in | | |
| Thu 11 Sep | 19:15 | logs in | | |
| Fri 12 Sep | | card spending: 2 payments at shops | $125.07 | |

Realistic? yes / no. Notes:

### N33: ordinary customer

age band 18-29, New York-Newark-Jersey City, NY-NJ, banks mainly by branch and phone, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sun 13 Jul | | card spending: 2 payments at shops | $34.65 | |
| Tue 15 Jul | | card spending: 1 payment at shops | $7.09 | |
| Wed 16 Jul | 06:10 | sends ACH to a biller | $40.79 |  |
| Wed 16 Jul | | card spending: 1 payment at shops | $4.59 | |
| Mon 21 Jul | | card spending: 1 payment at shops | $54.88 | |
| Thu 24 Jul | | card spending: 2 payments at shops | $42.72 | |

Realistic? yes / no. Notes:

### N34: ordinary customer

age band 30-39, New York-Newark-Jersey City, NY-NJ, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 22 Aug | 05:41 | receives ACH from an employer | $1,114.08 |  |
| Fri 22 Aug | 09:13 | logs in | | |
| Sat 23 Aug | 20:26 | logs in | | |
| Sun 24 Aug | 13:09 | logs in | | |
| Sun 24 Aug | 21:28 | logs in | | |
| Sun 24 Aug | | card spending: 1 payment at shops | $12.25 | |
| Tue 26 Aug | 05:19 | sends CHECK to a biller | $2,339.67 |  |
| Tue 26 Aug | 08:52 | receives P2P from another customer here | $89.69 |  |
| Tue 26 Aug | 22:12 | sends ACH to a person at another bank | $3,700.18 |  |
| Tue 26 Aug | | card spending: 2 payments at shops | $46.20 | |
| Wed 27 Aug | 17:49 | receives P2P from another customer here | $23.80 |  |
| Wed 27 Aug | 18:12 | receives P2P from another customer here | $60.22 |  |
| Wed 27 Aug | | card spending: 1 payment at shops | $3.89 | |
| Thu 28 Aug | 04:09 | sends ACH to a biller | $160.42 |  |
| Thu 28 Aug | | card spending: 2 payments at shops | $92.41 | |
| Fri 29 Aug | 14:15 | logs in | | |
| Sat 30 Aug | | card spending: 1 payment at shops | $34.33 | |
| Sun 31 Aug | 21:47 | sends P2P to a small business here | $3.92 |  |
| Sun 31 Aug | | card spending: 2 payments at shops | $27.31 | |
| Mon 01 Sep | 17:00 | logs in | | |
| Mon 01 Sep | | card spending: 1 payment at shops | $1.35 | |
| Tue 02 Sep | 11:11 | logs in | | |
| Tue 02 Sep | | card spending: 2 payments at shops | $52.62 | |
| Wed 03 Sep | 09:40 | logs in | | |
| Wed 03 Sep | 20:22 | logs in | | |
| Wed 03 Sep | | card spending: 1 payment at shops | $25.82 | |
| Thu 04 Sep | | card spending: 3 payments at shops | $116.60 | |

Realistic? yes / no. Notes:

### N35: ordinary customer

age band 40-49, Minneapolis-St. Paul-Bloomington, MN-WI, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sun 20 Apr | 07:01 | logs in | | |
| Sun 20 Apr | 12:22 | logs in | | |
| Sun 20 Apr | 12:48 | adds a new payee: a person at another bank | | |
| Sun 20 Apr | 12:59 | sends P2P to a person at another bank (new payee) | $153.89 |  |
| Sun 20 Apr | 14:15 | logs in | | |
| Sun 20 Apr | 22:22 | sends P2P to a person at another bank | $278.23 |  |
| Sun 20 Apr | | card spending: 2 payments at shops | $58.06 | |
| Mon 21 Apr | 07:07 | sends ACH to a biller | $206.28 |  |
| Mon 21 Apr | 07:37 | sends ACH to a biller | $238.22 |  |
| Tue 22 Apr | | card spending: 2 payments at shops | $281.19 | |
| Wed 23 Apr | | card spending: 1 payment at shops | $828.45 | |
| Thu 24 Apr | | card spending: 1 payment at shops | $21.88 | |
| Sat 26 Apr | 11:33 | logs in | | |
| Sun 27 Apr | 11:17 | logs in | | |
| Sun 27 Apr | | card spending: 1 payment at shops | $89.91 | |
| Tue 29 Apr | 05:51 | logs in | | |
| Tue 29 Apr | 16:16 | logs in | | |
| Tue 29 Apr | | card spending: 2 payments at shops | $120.81 | |
| Thu 01 May | 05:22 | sends ACH to a biller | $118.24 |  |
| Thu 01 May | 06:56 | sends ACH to a biller | $70.74 |  |
| Fri 02 May | 07:27 | receives ACH from a small business here | $1,602.23 |  |

Realistic? yes / no. Notes:

### N36: ordinary customer

age band 50-59, Burlington-South Burlington, VT, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Wed 12 Mar | 16:46 | sends P2P to another customer here | $66.73 |  |
| Thu 13 Mar | 12:36 | sends P2P to a person at another bank | $78.44 |  |
| Thu 13 Mar | | card spending: 5 payments at shops | $109.97 | |
| Fri 14 Mar | | card spending: 2 payments at shops | $61.35 | |
| Sat 15 Mar | 20:14 | sends P2P to another customer here | $162.46 |  |
| Sat 15 Mar | | card spending: 2 payments at shops | $26.78 | |
| Sun 16 Mar | 13:04 | logs in | | |
| Sun 16 Mar | 14:56 | sends RTP to a person at another bank | $443.34 |  |
| Sun 16 Mar | | card spending: 3 payments at shops | $49.51 | |
| Mon 17 Mar | 16:04 | sends P2P to another customer here | $120.79 |  |
| Mon 17 Mar | 18:26 | logs in | | |
| Mon 17 Mar | | card spending: 2 payments at shops | $111.03 | |
| Tue 18 Mar | | card spending: 2 payments at shops | $96.18 | |
| Wed 19 Mar | | card spending: 1 payment at shops | $9.43 | |
| Thu 20 Mar | | card spending: 2 payments at shops | $174.33 | |
| Fri 21 Mar | 19:40 | logs in | | |
| Fri 21 Mar | 19:53 | logs in | | |
| Fri 21 Mar | | card spending: 3 payments at shops | $57.24 | |
| Sat 22 Mar | 05:36 | sends P2P to a person at another bank | $55.43 |  |
| Sat 22 Mar | | card spending: 4 payments at shops | $77.17 | |
| Sun 23 Mar | 19:57 | logs in | | |
| Sun 23 Mar | | card spending: 1 payment at shops | $48.58 | |
| Mon 24 Mar | 01:26 | adds a new payee: a person at another bank | | |
| Mon 24 Mar | 08:00 | sends P2P to a person at another bank (new payee) | $70.78 |  |
| Tue 25 Mar | 06:28 | sends ACH to a biller | $149.68 |  |
| Tue 25 Mar | | card spending: 3 payments at shops | $43.19 | |

Realistic? yes / no. Notes:

### N37: ordinary customer

age band 18-29, Morgantown, WV, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sun 23 Feb | 05:55 | logs in | | |
| Sun 23 Feb | 14:01 | logs in | | |
| Sun 23 Feb | 14:57 | logs in | | |
| Mon 24 Feb | 17:30 | logs in | | |
| Mon 24 Feb | 20:32 | logs in | | |
| Mon 24 Feb | | card spending: 3 payments at shops | $174.12 | |
| Wed 26 Feb | | card spending: 1 payment at shops | $19.20 | |
| Thu 27 Feb | 08:33 | logs in | | |
| Thu 27 Feb | 16:04 | logs in | | |
| Thu 27 Feb | | card spending: 1 payment at shops | $10.97 | |
| Fri 28 Feb | 08:47 | logs in | | |
| Sun 02 Mar | 08:07 | logs in | | |
| Sun 02 Mar | | card spending: 1 payment at shops | $6.74 | |
| Mon 03 Mar | 08:34 | sends ACH to a biller | $80.04 |  |
| Mon 03 Mar | 18:01 | sends P2P to a small business here | $12.60 |  |
| Mon 03 Mar | | card spending: 1 payment at shops | $24.87 | |
| Wed 05 Mar | 19:13 | logs in | | |
| Wed 05 Mar | | card spending: 2 payments at shops | $16.57 | |
| Thu 06 Mar | 07:17 | logs in | | |
| Thu 06 Mar | 12:44 | logs in | | |
| Thu 06 Mar | | card spending: 1 payment at shops | $6.15 | |
| Fri 07 Mar | 05:48 | logs in | | |
| Fri 07 Mar | 06:47 | receives ACH from an employer | $1,586.24 |  |
| Fri 07 Mar | 10:16 | logs in | | |
| Fri 07 Mar | 13:55 | receives P2P from another customer here | $53.34 |  |
| Fri 07 Mar | | card spending: 1 payment at shops | $2.66 | |
| Sat 08 Mar | 15:36 | logs in | | |
| Sat 08 Mar | 20:47 | logs in | | |

Realistic? yes / no. Notes:

### N38: ordinary customer

age band 50-59, Tampa-St. Petersburg-Clearwater, FL, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Wed 13 Aug | 10:08 | logs in | | |
| Thu 14 Aug | 11:35 | logs in | | |
| Thu 14 Aug | 16:03 | logs in | | |
| Fri 15 Aug | 05:58 | receives ACH from an employer | $1,479.82 |  |
| Sat 16 Aug | 16:58 | logs in | | |
| Sun 17 Aug | | card spending: 1 payment at shops | $63.04 | |
| Tue 19 Aug | | card spending: 1 payment at shops | $40.36 | |
| Wed 20 Aug | 14:24 | logs in | | |
| Wed 20 Aug | 19:00 | logs in | | |
| Wed 20 Aug | | card spending: 1 payment at shops | $17.75 | |
| Thu 21 Aug | 17:39 | logs in | | |
| Fri 22 Aug | 12:09 | logs in | | |
| Sat 23 Aug | 11:31 | logs in | | |
| Sun 24 Aug | 05:35 | logs in | | |
| Tue 26 Aug | 08:46 | sends ACH to a biller | $164.53 |  |
| Tue 26 Aug | 19:54 | logs in | | |

Realistic? yes / no. Notes:

### N39: ordinary customer

age band 40-49, New York-Newark-Jersey City, NY-NJ, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 07 Aug | | card spending: 1 payment at shops | $29.54 | |
| Fri 08 Aug | 15:00 | logs in | | |
| Sun 10 Aug | 07:08 | logs in | | |
| Sun 10 Aug | | card spending: 3 payments at shops | $329.00 | |
| Mon 11 Aug | 07:40 | sends ACH to a biller | $15.99 |  |
| Mon 11 Aug | 08:18 | sends ACH to a biller | $79.70 |  |
| Mon 11 Aug | | card spending: 1 payment at shops | $158.31 | |
| Fri 15 Aug | 09:59 | receives ACH from an employer | $2,562.79 |  |
| Sun 17 Aug | 15:02 | logs in | | |
| Sun 17 Aug | 17:01 | logs in | | |
| Mon 18 Aug | | card spending: 3 payments at shops | $365.79 | |
| Tue 19 Aug | 04:09 | sends CHECK to a biller | $110.02 |  |
| Tue 19 Aug | 10:04 | logs in | | |

Realistic? yes / no. Notes:

### N40: ordinary customer

age band 30-39, San Francisco-Oakland-Fremont, CA, banks mainly by branch and phone, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Mon 24 Feb | 16:49 | sends P2P to another customer here | $25.06 |  |
| Tue 25 Feb | | card spending: 1 payment at shops | $43.34 | |
| Thu 27 Feb | | card spending: 3 payments at shops | $105.48 | |
| Fri 28 Feb | 05:14 | receives ACH from an employer | $1,370.18 |  |
| Fri 28 Feb | | card spending: 1 payment at shops | $62.07 | |
| Sun 02 Mar | 14:05 | sends P2P to a person at another bank | $20.52 |  |
| Tue 04 Mar | | card spending: 1 payment at shops | $51.31 | |
| Wed 05 Mar | 04:22 | sends P2P to another customer here | $95.78 |  |
| Wed 05 Mar | | card spending: 1 payment at shops | $24.50 | |
| Thu 06 Mar | 20:00 | sends RTP to a person at another bank | $1,516.73 |  |
| Thu 06 Mar | | card spending: 1 payment at shops | $12.76 | |
| Sat 08 Mar | | card spending: 1 payment at shops | $8.25 | |

Realistic? yes / no. Notes:

### N41: ordinary customer

age band 40-49, Chicago-Naperville-Elgin, IL-IN, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sun 20 Apr | | card spending: 1 payment at shops | $69.60 | |
| Mon 21 Apr | | card spending: 1 payment at shops | $40.52 | |
| Tue 22 Apr | | card spending: 1 payment at shops | $77.13 | |
| Wed 23 Apr | | card spending: 1 payment at shops | $68.66 | |
| Thu 24 Apr | | card spending: 1 payment at shops | $27.71 | |
| Sat 26 Apr | 01:02 | logs in | | |
| Sat 26 Apr | | card spending: 1 payment at shops | $23.49 | |
| Mon 28 Apr | 01:01 | sends ACH to a biller | $20.09 |  |
| Fri 02 May | 08:55 | logs in | | |

Realistic? yes / no. Notes:

### N42: ordinary customer

age band 18-29, Houston-Pasadena-The Woodlands, TX, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Wed 02 Apr | | card spending: 1 payment at shops | $18.01 | |
| Thu 03 Apr | 20:19 | receives P2P from another customer here | $13.67 |  |
| Thu 03 Apr | | card spending: 1 payment at shops | $11.96 | |
| Fri 04 Apr | | card spending: 1 payment at shops | $41.69 | |
| Sat 05 Apr | 17:33 | logs in | | |
| Mon 07 Apr | 19:07 | logs in | | |
| Tue 08 Apr | | card spending: 2 payments at shops | $40.66 | |
| Wed 09 Apr | 17:47 | receives P2P from another customer here | $21.60 |  |
| Fri 11 Apr | 06:25 | receives ACH from a small business here | $1,578.69 |  |
| Fri 11 Apr | | card spending: 1 payment at shops | $38.77 | |
| Sat 12 Apr | | card spending: 1 payment at shops | $28.22 | |
| Sun 13 Apr | | card spending: 1 payment at shops | $49.01 | |
| Mon 14 Apr | 09:26 | logs in | | |
| Tue 15 Apr | | card spending: 1 payment at shops | $18.87 | |

Realistic? yes / no. Notes:

### N43: ordinary customer

age band 50-59, Punta Gorda, FL, banks mainly by branch and phone, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 14 Aug | 20:41 | sends CHECK to a biller | $168.88 |  |
| Sun 17 Aug | | card spending: 1 payment at shops | $22.18 | |
| Wed 20 Aug | | card spending: 4 payments at shops | $154.28 | |
| Thu 21 Aug | 01:09 | adds a new payee: a person at another bank | | |
| Thu 21 Aug | | card spending: 1 payment at shops | $43.55 | |
| Fri 22 Aug | 16:06 | adds a new payee: a person at another bank | | |
| Fri 22 Aug | 16:08 | sends P2P to a person at another bank (new payee) | $40.26 |  |
| Sat 23 Aug | 16:50 | sends P2P to a person at another bank | $223.14 |  |
| Sun 24 Aug | | card spending: 2 payments at shops | $101.76 | |
| Mon 25 Aug | 16:14 | sends P2P to a small business here | $56.44 |  |
| Mon 25 Aug | | card spending: 1 payment at shops | $26.63 | |
| Tue 26 Aug | | card spending: 2 payments at shops | $44.88 | |

Realistic? yes / no. Notes:

### N44: ordinary customer

age band 60-69, Columbus, OH, banks mainly by branch and phone, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Mon 03 Mar | 06:57 | sends ACH to a biller | $153.59 |  |
| Mon 03 Mar | | card spending: 2 payments at shops | $111.22 | |
| Wed 05 Mar | 20:45 | logs in | | |
| Wed 05 Mar | 21:09 | logs in | | |
| Wed 05 Mar | | card spending: 1 payment at shops | $86.64 | |
| Fri 07 Mar | 04:28 | sends ACH to a biller | $3,051.44 |  |
| Mon 10 Mar | | card spending: 1 payment at shops | $38.59 | |
| Tue 11 Mar | | card spending: 1 payment at shops | $92.28 | |
| Sat 15 Mar | | card spending: 1 payment at shops | $110.58 | |

Realistic? yes / no. Notes:

### N45: ordinary customer

age band 18-29, Bennington, VT, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sat 16 Aug | 08:17 | logs in | | |
| Sat 16 Aug | 21:21 | sends P2P to a person at another bank | $33.37 |  |
| Sun 17 Aug | 17:25 | logs in | | |
| Sun 17 Aug | | card spending: 3 payments at shops | $266.69 | |
| Mon 18 Aug | 06:43 | logs in | | |
| Mon 18 Aug | | card spending: 1 payment at shops | $232.69 | |
| Tue 19 Aug | 16:52 | logs in | | |
| Thu 21 Aug | 09:36 | logs in | | |
| Fri 22 Aug | 08:52 | receives ACH from an employer | $1,499.78 |  |
| Fri 22 Aug | 15:57 | logs in | | |
| Sat 23 Aug | 17:53 | logs in | | |
| Mon 25 Aug | | card spending: 1 payment at shops | $54.53 | |
| Tue 26 Aug | 06:07 | sends ACH to a biller | $794.48 |  |
| Thu 28 Aug | 14:47 | logs in | | |

Realistic? yes / no. Notes:

### N46: ordinary customer

age band 60-69, Lafayette, LA, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Mon 25 Aug | 20:17 | logs in | | |
| Mon 25 Aug | | card spending: 1 payment at shops | $22.60 | |
| Tue 26 Aug | 04:50 | sends ACH to a biller | $33.79 |  |
| Tue 26 Aug | 08:43 | logs in | | |
| Tue 26 Aug | 12:26 | logs in | | |
| Tue 26 Aug | 13:29 | logs in | | |
| Tue 26 Aug | | card spending: 4 payments at shops | $116.14 | |
| Wed 27 Aug | 11:30 | logs in | | |
| Wed 27 Aug | 12:06 | logs in | | |
| Thu 28 Aug | 12:50 | logs in | | |
| Thu 28 Aug | 16:22 | logs in | | |
| Fri 29 Aug | | card spending: 2 payments at shops | $90.25 | |
| Sat 30 Aug | 07:19 | logs in | | |
| Sat 30 Aug | 10:44 | logs in | | |
| Sat 30 Aug | | card spending: 3 payments at shops | $73.59 | |
| Sun 31 Aug | 09:17 | logs in | | |
| Sun 31 Aug | 16:26 | logs in | | |
| Mon 01 Sep | 09:54 | logs in | | |
| Mon 01 Sep | 12:41 | logs in | | |
| Mon 01 Sep | 20:17 | logs in | | |
| Mon 01 Sep | | card spending: 2 payments at shops | $100.63 | |
| Tue 02 Sep | 09:02 | logs in | | |
| Tue 02 Sep | 12:33 | logs in | | |
| Tue 02 Sep | 14:15 | sends ACH to a person at another bank | $336.40 |  |
| Tue 02 Sep | | card spending: 1 payment at shops | $24.41 | |
| Wed 03 Sep | 02:47 | logs in | | |
| Wed 03 Sep | | card spending: 2 payments at shops | $159.22 | |
| Thu 04 Sep | 09:47 | logs in | | |
| Thu 04 Sep | 15:28 | logs in | | |
| Thu 04 Sep | | card spending: 1 payment at shops | $37.21 | |
| Fri 05 Sep | 07:16 | sends ACH to a biller | $62.62 |  |
| Fri 05 Sep | 20:08 | logs in | | |
| Fri 05 Sep | | card spending: 2 payments at shops | $192.93 | |
| Sat 06 Sep | | card spending: 1 payment at shops | $21.30 | |
| Sun 07 Sep | 09:52 | logs in | | |
| Sun 07 Sep | | card spending: 4 payments at shops | $204.65 | |

Realistic? yes / no. Notes:

### N47: ordinary customer

age band 50-59, New Bern, NC, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sun 27 Apr | 04:08 | logs in | | |
| Sun 27 Apr | 04:23 | logs in | | |
| Sun 27 Apr | 08:58 | logs in | | |
| Sun 27 Apr | 11:30 | adds a new payee: a person at another bank | | |
| Sun 27 Apr | 11:39 | sends P2P to a person at another bank (new payee) | $44.21 |  |
| Sun 27 Apr | | card spending: 2 payments at shops | $265.88 | |
| Mon 28 Apr | 08:55 | logs in | | |
| Mon 28 Apr | 10:17 | logs in | | |
| Mon 28 Apr | | card spending: 2 payments at shops | $149.19 | |
| Tue 29 Apr | 06:58 | logs in | | |
| Tue 29 Apr | 18:28 | sends P2P to a person at another bank | $169.53 |  |
| Tue 29 Apr | | card spending: 1 payment at shops | $59.83 | |
| Wed 30 Apr | 04:30 | logs in | | |
| Wed 30 Apr | 08:55 | receives ACH from an employer | $1,564.91 |  |
| Wed 30 Apr | 20:24 | logs in | | |
| Thu 01 May | 11:11 | sends P2P to a person at another bank | $72.95 |  |
| Thu 01 May | 15:57 | logs in | | |
| Thu 01 May | 16:18 | logs in | | |
| Thu 01 May | | card spending: 1 payment at shops | $53.95 | |
| Fri 02 May | 09:19 | logs in | | |
| Fri 02 May | 11:37 | logs in | | |
| Fri 02 May | 16:59 | logs in | | |
| Fri 02 May | 17:22 | sends P2P to a person at another bank | $33.48 |  |
| Fri 02 May | | card spending: 1 payment at shops | $22.94 | |
| Sat 03 May | 08:17 | logs in | | |
| Sat 03 May | 13:51 | logs in | | |
| Sat 03 May | | card spending: 3 payments at shops | $234.89 | |
| Sun 04 May | 15:03 | logs in | | |
| Sun 04 May | 18:04 | logs in | | |
| Sun 04 May | | card spending: 2 payments at shops | $38.56 | |
| Mon 05 May | 09:35 | logs in | | |
| Tue 06 May | 08:03 | logs in | | |
| Tue 06 May | 11:36 | sends ACH to a person at another bank | $782.95 |  |
| Tue 06 May | 22:47 | logs in | | |
| Wed 07 May | | card spending: 2 payments at shops | $75.67 | |
| Thu 08 May | 06:43 | sends CHECK to a biller | $29.77 |  |
| Thu 08 May | 19:59 | logs in | | |
| Sat 10 May | 21:40 | logs in | | |
| Sat 10 May | | card spending: 2 payments at shops | $271.01 | |

Realistic? yes / no. Notes:

### N48: ordinary customer

age band 40-49, Pittsburgh, PA, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 21 Aug | 09:30 | sends ACH to a biller | $213.70 |  |
| Fri 22 Aug | 12:18 | logs in | | |
| Fri 22 Aug | 13:31 | logs in | | |
| Fri 22 Aug | 18:30 | logs in | | |
| Sat 23 Aug | 18:24 | logs in | | |
| Sun 24 Aug | 00:45 | logs in | | |
| Sun 24 Aug | 11:39 | logs in | | |
| Sun 24 Aug | 19:58 | logs in | | |
| Mon 25 Aug | 06:19 | logs in | | |
| Mon 25 Aug | 14:21 | logs in | | |
| Mon 25 Aug | 18:57 | logs in | | |
| Mon 25 Aug | 21:41 | logs in | | |
| Mon 25 Aug | 22:46 | logs in | | |
| Tue 26 Aug | 10:49 | logs in | | |
| Tue 26 Aug | 21:20 | logs in | | |
| Tue 26 Aug | 23:52 | logs in | | |
| Wed 27 Aug | 04:15 | sends ACH to a biller | $246.19 |  |
| Wed 27 Aug | 11:27 | logs in | | |
| Wed 27 Aug | 15:34 | sends ACH to a biller | $139.35 |  |
| Thu 28 Aug | 12:35 | logs in | | |
| Thu 28 Aug | 14:46 | logs in | | |
| Thu 28 Aug | 19:44 | logs in | | |
| Thu 28 Aug | | card spending: 2 payments at shops | $223.38 | |
| Fri 29 Aug | 12:47 | logs in | | |
| Fri 29 Aug | 14:13 | receives ACH from an employer | $2,813.83 |  |
| Fri 29 Aug | | card spending: 2 payments at shops | $131.81 | |
| Sat 30 Aug | 10:30 | logs in | | |
| Sat 30 Aug | 10:58 | logs in | | |
| Sat 30 Aug | 12:25 | logs in | | |
| Sat 30 Aug | 19:59 | logs in | | |
| Sat 30 Aug | | card spending: 1 payment at shops | $13.93 | |
| Sun 31 Aug | 18:53 | logs in | | |
| Sun 31 Aug | 19:03 | logs in | | |
| Sun 31 Aug | | card spending: 1 payment at shops | $12.98 | |
| Mon 01 Sep | 07:36 | logs in | | |
| Mon 01 Sep | 10:23 | logs in | | |
| Mon 01 Sep | 11:51 | logs in | | |
| Tue 02 Sep | 04:18 | logs in | | |
| Tue 02 Sep | | card spending: 1 payment at shops | $34.62 | |
| Wed 03 Sep | 14:54 | logs in | | |
| Wed 03 Sep | | card spending: 3 payments at shops | $242.52 | |

Realistic? yes / no. Notes:

### N49: ordinary customer

age band 18-29, Dallas-Fort Worth-Arlington, TX, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Mon 17 Feb | 02:05 | logs in | | |
| Mon 17 Feb | | card spending: 1 payment at shops | $22.75 | |
| Wed 19 Feb | | card spending: 1 payment at shops | $20.08 | |
| Thu 20 Feb | | card spending: 2 payments at shops | $115.38 | |
| Sat 22 Feb | 16:17 | receives P2P from another customer here | $41.51 |  |
| Sat 22 Feb | | card spending: 1 payment at shops | $29.93 | |
| Sun 23 Feb | 12:21 | logs in | | |
| Mon 24 Feb | 05:03 | sends CHECK to a biller | $133.42 |  |
| Mon 24 Feb | 17:06 | adds a new payee: a person at another bank | | |
| Mon 24 Feb | 18:11 | logs in | | |
| Mon 24 Feb | 18:54 | sends P2P to a person at another bank (new payee) | $40.15 |  |
| Wed 26 Feb | | card spending: 1 payment at shops | $9.73 | |
| Sat 01 Mar | 15:13 | logs in | | |
| Sat 01 Mar | | card spending: 2 payments at shops | $57.56 | |

Realistic? yes / no. Notes:

### N50: ordinary customer

age band 80+, Yuba City, CA, banks mainly by app or online, customer since before the run. Two weeks, no scam.

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Wed 20 Aug | 02:16 | logs in | | |
| Wed 20 Aug | 18:21 | logs in | | |
| Thu 21 Aug | | card spending: 1 payment at shops | $7.02 | |
| Fri 22 Aug | 10:06 | sends CHECK to a biller | $100.85 |  |
| Sat 23 Aug | | card spending: 2 payments at shops | $44.42 | |
| Sun 24 Aug | 18:01 | logs in | | |
| Sun 24 Aug | | card spending: 1 payment at shops | $37.11 | |
| Mon 25 Aug | 03:29 | logs in | | |
| Mon 25 Aug | 10:37 | logs in | | |
| Tue 26 Aug | 19:44 | logs in | | |
| Tue 26 Aug | | card spending: 2 payments at shops | $89.68 | |
| Wed 27 Aug | 05:46 | receives ACH from a government payer | $1,332.21 |  |
| Wed 27 Aug | 06:18 | logs in | | |
| Wed 27 Aug | 07:14 | logs in | | |
| Fri 29 Aug | 09:09 | logs in | | |
| Sat 30 Aug | 22:06 | logs in | | |
| Sat 30 Aug | | card spending: 1 payment at shops | $16.98 | |
| Sun 31 Aug | 09:58 | logs in | | |
| Sun 31 Aug | 17:02 | logs in | | |
| Sun 31 Aug | 19:44 | logs in | | |
| Sun 31 Aug | | card spending: 1 payment at shops | $3.77 | |
| Mon 01 Sep | 13:31 | logs in | | |

Realistic? yes / no. Notes:

## Scam victims

### S01: scam victim

age band 18-29, Deming, NM, banks mainly by app or online, customer joined on day 34.

investment scam. Bank: went ahead despite the warning. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 23 May | | card spending: 1 payment at shops | $31.33 | |
| Sun 25 May | | card spending: 1 payment at shops | $29.18 | |
| Mon 26 May | 10:59 | adds a new payee: an account at another bank **(scam)** | | |
| Mon 26 May | 11:01 | sends P2P to an account at another bank (new payee) **(scam)** | $500.00 |  |
| Mon 26 May | 20:43 | sends P2P to another customer here | $67.02 |  |
| Mon 26 May | | card spending: 1 payment at shops | $17.79 | |
| Tue 27 May | | card spending: 1 payment at shops | $9.04 | |
| Wed 28 May | | card spending: 1 payment at shops | $66.44 | |
| Fri 30 May | | card spending: 2 payments at shops | $130.76 | |
| Sun 01 Jun | 11:27 | logs in | | |
| Sun 01 Jun | | card spending: 2 payments at shops | $103.07 | |
| Tue 03 Jun | 07:28 | logs in | | |
| Wed 04 Jun | | card spending: 3 payments at shops | $108.20 | |
| Thu 05 Jun | 16:21 | logs in | | |
| Thu 05 Jun | 21:23 | sends P2P to an account at another bank **(scam)** | $2,771.06 |  |
| Fri 06 Jun | 06:55 | sends ACH to a biller | $73.21 |  |
| Fri 06 Jun | | card spending: 1 payment at shops | $69.04 | |
| Sat 07 Jun | 14:13 | logs in | | |
| Sat 07 Jun | 15:09 | logs in | | |
| Sat 07 Jun | 22:46 | logs in | | |
| Sat 07 Jun | | card spending: 1 payment at shops | $85.69 | |
| Sun 08 Jun | 13:28 | logs in | | |
| Mon 09 Jun | | card spending: 1 payment at shops | $20.88 | |
| Tue 10 Jun | 14:29 | logs in | | |
| Tue 10 Jun | 17:50 | adds a new payee: an account at another bank **(scam)** | | |
| Tue 10 Jun | 17:55 | sends RTP to an account at another bank (new payee) **(scam)** | $4,710.79 | warn |
| Wed 11 Jun | | card spending: 1 payment at shops | $20.33 | |
| Fri 13 Jun | 06:47 | logs in | | |
| Fri 13 Jun | 17:54 | sends P2P to a person at another bank | $20.26 |  |
| Sat 14 Jun | 07:19 | sends P2P to a small business here | $20.58 |  |
| Sat 14 Jun | | card spending: 1 payment at shops | $21.91 | |
| Sun 15 Jun | 11:57 | logs in | | |
| Mon 16 Jun | 23:08 | sends ACH to a biller | $63.34 |  |
| Mon 16 Jun | | card spending: 3 payments at shops | $287.64 | |
| Tue 17 Jun | | card spending: 1 payment at shops | $132.16 | |
| Wed 18 Jun | | card spending: 1 payment at shops | $86.25 | |
| Thu 19 Jun | 18:02 | logs in | | |
| Thu 19 Jun | | card spending: 1 payment at shops | $44.97 | |
| Sat 21 Jun | 13:39 | sends P2P to a person at another bank | $65.55 |  |
| Sat 21 Jun | 20:17 | logs in | | |
| Sat 21 Jun | | card spending: 1 payment at shops | $32.98 | |
| Sun 22 Jun | 14:12 | sends RTP to an account at another bank **(scam)** | $8,008.35 |  |
| Sun 22 Jun | 20:04 | logs in | | |
| Mon 23 Jun | 08:20 | logs in | | |
| Mon 23 Jun | 22:03 | logs in | | |
| Wed 25 Jun | | card spending: 2 payments at shops | $70.16 | |
| Thu 26 Jun | 20:20 | logs in | | |
| Thu 26 Jun | | card spending: 2 payments at shops | $72.41 | |
| Fri 27 Jun | 12:46 | logs in | | |
| Fri 27 Jun | | card spending: 1 payment at shops | $43.48 | |
| Sat 28 Jun | 11:29 | logs in | | |
| Sat 28 Jun | 13:02 | sends P2P to another customer here | $188.94 |  |
| Sat 28 Jun | 19:51 | logs in | | |
| Sun 29 Jun | 04:08 | sends RTP to a person at another bank | $398.92 |  |
| Sun 29 Jun | | card spending: 1 payment at shops | $38.46 | |
| Mon 30 Jun | | card spending: 1 payment at shops | $86.20 | |
| Tue 01 Jul | | card spending: 1 payment at shops | $21.22 | |
| Thu 03 Jul | 09:45 | logs in | | |
| Thu 03 Jul | | card spending: 2 payments at shops | $199.85 | |
| Fri 04 Jul | 13:29 | logs in | | |
| Fri 04 Jul | | card spending: 1 payment at shops | $66.26 | |
| Sat 05 Jul | | card spending: 4 payments at shops | $182.37 | |

Realistic? yes / no. Notes:

### S02: scam victim

age band 70-79, San Diego-Chula Vista-Carlsbad, CA, banks mainly by app or online, customer since before the run.

romance scam. Bank: the bank did not step in. Victim reports after 21 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sat 06 Sep | 15:49 | sends P2P to a person at another bank | $47.54 |  |
| Sun 07 Sep | | card spending: 1 payment at shops | $7.61 | |
| Mon 08 Sep | 08:00 | sends P2P to another customer here | $54.22 |  |
| Tue 09 Sep | 07:06 | logs in | | |
| Tue 09 Sep | 08:13 | adds a new payee: an account at another bank **(scam)** | | |
| Tue 09 Sep | 08:15 | sends RTP to an account at another bank (new payee) **(scam)** | $261.77 |  |
| Tue 09 Sep | | card spending: 1 payment at shops | $11.05 | |
| Sun 14 Sep | 08:40 | logs in | | |
| Sun 14 Sep | 11:23 | sends RTP to an account at another bank **(scam)** | $509.35 |  |
| Sun 14 Sep | 17:36 | sends P2P to another customer here | $33.73 |  |
| Sun 14 Sep | | card spending: 1 payment at shops | $12.19 | |
| Mon 15 Sep | 07:10 | sends ACH to a biller | $297.33 |  |
| Mon 15 Sep | 20:31 | logs in | | |
| Mon 15 Sep | | card spending: 2 payments at shops | $61.06 | |
| Tue 16 Sep | | card spending: 1 payment at shops | $63.10 | |
| Wed 17 Sep | 09:33 | sends CHECK to a biller | $67.73 |  |
| Wed 17 Sep | 12:29 | sends P2P to another customer here | $32.86 |  |
| Wed 17 Sep | | card spending: 1 payment at shops | $26.57 | |
| Fri 19 Sep | | card spending: 1 payment at shops | $96.67 | |
| Sat 20 Sep | 12:58 | sends P2P to a person at another bank | $57.08 |  |
| Sat 20 Sep | | card spending: 1 payment at shops | $23.11 | |
| Sun 21 Sep | 04:30 | logs in | | |
| Sun 21 Sep | | card spending: 1 payment at shops | $8.86 | |
| Tue 23 Sep | | card spending: 1 payment at shops | $25.54 | |
| Wed 24 Sep | 08:10 | sends ACH to a biller | $86.49 |  |
| Wed 24 Sep | 09:22 | receives ACH from a government payer | $1,699.67 |  |
| Wed 24 Sep | | card spending: 2 payments at shops | $41.90 | |
| Thu 25 Sep | 15:34 | logs in | | |
| Thu 25 Sep | | card spending: 2 payments at shops | $13.43 | |
| Fri 26 Sep | 07:23 | logs in | | |
| Fri 26 Sep | | card spending: 3 payments at shops | $133.25 | |

Realistic? yes / no. Notes:

### S03: scam victim

age band 50-59, Beaumont-Port Arthur, TX, banks mainly by app or online, customer since before the run.

impersonation government scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sun 25 May | 11:08 | logs in | | |
| Sun 25 May | 13:29 | logs in | | |
| Sun 25 May | 15:27 | logs in | | |
| Sun 25 May | 20:41 | logs in | | |
| Sun 25 May | | card spending: 1 payment at shops | $28.64 | |
| Mon 26 May | 14:43 | logs in | | |
| Mon 26 May | 18:53 | logs in | | |
| Mon 26 May | | card spending: 2 payments at shops | $204.04 | |
| Tue 27 May | 01:28 | logs in | | |
| Tue 27 May | 04:30 | sends ACH to a biller | $55.25 |  |
| Tue 27 May | | card spending: 1 payment at shops | $27.69 | |
| Wed 28 May | 08:48 | adds a new payee: an account at another bank **(scam)** | | |
| Wed 28 May | 08:54 | sends P2P to an account at another bank (new payee) **(scam)** | $3.72 |  |
| Wed 28 May | 20:16 | logs in | | |
| Thu 29 May | 08:38 | sends RTP to an account at another bank (new payee) **(scam)** | $3.72 |  |
| Thu 29 May | 11:58 | logs in | | |
| Thu 29 May | 17:24 | logs in | | |
| Thu 29 May | 22:47 | logs in | | |
| Fri 30 May | 08:56 | logs in | | |
| Fri 30 May | 09:00 | sends WIRE to an account at another bank **(scam)** | $3.72 |  |
| Sat 31 May | 11:16 | logs in | | |
| Sat 31 May | | card spending: 2 payments at shops | $261.53 | |
| Sun 01 Jun | 03:42 | logs in | | |
| Sun 01 Jun | 10:26 | logs in | | |
| Sun 01 Jun | | card spending: 2 payments at shops | $84.77 | |
| Mon 02 Jun | | card spending: 1 payment at shops | $354.62 | |
| Tue 03 Jun | 05:11 | sends ACH to a biller | $2,470.43 |  |
| Fri 06 Jun | 04:46 | receives ACH from an employer | $777.36 |  |
| Fri 06 Jun | 08:04 | logs in | | |
| Fri 06 Jun | 22:42 | logs in | | |
| Fri 06 Jun | | card spending: 1 payment at shops | $163.44 | |
| Sat 07 Jun | 10:51 | logs in | | |
| Mon 09 Jun | 10:33 | logs in | | |
| Mon 09 Jun | | card spending: 2 payments at shops | $113.75 | |
| Tue 10 Jun | 05:16 | sends ACH to a biller | $69.79 |  |
| Tue 10 Jun | 19:57 | sends P2P to a small business here | $14.26 |  |
| Tue 10 Jun | 20:43 | sends P2P to another customer here | $81.26 |  |
| Wed 11 Jun | | card spending: 2 payments at shops | $85.47 | |
| Thu 12 Jun | | card spending: 1 payment at shops | $30.17 | |
| Fri 13 Jun | | card spending: 1 payment at shops | $11.77 | |

Realistic? yes / no. Notes:

### S04: scam victim

age band 18-29, Morristown, TN, banks mainly by app or online, customer since before the run.

impersonation bank scam, coached on the phone by the scammer. Bank: the bank did not step in. Victim reports after 2 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Tue 17 Jun | 19:15 | sends ACH to a person at another bank | $492.96 |  |
| Tue 17 Jun | | card spending: 2 payments at shops | $60.04 | |
| Thu 19 Jun | 15:10 | adds a new payee: an account at another bank **(scam)** | | |
| Thu 19 Jun | 15:15 | sends FEDNOW to an account at another bank (new payee) **(scam)** | $279.50 |  |
| Thu 19 Jun | 15:24 | sends FEDNOW to an account at another bank (new payee) **(scam)** | $279.50 |  |
| Thu 19 Jun | 18:45 | logs in | | |
| Thu 19 Jun | 20:39 | logs in | | |
| Fri 20 Jun | 14:02 | sends ACH to a biller | $242.17 |  |
| Fri 20 Jun | | card spending: 2 payments at shops | $136.72 | |
| Sat 21 Jun | 11:29 | reports a payment to the bank as scam **(scam)** | $279.50 | |
| Sat 21 Jun | 11:29 | reports a payment to the bank as scam **(scam)** | $279.50 | |
| Mon 23 Jun | | card spending: 1 payment at shops | $60.19 | |
| Tue 24 Jun | | card spending: 2 payments at shops | $67.42 | |
| Wed 25 Jun | 08:05 | sends ACH to a biller | $103.42 |  |
| Wed 25 Jun | | card spending: 1 payment at shops | $22.46 | |
| Thu 26 Jun | 20:26 | logs in | | |
| Thu 26 Jun | | card spending: 1 payment at shops | $21.49 | |
| Sat 28 Jun | 12:46 | logs in | | |
| Sat 28 Jun | | card spending: 1 payment at shops | $188.70 | |
| Sun 29 Jun | | card spending: 1 payment at shops | $32.19 | |
| Tue 01 Jul | | card spending: 1 payment at shops | $77.87 | |
| Wed 02 Jul | 15:22 | logs in | | |
| Wed 02 Jul | | card spending: 3 payments at shops | $75.77 | |

Realistic? yes / no. Notes:

### S05: scam victim

age band 40-49, Laredo, TX, banks mainly by app or online, customer since before the run.

impersonation business scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 18 Jul | 05:57 | receives ACH from an employer | $5,030.99 |  |
| Sat 19 Jul | | card spending: 2 payments at shops | $168.34 | |
| Sun 20 Jul | 08:30 | sends CARD to an account at another bank **(scam)** | $444.43 |  |
| Mon 21 Jul | | card spending: 1 payment at shops | $69.48 | |
| Tue 22 Jul | 13:36 | logs in | | |
| Fri 25 Jul | | card spending: 2 payments at shops | $126.98 | |
| Sun 27 Jul | 09:46 | logs in | | |
| Sun 27 Jul | | card spending: 1 payment at shops | $81.51 | |
| Mon 28 Jul | | card spending: 1 payment at shops | $46.01 | |
| Tue 29 Jul | 14:50 | logs in | | |
| Tue 29 Jul | 21:28 | logs in | | |
| Wed 30 Jul | | card spending: 1 payment at shops | $30.65 | |
| Thu 31 Jul | 10:51 | logs in | | |
| Thu 31 Jul | 13:45 | logs in | | |
| Fri 01 Aug | 07:17 | receives ACH from an employer | $5,152.69 |  |
| Sat 02 Aug | | card spending: 1 payment at shops | $23.12 | |

Realistic? yes / no. Notes:

### S06: scam victim

age band 50-59, Detroit-Warren-Dearborn, MI, banks mainly by branch and phone, customer since before the run.

tech support scam, coached on the phone by the scammer. Bank: the bank did not step in. Victim reports after 2 days (claim: unauthorised).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Wed 19 Feb | | card spending: 1 payment at shops | $17.76 | |
| Thu 20 Feb | | card spending: 1 payment at shops | $48.58 | |
| Fri 21 Feb | 09:31 | sends ACH to a person at another bank | $1,406.99 |  |
| Fri 21 Feb | 10:29 | sends CHECK to a biller | $49.36 |  |
| Fri 21 Feb | 15:18 | adds a new payee: an account at another bank **(scam)** | | |
| Fri 21 Feb | 15:21 | sends WIRE to an account at another bank (new payee) **(scam)** | $49.64 |  |
| Sun 23 Feb | 15:36 | reports a payment to the bank as unauthorised **(scam)** | $49.64 | |
| Tue 25 Feb | | card spending: 1 payment at shops | $4.93 | |
| Thu 27 Feb | | card spending: 2 payments at shops | $54.65 | |
| Fri 28 Feb | 08:11 | receives ACH from an employer | $1,459.57 |  |
| Fri 28 Feb | | card spending: 2 payments at shops | $20.90 | |
| Sat 01 Mar | | card spending: 1 payment at shops | $9.55 | |
| Sun 02 Mar | | card spending: 1 payment at shops | $36.89 | |
| Mon 03 Mar | | card spending: 1 payment at shops | $20.98 | |
| Tue 04 Mar | 07:08 | logs in | | |
| Wed 05 Mar | 06:14 | sends ACH to a biller | $44.09 |  |
| Wed 05 Mar | | card spending: 1 payment at shops | $40.79 | |
| Fri 07 Mar | | card spending: 1 payment at shops | $114.79 | |

Realistic? yes / no. Notes:

### S07: scam victim

age band 30-39, Detroit-Warren-Dearborn, MI, banks mainly by app or online, customer since before the run.

job scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Mon 24 Mar | 21:07 | logs in | | |
| Mon 24 Mar | 22:29 | logs in | | |
| Tue 25 Mar | 16:43 | sends ACH to a biller | $109.52 |  |
| Tue 25 Mar | | card spending: 1 payment at shops | $72.60 | |
| Wed 26 Mar | | card spending: 2 payments at shops | $33.44 | |
| Thu 27 Mar | 10:00 | receives CHECK from an account at another bank **(scam)** | $473.05 |  |
| Thu 27 Mar | 12:10 | logs in | | |
| Thu 27 Mar | 14:54 | logs in | | |
| Thu 27 Mar | | card spending: 1 payment at shops | $27.76 | |
| Fri 28 Mar | 20:00 | adds a new payee: an account at another bank **(scam)** | | |
| Fri 28 Mar | 20:03 | sends RTP to an account at another bank (new payee) **(scam)** | $430.05 |  |
| Fri 28 Mar | 20:27 | sends P2P to another customer here | $125.60 |  |
| Sat 29 Mar | 10:03 | logs in | | |
| Sun 30 Mar | 11:46 | logs in | | |
| Sun 30 Mar | 18:06 | logs in | | |
| Mon 31 Mar | | card spending: 1 payment at shops | $24.30 | |
| Wed 02 Apr | | card spending: 2 payments at shops | $146.39 | |
| Thu 03 Apr | 05:50 | logs in | | |
| Thu 03 Apr | 11:44 | logs in | | |
| Thu 03 Apr | 12:16 | logs in | | |
| Thu 03 Apr | 20:15 | logs in | | |
| Thu 03 Apr | | card spending: 1 payment at shops | $31.52 | |
| Fri 04 Apr | 08:38 | receives ACH from a small business here | $1,923.51 |  |
| Fri 04 Apr | | card spending: 1 payment at shops | $233.94 | |
| Sat 05 Apr | 10:28 | logs in | | |
| Sat 05 Apr | 12:32 | logs in | | |
| Sun 06 Apr | | card spending: 1 payment at shops | $74.50 | |
| Thu 10 Apr | 15:47 | logs in | | |
| Thu 10 Apr | 17:40 | adds a new payee: a person at another bank | | |
| Thu 10 Apr | 17:45 | sends P2P to a person at another bank (new payee) | $117.69 |  |
| Thu 10 Apr | 18:56 | logs in | | |

Realistic? yes / no. Notes:

### S08: scam victim

age band 18-29, Lancaster, PA, banks mainly by app or online, customer since before the run.

purchase non delivery scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Mon 07 Jul | | card spending: 2 payments at shops | $58.04 | |
| Tue 08 Jul | 13:35 | logs in | | |
| Wed 09 Jul | | card spending: 1 payment at shops | $17.43 | |
| Thu 10 Jul | 16:44 | sends CARD to an account at another bank **(scam)** | $135.60 |  |
| Sat 12 Jul | | card spending: 2 payments at shops | $62.46 | |
| Mon 14 Jul | 06:27 | sends ACH to a biller | $172.51 |  |
| Mon 14 Jul | | card spending: 3 payments at shops | $32.85 | |
| Tue 15 Jul | | card spending: 1 payment at shops | $32.16 | |
| Wed 16 Jul | 13:50 | sends ACH to a person at another bank | $543.88 |  |
| Thu 17 Jul | | card spending: 1 payment at shops | $3.60 | |
| Fri 18 Jul | | card spending: 3 payments at shops | $34.21 | |
| Sat 19 Jul | 22:36 | logs in | | |
| Sat 19 Jul | | card spending: 1 payment at shops | $3.95 | |
| Sun 20 Jul | 16:52 | logs in | | |
| Sun 20 Jul | | card spending: 1 payment at shops | $29.51 | |
| Mon 21 Jul | | card spending: 1 payment at shops | $19.87 | |
| Tue 22 Jul | 09:56 | sends ACH to a biller | $116.44 |  |
| Tue 22 Jul | 13:14 | sends P2P to a small business here | $18.29 |  |
| Tue 22 Jul | | card spending: 2 payments at shops | $11.07 | |
| Wed 23 Jul | | card spending: 2 payments at shops | $27.44 | |

Realistic? yes / no. Notes:

### S09: scam victim

a small business customer.

invoice redirection bec scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 09 May | 18:30 | logs in | | |
| Fri 09 May | 20:38 | sends ACH to another customer here | $1,967.83 |  |
| Mon 12 May | 07:45 | receives CARD from another customer here | $30.94 |  |
| Mon 12 May | 08:47 | logs in | | |
| Mon 12 May | 09:22 | sends ACH to a business at another bank | $26,432.13 |  |
| Mon 12 May | 09:31 | sends CHECK to a business at another bank | $3,104.09 |  |
| Mon 12 May | 13:05 | adds a new payee: an account at another bank **(scam)** | | |
| Mon 12 May | 13:17 | sends ACH to an account at another bank (new payee) **(scam)** | $133,651.64 |  |
| Mon 12 May | 15:48 | sends CHECK to a business at another bank | $19,627.16 |  |
| Tue 13 May | 13:25 | receives CREDIT_CARD from another customer here | $45.73 |  |
| Tue 13 May | 14:04 | sends CHECK to a business at another bank | $17,513.52 |  |
| Tue 13 May | 18:44 | logs in | | |
| Wed 14 May | 13:33 | logs in | | |
| Thu 15 May | 09:50 | sends ACH to a government payer | $9,063.90 |  |
| Thu 15 May | 15:31 | logs in | | |
| Fri 16 May | 09:26 | sends CHECK to a business at another bank | $25,530.46 |  |
| Fri 16 May | 10:45 | receives CREDIT_CARD from another customer here | $40.51 |  |
| Fri 16 May | 12:28 | sends CHECK to a business at another bank | $3,694.78 |  |
| Fri 16 May | 18:16 | logs in | | |
| Fri 16 May | 20:28 | receives CARD from another customer here | $37.26 |  |
| Mon 19 May | 08:07 | logs in | | |
| Mon 19 May | 17:06 | sends WIRE to a business at another bank | $66,819.49 |  |
| Tue 20 May | 10:26 | logs in | | |
| Wed 21 May | 09:40 | logs in | | |
| Wed 21 May | 09:45 | sends FEDNOW to a business at another bank | $2,447.74 |  |
| Wed 21 May | 15:44 | sends CHECK to a business at another bank | $1,634.93 |  |
| Wed 21 May | 16:32 | sends CHECK to a business at another bank | $1,733.95 |  |
| Thu 22 May | 08:41 | logs in | | |
| Thu 22 May | 09:45 | sends ACH to a business at another bank | $23,235.82 |  |
| Thu 22 May | 12:44 | sends CHECK to a business at another bank | $6,333.70 |  |
| Thu 22 May | 15:29 | sends CHECK to a business at another bank | $6,431.22 |  |
| Fri 23 May | 02:05 | sends ACH to another customer here | $1,967.83 |  |
| Fri 23 May | 05:05 | sends CHECK to a business at another bank | $8,663.12 |  |
| Fri 23 May | 05:39 | sends ACH to another customer here | $1,201.77 |  |
| Fri 23 May | 05:53 | sends ACH to a person at another bank | $1,681.51 |  |
| Fri 23 May | 05:54 | sends ACH to a person at another bank | $1,670.87 |  |
| Fri 23 May | 06:04 | sends ACH to a person at another bank | $1,782.73 |  |
| Fri 23 May | 07:30 | sends ACH to a person at another bank | $832.02 |  |
| Fri 23 May | 07:34 | sends ACH to a person at another bank | $3,211.75 |  |
| Fri 23 May | 08:17 | sends ACH to another customer here | $2,794.36 |  |
| Fri 23 May | 08:42 | sends ACH to a person at another bank | $1,590.50 |  |
| Fri 23 May | 14:35 | logs in | | |
| Fri 23 May | 16:39 | sends FEDNOW to a business at another bank | $1,283.70 |  |

Realistic? yes / no. Notes:

### S10: scam victim

age band 18-29, Valdosta, GA, banks mainly by app or online, customer since before the run.

investment scam. Bank: blocked: scammer adapted. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sun 01 Jun | 18:08 | receives P2P from another customer here | $47.26 |  |
| Mon 02 Jun | 12:05 | logs in | | |
| Mon 02 Jun | 13:25 | receives P2P from another customer here | $153.24 |  |
| Mon 02 Jun | 17:30 | sends P2P to another customer here | $47.80 |  |
| Tue 03 Jun | | card spending: 1 payment at shops | $43.35 | |
| Wed 04 Jun | 14:05 | adds a new payee: an account at another bank **(scam)** | | |
| Wed 04 Jun | 14:38 | logs in | | |
| Wed 04 Jun | 19:44 | sends RTP to an account at another bank (new payee) **(scam)** | $21.22 |  |
| Wed 04 Jun | | card spending: 1 payment at shops | $23.51 | |
| Thu 05 Jun | 20:33 | receives P2P from another customer here | $95.30 |  |
| Fri 06 Jun | 10:37 | receives P2P from another customer here | $79.38 |  |
| Sat 07 Jun | 03:10 | sends P2P to another customer here | $67.94 |  |
| Sat 07 Jun | 15:32 | receives P2P from another customer here | $64.89 |  |
| Sat 07 Jun | | card spending: 2 payments at shops | $174.83 | |
| Sun 08 Jun | 21:29 | logs in | | |
| Mon 09 Jun | | card spending: 2 payments at shops | $35.17 | |
| Tue 10 Jun | 09:52 | tries to send P2P to an account at another bank **(scam)** | $149.35 | block, did not go ahead |
| Tue 10 Jun | | card spending: 2 payments at shops | $59.93 | |
| Wed 11 Jun | 09:50 | adds a new payee: an account at another bank **(scam)** | | |
| Wed 11 Jun | 10:00 | sends ACH to an account at another bank (new payee) **(scam)** | $49.78 |  |
| Wed 11 Jun | 10:30 | sends ACH to an account at another bank (new payee) **(scam)** | $49.78 |  |
| Wed 11 Jun | 11:00 | sends ACH to an account at another bank (new payee) **(scam)** | $49.78 |  |
| Thu 12 Jun | 09:38 | logs in | | |
| Fri 13 Jun | 17:20 | sends P2P to a person at another bank | $63.18 |  |
| Fri 13 Jun | 19:02 | logs in | | |
| Sat 14 Jun | | card spending: 1 payment at shops | $11.68 | |
| Sun 15 Jun | 13:37 | receives RTP from another customer here | $317.46 |  |
| Mon 16 Jun | 10:00 | sends ACH to an account at another bank **(scam)** | $253.90 |  |
| Mon 16 Jun | | card spending: 1 payment at shops | $38.04 | |
| Fri 20 Jun | 13:28 | logs in | | |
| Sat 21 Jun | 13:09 | logs in | | |
| Sat 21 Jun | 15:18 | logs in | | |
| Sat 21 Jun | | card spending: 1 payment at shops | $17.88 | |
| Sun 22 Jun | | card spending: 2 payments at shops | $69.13 | |
| Mon 23 Jun | 08:35 | sends ACH to a biller | $104.46 |  |
| Mon 23 Jun | | card spending: 1 payment at shops | $33.73 | |
| Tue 24 Jun | 11:22 | logs in | | |
| Tue 24 Jun | | card spending: 1 payment at shops | $39.22 | |
| Thu 26 Jun | | card spending: 1 payment at shops | $69.06 | |
| Fri 27 Jun | | card spending: 1 payment at shops | $31.28 | |
| Sun 29 Jun | 09:26 | sends P2P to another customer here | $9.76 |  |
| Sun 29 Jun | | card spending: 4 payments at shops | $331.42 | |

Realistic? yes / no. Notes:

### S11: scam victim

age band 18-29, Houston-Pasadena-The Woodlands, TX, banks mainly by app or online, customer since before the run.

romance scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sun 15 Jun | 14:13 | logs in | | |
| Mon 16 Jun | 07:56 | sends ACH to a biller | $92.51 |  |
| Mon 16 Jun | 18:46 | logs in | | |
| Tue 17 Jun | 07:32 | sends ACH to a biller | $1,501.25 |  |
| Tue 17 Jun | 18:55 | adds a new payee: an account at another bank **(scam)** | | |
| Tue 17 Jun | 21:13 | sends P2P to an account at another bank (new payee) **(scam)** | $75.90 |  |
| Wed 18 Jun | | card spending: 1 payment at shops | $26.41 | |
| Fri 20 Jun | 11:30 | logs in | | |
| Fri 20 Jun | 18:31 | logs in | | |
| Fri 20 Jun | | card spending: 3 payments at shops | $80.19 | |
| Sat 21 Jun | 20:17 | logs in | | |
| Sun 22 Jun | 13:26 | sends P2P to a small business here | $18.76 |  |
| Sun 22 Jun | | card spending: 2 payments at shops | $123.91 | |
| Tue 24 Jun | 06:54 | sends ACH to a biller | $94.30 |  |
| Wed 25 Jun | 08:47 | logs in | | |
| Wed 25 Jun | 12:19 | sends RTP to an account at another bank **(scam)** | $149.08 |  |
| Fri 27 Jun | 10:11 | receives ACH from a small business here | $2,185.35 |  |
| Fri 27 Jun | 10:18 | logs in | | |
| Fri 27 Jun | 15:58 | logs in | | |
| Sat 28 Jun | 19:26 | logs in | | |
| Mon 30 Jun | 17:35 | logs in | | |
| Wed 02 Jul | 07:16 | logs in | | |
| Fri 04 Jul | 12:07 | logs in | | |
| Fri 04 Jul | 19:40 | logs in | | |
| Fri 04 Jul | | card spending: 1 payment at shops | $22.79 | |
| Sat 05 Jul | | card spending: 1 payment at shops | $17.93 | |
| Sun 06 Jul | | card spending: 1 payment at shops | $27.91 | |
| Mon 07 Jul | 11:02 | sends P2P to a person at another bank | $82.53 |  |
| Mon 07 Jul | 12:26 | sends P2P to another customer here | $45.52 |  |
| Mon 07 Jul | | card spending: 1 payment at shops | $35.53 | |
| Tue 08 Jul | 18:37 | logs in | | |
| Tue 08 Jul | 22:33 | sends P2P to another customer here | $29.52 |  |
| Tue 08 Jul | 23:10 | logs in | | |
| Tue 08 Jul | | card spending: 1 payment at shops | $49.88 | |
| Thu 10 Jul | 21:38 | logs in | | |
| Fri 11 Jul | 05:32 | receives ACH from a small business here | $2,185.35 |  |
| Fri 11 Jul | 16:37 | sends P2P to an account at another bank **(scam)** | $216.16 |  |
| Sat 12 Jul | 05:41 | logs in | | |
| Mon 14 Jul | 20:06 | logs in | | |
| Tue 15 Jul | 07:05 | sends ACH to a biller | $102.06 |  |
| Tue 15 Jul | 16:31 | logs in | | |
| Wed 16 Jul | 10:27 | logs in | | |
| Wed 16 Jul | 11:54 | logs in | | |
| Thu 17 Jul | 07:58 | sends ACH to a biller | $1,418.59 |  |
| Thu 17 Jul | 21:48 | sends P2P to an account at another bank **(scam)** | $313.43 |  |
| Fri 18 Jul | | card spending: 1 payment at shops | $68.47 | |
| Sat 19 Jul | | card spending: 1 payment at shops | $36.73 | |
| Sun 20 Jul | | card spending: 1 payment at shops | $67.43 | |
| Mon 21 Jul | 18:10 | logs in | | |
| Mon 21 Jul | 20:27 | logs in | | |
| Tue 22 Jul | 20:16 | logs in | | |
| Tue 22 Jul | 20:56 | logs in | | |
| Tue 22 Jul | | card spending: 1 payment at shops | $40.79 | |
| Thu 24 Jul | 08:27 | sends ACH to a biller | $88.57 |  |
| Thu 24 Jul | 14:19 | logs in | | |
| Thu 24 Jul | 19:29 | adds a new payee: an account at another bank **(scam)** | | |
| Thu 24 Jul | 19:30 | sends RTP to an account at another bank (new payee) **(scam)** | $454.48 |  |
| Thu 24 Jul | 20:35 | logs in | | |
| Fri 25 Jul | 09:27 | receives ACH from a small business here | $2,185.35 |  |
| Fri 25 Jul | 12:53 | logs in | | |
| Sat 26 Jul | 05:28 | logs in | | |
| Sat 26 Jul | 10:16 | logs in | | |
| Sun 27 Jul | | card spending: 2 payments at shops | $57.76 | |
| Wed 30 Jul | 08:51 | sends P2P to an account at another bank **(scam)** | $658.99 |  |
| Wed 30 Jul | 11:51 | logs in | | |
| Fri 01 Aug | 19:01 | logs in | | |
| Fri 01 Aug | | card spending: 1 payment at shops | $16.72 | |
| Sat 02 Aug | 10:35 | logs in | | |
| Sat 02 Aug | 18:13 | logs in | | |
| Sat 02 Aug | | card spending: 1 payment at shops | $31.58 | |
| Mon 04 Aug | 08:36 | sends RTP to an account at another bank **(scam)** | $955.54 |  |
| Mon 04 Aug | 22:55 | logs in | | |
| Mon 04 Aug | 23:12 | logs in | | |
| Wed 06 Aug | | card spending: 1 payment at shops | $16.91 | |
| Thu 07 Aug | 09:57 | logs in | | |
| Thu 07 Aug | 16:27 | sends P2P to another customer here | $22.22 |  |
| Fri 08 Aug | 05:49 | receives ACH from a small business here | $2,185.35 |  |
| Fri 08 Aug | 09:40 | logs in | | |
| Fri 08 Aug | | card spending: 1 payment at shops | $86.18 | |
| Sat 09 Aug | 11:58 | sends RTP to an account at another bank **(scam)** | $1,385.53 |  |
| Sat 09 Aug | | card spending: 1 payment at shops | $79.26 | |
| Sun 10 Aug | 17:35 | logs in | | |
| Mon 11 Aug | 09:28 | sends P2P to another customer here | $63.80 |  |
| Wed 13 Aug | 18:08 | logs in | | |
| Wed 13 Aug | 18:56 | logs in | | |
| Thu 14 Aug | 14:06 | logs in | | |
| Thu 14 Aug | 18:10 | logs in | | |
| Thu 14 Aug | | card spending: 1 payment at shops | $160.75 | |
| Fri 15 Aug | 07:21 | sends ACH to a biller | $99.02 |  |
| Fri 15 Aug | | card spending: 1 payment at shops | $156.93 | |
| Sun 17 Aug | 19:14 | sends P2P to another customer here | $95.98 |  |
| Mon 18 Aug | 07:49 | sends ACH to a biller | $1,526.40 |  |
| Mon 18 Aug | 14:49 | logs in | | |
| Wed 20 Aug | | card spending: 1 payment at shops | $53.65 | |
| Thu 21 Aug | 13:17 | logs in | | |
| Fri 22 Aug | 10:25 | receives ACH from a small business here | $2,185.35 |  |

Realistic? yes / no. Notes:

### S12: scam victim

age band 30-39, Portland-Vancouver-Hillsboro, OR-WA, banks mainly by app or online, customer since before the run.

impersonation government scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sun 07 Sep | | card spending: 1 payment at shops | $109.98 | |
| Mon 08 Sep | 06:54 | sends ACH to a biller | $69.93 |  |
| Mon 08 Sep | | card spending: 1 payment at shops | $18.59 | |
| Tue 09 Sep | | card spending: 2 payments at shops | $135.34 | |
| Wed 10 Sep | 13:18 | logs in | | |
| Wed 10 Sep | 16:42 | adds a new payee: an account at another bank **(scam)** | | |
| Wed 10 Sep | 16:43 | sends RTP to an account at another bank (new payee) **(scam)** | $10.00 |  |
| Wed 10 Sep | | card spending: 1 payment at shops | $16.70 | |
| Thu 11 Sep | 17:46 | sends P2P to a small business here | $12.93 |  |
| Thu 11 Sep | | card spending: 1 payment at shops | $31.31 | |
| Fri 12 Sep | 08:30 | receives ACH from an employer | $2,857.47 |  |
| Fri 12 Sep | 17:55 | logs in | | |
| Fri 12 Sep | | card spending: 1 payment at shops | $20.45 | |
| Sat 13 Sep | | card spending: 3 payments at shops | $63.63 | |
| Sun 14 Sep | | card spending: 1 payment at shops | $17.67 | |
| Mon 15 Sep | 06:02 | sends ACH to a biller | $142.47 |  |
| Mon 15 Sep | | card spending: 2 payments at shops | $108.78 | |
| Tue 16 Sep | | card spending: 1 payment at shops | $4.99 | |
| Wed 17 Sep | 07:56 | logs in | | |
| Wed 17 Sep | | card spending: 2 payments at shops | $11.99 | |
| Thu 18 Sep | | card spending: 5 payments at shops | $127.44 | |
| Fri 19 Sep | | card spending: 1 payment at shops | $10.62 | |
| Sat 20 Sep | | card spending: 5 payments at shops | $82.27 | |
| Sun 21 Sep | | card spending: 2 payments at shops | $42.04 | |
| Tue 23 Sep | 10:05 | sends ACH to a biller | $137.77 |  |
| Tue 23 Sep | | card spending: 3 payments at shops | $57.68 | |

Realistic? yes / no. Notes:

### S13: scam victim

age band 18-29, Mobile, AL, banks mainly by app or online, customer since before the run.

impersonation bank scam, coached on the phone by the scammer. Bank: released after the call; released after the call. Victim reports after 1 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 09 May | 07:10 | sends ACH to a biller | $1,606.95 |  |
| Fri 09 May | 14:56 | logs in | | |
| Fri 09 May | | card spending: 1 payment at shops | $51.26 | |
| Sun 11 May | 18:39 | adds a new payee: an account at another bank **(scam)** | | |
| Sun 11 May | 18:41 | sends RTP to an account at another bank (new payee) **(scam)** | $17,443.56 | hold |
| Sun 11 May | 19:38 | sends RTP to an account at another bank (new payee) **(scam)** | $17,443.56 | hold |
| Sun 11 May | 21:33 | receives P2P from another customer here | $112.24 |  |
| Sun 11 May | | card spending: 1 payment at shops | $30.96 | |
| Mon 12 May | 08:11 | reports a payment to the bank as scam **(scam)** | $17,443.56 | |
| Mon 12 May | 08:11 | reports a payment to the bank as scam **(scam)** | $17,443.56 | |
| Mon 12 May | 09:15 | logs in | | |
| Mon 12 May | 21:17 | sends P2P to another customer here | $49.13 |  |
| Mon 12 May | | card spending: 1 payment at shops | $126.72 | |
| Tue 13 May | 12:02 | sends P2P to a small business here | $95.84 |  |
| Tue 13 May | | card spending: 2 payments at shops | $158.69 | |
| Thu 15 May | | card spending: 4 payments at shops | $131.49 | |
| Sat 17 May | | card spending: 1 payment at shops | $65.88 | |
| Sun 18 May | 11:50 | sends P2P to another customer here | $9.68 |  |
| Sun 18 May | | card spending: 1 payment at shops | $17.16 | |
| Mon 19 May | 08:03 | logs in | | |
| Mon 19 May | | card spending: 1 payment at shops | $26.87 | |
| Tue 20 May | 17:12 | logs in | | |
| Wed 21 May | | card spending: 1 payment at shops | $64.62 | |
| Thu 22 May | 11:12 | logs in | | |
| Thu 22 May | 12:32 | logs in | | |
| Thu 22 May | 19:24 | logs in | | |
| Fri 23 May | 14:36 | receives P2P from another customer here | $145.13 |  |
| Sat 24 May | | card spending: 2 payments at shops | $41.13 | |
| Sun 25 May | | card spending: 1 payment at shops | $6.09 | |

Realistic? yes / no. Notes:

### S14: scam victim

age band 60-69, Russellville, AR, banks mainly by branch and phone, customer since before the run.

impersonation business scam, coached on the phone by the scammer. Bank: the bank did not step in. Victim reports after 1 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sat 23 Aug | | card spending: 1 payment at shops | $82.00 | |
| Sun 24 Aug | 19:35 | adds a new payee: an account at another bank **(scam)** | | |
| Sun 24 Aug | 19:39 | sends P2P to an account at another bank (new payee) **(scam)** | $178.88 |  |
| Mon 25 Aug | 09:12 | sends RTP to an account at another bank (new payee) **(scam)** | $178.88 |  |
| Mon 25 Aug | | card spending: 1 payment at shops | $28.60 | |
| Tue 26 Aug | 02:05 | reports a payment to the bank as scam **(scam)** | $178.88 | |
| Tue 26 Aug | 02:05 | reports a payment to the bank as scam **(scam)** | $178.88 | |
| Tue 26 Aug | | card spending: 2 payments at shops | $99.74 | |
| Thu 28 Aug | 06:32 | sends ACH to a biller | $2,014.09 |  |
| Fri 29 Aug | 06:37 | receives ACH from an employer | $6,864.08 |  |
| Tue 02 Sep | 06:56 | sends ACH to a biller | $32.45 |  |
| Wed 03 Sep | | card spending: 1 payment at shops | $30.54 | |
| Thu 04 Sep | 08:00 | sends ACH to a biller | $146.70 |  |
| Fri 05 Sep | | card spending: 1 payment at shops | $24.97 | |
| Sat 06 Sep | 11:47 | sends P2P to a person at another bank | $14.53 |  |
| Sat 06 Sep | | card spending: 2 payments at shops | $46.36 | |
| Sun 07 Sep | | card spending: 1 payment at shops | $16.02 | |
| Mon 08 Sep | 05:25 | sends ACH to a biller | $87.23 |  |

Realistic? yes / no. Notes:

### S15: scam victim

age band 40-49, Zapata, TX, banks mainly by app or online, customer since before the run.

tech support scam. Bank: blocked: scammer adapted. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 25 Apr | 08:41 | sends ACH to a biller | $1,067.75 |  |
| Fri 25 Apr | 08:57 | receives ACH from an employer | $2,599.53 |  |
| Fri 25 Apr | | card spending: 1 payment at shops | $68.80 | |
| Sun 27 Apr | 23:49 | logs in | | |
| Sun 27 Apr | | card spending: 1 payment at shops | $84.09 | |
| Mon 28 Apr | 07:42 | adds a new payee: an account at another bank **(scam)** | | |
| Mon 28 Apr | 10:00 | tries to send WIRE to an account at another bank **(scam)** | $768.25 | block, did not go ahead |
| Mon 28 Apr | 14:31 | adds a new payee: an account at another bank **(scam)** | | |
| Mon 28 Apr | 14:41 | sends P2P to an account at another bank (new payee) **(scam)** | $384.12 |  |
| Mon 28 Apr | 15:11 | sends P2P to an account at another bank (new payee) **(scam)** | $384.12 |  |
| Mon 28 Apr | 18:38 | sends P2P to a small business here | $455.61 |  |
| Mon 28 Apr | | card spending: 1 payment at shops | $17.29 | |
| Tue 29 Apr | 08:35 | sends P2P to an account at another bank (new payee) **(scam)** | $998.73 |  |
| Tue 29 Apr | 09:26 | logs in | | |
| Tue 29 Apr | | card spending: 2 payments at shops | $260.06 | |
| Wed 30 Apr | | card spending: 1 payment at shops | $23.11 | |
| Thu 01 May | 20:59 | logs in | | |
| Thu 01 May | | card spending: 1 payment at shops | $575.52 | |
| Fri 02 May | 07:32 | logs in | | |
| Fri 02 May | | card spending: 1 payment at shops | $145.24 | |
| Sat 03 May | 16:11 | logs in | | |
| Sat 03 May | | card spending: 4 payments at shops | $1,093.00 | |
| Sun 04 May | | card spending: 2 payments at shops | $276.86 | |
| Mon 05 May | | card spending: 1 payment at shops | $33.19 | |
| Tue 06 May | | card spending: 1 payment at shops | $135.69 | |
| Wed 07 May | | card spending: 1 payment at shops | $88.17 | |
| Thu 08 May | | card spending: 1 payment at shops | $507.60 | |
| Fri 09 May | 07:19 | receives ACH from an employer | $3,010.99 |  |
| Fri 09 May | 11:00 | receives P2P from another customer here | $353.78 |  |
| Sat 10 May | | card spending: 1 payment at shops | $45.09 | |
| Sun 11 May | 02:38 | sends P2P to another customer here | $129.14 |  |
| Sun 11 May | 08:31 | receives P2P from another customer here | $185.28 |  |
| Sun 11 May | | card spending: 4 payments at shops | $450.85 | |
| Mon 12 May | 04:56 | logs in | | |
| Mon 12 May | 08:16 | sends ACH to a biller | $140.50 |  |
| Mon 12 May | 19:08 | logs in | | |
| Mon 12 May | | card spending: 2 payments at shops | $195.17 | |

Realistic? yes / no. Notes:

### S16: scam victim

age band 60-69, Napa, CA, banks mainly by app or online, customer since before the run.

job scam. Bank: stopped, but talked round: tries again later. Victim reports after 57 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Mon 15 Sep | 06:23 | sends ACH to a biller | $198.71 |  |
| Mon 15 Sep | 09:08 | adds a new payee: another customer here **(scam)** | | |
| Mon 15 Sep | 10:00 | receives CHECK from an account at another bank **(scam)** | $6,492.51 |  |
| Mon 15 Sep | 11:00 | tries to send RTP to another customer here **(scam)** | $5,902.29 | warn, did not go ahead |
| Mon 15 Sep | | card spending: 1 payment at shops | $81.10 | |
| Tue 16 Sep | 20:05 | logs in | | |
| Wed 17 Sep | 08:00 | sends RTP to another customer here **(scam)** | $5,902.29 |  |
| Wed 17 Sep | | card spending: 1 payment at shops | $62.68 | |
| Sat 20 Sep | | card spending: 1 payment at shops | $51.54 | |
| Mon 22 Sep | 06:21 | sends ACH to a biller | $1,034.68 |  |
| Fri 26 Sep | 08:21 | receives ACH from an employer | $5,416.82 |  |
| Sun 28 Sep | | card spending: 1 payment at shops | $52.93 | |
| Mon 29 Sep | 08:30 | sends ACH to a biller | $115.44 |  |
| Mon 29 Sep | | card spending: 1 payment at shops | $22.72 | |

Realistic? yes / no. Notes:

### S17: scam victim

age band 40-49, Martinsville, VA, banks mainly by app or online, customer since before the run.

purchase non delivery scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sat 01 Mar | 14:37 | logs in | | |
| Sat 01 Mar | 15:19 | sends P2P to a person at another bank | $71.78 |  |
| Sat 01 Mar | | card spending: 2 payments at shops | $138.11 | |
| Mon 03 Mar | 08:39 | sends ACH to a biller | $93.35 |  |
| Mon 03 Mar | 14:02 | logs in | | |
| Mon 03 Mar | | card spending: 1 payment at shops | $83.35 | |
| Tue 04 Mar | 09:10 | adds a new payee: an account at another bank **(scam)** | | |
| Tue 04 Mar | 09:43 | sends P2P to an account at another bank (new payee) **(scam)** | $37.82 |  |
| Tue 04 Mar | 16:01 | logs in | | |
| Tue 04 Mar | | card spending: 1 payment at shops | $17.67 | |
| Thu 06 Mar | 09:15 | logs in | | |
| Thu 06 Mar | 13:37 | sends P2P to a person at another bank | $158.94 |  |
| Fri 07 Mar | 07:34 | receives ACH from a small business here | $1,664.18 |  |
| Fri 07 Mar | 08:09 | logs in | | |
| Fri 07 Mar | 17:54 | logs in | | |
| Fri 07 Mar | | card spending: 4 payments at shops | $239.90 | |
| Sat 08 Mar | 22:48 | logs in | | |
| Sat 08 Mar | | card spending: 1 payment at shops | $29.79 | |
| Mon 10 Mar | 18:24 | logs in | | |
| Mon 10 Mar | | card spending: 1 payment at shops | $12.65 | |
| Tue 11 Mar | 19:41 | logs in | | |
| Wed 12 Mar | 01:21 | logs in | | |
| Wed 12 Mar | 05:03 | sends ACH to a biller | $32.24 |  |
| Wed 12 Mar | | card spending: 1 payment at shops | $37.37 | |
| Thu 13 Mar | | card spending: 1 payment at shops | $62.54 | |
| Fri 14 Mar | 05:32 | sends CHECK to a biller | $1,146.17 |  |
| Fri 14 Mar | 21:54 | logs in | | |
| Sat 15 Mar | 11:25 | logs in | | |
| Sat 15 Mar | 18:42 | logs in | | |
| Sat 15 Mar | | card spending: 1 payment at shops | $22.65 | |
| Sun 16 Mar | 14:53 | logs in | | |
| Mon 17 Mar | 15:19 | logs in | | |
| Mon 17 Mar | 19:00 | logs in | | |
| Mon 17 Mar | 20:27 | logs in | | |

Realistic? yes / no. Notes:

### S18: scam victim

a small business customer.

invoice redirection bec scam. Bank: the bank did not step in. Victim reports after 54 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 15 Aug | 13:39 | receives CARD from another customer here | $15.78 |  |
| Fri 15 Aug | 16:40 | logs in | | |
| Fri 15 Aug | 16:47 | sends ACH to a government payer | $1,284.84 |  |
| Fri 15 Aug | 18:16 | receives CARD from another customer here | $18.05 |  |
| Sat 16 Aug | 11:23 | receives CARD from another customer here | $12.64 |  |
| Sat 16 Aug | 11:56 | receives CARD from another customer here | $31.11 |  |
| Sat 16 Aug | 12:20 | receives P2P from another customer here | $38.53 |  |
| Sat 16 Aug | 16:58 | receives CARD from another customer here | $70.35 |  |
| Sun 17 Aug | 12:19 | receives CARD from another customer here | $7.75 |  |
| Mon 18 Aug | 09:57 | adds a new payee: an account at another bank **(scam)** | | |
| Mon 18 Aug | 10:00 | sends ACH to an account at another bank (new payee) **(scam)** | $28,757.73 |  |
| Mon 18 Aug | 10:43 | receives CARD from another customer here | $12.32 |  |
| Mon 18 Aug | 16:23 | logs in | | |
| Mon 18 Aug | 18:27 | receives CREDIT_CARD from another customer here | $91.29 |  |
| Mon 18 Aug | 19:59 | receives CREDIT_CARD from another customer here | $92.22 |  |
| Tue 19 Aug | 14:25 | logs in | | |
| Tue 19 Aug | 20:05 | receives CARD from another customer here | $13.29 |  |
| Wed 20 Aug | 07:23 | receives CREDIT_CARD from another customer here | $136.19 |  |
| Wed 20 Aug | 08:26 | receives CHECK from a small business here | $5,919.70 |  |
| Wed 20 Aug | 11:11 | logs in | | |
| Wed 20 Aug | 15:53 | sends CHECK to a business at another bank | $5,784.78 |  |
| Thu 21 Aug | 03:21 | receives CARD from another customer here | $55.86 |  |
| Thu 21 Aug | 05:41 | logs in | | |
| Thu 21 Aug | 09:32 | receives CARD from another customer here | $26.41 |  |
| Fri 22 Aug | 02:14 | sends ACH to a person at another bank | $854.90 |  |
| Fri 22 Aug | 07:36 | sends ACH to a person at another bank | $1,517.11 |  |
| Fri 22 Aug | 08:13 | sends CHECK to a business at another bank | $4,258.12 |  |
| Fri 22 Aug | 13:33 | sends CHECK to a business at another bank | $2,951.00 |  |
| Fri 22 Aug | 14:16 | sends CHECK to a business at another bank | $1,916.30 |  |
| Fri 22 Aug | 15:50 | receives CARD from another customer here | $32.18 |  |
| Fri 22 Aug | 15:59 | receives CREDIT_CARD from another customer here | $89.80 |  |
| Fri 22 Aug | 20:08 | receives CREDIT_CARD from another customer here | $98.07 |  |
| Fri 22 Aug | 20:35 | receives CARD from another customer here | $6.18 |  |
| Fri 22 Aug | 21:39 | logs in | | |
| Sat 23 Aug | 11:17 | receives CARD from another customer here | $34.73 |  |
| Sat 23 Aug | 12:22 | receives CARD from another customer here | $49.08 |  |
| Sun 24 Aug | 09:49 | receives CARD from another customer here | $18.98 |  |
| Sun 24 Aug | 15:16 | receives CARD from another customer here | $76.82 |  |
| Sun 24 Aug | 21:52 | receives CREDIT_CARD from another customer here | $131.93 |  |
| Mon 25 Aug | 10:00 | sends WIRE to an account at another bank **(scam)** | $28,757.73 |  |
| Mon 25 Aug | 10:11 | logs in | | |
| Mon 25 Aug | 10:34 | receives CARD from another customer here | $91.98 |  |
| Mon 25 Aug | 10:40 | receives CARD from another customer here | $73.81 |  |
| Mon 25 Aug | 10:54 | receives CARD from another customer here | $18.84 |  |
| Mon 25 Aug | 13:18 | receives CREDIT_CARD from another customer here | $235.57 |  |
| Tue 26 Aug | 13:22 | receives CREDIT_CARD from another customer here | $38.56 |  |
| Tue 26 Aug | 14:54 | logs in | | |
| Wed 27 Aug | 11:50 | logs in | | |
| Wed 27 Aug | 14:33 | receives CARD from another customer here | $11.95 |  |
| Wed 27 Aug | 14:43 | receives P2P from another customer here | $462.24 |  |
| Wed 27 Aug | 17:54 | sends ACH to a business at another bank | $1,532.44 |  |
| Wed 27 Aug | 21:39 | receives CARD from another customer here | $12.22 |  |
| Thu 28 Aug | 03:24 | receives CREDIT_CARD from another customer here | $39.35 |  |
| Thu 28 Aug | 15:37 | logs in | | |
| Thu 28 Aug | 16:29 | sends ACH to a business at another bank | $2,774.90 |  |
| Fri 29 Aug | 09:01 | receives CREDIT_CARD from another customer here | $53.48 |  |
| Fri 29 Aug | 10:17 | receives CARD from another customer here | $24.49 |  |
| Fri 29 Aug | 10:31 | receives P2P from another customer here | $5.13 |  |
| Fri 29 Aug | 13:19 | sends CHECK to a business at another bank | $2,644.64 |  |
| Fri 29 Aug | 13:50 | logs in | | |
| Fri 29 Aug | 14:50 | sends CHECK to a business at another bank | $1,197.94 |  |
| Sat 30 Aug | 08:47 | receives CARD from another customer here | $434.11 |  |
| Sat 30 Aug | 13:54 | receives P2P from another customer here | $15.94 |  |
| Sat 30 Aug | 21:51 | receives CARD from another customer here | $6.30 |  |
| Sun 31 Aug | 12:22 | receives CREDIT_CARD from another customer here | $210.20 |  |
| Sun 31 Aug | 13:06 | receives CREDIT_CARD from another customer here | $34.14 |  |
| Sun 31 Aug | 14:29 | sends RTP to a business at another bank | $9,730.52 |  |
| Sun 31 Aug | 16:30 | sends RTP to a business at another bank | $3,839.09 |  |
| Mon 01 Sep | 11:21 | receives CREDIT_CARD from another customer here | $64.55 |  |
| Mon 01 Sep | 14:00 | receives CREDIT_CARD from another customer here | $74.31 |  |
| Mon 01 Sep | 18:32 | receives CARD from another customer here | $37.55 |  |
| Tue 02 Sep | 11:57 | logs in | | |
| Tue 02 Sep | 13:17 | receives CARD from another customer here | $10.33 |  |
| Tue 02 Sep | 14:16 | receives CREDIT_CARD from another customer here | $36.40 |  |
| Tue 02 Sep | 14:21 | receives CREDIT_CARD from another customer here | $34.34 |  |
| Tue 02 Sep | 14:31 | sends WIRE to a business at another bank | $11,529.26 |  |
| Tue 02 Sep | 14:34 | receives CARD from another customer here | $17.93 |  |
| Tue 02 Sep | 14:46 | sends ACH to a business at another bank | $679.91 |  |
| Tue 02 Sep | 17:41 | receives CARD from another customer here | $14.05 |  |
| Wed 03 Sep | 09:31 | sends CHECK to a business at another bank | $1,377.33 |  |
| Wed 03 Sep | 12:43 | logs in | | |
| Wed 03 Sep | 13:25 | sends CHECK to a business at another bank | $977.22 |  |
| Thu 04 Sep | 03:05 | receives CARD from another customer here | $9.14 |  |
| Thu 04 Sep | 13:58 | receives P2P from another customer here | $31.12 |  |
| Thu 04 Sep | 14:11 | sends CHECK to a business at another bank | $572.21 |  |
| Thu 04 Sep | 14:27 | receives CARD from another customer here | $39.92 |  |
| Thu 04 Sep | 16:32 | logs in | | |
| Thu 04 Sep | 17:10 | receives CREDIT_CARD from another customer here | $34.38 |  |
| Thu 04 Sep | 20:49 | receives CARD from another customer here | $13.74 |  |
| Fri 05 Sep | 04:32 | sends ACH to a person at another bank | $854.90 |  |
| Fri 05 Sep | 06:48 | sends ACH to a person at another bank | $1,517.11 |  |
| Fri 05 Sep | 12:47 | receives CREDIT_CARD from another customer here | $306.23 |  |
| Fri 05 Sep | 13:07 | receives CREDIT_CARD from another customer here | $89.88 |  |
| Fri 05 Sep | 16:00 | receives CARD from another customer here | $67.79 |  |
| Fri 05 Sep | 16:26 | logs in | | |
| Fri 05 Sep | 19:11 | receives P2P from another customer here | $85.88 |  |
| Fri 05 Sep | 19:28 | receives CREDIT_CARD from another customer here | $226.21 |  |

Realistic? yes / no. Notes:

### S19: scam victim

age band 50-59, New York-Newark-Jersey City, NY-NJ, banks mainly by branch and phone, customer since before the run.

investment scam. Bank: the bank did not step in. Victim never reports it (claim: unauthorised).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Wed 03 Sep | 18:01 | receives P2P from another customer here | $55.15 |  |
| Wed 03 Sep | | card spending: 1 payment at shops | $35.27 | |
| Sat 06 Sep | 12:12 | adds a new payee: an account at another bank **(scam)** | | |
| Sat 06 Sep | | card spending: 2 payments at shops | $112.25 | |
| Mon 08 Sep | 10:00 | sends WIRE to an account at another bank **(scam)** | $239.90 |  |
| Mon 08 Sep | | card spending: 1 payment at shops | $21.05 | |
| Wed 10 Sep | | card spending: 2 payments at shops | $55.17 | |
| Mon 15 Sep | 05:25 | receives ACH from an employer | $2,303.80 |  |
| Mon 15 Sep | 10:00 | sends WIRE to an account at another bank **(scam)** | $478.38 |  |
| Mon 15 Sep | 17:51 | sends ACH to a biller | $90.87 |  |
| Thu 18 Sep | | card spending: 1 payment at shops | $54.40 | |
| Fri 19 Sep | | card spending: 3 payments at shops | $101.56 | |
| Sun 21 Sep | | card spending: 1 payment at shops | $7.52 | |
| Mon 22 Sep | 08:13 | sends CHECK to a biller | $841.63 |  |
| Mon 22 Sep | | card spending: 1 payment at shops | $27.35 | |
| Tue 23 Sep | | card spending: 1 payment at shops | $55.31 | |
| Wed 24 Sep | 14:55 | receives P2P from another customer here | $49.58 |  |
| Wed 24 Sep | | card spending: 1 payment at shops | $44.52 | |
| Thu 25 Sep | 10:00 | sends ACH to an account at another bank **(scam)** | $813.24 |  |
| Fri 26 Sep | | card spending: 1 payment at shops | $8.93 | |
| Sat 27 Sep | | card spending: 2 payments at shops | $108.52 | |
| Mon 29 Sep | 05:14 | sends ACH to a biller | $62.37 |  |
| Mon 29 Sep | | card spending: 1 payment at shops | $46.31 | |
| Tue 30 Sep | 10:58 | receives ACH from an employer | $2,028.33 |  |

Realistic? yes / no. Notes:

### S20: scam victim

age band 30-39, Charlotte-Concord-Gastonia, NC-SC, banks mainly by branch and phone, customer since before the run.

romance scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sun 04 May | | card spending: 1 payment at shops | $75.12 | |
| Mon 05 May | | card spending: 1 payment at shops | $175.80 | |
| Wed 07 May | 09:34 | adds a new payee: an account at another bank **(scam)** | | |
| Wed 07 May | 09:41 | sends WIRE to an account at another bank (new payee) **(scam)** | $54.77 |  |
| Wed 07 May | 17:44 | logs in | | |
| Thu 08 May | | card spending: 1 payment at shops | $98.56 | |
| Tue 13 May | | card spending: 1 payment at shops | $21.36 | |
| Wed 14 May | 20:07 | sends P2P to a person at another bank | $43.17 |  |
| Wed 14 May | | card spending: 3 payments at shops | $177.92 | |
| Thu 15 May | 02:54 | sends ACH to a biller | $49.35 |  |
| Thu 15 May | 10:10 | sends WIRE to an account at another bank **(scam)** | $228.62 |  |
| Fri 16 May | 06:49 | receives ACH from a small business here | $3,143.87 |  |
| Sat 17 May | | card spending: 1 payment at shops | $42.97 | |
| Sun 18 May | | card spending: 1 payment at shops | $11.65 | |
| Mon 19 May | | card spending: 2 payments at shops | $26.64 | |
| Tue 20 May | | card spending: 1 payment at shops | $22.24 | |
| Wed 21 May | 11:19 | logs in | | |
| Thu 22 May | 14:07 | logs in | | |
| Sat 24 May | | card spending: 1 payment at shops | $15.22 | |
| Sun 25 May | 19:49 | sends P2P to a person at another bank | $51.00 |  |
| Mon 26 May | 10:14 | sends P2P to a person at another bank | $74.76 |  |
| Mon 26 May | | card spending: 1 payment at shops | $30.13 | |
| Tue 27 May | 07:42 | sends ACH to a biller | $41.62 |  |
| Tue 27 May | | card spending: 1 payment at shops | $33.51 | |
| Thu 29 May | 09:19 | adds a new payee: an account at another bank **(scam)** | | |
| Thu 29 May | 09:59 | sends RTP to an account at another bank (new payee) **(scam)** | $331.49 |  |
| Fri 30 May | 04:16 | receives ACH from a small business here | $3,143.87 |  |
| Sat 31 May | 16:42 | sends P2P to another customer here | $286.26 |  |
| Sat 31 May | | card spending: 3 payments at shops | $134.32 | |
| Sun 01 Jun | | card spending: 2 payments at shops | $74.95 | |
| Mon 02 Jun | 05:44 | sends ACH to a biller | $1,320.70 |  |
| Mon 02 Jun | 15:05 | sends P2P to another customer here | $40.13 |  |
| Tue 03 Jun | | card spending: 1 payment at shops | $16.39 | |
| Wed 04 Jun | 16:40 | sends P2P to a person at another bank | $185.79 |  |
| Wed 04 Jun | | card spending: 1 payment at shops | $32.79 | |
| Thu 05 Jun | 09:45 | sends P2P to another customer here | $69.29 |  |
| Thu 05 Jun | | card spending: 2 payments at shops | $83.08 | |
| Fri 06 Jun | 20:26 | sends P2P to an account at another bank **(scam)** | $480.66 |  |
| Sat 07 Jun | | card spending: 3 payments at shops | $177.24 | |
| Sun 08 Jun | | card spending: 3 payments at shops | $158.47 | |
| Mon 09 Jun | | card spending: 1 payment at shops | $6.57 | |
| Tue 10 Jun | | card spending: 1 payment at shops | $6.06 | |
| Wed 11 Jun | | card spending: 2 payments at shops | $21.40 | |
| Thu 12 Jun | | card spending: 1 payment at shops | $81.61 | |
| Fri 13 Jun | 07:55 | receives ACH from a small business here | $3,143.87 |  |
| Fri 13 Jun | | card spending: 2 payments at shops | $154.09 | |
| Sat 14 Jun | | card spending: 2 payments at shops | $155.35 | |
| Mon 16 Jun | 08:29 | sends ACH to a biller | $55.04 |  |
| Mon 16 Jun | 18:15 | sends P2P to a person at another bank | $9.27 |  |
| Tue 17 Jun | | card spending: 2 payments at shops | $41.90 | |

Realistic? yes / no. Notes:

### S21: scam victim

age band 30-39, Los Angeles-Long Beach-Anaheim, CA, banks mainly by branch and phone, customer since before the run.

impersonation government scam, coached on the phone by the scammer. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 25 Sep | | card spending: 3 payments at shops | $297.65 | |
| Fri 26 Sep | | card spending: 2 payments at shops | $22.14 | |
| Sat 27 Sep | 17:01 | adds a new payee: an account at another bank **(scam)** | | |
| Sat 27 Sep | 18:15 | sends P2P to an account at another bank (new payee) **(scam)** | $26.39 |  |
| Sat 27 Sep | | card spending: 1 payment at shops | $60.28 | |
| Sun 28 Sep | | card spending: 1 payment at shops | $24.90 | |

Realistic? yes / no. Notes:

### S22: scam victim

age band 18-29, Medford, OR, banks mainly by branch and phone, customer since before the run.

impersonation bank scam, coached on the phone by the scammer. Bank: the bank did not step in. Victim never reports it (claim: unauthorised).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Tue 09 Sep | | card spending: 1 payment at shops | $23.68 | |
| Thu 11 Sep | 09:59 | adds a new payee: another customer here **(scam)** | | |
| Thu 11 Sep | 10:00 | sends P2P to another customer here (new payee) **(scam)** | $381.25 |  |
| Thu 11 Sep | 10:23 | sends RTP to another customer here (new payee) **(scam)** | $381.25 |  |
| Thu 11 Sep | 10:34 | sends CHECK to a biller | $199.42 |  |
| Thu 11 Sep | 10:39 | sends P2P to another customer here | $98.94 |  |
| Fri 12 Sep | 05:18 | receives ACH from an employer | $2,109.02 |  |
| Sun 14 Sep | | card spending: 1 payment at shops | $26.38 | |
| Mon 15 Sep | 06:04 | sends CHECK to a biller | $198.88 |  |
| Mon 15 Sep | 09:29 | sends ACH to a biller | $57.77 |  |
| Tue 16 Sep | | card spending: 1 payment at shops | $94.71 | |
| Fri 19 Sep | 08:34 | logs in | | |
| Fri 19 Sep | | card spending: 3 payments at shops | $227.98 | |
| Thu 25 Sep | 07:24 | sends ACH to a biller | $1,079.30 |  |

Realistic? yes / no. Notes:

### S23: scam victim

age band 30-39, Chicago-Naperville-Elgin, IL-IN, banks mainly by branch and phone, customer since before the run.

impersonation business scam, coached on the phone by the scammer. Bank: went ahead despite the warning. Victim reports after 3 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Tue 08 Jul | 06:31 | sends ACH to a biller | $137.57 |  |
| Tue 08 Jul | 10:11 | sends P2P to another customer here | $14.75 |  |
| Tue 08 Jul | 20:20 | receives P2P from another customer here | $107.75 |  |
| Tue 08 Jul | | card spending: 1 payment at shops | $96.52 | |
| Wed 09 Jul | 16:14 | sends CHECK to a biller | $220.10 |  |
| Wed 09 Jul | | card spending: 1 payment at shops | $23.99 | |
| Fri 11 Jul | 05:30 | adds a new payee: an account at another bank **(scam)** | | |
| Fri 11 Jul | 07:11 | sends RTP to an account at another bank (new payee) **(scam)** | $3,168.18 | warn |
| Sun 13 Jul | 08:22 | logs in | | |
| Sun 13 Jul | 22:56 | reports a payment to the bank as scam **(scam)** | $3,168.18 | |
| Mon 14 Jul | 03:10 | sends ACH to a biller | $688.82 |  |
| Mon 14 Jul | 05:29 | sends ACH to a biller | $70.08 |  |
| Tue 15 Jul | | card spending: 1 payment at shops | $25.42 | |
| Thu 17 Jul | | card spending: 1 payment at shops | $66.54 | |
| Fri 18 Jul | 06:55 | receives ACH from a small business here | $2,979.86 |  |
| Sun 20 Jul | | card spending: 1 payment at shops | $30.22 | |
| Mon 21 Jul | | card spending: 2 payments at shops | $42.87 | |
| Tue 22 Jul | 05:31 | sends ACH to a biller | $32.24 |  |
| Tue 22 Jul | 06:00 | sends ACH to a biller | $165.24 |  |
| Tue 22 Jul | | card spending: 1 payment at shops | $20.41 | |
| Fri 25 Jul | | card spending: 1 payment at shops | $42.73 | |

Realistic? yes / no. Notes:

### S24: scam victim

age band 18-29, Baton Rouge, LA, banks mainly by app or online, customer since before the run.

tech support scam. Bank: stopped, but talked round: tries again later; went ahead despite the warning. Victim reports after 0 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sat 05 Jul | | card spending: 3 payments at shops | $205.02 | |
| Sun 06 Jul | | card spending: 1 payment at shops | $109.93 | |
| Mon 07 Jul | 07:09 | sends ACH to a biller | $66.96 |  |
| Mon 07 Jul | | card spending: 1 payment at shops | $30.51 | |
| Tue 08 Jul | 11:44 | adds a new payee: another customer here **(scam)** | | |
| Tue 08 Jul | 11:45 | tries to send RTP to another customer here **(scam)** | $3,173.10 | warn, did not go ahead |
| Tue 08 Jul | 16:50 | sends RTP to another customer here (new payee) **(scam)** | $3,173.10 | warn |
| Tue 08 Jul | | card spending: 4 payments at shops | $193.80 | |
| Wed 09 Jul | 03:22 | reports a payment to the bank as scam **(scam)** | $3,173.10 | |
| Wed 09 Jul | | card spending: 1 payment at shops | $25.57 | |
| Fri 11 Jul | 08:45 | sends ACH to a biller | $83.45 |  |
| Fri 11 Jul | 10:51 | logs in | | |
| Fri 11 Jul | | card spending: 3 payments at shops | $275.36 | |
| Sun 13 Jul | | card spending: 1 payment at shops | $84.59 | |
| Mon 14 Jul | 12:22 | sends P2P to a small business here | $30.43 |  |
| Mon 14 Jul | | card spending: 2 payments at shops | $184.82 | |
| Tue 15 Jul | 08:54 | receives ACH from an employer | $2,982.37 |  |
| Wed 16 Jul | | card spending: 3 payments at shops | $457.44 | |
| Thu 17 Jul | 20:15 | adds a new payee: a person at another bank | | |
| Thu 17 Jul | 20:50 | sends P2P to a person at another bank (new payee) | $152.63 |  |
| Thu 17 Jul | | card spending: 2 payments at shops | $324.00 | |
| Fri 18 Jul | 01:35 | logs in | | |
| Sat 19 Jul | | card spending: 1 payment at shops | $201.31 | |
| Sun 20 Jul | 16:28 | sends P2P to a person at another bank | $312.82 |  |
| Sun 20 Jul | | card spending: 4 payments at shops | $562.27 | |
| Mon 21 Jul | 06:02 | sends ACH to a biller | $183.71 |  |
| Mon 21 Jul | 06:57 | sends ACH to a biller | $162.80 |  |
| Mon 21 Jul | | card spending: 3 payments at shops | $327.97 | |
| Tue 22 Jul | 06:04 | sends ACH to a biller | $200.92 |  |
| Tue 22 Jul | | card spending: 1 payment at shops | $69.50 | |

Realistic? yes / no. Notes:

### S25: scam victim

age band 30-39, Lebanon-Claremont, NH-VT, banks mainly by branch and phone, customer since before the run.

job scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 05 Sep | | card spending: 1 payment at shops | $106.64 | |
| Sun 07 Sep | | card spending: 1 payment at shops | $63.24 | |
| Mon 08 Sep | 04:51 | sends ACH to a biller | $62.08 |  |
| Mon 08 Sep | 10:00 | receives CHECK from an account at another bank **(scam)** | $457.68 |  |
| Tue 09 Sep | 09:48 | adds a new payee: an account at another bank **(scam)** | | |
| Tue 09 Sep | 09:53 | sends RTP to an account at another bank (new payee) **(scam)** | $416.08 |  |
| Tue 09 Sep | | card spending: 2 payments at shops | $53.26 | |
| Fri 12 Sep | 04:54 | sends CHECK to a biller | $351.69 |  |
| Sun 14 Sep | | card spending: 1 payment at shops | $137.42 | |
| Mon 15 Sep | | card spending: 1 payment at shops | $118.35 | |
| Tue 16 Sep | 11:46 | sends RTP to a person at another bank | $1,211.11 |  |
| Wed 17 Sep | 04:23 | sends ACH to a biller | $79.54 |  |
| Sat 20 Sep | | card spending: 1 payment at shops | $67.93 | |
| Sun 21 Sep | | card spending: 1 payment at shops | $247.38 | |
| Mon 22 Sep | | card spending: 2 payments at shops | $231.93 | |

Realistic? yes / no. Notes:

### S26: scam victim

age band 30-39, Nashville-Davidson--Murfreesboro--Franklin, TN, banks mainly by app or online, customer since before the run.

purchase non delivery scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Mon 06 Jan | 20:37 | logs in | | |
| Mon 06 Jan | | card spending: 3 payments at shops | $74.66 | |
| Tue 07 Jan | | card spending: 1 payment at shops | $5.26 | |
| Wed 08 Jan | 18:09 | logs in | | |
| Wed 08 Jan | 20:02 | sends CARD to an account at another bank **(scam)** | $130.17 |  |
| Thu 09 Jan | | card spending: 2 payments at shops | $76.61 | |
| Fri 10 Jan | 09:28 | logs in | | |
| Fri 10 Jan | 15:43 | logs in | | |
| Fri 10 Jan | | card spending: 2 payments at shops | $82.62 | |
| Sat 11 Jan | | card spending: 2 payments at shops | $48.00 | |
| Sun 12 Jan | | card spending: 1 payment at shops | $23.65 | |
| Mon 13 Jan | | card spending: 3 payments at shops | $311.79 | |
| Tue 14 Jan | 15:35 | logs in | | |
| Tue 14 Jan | | card spending: 1 payment at shops | $31.40 | |
| Wed 15 Jan | | card spending: 1 payment at shops | $6.39 | |
| Thu 16 Jan | | card spending: 2 payments at shops | $107.19 | |
| Fri 17 Jan | | card spending: 1 payment at shops | $14.72 | |
| Mon 20 Jan | 13:09 | logs in | | |
| Mon 20 Jan | | card spending: 3 payments at shops | $70.37 | |
| Tue 21 Jan | 10:35 | logs in | | |
| Tue 21 Jan | 14:13 | sends P2P to another customer here | $38.30 |  |
| Tue 21 Jan | | card spending: 2 payments at shops | $53.00 | |
| Wed 22 Jan | | card spending: 1 payment at shops | $10.31 | |

Realistic? yes / no. Notes:

### S27: scam victim

a small business customer.

invoice redirection bec scam. Bank: went ahead despite the warning. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sat 06 Sep | 20:20 | receives CARD from another customer here | $109.32 |  |
| Mon 08 Sep | 08:02 | sends CHECK to a business at another bank | $1,340.83 |  |
| Mon 08 Sep | 12:09 | receives CARD from another customer here | $26.90 |  |
| Mon 08 Sep | 13:48 | logs in | | |
| Mon 08 Sep | 18:21 | receives CARD from another customer here | $17.06 |  |
| Mon 08 Sep | 20:16 | receives P2P from another customer here | $4.60 |  |
| Tue 09 Sep | 07:48 | adds a new payee: an account at another bank **(scam)** | | |
| Tue 09 Sep | 08:00 | sends WIRE to an account at another bank (new payee) **(scam)** | $9,430.38 | warn |
| Tue 09 Sep | 17:03 | receives P2P from another customer here | $83.83 |  |
| Tue 09 Sep | 18:58 | receives CREDIT_CARD from another customer here | $122.74 |  |
| Tue 09 Sep | 19:29 | logs in | | |
| Wed 10 Sep | 10:47 | logs in | | |
| Thu 11 Sep | 10:05 | sends ACH to a business at another bank | $5,110.57 |  |
| Thu 11 Sep | 13:13 | logs in | | |
| Fri 12 Sep | 08:32 | logs in | | |
| Fri 12 Sep | 11:42 | sends FEDNOW to a business at another bank | $894.51 |  |
| Sat 13 Sep | 10:31 | receives CARD from another customer here | $37.45 |  |
| Mon 15 Sep | 07:50 | receives CARD from another customer here | $16.71 |  |
| Mon 15 Sep | 10:42 | receives CARD from another customer here | $3.92 |  |
| Mon 15 Sep | 10:49 | receives ACH from a small business here | $86,359.17 |  |
| Mon 15 Sep | 14:27 | logs in | | |
| Mon 15 Sep | 15:11 | sends ACH to a government payer | $2,197.07 |  |
| Tue 16 Sep | 11:53 | logs in | | |
| Wed 17 Sep | 05:23 | receives CARD from another customer here | $47.54 |  |
| Wed 17 Sep | 13:42 | receives CARD from another customer here | $9.02 |  |
| Wed 17 Sep | 16:59 | sends ACH to a business at another bank | $14,190.70 |  |
| Wed 17 Sep | 17:22 | logs in | | |
| Wed 17 Sep | 20:47 | receives CARD from another customer here | $106.39 |  |
| Thu 18 Sep | 12:37 | receives CARD from another customer here | $96.21 |  |
| Thu 18 Sep | 13:13 | sends CHECK to a business at another bank | $9,957.96 |  |
| Thu 18 Sep | 17:11 | receives CARD from another customer here | $76.32 |  |
| Thu 18 Sep | 18:53 | logs in | | |
| Fri 19 Sep | 04:37 | sends ACH to a person at another bank | $2,088.15 |  |
| Fri 19 Sep | 06:34 | sends ACH to a person at another bank | $1,045.58 |  |
| Fri 19 Sep | 07:10 | sends ACH to a person at another bank | $922.40 |  |
| Fri 19 Sep | 10:40 | sends CHECK to a business at another bank | $272.69 |  |
| Fri 19 Sep | 11:31 | receives CARD from another customer here | $58.66 |  |
| Fri 19 Sep | 13:34 | logs in | | |
| Sun 21 Sep | 18:20 | receives CARD from another customer here | $154.85 |  |
| Mon 22 Sep | 09:20 | sends CHECK to a business at another bank | $4,156.99 |  |
| Mon 22 Sep | 13:11 | logs in | | |

Realistic? yes / no. Notes:

### S28: scam victim

age band 18-29, Ogden, UT, banks mainly by app or online, customer since before the run.

investment scam. Bank: went ahead despite the warning. Victim reports after 36 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Wed 16 Apr | 22:58 | logs in | | |
| Thu 17 Apr | 12:20 | logs in | | |
| Fri 18 Apr | | card spending: 4 payments at shops | $146.82 | |
| Sat 19 Apr | 17:03 | adds a new payee: an account at another bank **(scam)** | | |
| Sat 19 Apr | 20:15 | logs in | | |
| Sat 19 Apr | | card spending: 3 payments at shops | $53.66 | |
| Sun 20 Apr | 16:15 | logs in | | |
| Sun 20 Apr | 21:20 | logs in | | |
| Sun 20 Apr | | card spending: 3 payments at shops | $53.66 | |
| Mon 21 Apr | 05:42 | sends ACH to a biller | $147.97 |  |
| Mon 21 Apr | 10:00 | sends WIRE to an account at another bank **(scam)** | $250.42 |  |
| Mon 21 Apr | 19:16 | logs in | | |
| Mon 21 Apr | | card spending: 2 payments at shops | $93.78 | |
| Wed 23 Apr | 07:02 | logs in | | |
| Wed 23 Apr | | card spending: 2 payments at shops | $14.48 | |
| Thu 24 Apr | 06:35 | sends ACH to a biller | $23.53 |  |
| Thu 24 Apr | | card spending: 4 payments at shops | $81.51 | |
| Fri 25 Apr | 10:58 | logs in | | |
| Fri 25 Apr | | card spending: 2 payments at shops | $43.11 | |
| Sat 26 Apr | 14:36 | logs in | | |
| Sat 26 Apr | | card spending: 3 payments at shops | $48.48 | |
| Sun 27 Apr | 19:10 | logs in | | |
| Sun 27 Apr | | card spending: 4 payments at shops | $119.88 | |
| Mon 28 Apr | 16:44 | sends ACH to an account at another bank **(scam)** | $493.28 |  |
| Mon 28 Apr | | card spending: 6 payments at shops | $207.97 | |
| Tue 29 Apr | 08:33 | logs in | | |
| Tue 29 Apr | | card spending: 1 payment at shops | $24.80 | |
| Wed 30 Apr | | card spending: 3 payments at shops | $483.23 | |
| Thu 01 May | | card spending: 1 payment at shops | $24.18 | |
| Fri 02 May | 09:30 | logs in | | |
| Fri 02 May | | card spending: 2 payments at shops | $83.32 | |
| Sat 03 May | 13:09 | sends RTP to an account at another bank **(scam)** | $838.57 |  |
| Sat 03 May | | card spending: 1 payment at shops | $15.27 | |
| Sun 04 May | 02:59 | logs in | | |
| Sun 04 May | | card spending: 2 payments at shops | $27.00 | |
| Mon 05 May | 15:48 | logs in | | |
| Tue 06 May | 10:23 | logs in | | |
| Tue 06 May | | card spending: 1 payment at shops | $30.00 | |
| Wed 07 May | 08:38 | sends RTP to an account at another bank **(scam)** | $1,425.58 |  |
| Thu 08 May | 08:33 | receives P2P from another customer here | $39.66 |  |
| Thu 08 May | | card spending: 3 payments at shops | $64.68 | |
| Fri 09 May | | card spending: 3 payments at shops | $141.03 | |
| Sat 10 May | 05:13 | logs in | | |
| Sat 10 May | 10:32 | logs in | | |
| Sat 10 May | 20:26 | sends FEDNOW to a person at another bank | $45.69 |  |
| Sat 10 May | | card spending: 1 payment at shops | $13.00 | |
| Sun 11 May | 21:07 | logs in | | |
| Sun 11 May | | card spending: 3 payments at shops | $186.01 | |
| Mon 12 May | 05:10 | adds a new payee: an account at another bank **(scam)** | | |
| Mon 12 May | 10:00 | sends WIRE to an account at another bank (new payee) **(scam)** | $2,423.48 | warn |
| Mon 12 May | 13:22 | sends ACH to a biller | $91.05 |  |
| Mon 12 May | 14:39 | logs in | | |
| Mon 12 May | | card spending: 2 payments at shops | $52.77 | |
| Tue 13 May | 08:34 | sends ACH to a biller | $84.30 |  |
| Tue 13 May | | card spending: 1 payment at shops | $25.05 | |
| Wed 14 May | | card spending: 1 payment at shops | $8.13 | |
| Thu 15 May | | card spending: 2 payments at shops | $27.77 | |
| Fri 16 May | 14:11 | sends ACH to an account at another bank **(scam)** | $4,119.92 |  |
| Fri 16 May | | card spending: 4 payments at shops | $68.51 | |
| Sat 17 May | | card spending: 6 payments at shops | $88.25 | |
| Sun 18 May | | card spending: 3 payments at shops | $216.92 | |
| Mon 19 May | 08:03 | sends ACH to a biller | $186.12 |  |
| Mon 19 May | | card spending: 1 payment at shops | $9.20 | |
| Tue 20 May | | card spending: 4 payments at shops | $78.11 | |
| Wed 21 May | | card spending: 4 payments at shops | $53.22 | |
| Thu 22 May | | card spending: 1 payment at shops | $15.83 | |
| Fri 23 May | | card spending: 4 payments at shops | $90.57 | |
| Sat 24 May | 10:18 | sends P2P to an account at another bank **(scam)** | $7,003.86 |  |
| Sat 24 May | | card spending: 1 payment at shops | $21.30 | |
| Sun 25 May | | card spending: 3 payments at shops | $49.80 | |
| Mon 26 May | 10:45 | logs in | | |
| Mon 26 May | | card spending: 3 payments at shops | $64.11 | |
| Tue 27 May | 07:43 | sends ACH to a biller | $24.59 |  |
| Tue 27 May | | card spending: 2 payments at shops | $149.10 | |
| Wed 28 May | 14:05 | logs in | | |
| Wed 28 May | | card spending: 1 payment at shops | $18.66 | |
| Thu 29 May | 16:38 | sends P2P to a person at another bank | $25.22 |  |
| Thu 29 May | | card spending: 2 payments at shops | $36.63 | |
| Fri 30 May | 05:33 | logs in | | |
| Fri 30 May | 08:54 | logs in | | |
| Fri 30 May | | card spending: 1 payment at shops | $2.03 | |
| Sat 31 May | 12:25 | logs in | | |
| Sat 31 May | 15:15 | logs in | | |
| Sat 31 May | | card spending: 2 payments at shops | $74.48 | |
| Sun 01 Jun | 07:12 | logs in | | |
| Sun 01 Jun | | card spending: 1 payment at shops | $13.19 | |
| Mon 02 Jun | | card spending: 4 payments at shops | $146.53 | |
| Tue 03 Jun | 18:37 | logs in | | |
| Tue 03 Jun | | card spending: 4 payments at shops | $163.61 | |
| Wed 04 Jun | | card spending: 2 payments at shops | $94.15 | |
| Thu 05 Jun | | card spending: 2 payments at shops | $9.73 | |
| Fri 06 Jun | 11:55 | logs in | | |

Realistic? yes / no. Notes:

### S29: scam victim

age band 40-49, Palm Bay-Melbourne-Titusville, FL, banks mainly by app or online, customer since before the run.

romance scam. Bank: went ahead despite the warning. Victim reports after 62 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 25 Jul | | card spending: 1 payment at shops | $25.60 | |
| Sat 26 Jul | | card spending: 1 payment at shops | $36.97 | |
| Sun 27 Jul | | card spending: 4 payments at shops | $143.63 | |
| Mon 28 Jul | 08:48 | logs in | | |
| Mon 28 Jul | 09:58 | adds a new payee: an account at another bank **(scam)** | | |
| Mon 28 Jul | 10:00 | sends WIRE to an account at another bank (new payee) **(scam)** | $286.62 |  |
| Mon 28 Jul | | card spending: 6 payments at shops | $128.10 | |
| Tue 29 Jul | | card spending: 2 payments at shops | $35.25 | |
| Wed 30 Jul | | card spending: 1 payment at shops | $29.75 | |
| Thu 31 Jul | | card spending: 4 payments at shops | $136.62 | |
| Fri 01 Aug | | card spending: 1 payment at shops | $11.21 | |
| Sat 02 Aug | 15:03 | logs in | | |
| Sat 02 Aug | | card spending: 3 payments at shops | $60.21 | |
| Sun 03 Aug | | card spending: 3 payments at shops | $164.68 | |
| Mon 04 Aug | 20:44 | logs in | | |
| Mon 04 Aug | | card spending: 1 payment at shops | $23.18 | |
| Tue 05 Aug | 11:54 | sends P2P to another customer here | $66.43 |  |
| Tue 05 Aug | 13:07 | logs in | | |
| Tue 05 Aug | | card spending: 2 payments at shops | $64.85 | |
| Wed 06 Aug | | card spending: 1 payment at shops | $12.16 | |
| Thu 07 Aug | | card spending: 2 payments at shops | $144.55 | |
| Fri 08 Aug | | card spending: 5 payments at shops | $283.67 | |
| Sat 09 Aug | | card spending: 1 payment at shops | $14.34 | |
| Sun 10 Aug | | card spending: 3 payments at shops | $61.75 | |
| Mon 11 Aug | 08:20 | sends ACH to a biller | $44.83 |  |
| Mon 11 Aug | | card spending: 3 payments at shops | $84.95 | |
| Tue 12 Aug | | card spending: 1 payment at shops | $15.74 | |
| Wed 13 Aug | | card spending: 1 payment at shops | $14.08 | |
| Thu 14 Aug | | card spending: 1 payment at shops | $51.23 | |
| Sat 16 Aug | | card spending: 2 payments at shops | $25.07 | |
| Sun 17 Aug | 09:52 | sends P2P to an account at another bank **(scam)** | $716.46 |  |
| Sun 17 Aug | 13:29 | logs in | | |
| Sun 17 Aug | 16:44 | sends P2P to a small business here | $38.51 |  |
| Sun 17 Aug | | card spending: 1 payment at shops | $65.65 | |
| Mon 18 Aug | | card spending: 1 payment at shops | $46.89 | |
| Tue 19 Aug | 04:47 | sends ACH to a biller | $50.22 |  |
| Tue 19 Aug | 20:39 | logs in | | |
| Tue 19 Aug | | card spending: 2 payments at shops | $145.66 | |
| Wed 20 Aug | | card spending: 1 payment at shops | $67.23 | |
| Thu 21 Aug | 09:24 | logs in | | |
| Thu 21 Aug | | card spending: 5 payments at shops | $283.38 | |
| Fri 22 Aug | | card spending: 3 payments at shops | $116.01 | |
| Sun 24 Aug | | card spending: 2 payments at shops | $87.07 | |
| Mon 25 Aug | 09:35 | logs in | | |
| Tue 26 Aug | 16:49 | sends ACH to a person at another bank | $423.50 |  |
| Tue 26 Aug | | card spending: 3 payments at shops | $149.59 | |
| Wed 27 Aug | 17:14 | logs in | | |
| Wed 27 Aug | | card spending: 1 payment at shops | $21.75 | |
| Thu 28 Aug | 12:24 | sends ACH to a person at another bank | $1,607.59 |  |
| Fri 29 Aug | 10:50 | logs in | | |
| Fri 29 Aug | 12:30 | sends WIRE to an account at another bank **(scam)** | $1,038.86 |  |
| Fri 29 Aug | 21:10 | logs in | | |
| Fri 29 Aug | | card spending: 1 payment at shops | $13.35 | |
| Sat 30 Aug | | card spending: 2 payments at shops | $46.18 | |
| Sun 31 Aug | | card spending: 5 payments at shops | $179.16 | |
| Mon 01 Sep | | card spending: 1 payment at shops | $48.38 | |
| Tue 02 Sep | | card spending: 2 payments at shops | $105.86 | |
| Wed 03 Sep | 20:09 | logs in | | |
| Wed 03 Sep | | card spending: 4 payments at shops | $231.69 | |
| Thu 04 Sep | 10:35 | logs in | | |
| Thu 04 Sep | 11:09 | sends P2P to a person at another bank | $64.21 |  |
| Thu 04 Sep | 16:00 | sends P2P to another customer here | $92.36 |  |
| Thu 04 Sep | | card spending: 3 payments at shops | $112.35 | |
| Fri 05 Sep | 12:54 | logs in | | |
| Fri 05 Sep | | card spending: 1 payment at shops | $28.37 | |
| Sat 06 Sep | 08:44 | logs in | | |
| Sat 06 Sep | 11:30 | logs in | | |
| Sat 06 Sep | | card spending: 2 payments at shops | $129.71 | |
| Sun 07 Sep | | card spending: 1 payment at shops | $67.96 | |
| Mon 08 Sep | 09:34 | adds a new payee: an account at another bank **(scam)** | | |
| Mon 08 Sep | 10:00 | sends WIRE to an account at another bank (new payee) **(scam)** | $1,506.35 | warn |
| Mon 08 Sep | | card spending: 2 payments at shops | $140.06 | |
| Tue 09 Sep | 05:16 | sends ACH to a biller | $47.78 |  |
| Tue 09 Sep | | card spending: 1 payment at shops | $24.36 | |
| Wed 10 Sep | | card spending: 4 payments at shops | $93.88 | |
| Thu 11 Sep | 04:52 | logs in | | |
| Thu 11 Sep | 21:55 | logs in | | |
| Thu 11 Sep | | card spending: 3 payments at shops | $94.91 | |
| Fri 12 Sep | 08:00 | logs in | | |
| Sat 13 Sep | | card spending: 1 payment at shops | $227.11 | |
| Sun 14 Sep | | card spending: 1 payment at shops | $4.27 | |
| Tue 16 Sep | | card spending: 3 payments at shops | $164.71 | |
| Wed 17 Sep | | card spending: 4 payments at shops | $220.02 | |
| Thu 18 Sep | | card spending: 1 payment at shops | $19.16 | |
| Fri 19 Sep | 05:25 | sends ACH to a biller | $54.67 |  |
| Fri 19 Sep | 08:35 | sends RTP to an account at another bank **(scam)** | $2,184.21 |  |
| Fri 19 Sep | 20:24 | logs in | | |
| Fri 19 Sep | | card spending: 4 payments at shops | $238.74 | |
| Sat 20 Sep | 18:12 | logs in | | |
| Sat 20 Sep | | card spending: 1 payment at shops | $13.13 | |
| Sun 21 Sep | | card spending: 4 payments at shops | $86.23 | |
| Mon 22 Sep | | card spending: 2 payments at shops | $132.92 | |
| Tue 23 Sep | | card spending: 3 payments at shops | $60.49 | |
| Thu 25 Sep | | card spending: 1 payment at shops | $24.41 | |
| Fri 26 Sep | | card spending: 2 payments at shops | $36.28 | |
| Sat 27 Sep | | card spending: 1 payment at shops | $19.76 | |
| Sun 28 Sep | | card spending: 4 payments at shops | $121.13 | |
| Mon 29 Sep | | card spending: 1 payment at shops | $17.56 | |
| Tue 30 Sep | | card spending: 1 payment at shops | $30.53 | |

Realistic? yes / no. Notes:

### S30: scam victim

age band 40-49, Chicago-Naperville-Elgin, IL-IN, banks mainly by app or online, customer since before the run.

impersonation government scam, coached on the phone by the scammer. Bank: released after the call. Victim reports after 1 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 02 Jan | 20:57 | logs in | | |
| Fri 03 Jan | 04:44 | receives ACH from a small business here | $1,864.46 |  |
| Fri 03 Jan | 18:30 | logs in | | |
| Sat 04 Jan | 03:30 | logs in | | |
| Sat 04 Jan | 09:45 | logs in | | |
| Sat 04 Jan | 12:40 | logs in | | |
| Sat 04 Jan | | card spending: 3 payments at shops | $303.71 | |
| Sun 05 Jan | 08:15 | logs in | | |
| Sun 05 Jan | 19:00 | adds a new payee: an account at another bank **(scam)** | | |
| Sun 05 Jan | 19:02 | sends RTP to an account at another bank (new payee) **(scam)** | $27,286.97 | hold |
| Sun 05 Jan | | card spending: 1 payment at shops | $39.24 | |
| Mon 06 Jan | 08:27 | reports a payment to the bank as scam **(scam)** | $27,286.97 | |
| Mon 06 Jan | | card spending: 1 payment at shops | $31.82 | |
| Tue 07 Jan | 05:51 | sends ACH to a biller | $47.25 |  |
| Tue 07 Jan | 21:01 | logs in | | |
| Tue 07 Jan | | card spending: 1 payment at shops | $23.47 | |
| Wed 08 Jan | 13:50 | logs in | | |
| Wed 08 Jan | | card spending: 2 payments at shops | $22.46 | |
| Thu 09 Jan | 06:25 | sends ACH to a biller | $1,532.13 |  |
| Thu 09 Jan | | card spending: 6 payments at shops | $158.18 | |
| Fri 10 Jan | 15:00 | logs in | | |
| Fri 10 Jan | 17:25 | sends P2P to another customer here | $178.60 |  |
| Fri 10 Jan | 21:48 | logs in | | |
| Sat 11 Jan | 03:28 | logs in | | |
| Sat 11 Jan | 09:34 | logs in | | |
| Sat 11 Jan | 16:07 | logs in | | |
| Sat 11 Jan | | card spending: 1 payment at shops | $6.91 | |
| Sun 12 Jan | 05:07 | logs in | | |
| Sun 12 Jan | 07:36 | logs in | | |
| Sun 12 Jan | 08:13 | logs in | | |
| Sun 12 Jan | 13:50 | logs in | | |
| Sun 12 Jan | 20:54 | logs in | | |
| Sun 12 Jan | | card spending: 1 payment at shops | $34.78 | |
| Mon 13 Jan | | card spending: 1 payment at shops | $17.08 | |
| Tue 14 Jan | 14:30 | logs in | | |
| Tue 14 Jan | | card spending: 1 payment at shops | $69.89 | |
| Wed 15 Jan | 08:27 | sends ACH to a biller | $53.35 |  |
| Thu 16 Jan | 15:31 | logs in | | |
| Thu 16 Jan | 19:03 | logs in | | |
| Fri 17 Jan | 04:43 | receives ACH from a small business here | $1,864.46 |  |
| Fri 17 Jan | 05:38 | logs in | | |
| Sat 18 Jan | 09:50 | logs in | | |
| Sat 18 Jan | 13:01 | logs in | | |
| Sat 18 Jan | 18:48 | sends P2P to a person at another bank | $78.93 |  |
| Sat 18 Jan | 20:12 | sends P2P to a person at another bank | $144.69 |  |
| Sat 18 Jan | | card spending: 1 payment at shops | $29.82 | |
| Sun 19 Jan | 07:30 | logs in | | |
| Sun 19 Jan | 16:28 | logs in | | |
| Sun 19 Jan | 18:03 | logs in | | |
| Sun 19 Jan | | card spending: 1 payment at shops | $50.86 | |

Realistic? yes / no. Notes:

### S31: scam victim

age band 40-49, Hutchinson, KS, banks mainly by branch and phone, customer since before the run.

impersonation bank scam. Bank: blocked: scammer adapted. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sun 27 Jul | | card spending: 1 payment at shops | $21.47 | |
| Mon 28 Jul | 17:43 | adds a new payee: an account at another bank **(scam)** | | |
| Mon 28 Jul | 17:59 | tries to send RTP to an account at another bank **(scam)** | $79.48 | block, did not go ahead |
| Tue 29 Jul | 09:50 | adds a new payee: an account at another bank **(scam)** | | |
| Tue 29 Jul | 10:00 | sends WIRE to an account at another bank (new payee) **(scam)** | $26.49 |  |
| Tue 29 Jul | 10:30 | sends WIRE to an account at another bank (new payee) **(scam)** | $26.49 |  |
| Tue 29 Jul | 11:00 | sends WIRE to an account at another bank (new payee) **(scam)** | $26.49 |  |
| Wed 30 Jul | 14:04 | sends P2P to a person at another bank | $11.35 |  |
| Thu 31 Jul | 05:11 | receives ACH from an employer | $1,534.26 |  |
| Sun 03 Aug | | card spending: 1 payment at shops | $97.09 | |
| Mon 04 Aug | | card spending: 1 payment at shops | $99.54 | |
| Thu 07 Aug | 07:35 | sends ACH to a biller | $51.66 |  |
| Fri 08 Aug | 02:43 | sends ACH to a person at another bank | $1,791.03 |  |
| Sun 10 Aug | | card spending: 2 payments at shops | $51.81 | |
| Mon 11 Aug | 09:19 | sends ACH to a biller | $1,488.93 |  |

Realistic? yes / no. Notes:

### S32: scam victim

age band 50-59, Hilo-Kailua, HI, banks mainly by app or online, customer since before the run.

impersonation business scam, coached on the phone by the scammer. Bank: the bank did not step in. Victim reports after 3 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 08 May | | card spending: 1 payment at shops | $40.36 | |
| Fri 09 May | 05:31 | logs in | | |
| Fri 09 May | 06:04 | sends P2P to a person at another bank | $24.02 |  |
| Fri 09 May | | card spending: 1 payment at shops | $25.12 | |
| Sat 10 May | 01:17 | logs in | | |
| Sun 11 May | 09:17 | sends CARD to an account at another bank **(scam)** | $938.39 |  |
| Sun 11 May | 19:15 | logs in | | |
| Mon 12 May | 14:32 | sends ACH to a biller | $313.38 |  |
| Tue 13 May | 16:10 | sends CHECK to a biller | $589.50 |  |
| Tue 13 May | | card spending: 1 payment at shops | $68.60 | |
| Wed 14 May | 14:10 | reports a payment to the bank as scam **(scam)** | $938.39 | |
| Wed 14 May | | card spending: 1 payment at shops | $41.83 | |
| Thu 15 May | | card spending: 2 payments at shops | $261.72 | |
| Fri 16 May | 04:03 | logs in | | |
| Fri 16 May | 07:20 | receives ACH from an employer | $1,734.44 |  |
| Fri 16 May | 17:45 | logs in | | |
| Fri 16 May | 21:31 | sends P2P to another customer here | $38.23 |  |
| Sat 17 May | 21:15 | logs in | | |
| Sun 18 May | 17:55 | logs in | | |
| Mon 19 May | 12:50 | sends ACH to a biller | $55.60 |  |
| Tue 20 May | | card spending: 1 payment at shops | $26.10 | |
| Wed 21 May | | card spending: 2 payments at shops | $85.57 | |
| Thu 22 May | 08:38 | sends ACH to a biller | $130.34 |  |
| Thu 22 May | 11:23 | logs in | | |
| Thu 22 May | | card spending: 2 payments at shops | $43.31 | |
| Fri 23 May | 17:30 | logs in | | |
| Fri 23 May | | card spending: 1 payment at shops | $40.02 | |
| Sat 24 May | | card spending: 1 payment at shops | $121.15 | |

Realistic? yes / no. Notes:

### S33: scam victim

age band 40-49, Sevierville, TN, banks mainly by app or online, customer since before the run.

tech support scam, coached on the phone by the scammer. Bank: went ahead despite the warning. Victim reports after 15 days (claim: unauthorised).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sat 15 Feb | 20:46 | logs in | | |
| Sat 15 Feb | | card spending: 2 payments at shops | $57.90 | |
| Sun 16 Feb | 09:28 | logs in | | |
| Mon 17 Feb | 19:17 | logs in | | |
| Mon 17 Feb | | card spending: 1 payment at shops | $28.72 | |
| Tue 18 Feb | 05:52 | sends CHECK to a biller | $112.29 |  |
| Tue 18 Feb | 09:42 | adds a new payee: an account at another bank **(scam)** | | |
| Tue 18 Feb | 10:00 | sends WIRE to an account at another bank (new payee) **(scam)** | $4,443.28 | warn |
| Tue 18 Feb | | card spending: 2 payments at shops | $23.06 | |
| Wed 19 Feb | 05:04 | logs in | | |
| Wed 19 Feb | 10:09 | sends FEDNOW to a person at another bank | $818.67 |  |
| Wed 19 Feb | 21:38 | logs in | | |
| Wed 19 Feb | | card spending: 1 payment at shops | $25.42 | |
| Thu 20 Feb | | card spending: 2 payments at shops | $35.04 | |
| Fri 21 Feb | 06:24 | sends ACH to a biller | $162.75 |  |
| Fri 21 Feb | 11:54 | logs in | | |
| Fri 21 Feb | 16:44 | logs in | | |
| Fri 21 Feb | 16:57 | logs in | | |
| Fri 21 Feb | 21:15 | logs in | | |
| Fri 21 Feb | | card spending: 1 payment at shops | $8.88 | |
| Sat 22 Feb | 14:32 | logs in | | |
| Sat 22 Feb | | card spending: 1 payment at shops | $8.68 | |
| Sun 23 Feb | 12:32 | logs in | | |
| Sun 23 Feb | 12:51 | sends P2P to a person at another bank | $47.65 |  |
| Sun 23 Feb | 13:22 | logs in | | |
| Sun 23 Feb | | card spending: 4 payments at shops | $61.34 | |
| Mon 24 Feb | 18:19 | logs in | | |
| Tue 25 Feb | | card spending: 1 payment at shops | $10.63 | |
| Thu 27 Feb | | card spending: 1 payment at shops | $135.43 | |
| Fri 28 Feb | | card spending: 2 payments at shops | $71.75 | |
| Sat 01 Mar | 13:07 | logs in | | |
| Sat 01 Mar | | card spending: 2 payments at shops | $38.11 | |
| Sun 02 Mar | 22:48 | logs in | | |
| Sun 02 Mar | | card spending: 1 payment at shops | $50.50 | |
| Mon 03 Mar | | card spending: 2 payments at shops | $75.15 | |
| Tue 04 Mar | 06:25 | logs in | | |

Realistic? yes / no. Notes:

### S34: scam victim

age band 30-39, Detroit-Warren-Dearborn, MI, banks mainly by app or online, customer since before the run.

job scam. Bank: went ahead despite the warning. Victim reports after 4 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 24 Jan | 21:57 | logs in | | |
| Sat 25 Jan | 11:41 | logs in | | |
| Sat 25 Jan | 12:32 | logs in | | |
| Sat 25 Jan | 19:32 | logs in | | |
| Sat 25 Jan | 22:28 | logs in | | |
| Sun 26 Jan | 12:22 | logs in | | |
| Mon 27 Jan | 10:00 | receives CHECK from an account at another bank **(scam)** | $10,794.12 |  |
| Mon 27 Jan | 10:43 | logs in | | |
| Mon 27 Jan | 16:17 | logs in | | |
| Tue 28 Jan | 11:15 | adds a new payee: an account at another bank **(scam)** | | |
| Tue 28 Jan | 11:18 | sends P2P to an account at another bank (new payee) **(scam)** | $4,906.42 | warn |
| Tue 28 Jan | 19:08 | logs in | | |
| Tue 28 Jan | 20:57 | logs in | | |
| Tue 28 Jan | | card spending: 1 payment at shops | $18.97 | |
| Wed 29 Jan | 11:58 | logs in | | |
| Wed 29 Jan | 13:35 | sends P2P to an account at another bank **(scam)** | $4,906.42 |  |
| Wed 29 Jan | | card spending: 1 payment at shops | $64.18 | |
| Thu 30 Jan | 18:22 | logs in | | |
| Thu 30 Jan | | card spending: 2 payments at shops | $82.36 | |
| Fri 31 Jan | 07:13 | receives ACH from a small business here | $979.77 |  |
| Fri 31 Jan | 07:33 | logs in | | |
| Fri 31 Jan | | card spending: 1 payment at shops | $253.90 | |
| Sat 01 Feb | 15:27 | logs in | | |
| Sat 01 Feb | | card spending: 2 payments at shops | $99.98 | |
| Sun 02 Feb | 03:59 | reports a payment to the bank as scam **(scam)** | $4,906.42 | |
| Sun 02 Feb | 03:59 | reports a payment to the bank as scam **(scam)** | $4,906.42 | |
| Mon 03 Feb | 04:03 | sends ACH to a biller | $51.30 |  |
| Mon 03 Feb | 07:03 | sends CHECK to a biller | $211.23 |  |
| Mon 03 Feb | | card spending: 2 payments at shops | $98.70 | |
| Tue 04 Feb | | card spending: 2 payments at shops | $205.13 | |
| Wed 05 Feb | | card spending: 1 payment at shops | $107.07 | |
| Thu 06 Feb | 17:18 | receives P2P from a person at another bank | $2,380.41 |  |
| Thu 06 Feb | 18:54 | receives RTP from a person at another bank | $554.71 |  |
| Thu 06 Feb | 21:21 | logs in | | |
| Thu 06 Feb | 23:40 | logs in | | |
| Thu 06 Feb | 23:42 | sends RTP to another customer here | $1,077.38 |  |
| Fri 07 Feb | 01:25 | logs in | | |
| Fri 07 Feb | 01:27 | sends RTP to an account at another bank | $179.24 |  |
| Fri 07 Feb | 02:19 | logs in | | |
| Fri 07 Feb | 02:21 | sends FEDNOW to an account at another bank | $1,077.38 |  |
| Fri 07 Feb | 02:35 | logs in | | |
| Fri 07 Feb | 05:24 | logs in | | |
| Fri 07 Feb | 05:26 | sends RTP to an account at another bank | $179.24 |  |
| Fri 07 Feb | 11:43 | sends ACH to a person at another bank | $440.99 |  |
| Fri 07 Feb | 12:45 | logs in | | |
| Fri 07 Feb | 12:47 | sends WIRE to another customer here | $179.24 |  |
| Fri 07 Feb | 21:40 | logs in | | |
| Sat 08 Feb | 05:56 | logs in | | |
| Sat 08 Feb | 20:37 | logs in | | |
| Sat 08 Feb | | card spending: 2 payments at shops | $207.73 | |
| Sun 09 Feb | 20:40 | logs in | | |
| Sun 09 Feb | | card spending: 3 payments at shops | $260.52 | |
| Mon 10 Feb | 12:20 | logs in | | |
| Mon 10 Feb | 21:46 | receives P2P from another customer here | $763.62 |  |
| Mon 10 Feb | 23:19 | logs in | | |
| Mon 10 Feb | 23:21 | sends RTP to an account at another bank | $233.07 |  |
| Tue 11 Feb | 00:03 | logs in | | |
| Tue 11 Feb | 00:05 | sends P2P to another customer here | $233.07 |  |
| Tue 11 Feb | 06:03 | receives RTP from another customer here | $73.29 |  |
| Tue 11 Feb | 07:35 | logs in | | |
| Tue 11 Feb | 07:37 | sends RTP to an account at another bank | $23.35 |  |
| Tue 11 Feb | 07:52 | logs in | | |
| Tue 11 Feb | 07:54 | sends FEDNOW to another customer here | $23.35 |  |
| Tue 11 Feb | 10:00 | receives WIRE from another customer here | $763.62 |  |
| Tue 11 Feb | 10:00 | logs in | | |
| Tue 11 Feb | 10:00 | sends WIRE to another customer here | $233.07 |  |
| Tue 11 Feb | 10:08 | logs in | | |
| Tue 11 Feb | 10:10 | sends WIRE to an account at another bank | $23.35 |  |
| Tue 11 Feb | 14:44 | logs in | | |
| Tue 11 Feb | 17:29 | logs in | | |
| Tue 11 Feb | 21:53 | logs in | | |
| Tue 11 Feb | | card spending: 4 payments at shops | $156.55 | |
| Wed 12 Feb | 10:00 | logs in | | |
| Wed 12 Feb | 10:00 | sends WIRE to an account at another bank | $735.86 |  |
| Wed 12 Feb | | card spending: 1 payment at shops | $27.96 | |

Realistic? yes / no. Notes:

### S35: scam victim

age band 60-69, North Port-Bradenton-Sarasota, FL, banks mainly by app or online, customer since before the run.

purchase non delivery scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 05 Jun | | card spending: 1 payment at shops | $52.39 | |
| Fri 06 Jun | | card spending: 1 payment at shops | $8.93 | |
| Sat 07 Jun | 08:12 | logs in | | |
| Sat 07 Jun | 19:53 | sends CARD to an account at another bank **(scam)** | $94.26 |  |
| Sun 08 Jun | | card spending: 1 payment at shops | $22.86 | |
| Mon 09 Jun | 08:55 | sends ACH to a biller | $19.36 |  |
| Mon 09 Jun | 16:11 | sends CHECK to a biller | $40.07 |  |
| Thu 12 Jun | | card spending: 2 payments at shops | $23.87 | |
| Fri 13 Jun | 12:05 | receives RTP from another customer here | $87.03 |  |
| Fri 13 Jun | | card spending: 1 payment at shops | $7.13 | |
| Sat 14 Jun | 14:25 | sends P2P to another customer here | $198.62 |  |
| Sat 14 Jun | | card spending: 1 payment at shops | $31.05 | |
| Mon 16 Jun | | card spending: 1 payment at shops | $52.12 | |
| Tue 17 Jun | 18:04 | receives P2P from another customer here | $180.90 |  |
| Tue 17 Jun | 20:20 | sends ACH to a biller | $17.53 |  |
| Fri 20 Jun | 19:38 | logs in | | |
| Sat 21 Jun | 12:33 | logs in | | |
| Sat 21 Jun | 18:11 | receives P2P from another customer here | $59.72 |  |
| Sat 21 Jun | 19:29 | receives P2P from another customer here | $138.16 |  |
| Sat 21 Jun | | card spending: 2 payments at shops | $98.07 | |

Realistic? yes / no. Notes:

### S36: scam victim

age band 70-79, Columbus, OH, banks mainly by app or online, customer since before the run.

investment scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 18 Jul | 10:15 | logs in | | |
| Sat 19 Jul | 16:48 | logs in | | |
| Sat 19 Jul | | card spending: 1 payment at shops | $3.84 | |
| Mon 21 Jul | 06:54 | adds a new payee: an account at another bank **(scam)** | | |
| Mon 21 Jul | 09:56 | logs in | | |
| Mon 21 Jul | 10:00 | sends WIRE to an account at another bank (new payee) **(scam)** | $31.43 |  |
| Mon 21 Jul | 20:29 | logs in | | |
| Mon 21 Jul | | card spending: 1 payment at shops | $31.06 | |
| Tue 22 Jul | 12:21 | logs in | | |
| Tue 22 Jul | 14:59 | logs in | | |
| Tue 22 Jul | 19:36 | logs in | | |
| Wed 23 Jul | 04:12 | logs in | | |
| Wed 23 Jul | 14:38 | receives ACH from a government payer | $2,408.32 |  |
| Wed 23 Jul | | card spending: 2 payments at shops | $74.51 | |
| Thu 24 Jul | 16:44 | logs in | | |
| Thu 24 Jul | 18:43 | receives P2P from another customer here | $45.04 |  |
| Thu 24 Jul | | card spending: 3 payments at shops | $52.65 | |
| Fri 25 Jul | | card spending: 1 payment at shops | $22.66 | |
| Sat 26 Jul | 17:10 | logs in | | |
| Sat 26 Jul | | card spending: 1 payment at shops | $7.34 | |
| Sun 27 Jul | 14:34 | logs in | | |
| Sun 27 Jul | 18:21 | sends P2P to a person at another bank | $16.33 |  |
| Sun 27 Jul | | card spending: 1 payment at shops | $30.45 | |
| Mon 28 Jul | 14:35 | sends P2P to a person at another bank | $43.48 |  |
| Tue 29 Jul | 05:10 | logs in | | |
| Tue 29 Jul | 13:34 | logs in | | |
| Tue 29 Jul | 18:32 | logs in | | |
| Tue 29 Jul | | card spending: 1 payment at shops | $85.79 | |
| Wed 30 Jul | 12:28 | logs in | | |
| Wed 30 Jul | 19:30 | sends CHECK to a biller | $31.69 |  |
| Wed 30 Jul | 19:47 | sends P2P to a person at another bank | $35.03 |  |
| Thu 31 Jul | 07:26 | logs in | | |
| Thu 31 Jul | 12:19 | logs in | | |
| Fri 01 Aug | 14:23 | logs in | | |
| Fri 01 Aug | 14:48 | logs in | | |
| Fri 01 Aug | | card spending: 3 payments at shops | $76.32 | |
| Sat 02 Aug | 13:32 | logs in | | |
| Sat 02 Aug | 17:58 | sends RTP to an account at another bank **(scam)** | $221.19 |  |
| Sat 02 Aug | 20:33 | logs in | | |
| Sat 02 Aug | | card spending: 3 payments at shops | $109.34 | |
| Sun 03 Aug | 20:00 | logs in | | |
| Sun 03 Aug | | card spending: 1 payment at shops | $5.85 | |
| Mon 04 Aug | 07:46 | logs in | | |
| Mon 04 Aug | 09:42 | logs in | | |
| Mon 04 Aug | 12:46 | sends P2P to another customer here | $10.44 |  |
| Mon 04 Aug | | card spending: 1 payment at shops | $286.38 | |
| Tue 05 Aug | 15:59 | logs in | | |
| Wed 06 Aug | | card spending: 1 payment at shops | $26.87 | |
| Thu 07 Aug | 18:20 | logs in | | |
| Thu 07 Aug | | card spending: 1 payment at shops | $11.53 | |
| Fri 08 Aug | 08:47 | sends CHECK to a biller | $162.83 |  |
| Fri 08 Aug | 08:55 | logs in | | |
| Fri 08 Aug | 15:08 | sends P2P to a person at another bank | $86.44 |  |
| Fri 08 Aug | 15:55 | logs in | | |
| Fri 08 Aug | 16:01 | logs in | | |
| Fri 08 Aug | | card spending: 1 payment at shops | $23.83 | |
| Sat 09 Aug | 05:38 | logs in | | |
| Sat 09 Aug | | card spending: 2 payments at shops | $66.47 | |
| Sun 10 Aug | 10:13 | logs in | | |
| Sun 10 Aug | 10:16 | logs in | | |
| Sun 10 Aug | 15:51 | logs in | | |
| Mon 11 Aug | 10:00 | sends ACH to an account at another bank **(scam)** | $376.01 |  |
| Mon 11 Aug | 11:23 | logs in | | |
| Mon 11 Aug | | card spending: 1 payment at shops | $8.34 | |
| Tue 12 Aug | 15:08 | logs in | | |
| Tue 12 Aug | | card spending: 1 payment at shops | $7.00 | |
| Wed 13 Aug | 21:10 | logs in | | |
| Wed 13 Aug | | card spending: 1 payment at shops | $18.83 | |
| Thu 14 Aug | 19:30 | logs in | | |
| Thu 14 Aug | | card spending: 1 payment at shops | $14.15 | |
| Fri 15 Aug | | card spending: 1 payment at shops | $43.75 | |
| Sat 16 Aug | 07:39 | logs in | | |
| Sat 16 Aug | | card spending: 4 payments at shops | $41.16 | |
| Sun 17 Aug | 09:58 | logs in | | |
| Mon 18 Aug | 13:34 | logs in | | |
| Mon 18 Aug | 18:30 | sends P2P to a person at another bank | $33.81 |  |
| Mon 18 Aug | 19:08 | logs in | | |
| Thu 21 Aug | 12:32 | logs in | | |
| Fri 22 Aug | | card spending: 2 payments at shops | $29.17 | |
| Mon 25 Aug | 06:45 | logs in | | |
| Mon 25 Aug | 09:40 | logs in | | |
| Mon 25 Aug | | card spending: 1 payment at shops | $45.33 | |

Realistic? yes / no. Notes:

### S37: scam victim

age band 60-69, Columbus, OH, banks mainly by branch and phone, customer since before the run.

romance scam. Bank: stopped: realised it was a scam. Victim reports after 136 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Wed 02 Jul | | card spending: 2 payments at shops | $105.40 | |
| Thu 03 Jul | | card spending: 1 payment at shops | $20.88 | |
| Fri 04 Jul | 12:50 | sends P2P to another customer here | $27.62 |  |
| Sat 05 Jul | 12:08 | sends P2P to another customer here | $50.56 |  |
| Sat 05 Jul | 12:35 | adds a new payee: an account at another bank **(scam)** | | |
| Sat 05 Jul | 12:38 | sends P2P to an account at another bank (new payee) **(scam)** | $500.00 |  |
| Sat 05 Jul | | card spending: 1 payment at shops | $32.40 | |
| Sun 06 Jul | | card spending: 2 payments at shops | $55.19 | |
| Wed 09 Jul | 18:07 | receives P2P from another customer here | $81.34 |  |
| Wed 09 Jul | | card spending: 1 payment at shops | $47.07 | |
| Thu 10 Jul | 18:31 | sends RTP to an account at another bank **(scam)** | $4,221.18 |  |
| Sun 13 Jul | | card spending: 2 payments at shops | $155.90 | |
| Mon 14 Jul | | card spending: 1 payment at shops | $216.57 | |
| Wed 16 Jul | | card spending: 1 payment at shops | $23.85 | |
| Thu 17 Jul | | card spending: 1 payment at shops | $18.49 | |
| Sat 19 Jul | | card spending: 3 payments at shops | $88.10 | |
| Sun 20 Jul | 02:17 | sends P2P to another customer here | $186.38 |  |
| Mon 21 Jul | 07:42 | sends ACH to a biller | $42.28 |  |
| Mon 21 Jul | | card spending: 3 payments at shops | $98.11 | |
| Tue 22 Jul | 08:50 | sends P2P to an account at another bank **(scam)** | $6,120.71 |  |
| Thu 24 Jul | | card spending: 2 payments at shops | $26.98 | |
| Fri 25 Jul | 20:13 | sends P2P to a person at another bank | $68.63 |  |
| Fri 25 Jul | | card spending: 1 payment at shops | $20.86 | |
| Sat 26 Jul | 08:27 | sends P2P to another customer here | $295.64 |  |
| Mon 28 Jul | 14:47 | sends ACH to a biller | $68.21 |  |
| Wed 30 Jul | | card spending: 2 payments at shops | $135.26 | |
| Thu 31 Jul | 15:17 | sends CHECK to a biller | $317.27 |  |
| Sat 02 Aug | | card spending: 1 payment at shops | $16.37 | |
| Mon 04 Aug | | card spending: 1 payment at shops | $32.93 | |
| Tue 05 Aug | 15:29 | sends P2P to another customer here | $101.24 |  |
| Wed 06 Aug | 06:44 | adds a new payee: an account at another bank **(scam)** | | |
| Wed 06 Aug | 07:27 | tries to send RTP to an account at another bank **(scam)** | $8,875.03 | warn, did not go ahead |
| Wed 06 Aug | | card spending: 1 payment at shops | $32.01 | |
| Thu 07 Aug | | card spending: 1 payment at shops | $22.77 | |
| Fri 08 Aug | | card spending: 2 payments at shops | $115.44 | |
| Sat 09 Aug | | card spending: 1 payment at shops | $53.69 | |
| Mon 11 Aug | | card spending: 1 payment at shops | $34.07 | |
| Tue 12 Aug | 20:53 | logs in | | |
| Tue 12 Aug | | card spending: 2 payments at shops | $35.85 | |
| Wed 13 Aug | | card spending: 1 payment at shops | $52.94 | |
| Thu 14 Aug | | card spending: 1 payment at shops | $35.99 | |
| Sat 16 Aug | 13:38 | sends P2P to a person at another bank | $331.57 |  |
| Sat 16 Aug | | card spending: 2 payments at shops | $150.48 | |
| Sun 17 Aug | | card spending: 1 payment at shops | $27.06 | |
| Tue 19 Aug | | card spending: 2 payments at shops | $57.87 | |
| Wed 20 Aug | 10:23 | sends P2P to another customer here | $31.63 |  |
| Thu 21 Aug | 04:34 | sends P2P to another customer here | $61.60 |  |
| Thu 21 Aug | 06:00 | sends ACH to a biller | $52.54 |  |
| Thu 21 Aug | | card spending: 1 payment at shops | $26.66 | |
| Fri 22 Aug | | card spending: 2 payments at shops | $80.05 | |
| Sat 23 Aug | | card spending: 1 payment at shops | $40.28 | |
| Sun 24 Aug | | card spending: 1 payment at shops | $74.19 | |
| Mon 25 Aug | | card spending: 1 payment at shops | $172.31 | |
| Tue 26 Aug | 16:15 | sends P2P to a small business here | $71.15 |  |
| Tue 26 Aug | | card spending: 1 payment at shops | $23.66 | |
| Wed 27 Aug | 08:54 | sends ACH to a biller | $68.67 |  |
| Wed 27 Aug | 10:11 | sends P2P to another customer here | $36.15 |  |
| Thu 28 Aug | | card spending: 3 payments at shops | $147.22 | |
| Sat 30 Aug | | card spending: 1 payment at shops | $56.37 | |
| Mon 01 Sep | | card spending: 1 payment at shops | $192.73 | |
| Tue 02 Sep | | card spending: 1 payment at shops | $47.75 | |
| Thu 04 Sep | | card spending: 1 payment at shops | $96.79 | |
| Fri 05 Sep | | card spending: 1 payment at shops | $42.33 | |
| Sat 06 Sep | | card spending: 2 payments at shops | $85.80 | |
| Sun 07 Sep | 08:47 | sends P2P to another customer here | $29.29 |  |
| Sun 07 Sep | | card spending: 1 payment at shops | $40.19 | |
| Mon 08 Sep | | card spending: 2 payments at shops | $215.59 | |
| Tue 09 Sep | | card spending: 1 payment at shops | $20.48 | |
| Wed 10 Sep | | card spending: 2 payments at shops | $83.46 | |

Realistic? yes / no. Notes:

### S38: scam victim

age band 18-29, Nashville-Davidson--Murfreesboro--Franklin, TN, banks mainly by app or online, customer since before the run.

impersonation government scam, coached on the phone by the scammer. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 08 May | 13:08 | logs in | | |
| Thu 08 May | 16:50 | logs in | | |
| Sat 10 May | 20:15 | adds a new payee: an account at another bank **(scam)** | | |
| Sat 10 May | 20:34 | sends RTP to an account at another bank (new payee) **(scam)** | $349.89 |  |
| Sat 10 May | | card spending: 1 payment at shops | $54.49 | |
| Sun 11 May | | card spending: 1 payment at shops | $281.82 | |
| Tue 13 May | 11:46 | logs in | | |
| Tue 13 May | | card spending: 1 payment at shops | $32.66 | |
| Fri 16 May | 06:26 | receives ACH from an employer | $1,091.65 |  |
| Fri 16 May | | card spending: 1 payment at shops | $163.25 | |
| Sat 17 May | 02:01 | logs in | | |
| Sat 17 May | 17:40 | logs in | | |
| Sat 17 May | 22:06 | logs in | | |
| Sun 18 May | | card spending: 1 payment at shops | $142.29 | |
| Mon 19 May | 12:44 | logs in | | |
| Tue 20 May | 08:42 | receives P2P from another customer here | $79.15 |  |
| Fri 23 May | 09:03 | receives P2P from another customer here | $58.85 |  |

Realistic? yes / no. Notes:

### S39: scam victim

age band 40-49, Athens, TN, banks mainly by app or online, customer since before the run.

impersonation bank scam, coached on the phone by the scammer. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 08 May | | card spending: 2 payments at shops | $37.27 | |
| Sat 10 May | 18:59 | adds a new payee: an account at another bank **(scam)** | | |
| Sat 10 May | 19:01 | sends RTP to an account at another bank (new payee) **(scam)** | $191.78 |  |
| Sat 10 May | 19:52 | sends FEDNOW to an account at another bank (new payee) **(scam)** | $191.78 |  |
| Mon 12 May | | card spending: 1 payment at shops | $81.47 | |
| Tue 13 May | 18:10 | logs in | | |
| Tue 13 May | | card spending: 1 payment at shops | $9.50 | |
| Wed 14 May | | card spending: 1 payment at shops | $38.90 | |
| Thu 15 May | 08:13 | receives ACH from an employer | $1,198.17 |  |
| Fri 16 May | 08:49 | sends RTP to a person at another bank | $86.39 |  |
| Fri 16 May | | card spending: 1 payment at shops | $47.56 | |
| Sat 17 May | | card spending: 2 payments at shops | $37.03 | |
| Sun 18 May | | card spending: 2 payments at shops | $73.94 | |
| Mon 19 May | | card spending: 1 payment at shops | $21.57 | |
| Tue 20 May | 12:52 | logs in | | |
| Thu 22 May | 15:12 | logs in | | |

Realistic? yes / no. Notes:

### S40: scam victim

age band 60-69, Fargo, ND-MN, banks mainly by branch and phone, customer since before the run.

impersonation business scam, coached on the phone by the scammer. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sun 23 Feb | | card spending: 1 payment at shops | $77.25 | |
| Mon 24 Feb | | card spending: 1 payment at shops | $49.72 | |
| Tue 25 Feb | 05:11 | sends ACH to a biller | $61.91 |  |
| Tue 25 Feb | 11:01 | adds a new payee: another customer here **(scam)** | | |
| Tue 25 Feb | 14:12 | sends P2P to another customer here (new payee) **(scam)** | $58.45 |  |
| Wed 26 Feb | | card spending: 1 payment at shops | $17.77 | |
| Thu 27 Feb | | card spending: 2 payments at shops | $164.54 | |
| Fri 28 Feb | | card spending: 2 payments at shops | $102.45 | |
| Sat 01 Mar | 10:12 | logs in | | |
| Sun 02 Mar | | card spending: 1 payment at shops | $111.52 | |
| Mon 03 Mar | 09:13 | logs in | | |
| Mon 03 Mar | | card spending: 1 payment at shops | $59.74 | |
| Tue 04 Mar | 04:25 | sends ACH to a biller | $116.15 |  |
| Wed 05 Mar | 12:17 | sends ACH to a biller | $963.98 |  |
| Wed 05 Mar | | card spending: 1 payment at shops | $97.58 | |
| Thu 06 Mar | 14:35 | logs in | | |
| Fri 07 Mar | 10:41 | logs in | | |
| Sat 08 Mar | | card spending: 1 payment at shops | $91.88 | |
| Tue 11 Mar | 08:00 | sends CHECK to a biller | $142.99 |  |

Realistic? yes / no. Notes:

### S41: scam victim

age band 40-49, Lawrence, KS, banks mainly by app or online, customer joined on day 115.

tech support scam, coached on the phone by the scammer. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Tue 12 Aug | 06:01 | sends ACH to a biller | $93.94 |  |
| Wed 13 Aug | 10:45 | logs in | | |
| Thu 14 Aug | 07:57 | sends ACH to a biller | $1,409.74 |  |
| Thu 14 Aug | 13:16 | adds a new payee: an account at another bank **(scam)** | | |
| Thu 14 Aug | 14:19 | sends WIRE to an account at another bank (new payee) **(scam)** | $637.63 |  |
| Fri 15 Aug | 05:49 | receives ACH from an employer | $1,913.41 |  |
| Fri 15 Aug | | card spending: 1 payment at shops | $34.53 | |
| Sat 16 Aug | 12:06 | logs in | | |
| Sun 17 Aug | 16:17 | logs in | | |
| Sun 17 Aug | 17:49 | logs in | | |
| Sun 17 Aug | | card spending: 1 payment at shops | $17.58 | |
| Mon 18 Aug | | card spending: 1 payment at shops | $29.72 | |
| Tue 19 Aug | 06:47 | logs in | | |
| Wed 20 Aug | | card spending: 1 payment at shops | $22.78 | |
| Thu 21 Aug | 16:32 | logs in | | |
| Thu 21 Aug | | card spending: 1 payment at shops | $35.91 | |
| Fri 22 Aug | 12:17 | adds a new payee: a person at another bank | | |
| Fri 22 Aug | 15:58 | sends P2P to a person at another bank (new payee) | $65.90 |  |
| Fri 22 Aug | | card spending: 1 payment at shops | $16.50 | |
| Sat 23 Aug | 09:10 | logs in | | |
| Sat 23 Aug | 11:39 | logs in | | |
| Sat 23 Aug | 12:03 | logs in | | |
| Sun 24 Aug | 11:16 | logs in | | |
| Mon 25 Aug | | card spending: 1 payment at shops | $13.00 | |
| Tue 26 Aug | 16:57 | sends P2P to a small business here | $30.80 |  |
| Wed 27 Aug | 10:05 | logs in | | |
| Wed 27 Aug | 20:24 | logs in | | |
| Wed 27 Aug | 22:48 | logs in | | |

Realistic? yes / no. Notes:

### S42: scam victim

age band 18-29, San Francisco-Oakland-Fremont, CA, banks mainly by app or online, customer since before the run.

purchase non delivery scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sat 23 Aug | | card spending: 1 payment at shops | $6.12 | |
| Mon 25 Aug | 09:59 | sends CARD to an account at another bank **(scam)** | $65.36 |  |
| Mon 25 Aug | 21:07 | logs in | | |
| Thu 28 Aug | 22:06 | logs in | | |
| Fri 29 Aug | 04:32 | receives ACH from a small business here | $1,968.22 |  |
| Sat 30 Aug | 13:56 | receives P2P from another customer here | $49.85 |  |
| Sun 31 Aug | | card spending: 1 payment at shops | $10.00 | |
| Tue 02 Sep | 11:07 | logs in | | |
| Tue 02 Sep | 11:49 | logs in | | |
| Tue 02 Sep | 17:49 | sends P2P to a person at another bank | $401.97 |  |
| Wed 03 Sep | 13:19 | logs in | | |
| Thu 04 Sep | 09:16 | logs in | | |
| Fri 05 Sep | 10:37 | logs in | | |

Realistic? yes / no. Notes:

### S43: scam victim

age band 30-39, Gallup, NM, banks mainly by app or online, customer since before the run.

investment scam. Bank: the bank did not step in. Victim reports after 31 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 27 Mar | 13:31 | logs in | | |
| Thu 27 Mar | | card spending: 1 payment at shops | $19.85 | |
| Sat 29 Mar | 13:56 | adds a new payee: an account at another bank **(scam)** | | |
| Sat 29 Mar | 13:58 | sends RTP to an account at another bank (new payee) **(scam)** | $87.83 |  |
| Sat 29 Mar | | card spending: 1 payment at shops | $103.84 | |
| Sun 30 Mar | | card spending: 1 payment at shops | $64.74 | |
| Mon 31 Mar | 09:32 | logs in | | |
| Mon 31 Mar | 17:47 | logs in | | |
| Mon 31 Mar | 19:52 | logs in | | |
| Tue 01 Apr | 09:56 | logs in | | |
| Tue 01 Apr | 21:07 | logs in | | |
| Wed 02 Apr | 09:28 | logs in | | |
| Wed 02 Apr | 16:41 | logs in | | |
| Wed 02 Apr | | card spending: 1 payment at shops | $14.58 | |
| Thu 03 Apr | | card spending: 1 payment at shops | $78.42 | |
| Fri 04 Apr | 04:35 | logs in | | |
| Fri 04 Apr | 09:06 | sends ACH to an account at another bank **(scam)** | $174.14 |  |
| Fri 04 Apr | 16:47 | sends P2P to a person at another bank | $41.63 |  |
| Sat 05 Apr | 09:09 | logs in | | |
| Sat 05 Apr | | card spending: 1 payment at shops | $142.89 | |
| Sun 06 Apr | 20:53 | logs in | | |
| Sun 06 Apr | 22:57 | logs in | | |
| Mon 07 Apr | 16:46 | sends WIRE to an account at another bank **(scam)** | $296.04 |  |
| Mon 07 Apr | | card spending: 1 payment at shops | $85.49 | |
| Tue 08 Apr | 05:45 | logs in | | |
| Tue 08 Apr | 10:50 | logs in | | |
| Wed 09 Apr | | card spending: 1 payment at shops | $173.80 | |
| Thu 10 Apr | | card spending: 1 payment at shops | $144.68 | |
| Fri 11 Apr | 08:22 | logs in | | |
| Fri 11 Apr | 09:43 | sends RTP to an account at another bank **(scam)** | $503.27 |  |
| Fri 11 Apr | 11:01 | logs in | | |
| Sat 12 Apr | 15:41 | logs in | | |
| Sat 12 Apr | 17:59 | logs in | | |
| Sun 13 Apr | 12:08 | logs in | | |
| Sun 13 Apr | | card spending: 1 payment at shops | $165.35 | |
| Mon 14 Apr | 08:23 | sends ACH to a biller | $1,578.40 |  |
| Mon 14 Apr | 10:58 | logs in | | |
| Mon 14 Apr | 20:03 | logs in | | |
| Mon 14 Apr | 21:02 | logs in | | |
| Mon 14 Apr | | card spending: 1 payment at shops | $51.66 | |
| Tue 15 Apr | 15:53 | logs in | | |
| Wed 16 Apr | 04:48 | logs in | | |
| Wed 16 Apr | 08:03 | logs in | | |
| Wed 16 Apr | 21:26 | logs in | | |
| Wed 16 Apr | 22:28 | logs in | | |
| Thu 17 Apr | 05:36 | sends ACH to a biller | $55.99 |  |
| Thu 17 Apr | 22:04 | logs in | | |
| Thu 17 Apr | | card spending: 1 payment at shops | $33.29 | |
| Fri 18 Apr | 12:09 | logs in | | |
| Fri 18 Apr | 15:25 | logs in | | |
| Fri 18 Apr | 20:45 | logs in | | |
| Fri 18 Apr | | card spending: 1 payment at shops | $56.43 | |
| Sat 19 Apr | 03:21 | logs in | | |
| Sat 19 Apr | 12:43 | logs in | | |
| Sat 19 Apr | | card spending: 3 payments at shops | $163.31 | |
| Sun 20 Apr | 19:45 | logs in | | |
| Mon 21 Apr | 11:31 | logs in | | |
| Mon 21 Apr | 19:02 | logs in | | |
| Tue 22 Apr | 07:24 | sends ACH to a biller | $110.64 |  |
| Tue 22 Apr | 11:47 | adds a new payee: an account at another bank **(scam)** | | |
| Tue 22 Apr | 12:34 | sends WIRE to an account at another bank (new payee) **(scam)** | $855.56 |  |
| Tue 22 Apr | | card spending: 2 payments at shops | $93.46 | |
| Wed 23 Apr | 05:00 | logs in | | |
| Wed 23 Apr | | card spending: 1 payment at shops | $17.28 | |
| Thu 24 Apr | 08:08 | logs in | | |
| Thu 24 Apr | 20:29 | logs in | | |
| Fri 25 Apr | 19:08 | logs in | | |
| Sun 27 Apr | 02:00 | logs in | | |
| Sun 27 Apr | 19:31 | logs in | | |
| Tue 29 Apr | 02:32 | logs in | | |
| Wed 30 Apr | 01:40 | logs in | | |
| Wed 30 Apr | 09:40 | logs in | | |
| Thu 01 May | 11:43 | logs in | | |
| Fri 02 May | 12:50 | logs in | | |
| Sat 03 May | 08:53 | logs in | | |
| Sun 04 May | 08:13 | logs in | | |
| Sun 04 May | | card spending: 1 payment at shops | $289.79 | |
| Mon 05 May | 13:33 | logs in | | |
| Tue 06 May | 07:35 | logs in | | |
| Tue 06 May | 08:49 | sends ACH to an account at another bank **(scam)** | $1,454.46 |  |
| Tue 06 May | 10:17 | logs in | | |
| Wed 07 May | 12:22 | logs in | | |
| Wed 07 May | 16:08 | sends P2P to a person at another bank | $37.45 |  |
| Wed 07 May | | card spending: 2 payments at shops | $459.02 | |
| Thu 08 May | 03:19 | logs in | | |
| Thu 08 May | 07:55 | logs in | | |
| Thu 08 May | 13:12 | logs in | | |
| Thu 08 May | 18:17 | logs in | | |
| Fri 09 May | 22:05 | logs in | | |
| Sat 10 May | | card spending: 1 payment at shops | $46.52 | |
| Sun 11 May | 11:45 | logs in | | |
| Sun 11 May | 19:14 | logs in | | |
| Sun 11 May | 19:28 | sends P2P to another customer here | $47.77 |  |
| Sun 11 May | | card spending: 1 payment at shops | $208.20 | |
| Mon 12 May | 06:31 | sends ACH to a biller | $1,648.05 |  |
| Mon 12 May | 12:20 | logs in | | |
| Tue 13 May | 15:32 | sends P2P to a person at another bank | $17.98 |  |
| Wed 14 May | | card spending: 1 payment at shops | $65.24 | |
| Thu 15 May | 12:09 | logs in | | |
| Fri 16 May | 12:30 | logs in | | |
| Fri 16 May | | card spending: 2 payments at shops | $127.36 | |
| Sat 17 May | 14:46 | logs in | | |
| Sat 17 May | | card spending: 1 payment at shops | $36.47 | |
| Sun 18 May | 12:31 | logs in | | |
| Sun 18 May | | card spending: 1 payment at shops | $49.13 | |
| Mon 19 May | 06:13 | sends ACH to a biller | $69.66 |  |
| Mon 19 May | 23:31 | logs in | | |
| Mon 19 May | | card spending: 1 payment at shops | $126.35 | |
| Tue 20 May | 09:22 | sends P2P to an account at another bank **(scam)** | $2,472.58 |  |
| Tue 20 May | 18:35 | logs in | | |
| Wed 21 May | 20:17 | logs in | | |
| Wed 21 May | | card spending: 1 payment at shops | $48.04 | |
| Thu 22 May | 07:18 | sends ACH to a biller | $92.48 |  |
| Thu 22 May | 13:00 | logs in | | |
| Thu 22 May | 19:38 | logs in | | |
| Thu 22 May | | card spending: 2 payments at shops | $226.35 | |
| Fri 23 May | 11:47 | sends P2P to a person at another bank | $145.93 |  |
| Fri 23 May | 14:00 | logs in | | |
| Fri 23 May | 23:39 | logs in | | |
| Fri 23 May | | card spending: 1 payment at shops | $61.46 | |
| Sat 24 May | 14:24 | logs in | | |
| Sat 24 May | | card spending: 1 payment at shops | $67.48 | |
| Sun 25 May | 19:37 | logs in | | |
| Mon 26 May | 12:58 | logs in | | |
| Tue 27 May | 11:26 | logs in | | |
| Tue 27 May | | card spending: 1 payment at shops | $343.00 | |
| Thu 29 May | 09:22 | logs in | | |
| Thu 29 May | | card spending: 1 payment at shops | $21.89 | |
| Fri 30 May | 10:40 | logs in | | |
| Fri 30 May | 11:41 | logs in | | |
| Sat 31 May | 11:17 | logs in | | |
| Sat 31 May | | card spending: 1 payment at shops | $72.05 | |
| Sun 01 Jun | 12:01 | sends P2P to an account at another bank **(scam)** | $4,203.39 |  |
| Mon 02 Jun | 15:45 | logs in | | |
| Mon 02 Jun | 17:13 | logs in | | |
| Mon 02 Jun | | card spending: 1 payment at shops | $70.69 | |
| Tue 03 Jun | 00:56 | logs in | | |
| Tue 03 Jun | | card spending: 1 payment at shops | $61.50 | |
| Thu 05 Jun | 06:32 | logs in | | |
| Fri 06 Jun | 10:17 | logs in | | |
| Fri 06 Jun | | card spending: 1 payment at shops | $102.11 | |
| Sat 07 Jun | 22:36 | logs in | | |
| Sun 08 Jun | 08:15 | logs in | | |
| Sun 08 Jun | 15:04 | adds a new payee: a person at another bank | | |
| Sun 08 Jun | 15:16 | sends P2P to a person at another bank (new payee) | $118.86 |  |
| Sun 08 Jun | 18:13 | logs in | | |
| Sun 08 Jun | 19:22 | logs in | | |
| Mon 09 Jun | 08:50 | logs in | | |
| Mon 09 Jun | 09:21 | logs in | | |
| Mon 09 Jun | | card spending: 2 payments at shops | $174.77 | |
| Tue 10 Jun | 16:21 | logs in | | |
| Tue 10 Jun | | card spending: 1 payment at shops | $393.23 | |
| Wed 11 Jun | 09:25 | logs in | | |
| Wed 11 Jun | 12:34 | logs in | | |
| Wed 11 Jun | 18:34 | logs in | | |
| Wed 11 Jun | | card spending: 2 payments at shops | $253.03 | |
| Thu 12 Jun | 07:53 | sends ACH to a biller | $1,584.13 |  |
| Fri 13 Jun | | card spending: 1 payment at shops | $35.41 | |
| Sat 14 Jun | 03:22 | logs in | | |
| Sat 14 Jun | | card spending: 2 payments at shops | $259.68 | |
| Sun 15 Jun | 01:50 | logs in | | |
| Sun 15 Jun | 10:15 | logs in | | |

Realistic? yes / no. Notes:

### S44: scam victim

age band 40-49, Worcester, MA, banks mainly by app or online, customer since before the run.

impersonation government scam. Bank: went ahead despite the warning. Victim reports after 1 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sat 03 May | | card spending: 3 payments at shops | $49.72 | |
| Sun 04 May | | card spending: 1 payment at shops | $19.95 | |
| Mon 05 May | 06:35 | sends ACH to a biller | $1,137.32 |  |
| Mon 05 May | 08:18 | logs in | | |
| Mon 05 May | 20:55 | adds a new payee: an account at another bank **(scam)** | | |
| Mon 05 May | 20:57 | sends RTP to an account at another bank (new payee) **(scam)** | $1,559.45 | warn |
| Tue 06 May | 14:33 | reports a payment to the bank as scam **(scam)** | $1,559.45 | |
| Thu 08 May | | card spending: 1 payment at shops | $9.26 | |
| Mon 12 May | 05:39 | sends ACH to a biller | $81.07 |  |
| Mon 12 May | | card spending: 3 payments at shops | $25.90 | |
| Wed 14 May | | card spending: 1 payment at shops | $28.20 | |
| Thu 15 May | 03:26 | receives P2P from another customer here | $135.13 |  |
| Thu 15 May | | card spending: 1 payment at shops | $36.65 | |
| Fri 16 May | 21:20 | logs in | | |
| Fri 16 May | | card spending: 1 payment at shops | $30.27 | |
| Sun 18 May | 15:00 | sends RTP to a person at another bank | $135.31 |  |
| Sun 18 May | | card spending: 2 payments at shops | $150.13 | |
| Wed 21 May | 12:21 | logs in | | |

Realistic? yes / no. Notes:

### S45: scam victim

age band 50-59, Grand Rapids-Wyoming-Kentwood, MI, banks mainly by app or online, customer since before the run.

impersonation bank scam, coached on the phone by the scammer. Bank: went ahead despite the warning; went ahead despite the warning. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Tue 05 Aug | 13:51 | sends CHECK to a biller | $391.84 |  |
| Tue 05 Aug | 16:51 | sends P2P to another customer here | $147.62 |  |
| Tue 05 Aug | | card spending: 1 payment at shops | $27.60 | |
| Wed 06 Aug | 09:27 | logs in | | |
| Wed 06 Aug | 10:10 | logs in | | |
| Wed 06 Aug | 20:08 | logs in | | |
| Thu 07 Aug | 13:17 | logs in | | |
| Thu 07 Aug | 17:04 | receives P2P from a person at another bank | $38.92 |  |
| Thu 07 Aug | 18:51 | logs in | | |
| Thu 07 Aug | | card spending: 1 payment at shops | $25.36 | |
| Fri 08 Aug | 08:47 | receives P2P from a person at another bank | $100.50 |  |
| Fri 08 Aug | 09:09 | adds a new payee: an account at another bank **(scam)** | | |
| Fri 08 Aug | 09:33 | sends P2P to an account at another bank (new payee) **(scam)** | $3,090.36 | warn |
| Fri 08 Aug | 10:02 | sends WIRE to an account at another bank (new payee) **(scam)** | $3,090.36 | warn |
| Fri 08 Aug | | card spending: 1 payment at shops | $34.39 | |
| Sun 10 Aug | 19:48 | receives P2P from a person at another bank | $350.75 |  |
| Mon 11 Aug | 15:29 | receives P2P from a person at another bank | $126.13 |  |
| Mon 11 Aug | 22:31 | receives P2P from a person at another bank | $25.80 |  |
| Mon 11 Aug | | card spending: 2 payments at shops | $80.97 | |
| Tue 12 Aug | 03:46 | logs in | | |
| Tue 12 Aug | | card spending: 1 payment at shops | $71.77 | |
| Wed 13 Aug | 22:35 | logs in | | |
| Wed 13 Aug | | card spending: 1 payment at shops | $27.66 | |
| Thu 14 Aug | 10:20 | sends P2P to another customer here | $95.87 |  |
| Thu 14 Aug | 13:19 | sends ACH to a person at another bank | $7,404.46 |  |
| Thu 14 Aug | 14:51 | logs in | | |
| Thu 14 Aug | | card spending: 1 payment at shops | $32.20 | |
| Fri 15 Aug | 09:40 | receives P2P from a person at another bank | $30.87 |  |
| Fri 15 Aug | 19:47 | receives P2P from a person at another bank | $40.01 |  |
| Fri 15 Aug | | card spending: 2 payments at shops | $88.09 | |
| Sat 16 Aug | 08:50 | receives P2P from another customer here | $61.00 |  |
| Sat 16 Aug | 13:36 | receives P2P from another customer here | $40.29 |  |
| Sat 16 Aug | 16:36 | logs in | | |
| Sat 16 Aug | | card spending: 1 payment at shops | $45.44 | |
| Mon 18 Aug | 08:03 | sends CHECK to a biller | $1,304.84 |  |
| Mon 18 Aug | 18:08 | logs in | | |
| Mon 18 Aug | 23:14 | logs in | | |
| Mon 18 Aug | | card spending: 2 payments at shops | $67.17 | |
| Wed 20 Aug | 15:32 | sends RTP to a person at another bank | $3,603.54 |  |
| Wed 20 Aug | | card spending: 1 payment at shops | $25.31 | |
| Thu 21 Aug | 08:13 | logs in | | |
| Thu 21 Aug | 10:26 | logs in | | |
| Thu 21 Aug | 18:01 | logs in | | |
| Thu 21 Aug | | card spending: 1 payment at shops | $9.75 | |

Realistic? yes / no. Notes:

### S46: scam victim

age band 30-39, North Wilkesboro, NC, banks mainly by branch and phone, customer since before the run.

impersonation business scam, coached on the phone by the scammer. Bank: the bank did not step in. Victim reports after 2 days (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 25 Apr | 15:51 | sends P2P to another customer here | $293.35 |  |
| Fri 25 Apr | | card spending: 1 payment at shops | $87.57 | |
| Sat 26 Apr | | card spending: 1 payment at shops | $67.48 | |
| Sun 27 Apr | 17:55 | adds a new payee: an account at another bank **(scam)** | | |
| Sun 27 Apr | 17:56 | sends P2P to an account at another bank (new payee) **(scam)** | $69.89 |  |
| Sun 27 Apr | 20:30 | sends P2P to a person at another bank | $16.24 |  |
| Tue 29 Apr | 12:34 | reports a payment to the bank as scam **(scam)** | $69.89 | |
| Wed 30 Apr | | card spending: 1 payment at shops | $26.99 | |
| Thu 01 May | 06:40 | logs in | | |
| Fri 02 May | | card spending: 1 payment at shops | $130.10 | |
| Sun 04 May | | card spending: 1 payment at shops | $148.61 | |
| Fri 09 May | 16:41 | sends RTP to a person at another bank | $343.16 |  |
| Sat 10 May | 00:48 | logs in | | |
| Sat 10 May | 11:18 | logs in | | |

Realistic? yes / no. Notes:

### S47: scam victim

age band 30-39, Miami-Fort Lauderdale-West Palm Beach, FL, banks mainly by app or online, customer since before the run.

tech support scam, coached on the phone by the scammer. Bank: blocked: scammer adapted. Victim never reports it (claim: unauthorised).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Sat 28 Jun | 12:54 | logs in | | |
| Sun 29 Jun | 16:16 | adds a new payee: an account at another bank **(scam)** | | |
| Sun 29 Jun | 16:42 | tries to send RTP to an account at another bank **(scam)** | $163.02 | block, did not go ahead |
| Sun 29 Jun | | card spending: 2 payments at shops | $44.85 | |
| Mon 30 Jun | 06:58 | logs in | | |
| Mon 30 Jun | 10:13 | adds a new payee: an account at another bank **(scam)** | | |
| Mon 30 Jun | 10:23 | sends WIRE to an account at another bank (new payee) **(scam)** | $81.51 |  |
| Mon 30 Jun | 10:53 | sends WIRE to an account at another bank (new payee) **(scam)** | $81.51 |  |
| Mon 30 Jun | 16:31 | logs in | | |
| Mon 30 Jun | 18:12 | logs in | | |
| Mon 30 Jun | 21:18 | logs in | | |
| Tue 01 Jul | 04:47 | logs in | | |
| Tue 01 Jul | 09:07 | logs in | | |
| Tue 01 Jul | 09:32 | sends RTP to an account at another bank (new payee) **(scam)** | $211.92 |  |
| Wed 02 Jul | | card spending: 2 payments at shops | $47.64 | |
| Thu 03 Jul | 06:30 | receives ACH from an employer | $1,325.19 |  |
| Thu 03 Jul | | card spending: 4 payments at shops | $66.97 | |
| Fri 04 Jul | 10:57 | logs in | | |
| Fri 04 Jul | 13:41 | logs in | | |
| Fri 04 Jul | 19:17 | receives P2P from another customer here | $44.85 |  |
| Sat 05 Jul | 06:19 | logs in | | |
| Sat 05 Jul | 08:11 | logs in | | |
| Sat 05 Jul | 08:41 | logs in | | |
| Sat 05 Jul | | card spending: 3 payments at shops | $48.03 | |
| Mon 07 Jul | 10:01 | logs in | | |
| Mon 07 Jul | | card spending: 2 payments at shops | $36.19 | |
| Tue 08 Jul | 02:48 | logs in | | |
| Tue 08 Jul | 22:01 | logs in | | |
| Tue 08 Jul | | card spending: 2 payments at shops | $12.10 | |
| Wed 09 Jul | 18:57 | logs in | | |
| Wed 09 Jul | | card spending: 2 payments at shops | $59.98 | |
| Thu 10 Jul | 20:51 | logs in | | |
| Fri 11 Jul | 18:25 | receives P2P from another customer here | $337.30 |  |
| Fri 11 Jul | | card spending: 1 payment at shops | $8.55 | |
| Sat 12 Jul | 21:23 | logs in | | |
| Sat 12 Jul | | card spending: 2 payments at shops | $40.13 | |
| Mon 14 Jul | 07:26 | sends ACH to a biller | $76.21 |  |
| Mon 14 Jul | | card spending: 1 payment at shops | $21.59 | |

Realistic? yes / no. Notes:

### S48: scam victim

age band 40-49, Fayetteville, NC, banks mainly by app or online, customer since before the run.

purchase non delivery scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Thu 25 Sep | | card spending: 2 payments at shops | $103.79 | |
| Fri 26 Sep | | card spending: 1 payment at shops | $76.34 | |
| Sat 27 Sep | 11:33 | adds a new payee: an account at another bank **(scam)** | | |
| Sat 27 Sep | 11:36 | sends P2P to an account at another bank (new payee) **(scam)** | $528.54 |  |
| Sat 27 Sep | 20:33 | logs in | | |
| Sat 27 Sep | | card spending: 1 payment at shops | $7.89 | |
| Sun 28 Sep | | card spending: 3 payments at shops | $298.47 | |
| Mon 29 Sep | | card spending: 3 payments at shops | $332.32 | |
| Tue 30 Sep | | card spending: 3 payments at shops | $102.51 | |

Realistic? yes / no. Notes:

### S49: scam victim

age band 70-79, Los Angeles-Long Beach-Anaheim, CA, banks mainly by branch and phone, customer since before the run.

investment scam. Bank: the bank did not step in. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 23 May | 16:06 | sends CHECK to a biller | $241.82 |  |
| Sat 24 May | | card spending: 2 payments at shops | $192.83 | |
| Sun 25 May | | card spending: 1 payment at shops | $93.31 | |
| Mon 26 May | 15:24 | adds a new payee: an account at another bank **(scam)** | | |
| Tue 27 May | 16:45 | sends WIRE to an account at another bank **(scam)** | $37.57 |  |
| Tue 27 May | | card spending: 2 payments at shops | $139.37 | |
| Sun 01 Jun | | card spending: 1 payment at shops | $48.53 | |
| Mon 02 Jun | 04:01 | sends ACH to a biller | $196.05 |  |
| Mon 02 Jun | | card spending: 1 payment at shops | $73.48 | |
| Tue 03 Jun | | card spending: 1 payment at shops | $146.49 | |
| Thu 05 Jun | 07:36 | sends CHECK to a biller | $19.92 |  |
| Thu 05 Jun | 15:02 | sends RTP to an account at another bank **(scam)** | $74.01 |  |
| Fri 06 Jun | 04:56 | receives ACH from a small business here | $2,724.63 |  |
| Mon 09 Jun | 05:08 | sends CHECK to a biller | $107.29 |  |
| Tue 10 Jun | 15:12 | sends ACH to a person at another bank | $1,623.01 |  |
| Tue 10 Jun | 15:59 | sends CHECK to a biller | $102.74 |  |
| Thu 12 Jun | | card spending: 1 payment at shops | $37.38 | |
| Fri 13 Jun | 10:00 | sends WIRE to an account at another bank **(scam)** | $125.81 |  |
| Sun 15 Jun | 08:44 | logs in | | |
| Sun 15 Jun | 21:46 | sends P2P to a small business here | $84.59 |  |
| Sun 15 Jun | | card spending: 2 payments at shops | $98.23 | |
| Mon 16 Jun | 22:14 | sends ACH to a person at another bank | $2,498.47 |  |
| Mon 16 Jun | | card spending: 1 payment at shops | $22.52 | |
| Tue 17 Jun | | card spending: 1 payment at shops | $70.23 | |
| Thu 19 Jun | | card spending: 1 payment at shops | $68.66 | |
| Fri 20 Jun | 04:52 | receives ACH from a small business here | $2,724.63 |  |
| Fri 20 Jun | 05:38 | sends CHECK to a biller | $1,825.60 |  |
| Fri 20 Jun | 10:00 | sends WIRE to an account at another bank **(scam)** | $213.88 |  |
| Sat 21 Jun | | card spending: 1 payment at shops | $28.84 | |
| Mon 23 Jun | | card spending: 1 payment at shops | $64.68 | |
| Tue 24 Jun | | card spending: 1 payment at shops | $8.77 | |
| Thu 26 Jun | | card spending: 1 payment at shops | $70.52 | |
| Fri 27 Jun | 12:22 | sends CHECK to a biller | $461.40 |  |
| Sat 28 Jun | | card spending: 1 payment at shops | $20.04 | |
| Wed 02 Jul | 08:21 | sends ACH to a biller | $231.83 |  |
| Wed 02 Jul | 14:32 | adds a new payee: an account at another bank **(scam)** | | |
| Wed 02 Jul | 14:35 | sends ACH to an account at another bank (new payee) **(scam)** | $363.60 |  |
| Wed 02 Jul | | card spending: 1 payment at shops | $149.91 | |
| Thu 03 Jul | 05:28 | receives ACH from a small business here | $2,724.63 |  |
| Mon 07 Jul | 07:18 | sends CHECK to a biller | $22.16 |  |
| Mon 07 Jul | 08:28 | sends WIRE to an account at another bank **(scam)** | $618.12 |  |
| Tue 08 Jul | 19:01 | logs in | | |
| Tue 08 Jul | | card spending: 1 payment at shops | $56.13 | |
| Wed 09 Jul | 23:06 | sends CHECK to a biller | $73.21 |  |
| Thu 10 Jul | | card spending: 1 payment at shops | $15.21 | |
| Sun 13 Jul | 14:00 | receives P2P from another customer here | $38.20 |  |
| Sun 13 Jul | | card spending: 1 payment at shops | $10.23 | |
| Tue 15 Jul | 10:51 | sends CHECK to a biller | $31.59 |  |
| Tue 15 Jul | | card spending: 1 payment at shops | $58.52 | |
| Fri 18 Jul | 06:05 | receives ACH from a small business here | $2,724.63 |  |
| Fri 18 Jul | 11:18 | sends RTP to an account at another bank **(scam)** | $1,050.81 |  |
| Mon 21 Jul | 04:05 | sends CHECK to a biller | $2,033.89 |  |
| Wed 23 Jul | | card spending: 1 payment at shops | $54.09 | |
| Fri 25 Jul | | card spending: 2 payments at shops | $36.33 | |
| Sun 27 Jul | | card spending: 1 payment at shops | $41.97 | |
| Wed 30 Jul | | card spending: 1 payment at shops | $13.94 | |
| Fri 01 Aug | 05:38 | receives ACH from a small business here | $2,724.63 |  |
| Fri 01 Aug | 10:46 | receives P2P from another customer here | $45.10 |  |

Realistic? yes / no. Notes:

### S50: scam victim

age band 60-69, Dallas-Fort Worth-Arlington, TX, banks mainly by app or online, customer joined on day 97.

impersonation government scam. Bank: blocked: scammer adapted; went ahead despite the warning; went ahead despite the warning. Victim never reports it (claim: scam).

| day | time | what happened | amount | bank |
|---|---|---|---|---|
| Fri 01 Aug | 10:01 | logs in | | |
| Fri 01 Aug | 10:32 | sends CHECK to a biller | $125.55 |  |
| Fri 01 Aug | 21:58 | logs in | | |
| Fri 01 Aug | | card spending: 1 payment at shops | $10.22 | |
| Sat 02 Aug | | card spending: 2 payments at shops | $97.62 | |
| Sun 03 Aug | 08:13 | sends P2P to another customer here | $43.86 |  |
| Sun 03 Aug | 09:52 | logs in | | |
| Sun 03 Aug | 11:46 | logs in | | |
| Sun 03 Aug | 15:19 | logs in | | |
| Sun 03 Aug | | card spending: 2 payments at shops | $115.55 | |
| Mon 04 Aug | 09:58 | adds a new payee: an account at another bank **(scam)** | | |
| Mon 04 Aug | 10:00 | tries to send WIRE to an account at another bank **(scam)** | $1,441.93 | block, did not go ahead |
| Mon 04 Aug | 12:30 | sends P2P to another customer here | $64.36 |  |
| Mon 04 Aug | 20:01 | adds a new payee: an account at another bank **(scam)** | | |
| Mon 04 Aug | 20:11 | sends RTP to an account at another bank (new payee) **(scam)** | $720.96 |  |
| Mon 04 Aug | 20:41 | sends RTP to an account at another bank (new payee) **(scam)** | $720.96 |  |
| Mon 04 Aug | | card spending: 1 payment at shops | $119.79 | |
| Tue 05 Aug | 09:17 | sends P2P to an account at another bank (new payee) **(scam)** | $1,441.93 | warn |
| Tue 05 Aug | 10:36 | sends WIRE to an account at another bank (new payee) **(scam)** | $1,441.93 | warn |
| Tue 05 Aug | 17:26 | logs in | | |
| Tue 05 Aug | | card spending: 2 payments at shops | $136.84 | |
| Thu 07 Aug | 05:50 | logs in | | |
| Thu 07 Aug | 17:36 | logs in | | |
| Thu 07 Aug | | card spending: 1 payment at shops | $70.98 | |
| Fri 08 Aug | 06:05 | sends ACH to a biller | $57.58 |  |
| Fri 08 Aug | 13:14 | logs in | | |
| Fri 08 Aug | | card spending: 1 payment at shops | $23.12 | |
| Sat 09 Aug | 01:50 | logs in | | |
| Sat 09 Aug | 07:35 | logs in | | |
| Sat 09 Aug | | card spending: 1 payment at shops | $125.25 | |
| Sun 10 Aug | | card spending: 2 payments at shops | $197.35 | |
| Mon 11 Aug | 09:03 | sends ACH to a biller | $28.02 |  |
| Mon 11 Aug | | card spending: 2 payments at shops | $34.41 | |
| Wed 13 Aug | 15:19 | logs in | | |
| Wed 13 Aug | 22:12 | logs in | | |
| Wed 13 Aug | 23:40 | logs in | | |
| Wed 13 Aug | | card spending: 2 payments at shops | $70.65 | |
| Thu 14 Aug | 08:59 | logs in | | |
| Thu 14 Aug | | card spending: 1 payment at shops | $113.53 | |
| Fri 15 Aug | 05:37 | receives ACH from an employer | $2,282.77 |  |
| Fri 15 Aug | 16:15 | logs in | | |
| Fri 15 Aug | | card spending: 1 payment at shops | $110.16 | |
| Sat 16 Aug | 10:31 | logs in | | |
| Sat 16 Aug | 13:08 | logs in | | |
| Sat 16 Aug | | card spending: 1 payment at shops | $234.14 | |
| Sun 17 Aug | 04:27 | logs in | | |
| Sun 17 Aug | 10:39 | logs in | | |
| Sun 17 Aug | | card spending: 2 payments at shops | $217.01 | |
| Mon 18 Aug | 10:00 | logs in | | |
| Mon 18 Aug | 15:07 | logs in | | |
| Mon 18 Aug | 15:42 | logs in | | |
| Mon 18 Aug | | card spending: 1 payment at shops | $311.55 | |
| Tue 19 Aug | 09:35 | logs in | | |

Realistic? yes / no. Notes:
