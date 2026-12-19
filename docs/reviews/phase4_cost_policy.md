# Phase 4 step 6: the cost-based policy

*All figures come from the calibrated simulation (synthetic data). Costs are Martins'
approved assumptions (16 Dec 2026); the warning effects are the experiment's measured
values. Money is per month, on payments over the rails the bank acts on (wire, P2P,
RTP, FedNow).*

> **Note on arm B.** Arm B's lift over arm A is not statistically significant on the main seed (+4.3 points, 95% interval -1.1 to +9.8). B's measured stop rate is used below as the
> best estimate, and its full range is in the tornado chart.

## Headline

- **With a block preventing 50.0% of a blocked case's loss (the approved
  starting value), the cost policy costs everyone $1,147,781 a month** on the
  fresh period, against $1,198,531 for the best single threshold and
  $1,219,023 for today's policy. It is 4.2% cheaper than the best threshold and stops
  68.8% of scam dollars, with 1,044 holds and 0 blocks a month.
- It is cheaper than the best threshold at both ends of every approved range (tornado chart below).
- **Upper end of the block range (a block prevents 100%, the earlier value):** the
  policy costs $117,118 against $225,388 for the best threshold. The
  big gap there comes from blocking large risky payments, and it shrinks as blocks get
  less effective.
- It uses warning C on 0 payments a month: at these costs C's
  extra give-ups and delay outweigh its extra stops. Where it warns, it prefers
  warning B, whose lift over A is not significant; the stress test with B no better
  than A shows how much rests on that.
- **A bank looking only at its own cost** under today's US practice would put 106,141 payments a month
  through confirm-payee: to the bank that check looks free, because its cost falls on
  customers.

## How it works

- For every payment the policy adds up the expected cost of each action (allow, warning
  A, B or C, confirm payee, hold and call, block) and picks the cheapest.
- **The chance it is a scam:** the frozen Phase 3 model's calibrated chance of a scam
  report, times 2.0 (not every scam is reported), capped at 1.
- **What it minimises:** the cost to everyone: the bank, its customers and the
  receiving banks (Martins, 16 Dec 2026). The bank's own cost is shown beside it, and a
  second version of the policy that minimises only the bank's cost shows where the two
  point to different actions.
- **Arm C's friction is a cost** (review stop 2): every genuine customer who gives up
  costs $8, so C (genuine give-ups 7.9% against
  3.0% for A) is used only where the risk is worth it. The guardrail
  flag on C from the experiment still stands.
- **Not judged on the data used to build it.** The best single threshold is chosen on
  the Phase 3 tune months (15-18). Every policy is then judged on a **fresh simulated
  period**: a new seed (20261220), 6 months at full size, used for nothing else, with
  516,737 payments a month on those rails, of which
  421 are scams (truth).
- **Judged with the truth:** a scam payment costs (1 - the action's stop chance) x (its
  amount + case handling); a genuine payment costs the action's friction; staff time
  always counts. This is an expected cost with average action effects, not a new run of
  the simulation.

## The assumptions

