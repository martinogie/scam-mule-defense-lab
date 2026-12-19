# Phase 4 proposal: what each action costs

Status: **APPROVED as proposed by Martins, 16 Dec 2026** (proposed 12 Dec 2026). Every figure
below is a starting assumption, not a published number. The three warning stop rates were then
replaced by the experiment's measured values (Phase 4 step 6:
docs/reviews/phase4_cost_policy.md). The ranges feed the tornado chart, which shows which
assumption changes the answer most.

Amended by Martins, 19 Dec 2026 (step 6 review): the block row is now "share of a blocked case's
loss actually prevented", starting at 50% with range 25-100%, because in the simulator a blocked
scammer often retries with a new account, smaller amounts or another rail. Likewise, a new row:
"share of an uncovered hold's loss actually prevented", 85% with range 60-100%; a hold's stop
chance is the call's stop rate times this share.

## How a decision is made

For each payment the policy adds up the expected cost of every action and picks the cheapest:

> expected cost = chance it is a scam x chance the action fails to stop it x cost of the loss
> + chance it is genuine x cost of annoying a good customer + staff time

## Cost of each action

| Assumption | Start | Range | Why |
|---|---|---|---|
| Staff cost per hour, all in | $45 | $30-$70 | Fraud-operations pay plus benefits and overheads |
| Hold and call, staff time per payment | 12 min | 6-25 min | Reaching the customer, the call, the notes |
| Warning shown to a genuine customer | $0.25 | $0.05-$1 | Seconds of time and mild annoyance |
| Extra cost of a 30-minute delay, genuine customer | $3 | $1-$10 | Real inconvenience when a payment is urgent |
| Confirm-the-payee step, genuine customer | $0.50 | $0.10-$2 | One extra screen |
| Held genuine payment, annoyance | $10 | $3-$30 | The payment waits for a call |
| Blocked genuine payment | $40 | $15-$150 | Complaint handling and the chance the customer leaves |
| Genuine customer gives up a payment | $8 | $2-$30 | Lost goodwill and activity, not the payment amount |
| Handling one reported scam case | $120 | $50-$300 | Intake, investigation, recall attempt, letters |

## Chance each action stops a scam

| Action | Start | Range | Source |
|---|---|---|---|
| Generic warning (A) | 18% | 10-28% | Blueprint illustration, until the experiment measures it |
| Scam-specific warning (B) | 31% | 18-45% | Same |
| Specific warning + delay (C) | 44% | 25-60% | Same |
| Confirm the payee's name | 15% | 5-30% | Assumption; weak when the scammer explains the mismatch |
| Hold and call | 70% | 50-85% | Assumption; coached victims may still insist |
| Block | ~~100% of that payment~~ 50% of the blocked case's loss (amended 19 Dec) | 25-100% | The scammer often tries again another way |

The simulator's hidden true effects were **not** looked at when choosing these. The experiment's
measured effects replace the first three rows.

## Who pays for a scam that gets through

| Regime | Sending bank pays | Receiving bank pays | Customer pays |
|---|---|---|---|
| Today's US practice (authorised payments) | 5% goodwill (0-15%) | 0% | the rest |
| Voluntary refund policy | 50% (25-100%) | 0% | the rest |
| UK-style split | 50%, up to the cap | 50%, up to the cap | anything above the cap |

Two totals are reported for every policy: the **bank's own cost**, and the **cost to everyone**
(bank + customer). Under today's US practice the bank bears little of the loss, so a policy that
looks only at the bank's cost would protect customers very little.

## Decisions for Martins

1. **Costs:** approve or change the starting values and ranges.
2. **What the policy minimises.** Proposed: the cost to everyone, with the bank's own cost shown
   beside it. This choice probably matters more than any single cost.
3. **Balancing the experiment by scam type.** The bank doesn't know the scam type when it assigns a
   warning. Proposed: balance on the risk band and the bank's *predicted* scam type, and report
   results by the type in the customer's later report.
