# Phase 4 step 6: the cost-based policy

*All figures come from the calibrated simulation (synthetic data). Costs are Martins'
approved assumptions (16 Dec 2026); the warning effects are the experiment's measured
values. Money is per month, on payments over the rails the bank acts on (wire, P2P,
RTP, FedNow).*

> **Note on arm B.** Arm B's lift over arm A is not statistically significant on the main seed (+4.3 points, 95% interval -1.1 to +9.8). B's measured stop rate is used below as the
> best estimate, and its full range is in the tornado chart.

## Headline

- **With the approved costs, the cost policy costs everyone $117,118 a month
  on the fresh period, against $225,388 for the best single threshold and
  $1,219,023 for today's policy.** It stops 98.0% of scam dollars.
- It is cheaper than the best threshold at both ends of every approved range (tornado chart below).
- **That gap leans on one approved assumption: a block stops 100% of a scam payment.**
  The policy blocks large, risky payments. If a block prevents only half the loss (in the
  simulation a blocked scammer usually tries again), the policy stops blocking and costs
  $1,147,781 against $1,198,531 for the best threshold.
- It uses warning C on 0 payments a month: at
  these costs C's extra give-ups and delay outweigh its extra stops. It prefers warning
  B, whose lift over A is not significant; the stress test with B no better than A shows
  how much rests on that.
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

## The result on the fresh period

### Refund regime: US today

| Policy | Cost to everyone | Bank's own cost | Customers | Receiving banks | Scam $ lost | Scam $ stopped | Warn A / B / C / confirm / hold / block | Genuine payments interrupted |
|---|---|---|---|---|---|---|---|---|
| cost policy (total) | $117,118 | $44,663 | $72,454 | $0 | $72,163 | 98.0% | 0 / 3,686 / 0 / 0 / 315 / 730 | 4,392 |
| best threshold (total) (block if p >= 0.00207) | $225,388 | $177,367 | $48,021 | $0 | $50,548 | 98.6% | 0 / 0 / 0 / 0 / 0 / 4,550 | 4,190 |
| today's policy | $1,219,023 | $102,981 | $1,116,042 | $0 | $1,150,301 | 67.4% | 11,494 / 0 / 0 / 0 / 2,376 / 0 | 13,477 |
| cost policy (bank) | $245,478 | $32,373 | $213,104 | $0 | $165,547 | 95.3% | 0 / 0 / 289 / 106,141 / 252 / 278 | 106,540 |
| best threshold (bank) (block if p >= 0.01333) | $388,554 | $66,928 | $321,626 | $0 | $338,554 | 90.4% | 0 / 0 / 0 / 0 / 0 / 1,219 | 911 |

**Where the bank's own cost and the cost to everyone disagree (US today):** 106,658 payments a month get a different action, of which 212 are scams carrying $269,462 a month.

| Cost to everyone says | Bank's own cost says | Payments per month |
|---|---|---|
| allow | confirm payee | 102,230 |
| warn B | confirm payee | 3,542 |
| hold and call | confirm payee | 256 |
| block | hold and call | 198 |
| block | warn C | 141 |
| warn B | warn C | 114 |
| block | confirm payee | 112 |
| hold and call | warn C | 35 |

### Refund regime: voluntary refund

| Policy | Cost to everyone | Bank's own cost | Customers | Receiving banks | Scam $ lost | Scam $ stopped | Warn A / B / C / confirm / hold / block | Genuine payments interrupted |
|---|---|---|---|---|---|---|---|---|
| cost policy (total) | $117,118 | $77,137 | $39,981 | $0 | $72,163 | 98.0% | 0 / 3,686 / 0 / 0 / 315 / 730 | 4,392 |
| best threshold (total) (block if p >= 0.00207) | $225,388 | $200,114 | $25,274 | $0 | $50,548 | 98.6% | 0 / 0 / 0 / 0 / 0 / 4,550 | 4,190 |
| today's policy | $1,219,023 | $620,617 | $598,406 | $0 | $1,150,301 | 67.4% | 11,494 / 0 / 0 / 0 / 2,376 / 0 | 13,477 |
| cost policy (bank) | $170,337 | $70,491 | $99,846 | $0 | $77,728 | 97.8% | 0 / 0 / 842 / 105,028 / 638 / 452 | 106,540 |
| best threshold (bank) (block if p >= 0.00257) | $216,228 | $181,034 | $35,194 | $0 | $70,388 | 98.0% | 0 / 0 / 0 / 0 / 0 / 3,800 | 3,446 |