| Assumption | Value used | Range (tornado) | Source |
|---|---|---|---|
| Staff cost per hour | $45 | $30 to $70 | approved assumption (16 Dec 2026) |
| Staff minutes per hold | 12 min | 6 min to 25 min | approved assumption (16 Dec 2026) |
| Warning, genuine customer | $0.25 | $0.05 to $1.00 | approved assumption (16 Dec 2026) |
| 30-minute delay, genuine customer | $3.00 | $1.00 to $10 | approved assumption (16 Dec 2026) |
| Confirm payee, genuine customer | $0.50 | $0.10 to $2.00 | approved assumption (16 Dec 2026) |
| Held genuine payment | $10 | $3.00 to $30 | approved assumption (16 Dec 2026) |
| Blocked genuine payment | $40 | $15 to $150 | approved assumption (16 Dec 2026) |
| Genuine customer gives up | $8.00 | $2.00 to $30 | approved assumption (16 Dec 2026) |
| Handling a reported scam case | $120 | $50 to $300 | approved assumption (16 Dec 2026) |
| Stop rate, warning A (measured) | 13.3% | 10.1% to 17.1% | measured (experiment, main seed; range = wider of 95% interval and 3 seeds) |
| Stop rate, warning B (measured; lift not significant) | 17.6% | 13.8% to 22.1% | measured (experiment, main seed; range = wider of 95% interval and 3 seeds); lift over A not significant |
| Stop rate, warning C (measured) | 23.8% | 19.7% to 28.5% | measured (experiment, main seed; range = wider of 95% interval and 3 seeds) |
| Stop rate, confirm payee | 15.0% | 5.0% to 30.0% | approved assumption (16 Dec 2026) |
| Stop rate, hold and call | 70.0% | 50.0% to 85.0% | approved assumption (16 Dec 2026) |
| Genuine give-up rate, warning A (measured) | 3.0% | 2.9% to 3.1% | measured (experiment, main seed; range = wider of 95% interval and 3 seeds) |
| Genuine give-up rate, warning B (measured) | 3.9% | 3.8% to 4.1% | measured (experiment, main seed; range = wider of 95% interval and 3 seeds) |
| Genuine give-up rate, warning C (measured) | 7.9% | 7.8% to 8.1% | measured (experiment, main seed; range = wider of 95% interval and 3 seeds) |
| True scams per reported scam | 2.0x | 1.5x to 3.0x | approved assumption (16 Dec 2026) |
| Share of a blocked case's loss prevented | 50.0% | 25.0% to 100.0% | approved assumption (approved 19 Dec 2026: in the simulator a blocked scammer often retries with a new account, smaller amounts or another rail) |

## The result on the fresh period

### Refund regime: US today

| Policy | Cost to everyone | Bank's own cost | Customers | Receiving banks | Scam $ lost | Scam $ stopped | Warn A / B / C / confirm / hold / block | Genuine payments interrupted |
|---|---|---|---|---|---|---|---|---|
| cost policy (total) | $1,147,781 | $92,452 | $1,055,328 | $0 | $1,101,707 | 68.8% | 0 / 3,686 / 0 / 0 / 1,044 / 0 | 4,392 |
| best threshold (total) (hold and call if p >= 0.00207) | $1,198,531 | $115,975 | $1,082,556 | $0 | $1,095,433 | 69.0% | 0 / 0 / 0 / 0 / 4,550 / 0 | 4,190 |
| today's policy | $1,219,023 | $102,981 | $1,116,042 | $0 | $1,150,301 | 67.4% | 11,494 / 0 / 0 / 0 / 2,376 / 0 | 13,477 |
| cost policy (bank) | $1,231,908 | $88,025 | $1,143,883 | $0 | $1,144,509 | 67.6% | 0 / 0 / 289 / 106,141 / 530 / 0 | 106,540 |
| best threshold (bank) (hold and call if p >= 0.00528) | $1,233,403 | $102,122 | $1,131,281 | $0 | $1,169,351 | 66.9% | 0 / 0 / 0 / 0 / 2,376 / 0 | 2,040 |

**Where the bank's own cost and the cost to everyone disagree (US today):** 106,459 payments a month get a different action, of which 174 are scams carrying $160,974 a month.

| Cost to everyone says | Bank's own cost says | Payments per month |
|---|---|---|
| allow | confirm payee | 102,230 |
| warn B | confirm payee | 3,542 |
| hold and call | confirm payee | 368 |
| hold and call | warn C | 176 |
| warn B | warn C | 114 |
| warn B | hold and call | 30 |

### Refund regime: voluntary refund

