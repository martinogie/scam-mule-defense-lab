# Phase 4 step 6: the cost-based policy

*All figures come from the calibrated simulation (synthetic data). Costs are Martins'
approved assumptions (16 Dec 2026); the warning effects are the experiment's measured
values. Money is per month, on payments over the rails the bank acts on (wire, P2P,
RTP, FedNow).*

> **Note on arm B.** Arm B's lift over arm A is not statistically significant on the main seed (+4.3 points, 95% interval -1.1 to +9.8). B's measured stop rate is used below as the
> best estimate, and its full range is in the tornado chart.

## Headline

- **With a block preventing 50.0% of a blocked case's loss and an uncovered
  hold 85.0% (the approved starting values), the cost policy costs everyone $1,515,623 a month** on the
  fresh period, against $1,568,787 for the best single threshold and
  $1,577,889 for today's policy. It is 3.4% cheaper than the best threshold and stops
  58.5% of scam dollars, with 921 holds and 0 blocks a month.
- It is cheaper than the best threshold at both ends of every approved range (tornado chart below).
- **Upper end of the block range (a block prevents 100%, the earlier value; holds at
  their starting value):** the
  policy costs $115,258 against $225,388 for the best threshold. The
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
| Share of an uncovered hold's loss prevented | 85.0% | 60.0% to 100.0% | approved assumption (approved 19 Dec 2026: staff explained the scam, but a coached victim may be talked round or sent to another bank) |

## The result on the fresh period

### Refund regime: US today

| Policy | Cost to everyone | Bank's own cost | Customers | Receiving banks | Scam $ lost | Scam $ stopped | Warn A / B / C / confirm / hold / block | Genuine payments interrupted |
|---|---|---|---|---|---|---|---|---|
| cost policy (total) | $1,515,623 | $113,309 | $1,402,314 | $0 | $1,468,163 | 58.5% | 0 / 3,809 / 0 / 0 / 921 / 0 | 4,392 |
| best threshold (total) (hold and call if p >= 0.00207) | $1,568,787 | $138,807 | $1,429,980 | $0 | $1,461,143 | 58.6% | 0 / 0 / 0 / 0 / 4,550 / 0 | 4,190 |
| today's policy | $1,577,889 | $124,956 | $1,452,933 | $0 | $1,504,923 | 57.4% | 11,494 / 0 / 0 / 0 / 2,376 / 0 | 13,477 |
| cost policy (bank) | $1,590,059 | $108,972 | $1,481,088 | $0 | $1,499,893 | 57.6% | 0 / 0 / 364 / 106,141 / 455 / 0 | 106,540 |
| best threshold (bank) (hold and call if p >= 0.00528) | $1,592,269 | $124,097 | $1,468,171 | $0 | $1,523,973 | 56.9% | 0 / 0 / 0 / 0 / 2,376 / 0 | 2,040 |

**Where the bank's own cost and the cost to everyone disagree (US today):** 106,509 payments a month get a different action, of which 182 are scams carrying $164,455 a month.

| Cost to everyone says | Bank's own cost says | Payments per month |
|---|---|---|
| allow | confirm payee | 102,230 |
| warn B | confirm payee | 3,642 |
| hold and call | confirm payee | 268 |
| hold and call | warn C | 202 |
| warn B | warn C | 162 |
| warn B | hold and call | 4 |

### Refund regime: voluntary refund

| Policy | Cost to everyone | Bank's own cost | Customers | Receiving banks | Scam $ lost | Scam $ stopped | Warn A / B / C / confirm / hold / block | Genuine payments interrupted |
|---|---|---|---|---|---|---|---|---|
| cost policy (total) | $1,515,623 | $773,982 | $741,640 | $0 | $1,468,163 | 58.5% | 0 / 3,809 / 0 / 0 / 921 / 0 | 4,392 |
| best threshold (total) (hold and call if p >= 0.00207) | $1,568,787 | $796,321 | $772,466 | $0 | $1,461,143 | 58.6% | 0 / 0 / 0 / 0 / 4,550 / 0 | 4,190 |
| today's policy | $1,577,889 | $802,172 | $775,717 | $0 | $1,504,923 | 57.4% | 11,494 / 0 / 0 / 0 / 2,376 / 0 | 13,477 |
| cost policy (bank) | $1,562,224 | $768,653 | $793,571 | $0 | $1,462,679 | 58.6% | 0 / 0 / 1,000 / 105,028 / 932 / 0 | 106,540 |
| best threshold (bank) (hold and call if p >= 0.00207) | $1,568,787 | $796,321 | $772,466 | $0 | $1,461,143 | 58.6% | 0 / 0 / 0 / 0 / 4,550 / 0 | 4,190 |