**Where the bank's own cost and the cost to everyone disagree (voluntary refund):** 106,202 payments a month get a different action, of which 179 are scams carrying $108,139 a month.

| Cost to everyone says | Bank's own cost says | Payments per month |
|---|---|---|
| allow | confirm payee | 102,230 |
| warn B | confirm payee | 2,798 |
| warn B | warn C | 834 |
| block | hold and call | 278 |
| warn B | hold and call | 54 |
| hold and call | warn C | 8 |

### Refund regime: UK-style 50/50

| Policy | Cost to everyone | Bank's own cost | Customers | Receiving banks | Scam $ lost | Scam $ stopped | Warn A / B / C / confirm / hold / block | Genuine payments interrupted |
|---|---|---|---|---|---|---|---|---|
| cost policy (total) | $117,118 | $77,137 | $3,900 | $36,081 | $72,163 | 98.0% | 0 / 3,686 / 0 / 0 / 315 / 730 | 4,392 |
| best threshold (total) (block if p >= 0.00207) | $225,388 | $200,114 | $0 | $25,274 | $50,548 | 98.6% | 0 / 0 / 0 / 0 / 0 / 4,550 | 4,190 |
| today's policy | $1,219,023 | $359,438 | $545,613 | $313,972 | $1,150,301 | 67.4% | 11,494 / 0 / 0 / 0 / 2,376 / 0 | 13,477 |
| cost policy (bank) | $169,811 | $70,002 | $60,945 | $38,864 | $77,728 | 97.8% | 0 / 0 / 844 / 105,042 / 633 / 441 | 106,540 |
| best threshold (bank) (block if p >= 0.00528) | $247,873 | $145,470 | $48,660 | $53,743 | $156,146 | 95.6% | 0 / 0 / 0 / 0 / 0 / 2,376 | 2,040 |

**Where the bank's own cost and the cost to everyone disagree (UK-style 50/50):** 106,224 payments a month get a different action, of which 179 are scams carrying $108,139 a month.

| Cost to everyone says | Bank's own cost says | Payments per month |
|---|---|---|
| allow | confirm payee | 102,230 |
| warn B | confirm payee | 2,812 |
| warn B | warn C | 820 |
| block | hold and call | 284 |
| warn B | hold and call | 54 |
| hold and call | warn C | 19 |
| block | warn C | 5 |
| hold and call | confirm payee | 1 |

**Reading the regimes.** The cost to everyone is the same under every regime: a refund
moves a loss from the customer to a bank, it doesn't make it smaller. So the policy that
minimises it makes the same decisions in all three. The regimes change the *bank's own*
cost, and so what a bank looking only at its own cost would do.

## How the policy acts, by payment size (cost to everyone)

| Amount | allow | warn A | warn B | warn C | confirm payee | hold and call | block |
|---|---|---|---|---|---|---|---|
| $0-100 | 317,763 | 0 | 289 | 0 | 0 | 12 | 86 |
| $100-1,000 | 153,154 | 0 | 928 | 0 | 0 | 47 | 175 |
| $1,000-5,000 | 27,857 | 0 | 1,115 | 0 | 0 | 67 | 154 |
| $5,000-25,000 | 9,890 | 0 | 912 | 0 | 0 | 127 | 173 |
| $25,000+ | 3,343 | 0 | 442 | 0 | 0 | 62 | 142 |

## Tornado chart: which assumption matters most

![Tornado chart](phase4_tornado.svg)

Each assumption is moved to each end of its range with the others at their values; the
policy is re-optimised and the best threshold re-chosen on the tune months each time.