| Policy | Cost to everyone | Bank's own cost | Customers | Receiving banks | Scam $ lost | Scam $ stopped | Warn A / B / C / confirm / hold / block | Genuine payments interrupted |
|---|---|---|---|---|---|---|---|---|
| cost policy (total) | $1,147,781 | $588,221 | $559,560 | $0 | $1,101,707 | 68.8% | 0 / 3,686 / 0 / 0 / 1,044 / 0 | 4,392 |
| best threshold (total) (hold and call if p >= 0.00207) | $1,198,531 | $608,919 | $589,611 | $0 | $1,095,433 | 69.0% | 0 / 0 / 0 / 0 / 4,550 / 0 | 4,190 |
| today's policy | $1,219,023 | $620,617 | $598,406 | $0 | $1,150,301 | 67.4% | 11,494 / 0 / 0 / 0 / 2,376 / 0 | 13,477 |
| cost policy (bank) | $1,194,377 | $582,974 | $611,403 | $0 | $1,096,326 | 69.0% | 0 / 0 / 842 / 105,028 / 1,090 / 0 | 106,540 |
| best threshold (bank) (hold and call if p >= 0.00207) | $1,198,531 | $608,919 | $589,611 | $0 | $1,095,433 | 69.0% | 0 / 0 / 0 / 0 / 4,550 / 0 | 4,190 |

**Where the bank's own cost and the cost to everyone disagree (voluntary refund):** 105,924 payments a month get a different action, of which 156 are scams carrying $71,651 a month.

| Cost to everyone says | Bank's own cost says | Payments per month |
|---|---|---|
| allow | confirm payee | 102,230 |
| warn B | confirm payee | 2,798 |
| warn B | warn C | 834 |
| warn B | hold and call | 54 |
| hold and call | warn C | 8 |

### Refund regime: UK-style 50/50

| Policy | Cost to everyone | Bank's own cost | Customers | Receiving banks | Scam $ lost | Scam $ stopped | Warn A / B / C / confirm / hold / block | Genuine payments interrupted |
|---|---|---|---|---|---|---|---|---|
| cost policy (total) | $1,147,781 | $340,847 | $503,453 | $303,480 | $1,101,707 | 68.8% | 0 / 3,686 / 0 / 0 / 1,044 / 0 | 4,392 |
| best threshold (total) (hold and call if p >= 0.00207) | $1,198,531 | $361,546 | $536,642 | $300,343 | $1,095,433 | 69.0% | 0 / 0 / 0 / 0 / 4,550 / 0 | 4,190 |
| today's policy | $1,219,023 | $359,438 | $545,613 | $313,972 | $1,150,301 | 67.4% | 11,494 / 0 / 0 / 0 / 2,376 / 0 | 13,477 |
| cost policy (bank) | $1,194,086 | $335,458 | $557,839 | $300,790 | $1,096,326 | 69.0% | 0 / 0 / 844 / 105,042 / 1,074 / 0 | 106,540 |
| best threshold (bank) (hold and call if p >= 0.00207) | $1,198,531 | $361,546 | $536,642 | $300,343 | $1,095,433 | 69.0% | 0 / 0 / 0 / 0 / 4,550 / 0 | 4,190 |

**Where the bank's own cost and the cost to everyone disagree (UK-style 50/50):** 105,940 payments a month get a different action, of which 156 are scams carrying $71,651 a month.

| Cost to everyone says | Bank's own cost says | Payments per month |
|---|---|---|
| allow | confirm payee | 102,230 |
| warn B | confirm payee | 2,812 |
| warn B | warn C | 820 |
| warn B | hold and call | 54 |
| hold and call | warn C | 24 |
| hold and call | confirm payee | 1 |

**Reading the regimes.** The cost to everyone is the same under every regime: a refund
moves a loss from the customer to a bank, it doesn't make it smaller. So the policy that
minimises it makes the same decisions in all three. The regimes change the *bank's own*
cost, and so what a bank looking only at its own cost would do.

## How the policy acts, by payment size (cost to everyone)