**Where the bank's own cost and the cost to everyone disagree (voluntary refund):** 106,062 payments a month get a different action, of which 162 are scams carrying $78,772 a month.

| Cost to everyone says | Bank's own cost says | Payments per month |
|---|---|---|
| allow | confirm payee | 102,230 |
| warn B | confirm payee | 2,798 |
| warn B | warn C | 977 |
| warn B | hold and call | 34 |
| hold and call | warn C | 23 |

### Refund regime: UK-style 50/50

| Policy | Cost to everyone | Bank's own cost | Customers | Receiving banks | Scam $ lost | Scam $ stopped | Warn A / B / C / confirm / hold / block | Genuine payments interrupted |
|---|---|---|---|---|---|---|---|---|
| cost policy (total) | $1,515,623 | $440,028 | $675,467 | $400,127 | $1,468,163 | 58.5% | 0 / 3,809 / 0 / 0 / 921 / 0 | 4,392 |
| best threshold (total) (hold and call if p >= 0.00207) | $1,568,787 | $462,367 | $709,803 | $396,617 | $1,461,143 | 58.6% | 0 / 0 / 0 / 0 / 4,550 / 0 | 4,190 |
| today's policy | $1,577,889 | $456,967 | $713,665 | $407,257 | $1,504,923 | 57.4% | 11,494 / 0 / 0 / 0 / 2,376 / 0 | 13,477 |
| cost policy (bank) | $1,561,795 | $434,479 | $729,930 | $397,385 | $1,462,679 | 58.6% | 0 / 0 / 1,010 / 105,042 / 907 / 0 | 106,540 |
| best threshold (bank) (hold and call if p >= 0.00207) | $1,568,787 | $462,367 | $709,803 | $396,617 | $1,461,143 | 58.6% | 0 / 0 / 0 / 0 / 4,550 / 0 | 4,190 |

**Where the bank's own cost and the cost to everyone disagree (UK-style 50/50):** 106,087 payments a month get a different action, of which 162 are scams carrying $78,772 a month.

| Cost to everyone says | Bank's own cost says | Payments per month |
|---|---|---|
| allow | confirm payee | 102,230 |
| warn B | confirm payee | 2,812 |
| warn B | warn C | 963 |
| hold and call | warn C | 48 |
| warn B | hold and call | 34 |
| hold and call | confirm payee | 0 |

**Reading the regimes.** The cost to everyone is the same under every regime: a refund
moves a loss from the customer to a bank, it doesn't make it smaller. So the policy that
minimises it makes the same decisions in all three. The regimes change the *bank's own*
cost, and so what a bank looking only at its own cost would do.

## How the policy acts, by payment size (cost to everyone)

| Amount | allow | warn A | warn B | warn C | confirm payee | hold and call | block |
|---|---|---|---|---|---|---|---|
| $0-100 | 317,763 | 0 | 300 | 0 | 0 | 87 | 0 |
| $100-1,000 | 153,154 | 0 | 945 | 0 | 0 | 205 | 0 |
| $1,000-5,000 | 27,857 | 0 | 1,139 | 0 | 0 | 197 | 0 |
| $5,000-25,000 | 9,890 | 0 | 962 | 0 | 0 | 250 | 0 |
| $25,000+ | 3,343 | 0 | 462 | 0 | 0 | 182 | 0 |

## Tornado chart: which assumption matters most

![Tornado chart](phase4_tornado.svg)

Each assumption is moved to each end of its range with the others at their values; the
policy is re-optimised and the best threshold re-chosen on the tune months each time.