| Assumption | Range | Policy, low end | Policy, high end | Best threshold, low end | Best threshold, high end | Policy cheaper at both ends? |
|---|---|---|---|---|---|---|
| Blocked genuine payment | $15 to $150 | $78,232 | $149,372 | $187,297 | $472,236 | yes |
| Handling a reported scam case | $50 to $300 | $107,698 | $138,698 | $221,153 | $236,278 | yes |
| True scams per reported scam | 1.5x to 3.0x | $121,500 | $109,973 | $225,388 | $225,388 | yes |
| Stop rate, confirm payee | 5.0% to 30.0% | $117,118 | $109,381 | $225,388 | $225,388 | yes |
| Held genuine payment | $3.00 to $30 | $107,926 | $115,285 | $225,388 | $225,388 | yes |
| Stop rate, hold and call | 50.0% to 85.0% | $115,285 | $110,066 | $225,388 | $225,388 | yes |
| Confirm payee, genuine customer | $0.10 to $2.00 | $114,589 | $117,118 | $225,388 | $225,388 | yes |
| Staff minutes per hold | 6 min to 25 min | $113,067 | $115,285 | $225,388 | $225,388 | yes |
| Stop rate, warning B (measured; lift not significant) | 13.8% to 22.1% | $116,630 | $114,697 | $225,388 | $225,388 | yes |
| Staff cost per hour | $30 to $70 | $113,633 | $115,159 | $225,388 | $225,388 | yes |
| 30-minute delay, genuine customer | $1.00 to $10 | $115,709 | $117,118 | $225,388 | $225,388 | yes |
| Genuine customer gives up | $2.00 to $30 | $115,639 | $116,627 | $225,388 | $225,388 | yes |
| Warning, genuine customer | $0.05 to $1.00 | $115,957 | $116,839 | $225,388 | $225,388 | yes |
| Stop rate, warning C (measured) | 19.7% to 28.5% | $117,118 | $116,367 | $225,388 | $225,388 | yes |
| Stop rate, warning A (measured) | 10.1% to 17.1% | $117,118 | $116,896 | $225,388 | $225,388 | yes |
| Genuine give-up rate, warning B (measured) | 3.8% to 4.1% | $117,080 | $117,163 | $225,388 | $225,388 | yes |
| Genuine give-up rate, warning A (measured) | 2.9% to 3.1% | $117,118 | $117,118 | $225,388 | $225,388 | yes |
| Genuine give-up rate, warning C (measured) | 7.8% to 8.1% | $117,118 | $117,118 | $225,388 | $225,388 | yes |

## Stress tests (outside the approved ranges)

These are not approved values. They show what the result leans on. A block is approved
as stopping 100% of *that payment*, but in the simulation a blocked scammer usually
tries again with a new account, smaller payments or another rail. And the policy
prefers warning B, whose lift over A is not significant.

| Test | Policy: cost to everyone | Policy: scam $ stopped | Policy: blocks / holds a month | Best threshold: cost to everyone | Best threshold rule |
|---|---|---|---|---|---|
| approved values | $117,118 | 98.0% | 730 / 315 | $225,388 | block if p >= 0.00207 |
| a block prevents 50% of the loss (the scammer often comes back) | $1,147,781 | 68.8% | 0 / 1,044 | $1,198,531 | hold and call if p >= 0.00207 |
| a block prevents 25% of the loss | $1,147,781 | 68.8% | 0 / 1,044 | $1,198,531 | hold and call if p >= 0.00207 |
| warning B works no better than A | $116,630 | 98.0% | 730 / 344 | $225,388 | block if p >= 0.00207 |

**The bank's share of a scam loss (bank-only policy, bank's own cost):**

| Regime | Bank's share | Bank's own cost | Cost to everyone | Scam $ stopped |
|---|---|---|---|---|
| US today | 0.0% | $23,715 | $674,507 | 83.1% |
| US today | 15.0% | $44,414 | $206,515 | 96.5% |
| voluntary refund | 25.0% | $53,030 | $187,871 | 97.1% |
| voluntary refund | 100.0% | $98,433 | $163,386 | 98.3% |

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
- **The scale-up of 2.0 looks low in the simulation.** Counting with the truth, there are
  3.3 true scam payments per predicted reported one on the
  tune months and 2.9 on the fresh period. (Reports also include
  unauthorised fraud, so this is a rough comparison.) A real bank couldn't see this. The
  approved 2.0 is kept; the tornado chart shows the effect up to 3.0.
- **Today's policy** here leaves out the live bank's blocking of reported payees.

## Decisions applied (review stop 2, 19 Dec 2026)

- Arm C kept as an option, with every extra genuine give-up counted as a cost; the
  guardrail flag stays in the experiment report. Step 7's uplift model should target C.
- Main-seed estimates as starting values; tornado ranges are the wider of each 95%
  interval and the 3-seed range.
- B vs A is not significant on the main seed: noted wherever B's effect is used.