| Amount | allow | warn A | warn B | warn C | confirm payee | hold and call | block |
|---|---|---|---|---|---|---|---|
| $0-100 | 317,763 | 0 | 289 | 0 | 0 | 98 | 0 |
| $100-1,000 | 153,154 | 0 | 928 | 0 | 0 | 223 | 0 |
| $1,000-5,000 | 27,857 | 0 | 1,115 | 0 | 0 | 221 | 0 |
| $5,000-25,000 | 9,890 | 0 | 912 | 0 | 0 | 300 | 0 |
| $25,000+ | 3,343 | 0 | 442 | 0 | 0 | 203 | 0 |

## Tornado chart: which assumption matters most

![Tornado chart](phase4_tornado.svg)

Each assumption is moved to each end of its range with the others at their values; the
policy is re-optimised and the best threshold re-chosen on the tune months each time.

| Assumption | Range | Policy, low end | Policy, high end | Best threshold, low end | Best threshold, high end | Policy cheaper at both ends? |
|---|---|---|---|---|---|---|
| Stop rate, hold and call | 50.0% to 85.0% | $1,847,931 | $620,128 | $1,903,781 | $669,594 | yes |
| Share of a blocked case's loss prevented | 25.0% to 100.0% | $1,147,781 | $117,118 | $1,198,531 | $225,388 | yes |
| Handling a reported scam case | $50 to $300 | $1,132,331 | $1,184,486 | $1,186,718 | $1,228,906 | yes |
| Held genuine payment | $3.00 to $30 | $1,133,830 | $1,167,988 | $1,226,705 | $1,267,668 | yes |
| Staff minutes per hold | 6 min to 25 min | $1,139,746 | $1,158,460 | $1,178,054 | $1,242,897 | yes |
| Staff cost per hour | $30 to $70 | $1,141,937 | $1,154,001 | $1,184,880 | $1,221,283 | yes |
| Stop rate, confirm payee | 5.0% to 30.0% | $1,147,781 | $1,140,043 | $1,198,531 | $1,198,531 | yes |
| True scams per reported scam | 1.5x to 3.0x | $1,150,084 | $1,144,492 | $1,198,531 | $1,198,531 | yes |
| Confirm payee, genuine customer | $0.10 to $2.00 | $1,145,252 | $1,147,781 | $1,198,531 | $1,198,531 | yes |
| Stop rate, warning B (measured; lift not significant) | 13.8% to 22.1% | $1,147,293 | $1,145,360 | $1,198,531 | $1,198,531 | yes |
| 30-minute delay, genuine customer | $1.00 to $10 | $1,146,372 | $1,147,781 | $1,198,531 | $1,198,531 | yes |
| Genuine customer gives up | $2.00 to $30 | $1,146,302 | $1,147,290 | $1,198,531 | $1,198,531 | yes |
| Warning, genuine customer | $0.05 to $1.00 | $1,146,620 | $1,147,502 | $1,198,531 | $1,198,531 | yes |
| Stop rate, warning C (measured) | 19.7% to 28.5% | $1,147,781 | $1,147,030 | $1,198,531 | $1,198,531 | yes |
| Stop rate, warning A (measured) | 10.1% to 17.1% | $1,147,781 | $1,147,559 | $1,198,531 | $1,198,531 | yes |
| Genuine give-up rate, warning B (measured) | 3.8% to 4.1% | $1,147,743 | $1,147,826 | $1,198,531 | $1,198,531 | yes |
| Blocked genuine payment | $15 to $150 | $1,147,781 | $1,147,781 | $1,198,531 | $1,198,531 | yes |
| Genuine give-up rate, warning A (measured) | 2.9% to 3.1% | $1,147,781 | $1,147,781 | $1,198,531 | $1,198,531 | yes |
| Genuine give-up rate, warning C (measured) | 7.8% to 8.1% | $1,147,781 | $1,147,781 | $1,198,531 | $1,198,531 | yes |

## Upper end of the block range: a block prevents 100% of the loss

This was the value before 19 Dec 2026 and is now the top of the approved range (25-100%).
It is shown in full because it is the most favourable case for blocking.

