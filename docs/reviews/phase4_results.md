# Phase 4 results: policy, warning experiment, uplift, refund rules

*19 Dec 2026, review stop 3. Every figure here comes from the **calibrated simulation**
(synthetic customers, scammers and payments, tuned to public FTC, FBI IC3 and Federal Reserve
figures). None of it is measured on a real bank. The detail is in each step's report, linked
below.*

## Did Phase 4 meet its "done when" tests?

| Test (CLAUDE.md roadmap) | Result |
|---|---|
| The experiment recovers the true effects | **Yes, 8 of 9.** On each of the 3 seeds, the 95% intervals for B-A, C-A and C-B contain the hidden true effect, except C-A on seed 20261218. That is about what chance predicts for 9 intervals at 95%. |
| Naive bias measured | **Yes.** The naive "warned vs never warned" comparison says the generic warning *adds* $4,985 of loss per case: the wrong sign. Warned payments are riskier to begin with, so comparing them with unwarned ones is badly biased. Only the randomised comparison can be trusted. |
| Policy beats the best single threshold | **Yes, by a small margin.** At the approved starting values, the cost policy costs everyone $1.516M a month, against $1.569M for the best single threshold (3.4% less). It is cheaper at both ends of all 20 assumption ranges. |

## What each step found

1. **Calibration recheck** ([5 seeds](phase4_step1_calibration_5seeds.md),
   [20 seeds](phase4_step1_calibration_20seeds_tail.md),
   [probabilities](phase4_calibration.md)).
   - 85 of 86 targets are within tolerance on 5 seeds. Romance's share of losses is the one
     out: it depends on a few huge losses (a "heavy tail"). All 18 tail-driven targets are within
     tolerance on 20 seeds.
   - The scam model's scores are now honest probabilities (isotonic calibration, chosen by a
     rule set before fitting).
2. **The bank's live policy inside the simulator** ([report](phase4_step2_live_policy.md)).
   The frozen Phase 3 model scores every payment as it happens. The bank holds, warns or
   allows, and deals the three warnings out evenly within each risk band and predicted scam
   group.
3. **The experiment plan** ([plan](../experiments/phase4_warning_experiment_plan.md)): the
   analysis and the power calculation were committed before the run.
4. **The experiment run** ([report](phase4_step4_experiment_run.md)): 3 seeds x 27 months at
   full size, 29 MB of output each, arms balanced.
5. **The experiment's results** ([report](phase4_experiment_results.md)), main seed:

   | Warning | Victims who stopped | Lift over A (95% interval) |
   |---|---|---|
   | A: today's generic warning | 13.3% (362 cases) | - |
   | B: scam-specific warning | 17.6% (319 cases) | +4.3 pts (-1.1 to +9.8), **not significant** |
   | C: B + a 30-minute delay | 23.8% (361 cases) | +10.6 pts (+4.9 to +16.2), significant |

   - **Guardrail:** C is flagged. Genuine customers gave up 5.0 points more often than with A,
     against a limit of 1 point.
   - **Diagnostic:** the main seed's arm A came out a little low by chance. That makes the
     main seed's B and C lifts look about 2 and 3 points bigger than the truth.
6. **The cost-based policy** ([report](phase4_cost_policy.md), [tornado chart](phase4_tornado.svg)).
   It picks, for each payment, the action with the lowest expected cost to everyone (bank,
   customers and receiving banks).

   | Policy (per month, fresh 6-month period, new seed) | Cost to everyone | Scam $ stopped |
   |---|---|---|
   | Cost policy | $1.516M | 58.5% |
   | Best single threshold (hold if risk score >= 0.00207) | $1.569M | 58.6% |
   | Today's policy | $1.578M | 57.4% |

   - The result depends most on how well blocks and holds really work. Martins approved the
     starting values on 19 Dec 2026: a block prevents 50% of the loss (range 25-100%) and an
     uncovered hold 85% (range 60-100%).
   - At the top of the block range (100%), the policy costs $115k against $225k: here
     blocking large, risky payments pays off.
   - **Refund rules:** the cost to everyone does not depend on who refunds; a refund only
     moves the loss between payers. The refund rules do change what a bank minimising only
     its *own* cost would do. Under today's US practice, such a bank would send about 106,000
     payments a month through confirm-payee, a check that looks free to the bank because the
     customer bears its cost.
   - **Warning C is never chosen:** its extra give-ups and delay cost more than its extra
     stops save.
