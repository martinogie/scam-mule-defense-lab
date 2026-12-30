# Phase 7 results: fraud operations and sanctions screening

*30 December 2026. Every customer, payment and account here comes from the **calibrated
simulation**. The sanctions lists are **real** (OFAC and OpenSanctions, retrieved 30 Dec 2026),
screened only against **made-up names**. Run on Martins' PC. Designs: [ADR 0009](../adr/0009-sanctions-name-matching.md)
(matching) and [ADR 0010](../adr/0010-fraud-ops-queue-and-audit-trail.md) (queue and audit
trail). Plans written first: [screening](../experiments/phase7_screening_plan.md),
[queue](../experiments/phase7_queue_plan.md). How to run it: [runbook](../runbooks/fraud_ops.md).*

**Status: STOP 2.** Everything below except section 4 is done. Section 4 waits for Martins to work
his 30 items (15 held payments, 10 mule reviews, 5 sanctions hits) on the local queue page.

## In one paragraph

The screen catches **87% of altered listed names** (typos, reordered, respelled, dropped middle
names, initials, other alphabets) with **about 2 false alarms per 1,000 made-up customers**, after
a second check on birth year and country clears nine in ten name hits. The threshold (0.92) was
chosen on one half of the listed names and tested once on the other: 87.4% caught, 2.05 false
alarms per 1,000, just over the 2.0 budget. Names in other alphabets remain the weak spot (38%).
The fraud-ops queue holds **4,783 items** from the simulated bank: every held payment of three
months, a half-year of mule reviews and 29 sanctions hits. A simulated analyst worked all but 30.
**Hold and call stopped $1.58 million of bad payments without stopping one genuine payment, but
released $2.30 million**, mostly from coached scam victims who insisted the payment was theirs.
**Mule freezes stopped $3.11 million** that frozen mules would otherwise have forwarded. **The
audit trail is complete and untouched**: 12,435 events, every fingerprint recomputed independently,
every item traceable from its first event, and the current state rebuilt from the log exactly.

## Limits (read these first)

- **Simulated bank, simplified calls.** Call answers are one fixed sentence chosen from who really
  made the payment; real calls are messier, and a coached victim can be more or less convincing.
- **The simulated analyst is a fixed rule,** not a model of real analysts: it stops a held payment
  only when the call shows a scam or a stolen login, so it never stops a genuine payment and never
  stops a coached victim. Its numbers are a baseline for Martins' 30 items, not a claim about
  real fraud teams.
- **No made-up times.** Time to decision is measured only on items a person works.
- **Screening false alarms are a lower bound:** the made-up customers have common US names; a
  customer base with more Arabic, Russian or Chinese names would meet more namesakes.
- **Planted sanctions matches are a test harness.** The simulated bank has no listed people, so 20
  altered listed names were planted among 6,000 new names.

## 1. Sanctions screening (step 3)

Full report: [phase7_screening_results.md](phase7_screening_results.md).

| | Tune half | Test half (once) |
|---|---|---|
| Threshold | 0.92 | 0.92 |
| Altered names caught | 87.6% | 87.4% |
| False alarms / 1,000 after the second check | 1.77 | 2.05 |
| Name hits / 1,000 before it | 20.4 | 21.8 |

The recall-versus-false-alarm curve (Phase 7's "done when") is in the screening report, from 90%
caught at 18 false alarms per 1,000 (0.85) to 43% at 0.08 (1.00). Two amendments were needed on
the tune half before the threshold was chosen: the second check (Martins' decision), and leaving
out counter-sanctions lists aimed at Americans (Russia's `RU-MFA` and similar) plus one matcher
bug fix.

## 2. The queue (steps 4-6)

| Kind | Items | Source |
|---|---|---|
| Held payment | 2,914 | every "hold and call" in Phase 6's live run, months 1-3 |
| Mule review | 1,840 | Phase 5's daily review list (10 a day), test months 19-24 |
| Sanctions hit | 29 | 6,000 made-up new customers and payees + 20 planted listed names |

Each item has a template summary (no AI). Held payments have a simulated call answer, shown only
after the reviewer records the call. The simulation's truth is kept in its own schema and read only
by the measures below.

## 3. What the simulated analyst achieved (step 7)

From `phase7_queue_metrics_before_review.json` (written before Martins' review).

**Held payments** (2,899 decided; the other 15 are Martins'):

| | Count | Dollars |
|---|---|---|
| Released | 2,568 (88.6%) | |
| Stopped | 331 (11.4%) | |
| Stopped and really bad (scam, stolen login) | 331 | $1,582,581 |
| Stopped but genuine | 0 | |
| Released but really bad | 334 (283 coached scam victims, 51 mule payments) | $2,299,771 |

So the call recovers about half of the bad held payments by count, and two-fifths by dollars. The
rest get through because the payer, coached or a mule, says the right thing. This is the case for
the warnings and delays of Phase 4, and for the receiving-side mule work of Phase 5: a phone call
alone can't beat coaching.

**Mule reviews** (1,830 decided):

| | |
|---|---|
| Frozen | 259 (222 real mules, 37 honest accounts: 2.0% of honest reviews, Phase 5's assumption) |
| Real mules cleared | 31 (the 10% a review misses) |
| Dollars frozen mules forwarded before their freeze | $648,591 |
| **Dollars stopped by the freezes** (they would have forwarded them after) | **$3,112,225** |

**Sanctions hits** (24 decided):

| | |
|---|---|
| Planted listed names in the queue | 20 of 20 reached it (15 decided, 5 are Martins') |
| Planted names confirmed by the rule | 14 of 15 (one listed person has no birth year on the list, so nothing could agree) |
| Namesakes | 9, of which the rule **wrongly confirmed 5** |

The rule confirms when one detail agrees. Five made-up customers had a birth year within 2 years of
a listed namesake's: one agreeing detail is evidence, not proof. A real team would look further
(middle names, address) before blocking.

**Audit traceability:** `python -m casemgmt.audit` reports 4,783 items, 12,435 events, chain
unbroken, every item traceable, state equal to the replayed log. Final fingerprint at this point
(event 12,435):

`2f1398fb3d50bea647b5ee15837c83f15db4ccc2955e0bf01a1347037da26e35`

Recorded here in git, so a later rewrite of the log (ADR 0010's limit) would no longer match.

## 4. Martins' 30 items (STOP 2, waiting)

*To be filled after Martins works the 30 items (runbook, section 3): his decisions against the
simulation's truth, his time to decision on the 15 held payments, how he did on coached victims
and namesakes compared with the simulated analyst, and the audit check after his work.*

## 5. Done when (CLAUDE.md, Phase 7)

| Criterion | Status |
|---|---|
| Recall-vs-false-alarm curve for screening | **Done** (tune and test curves) |
| Every held payment and freeze traceable in the audit trail | **Done** for 4,753 decided items; re-checked after Martins' 30 |
| Martins works 30 fraud-ops items | **Waiting** |

## Decisions for Martins

1. Work the 30 items (runbook `docs/runbooks/fraud_ops.md`, section 3), then tell me; I fill in
   section 4 and run the final audit check.
2. ADR 0009 and ADR 0010 conclusions, in your own words.
3. The screening test half's 2.05 against the 2.0 budget: my recommendation is to keep 0.92 and
   record the miss.
4. The counter-sanctions exclusion (my call under your standing instruction; reversible).