| Assumption | Range | Policy, low end | Policy, high end | Best threshold, low end | Best threshold, high end | Policy cheaper at both ends? |
|---|---|---|---|---|---|---|
| Share of a blocked case's loss prevented | 25.0% to 100.0% | $1,515,623 | $115,258 | $1,568,787 | $225,388 | yes |
| Stop rate, hold and call | 50.0% to 85.0% | $1,856,423 | $1,067,709 | $1,969,053 | $1,119,190 | yes |
| Share of an uncovered hold's loss prevented | 60.0% to 100.0% | $1,856,395 | $1,147,781 | $1,969,053 | $1,198,531 | yes |
| Handling a reported scam case | $50 to $300 | $1,498,077 | $1,559,395 | $1,554,322 | $1,605,982 | yes |
| Held genuine payment | $3.00 to $30 | $1,506,907 | $1,533,259 | $1,539,461 | $1,635,761 | yes |
| Staff minutes per hold | 6 min to 25 min | $1,508,653 | $1,529,217 | $1,548,311 | $1,613,153 | yes |
| Staff cost per hour | $30 to $70 | $1,511,133 | $1,522,189 | $1,555,136 | $1,591,539 | yes |
| Stop rate, confirm payee | 5.0% to 30.0% | $1,515,623 | $1,507,657 | $1,568,787 | $1,568,787 | yes |
| True scams per reported scam | 1.5x to 3.0x | $1,519,245 | $1,513,182 | $1,568,787 | $1,568,787 | yes |
| Stop rate, warning B (measured; lift not significant) | 13.8% to 22.1% | $1,517,056 | $1,512,128 | $1,568,787 | $1,568,787 | yes |
| Warning, genuine customer | $0.05 to $1.00 | $1,514,476 | $1,517,022 | $1,568,787 | $1,568,787 | yes |
| Confirm payee, genuine customer | $0.10 to $2.00 | $1,513,094 | $1,515,623 | $1,568,787 | $1,568,787 | yes |
| Genuine customer gives up | $2.00 to $30 | $1,514,163 | $1,516,462 | $1,568,787 | $1,568,787 | yes |
| 30-minute delay, genuine customer | $1.00 to $10 | $1,514,305 | $1,515,623 | $1,568,787 | $1,568,787 | yes |
| Stop rate, warning C (measured) | 19.7% to 28.5% | $1,515,623 | $1,514,617 | $1,568,787 | $1,568,787 | yes |
| Stop rate, warning A (measured) | 10.1% to 17.1% | $1,515,623 | $1,515,401 | $1,568,787 | $1,568,787 | yes |
| Genuine give-up rate, warning B (measured) | 3.8% to 4.1% | $1,515,578 | $1,515,669 | $1,568,787 | $1,568,787 | yes |
| Blocked genuine payment | $15 to $150 | $1,515,620 | $1,515,623 | $1,568,787 | $1,568,787 | yes |
| Genuine give-up rate, warning A (measured) | 2.9% to 3.1% | $1,515,623 | $1,515,623 | $1,568,787 | $1,568,787 | yes |
| Genuine give-up rate, warning C (measured) | 7.8% to 8.1% | $1,515,623 | $1,515,623 | $1,568,787 | $1,568,787 | yes |

## Upper end of the block range: a block prevents 100% of the loss

This was the value before 19 Dec 2026 and is now the top of the approved range (25-100%).
It is shown in full because it is the most favourable case for blocking.

| Policy | Cost to everyone | Bank's own cost | Customers | Receiving banks | Scam $ lost | Scam $ stopped | Warn A / B / C / confirm / hold / block | Genuine payments interrupted |
|---|---|---|---|---|---|---|---|---|
| cost policy (total) | $115,258 | $46,932 | $68,326 | $0 | $70,204 | 98.0% | 0 / 3,808 / 0 / 0 / 71 / 851 | 4,392 |
| best threshold (total) (block if p >= 0.00207) | $225,388 | $177,367 | $48,021 | $0 | $50,548 | 98.6% | 0 / 0 / 0 / 0 / 0 / 4,550 | 4,190 |

## Stress test (outside the approved ranges)

Not an approved value. The policy prefers warning B, whose lift over A is not
significant; this shows what the result leans on if B works no better than A.

| Test | Policy: cost to everyone | Policy: scam $ stopped | Policy: blocks / holds a month | Best threshold: cost to everyone | Best threshold rule |
|---|---|---|---|---|---|
| approved values | $1,515,623 | 58.5% | 0 / 921 | $1,568,787 | hold and call if p >= 0.00207 |
| warning B works no better than A | $1,517,056 | 58.4% | 0 / 940 | $1,568,787 | hold and call if p >= 0.00207 |

**The bank's share of a scam loss (bank-only policy, bank's own cost):**

| Regime | Bank's share | Bank's own cost | Cost to everyone | Scam $ stopped |
|---|---|---|---|---|
| US today | 0.0% | $33,753 | $1,815,573 | 51.1% |
| US today | 15.0% | $257,464 | $1,577,206 | 58.0% |
| voluntary refund | 25.0% | $404,484 | $1,570,416 | 58.2% |
| voluntary refund | 100.0% | $1,495,153 | $1,562,204 | 58.8% |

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
- **In the simulator a successful hold ends the case for good** (the scammer never
  tries again). The cost table does not rely on that: it counts only the approved share
  of an uncovered hold's loss as prevented (85%, range 60-100%).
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
- Likewise for holds: the share of an uncovered hold's loss that is prevented is an
  approved assumption, starting value 85%, range 60-100%. A hold's chance of stopping a
  scam is the call's stop rate (70%) times this share.
- The scale-up stays at the approved 2.0.