| Policy | Cost to everyone | Bank's own cost | Customers | Receiving banks | Scam $ lost | Scam $ stopped | Warn A / B / C / confirm / hold / block | Genuine payments interrupted |
|---|---|---|---|---|---|---|---|---|
| cost policy (total) | $117,118 | $44,663 | $72,454 | $0 | $72,163 | 98.0% | 0 / 3,686 / 0 / 0 / 315 / 730 | 4,392 |
| best threshold (total) (block if p >= 0.00207) | $225,388 | $177,367 | $48,021 | $0 | $50,548 | 98.6% | 0 / 0 / 0 / 0 / 0 / 4,550 | 4,190 |

## Stress test (outside the approved ranges)

Not an approved value. The policy prefers warning B, whose lift over A is not
significant; this shows what the result leans on if B works no better than A.

| Test | Policy: cost to everyone | Policy: scam $ stopped | Policy: blocks / holds a month | Best threshold: cost to everyone | Best threshold rule |
|---|---|---|---|---|---|
| approved values | $1,147,781 | 68.8% | 0 / 1,044 | $1,198,531 | hold and call if p >= 0.00207 |
| warning B works no better than A | $1,147,293 | 68.8% | 0 / 1,074 | $1,198,531 | hold and call if p >= 0.00207 |

**The bank's share of a scam loss (bank-only policy, bank's own cost):**

| Regime | Bank's share | Bank's own cost | Cost to everyone | Scam $ stopped |
|---|---|---|---|---|
| US today | 0.0% | $30,580 | $1,465,727 | 61.0% |
| US today | 15.0% | $200,146 | $1,212,903 | 68.2% |
| voluntary refund | 25.0% | $310,349 | $1,203,529 | 68.6% |
| voluntary refund | 100.0% | $1,122,691 | $1,191,201 | 69.3% |

## Limitations

- **Expected costs, not a re-run.** Action effects are averages; criminals adapting to
  the new policy, and victims who are stopped and try again, are not modelled here.
- **The measured warning effects come from the experiment's warned payments** (the
  elevated and high bands, each case's first warned payment). Using them on payments
  outside those bands assumes the effect carries over.
- **B's lift over A is not significant** on the main seed; the experiment's diagnostic
  also suggests the main seed's lifts are more likely a little high than low.
- **Hold and confirm-payee effects are assumptions**, not measured: holds were never
  randomised.
- **No staff limit:** the policy may hold more payments than a fraud team could call.
  Holds per month are shown above.
- Unauthorised fraud and mule forwards count as non-scam payments here (warnings don't
  act on them).
- **The scale-up of 2.0 looks low in the simulation, which suggests about 3.** Counting
  with the truth, there are 3.3 true scam payments per
  predicted reported one on the tune months and 2.9 on the fresh
  period. (Reports also include unauthorised fraud, so this is a rough comparison.)
  A real bank couldn't see this. The approved 2.0 is kept (Martins, 19 Dec 2026); the
  tornado
  bar "True scams per reported scam" shows the cost at 3.0.
- **A successful hold is assumed to stop that payment's loss for good.** In the
  simulator, when the bank's call uncovers a scam the case ends: the scammer never tries
  again. A
  real scammer may coach the victim and try again elsewhere. A range for this was
  proposed to Martins on 19 Dec 2026 and is not applied.
- **Today's policy** here leaves out the live bank's blocking of reported payees.

## Decisions applied (review stop 2, 19 Dec 2026)

- Arm C kept as an option, with every extra genuine give-up counted as a cost; the
  guardrail flag stays in the experiment report. Step 7's uplift model should target C.
- Main-seed estimates as starting values; tornado ranges are the wider of each 95%
  interval and the 3-seed range.
- B vs A is not significant on the main seed: noted wherever B's effect is used.

## Decisions applied (step 6 review, 19 Dec 2026)

- The share of a blocked case's loss that a block prevents is an approved assumption:
  starting value 50%, range 25-100%. It replaces the earlier 100% and the separate block
  stress tests; 100% is reported above as the upper end of the range.
- The scale-up stays at the approved 2.0.