7. **Uplift: which warning for which payment** ([report](phase4_uplift.md),
   [Qini chart](phase4_qini.svg), [plan](../experiments/phase4_uplift_plan.md), committed
   before fitting).
   - **What was tried:** a two-model baseline (LightGBM) and a causal forest (EconML 0.17.1).
     Each was trained on two seeds and tested on the third.
   - **Finding who responds:** neither model could tell which scam cases respond better to C.
     The Qini curves sit on or just below the random line: C over A scored -5.5 (two-model)
     and -2.0 (forest) extra stops per 1,000 cases.
   - **The targeted policies** did not beat giving everyone B, nor the same cost rule with
     average effects. They only beat giving everyone C. No targeted policy trips the
     give-up guardrail.
   - **Hidden truth:** there *is* real variation to find. The best 25% of cases have a true
     C-over-A lift of +13.6 points, against +8.3 on average. But both models' predictions are
     essentially unrelated to it (correlation 0.00-0.04). About 1,100 cases per warning is too
     few for this; the plan said so in advance.

## What this means, in plain words

- **Warnings help a little; adding a delay helps most, at a price.** The delay (C) stops about
  twice as many scams as the generic warning (A). It also makes genuine customers give up
  noticeably more often, so it is not worth using on everything.
- **Never judge a warning by comparing warned with unwarned payments.** That comparison gets
  even the direction wrong. A randomised test is what makes the answer trustworthy.
- **Choosing actions by cost beats a single risk cut-off, but only slightly** at the
  approved values. Most scam money is lost on payments that no action here stops.
- **Per-payment targeting of warnings is not supported yet.** With this much data, the simple
  rule (B on warned payments) is as good as any model.
- **The likely reason the uplift models found nothing:** what decides who responds to C may
  not be visible to the bank. The hidden truth makes the effect depend on things such as
  whether a scammer is coaching the victim live on the phone, the true scam type and the
  victim's age. The bank sees only rough traces of these: an "on a phone call" signal that
  genuine customers also show, and a scam-type guess that is right only part of the time. If
  the clues are missing from the inputs, more data alone may not help; better signals would.

## Recorded limitations

- All results come from the simulation. Its warning effects, scam behaviour and customer
  reactions are calibrated assumptions, not observations of a real bank.
- B's lift over A is not significant on the main seed. It is noted wherever B is used.
- The scam-type rule names the right scam group only part of the time: purchase/job/invoice
  is right 38% of the time (decided 16 Dec 2026). That limits how well a scam-specific
  warning can fit.
- Blocks, holds and confirm-payee effects are approved assumptions, not measured. Holds were
  never randomised.
- The scale-up from reported to true scams is kept at the approved 2.0. The simulator suggests
  about 3 (2.9-3.3).
- Policies are scored with average action effects. Criminals adapting to a new policy are not
  modelled here (Phase 8).

## Decisions (Martins, 20 Dec 2026)

- **Phase 4 signed off** (#53 merged).
- **Warning policy:** "warning B on warned payments, C not targeted" stands.
- **No bigger uplift study now.** It is recorded below as future work.

## Future work

- **A bigger uplift study.** Run more seeds or a longer experiment to see whether *who*
  responds to C can be found. Do it only together with better bank-visible signals of live
  coaching, because the missing clues, not only the sample size, are the likely obstacle.

## Next: Phase 5, mule detection

A payment network that changes over time, with graph signals, communities, LightGBM and
GraphSAGE / temporal GNN. Known-mule labels arrive late and incomplete, there is a daily
review budget, and mule risk feeds into the sending-side model.
