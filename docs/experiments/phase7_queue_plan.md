# Phase 7 steps 5-7: what goes into the fraud-ops queue, and how it is measured

*Written 30 December 2026, before the queue was filled. Code: `casemgmt/`; tables: ADR 0010.
Everything in the queue comes from the calibrated simulation (synthetic customers, payments and
accounts) or from screening made-up names against the real sanctions lists.*

## 1. Where the items come from

| Kind | Source | How many |
|---|---|---|
| Held payment | Phase 6's live run of months 1-3 (full size, seed 20261129): every payment the scoring service answered "hold and call" | 2,914 |
| Mule-freeze review | Phase 5's daily review list on the test months 19-24 of the same run: the 10 highest LightGBM mule scores each day, under the Phase 5 queue rules (models/mule/review.py) | about 1,800 |
| Sanctions hit | Screening (ADR 0009, threshold and second check from step 3) of the made-up names of new customers and new payees, plus planted altered listed names so that true matches exist (see 3) | small; reported |

One world, one seed: held payments and mule reviews describe the same simulated bank. Each item
keeps its simulated time as `raised_at`.

## 2. What the reviewer sees

A template case summary, no AI: the facts in fixed sentences, e.g. "Held $7,211.59 by RTP to a
payee added 6 minutes earlier; first payment to this payee; customer on a phone call while
paying; score 0.93 (very high band)." Reasons come from the same signals the scoring service
returns (Phase 6). Mule reviews show the mule score, how many different people paid the account in
the last 7 days, how much of what came in left again within a day, and the account's age.
Sanctions hits show the customer's name, the listed name, the list, the method that matched and the
score, and the listed birth years and countries.

**Simulated call answers** (held payments only). The hold's phone call is simulated from what the
simulation knows about the payer, never from the scoring model:
- a genuine customer or business confirms the payment and gives its purpose;
- a scam victim who was coached by the scammer (`coached` in the simulation's scam cases) insists
  the payment is genuine and repeats the cover story;
- a scam victim who was not coached describes what happened, which shows the scam (e.g. "someone
  from the bank's fraud team told me to move my savings to a safe account");
- after a stolen login (unauthorised fraud), the real customer says they did not make it;
- a mule forwarding money says it is their own money for a friend or a purchase.
These answers are written at the level of public consumer guidance (hard rule 7).

The reviewer never sees the simulation's truth. The truth is read only to write the call answer
and, in step 7, to score the decisions.

## 3. Planted sanctions matches

The simulated population has no listed people in it, so every real screening hit would be a false
alarm and "confirm" could never be right. A small number of new customers and payees are given an
altered listed name (the same alterations as the step 3 test: typo, reordered, respelled, initial,
dropped middle name), using the step 3 TEST half's listed entries. Which hits are planted is kept
out of the queue and used only for scoring. This is a test harness, stated as such in the report.

## 4. Who works which items

- **Martins works 30 items** (STOP 2): 15 held payments, 10 mule-freeze reviews, 5 sanctions hits,
  drawn at random (fixed seed 20261230) within each kind, before anyone looks at their truth.
- **Every other item is worked by a simulated analyst**, with fixed, simple rules written here
  first:
  - held payment: stop it if the call answer shows a scam or a stolen login; otherwise release it
    (so coached victims and mules, whose answers sound genuine, are released, as often happens in
    real life);
  - mule review: Phase 5's approved assumptions: a real mule is confirmed and frozen 90% of the
    time, an honest account is wrongly frozen 2% of the time, otherwise cleared (same hash of
    account and day as Phase 5, so the result matches Phase 5's);
  - sanctions hit: confirmed when the score is at least the step 3 threshold and the second check
    can't clear it and either the birth year or the country agrees; otherwise cleared.
  The simulated analyst's events use the actor name `simulated-analyst`, so the audit trail always
  shows which decisions a person made.

## 5. Step 7 measures (fixed now)

- **Time to decision on held payments**: only from Martins' items (real handling time: from
  opening the item to the decision). The simulated analyst gets no made-up times.
- **Share of holds released and stopped**, and how many stopped holds were really scams, frauds or
  mule payments (from the simulation's truth), for the simulated analyst on all holds and for
  Martins' 15 separately.
- **Dollars stopped by mule freezes**: money a frozen mule would have forwarded after the freeze
  (Phase 5's measure), plus dollars forwarded before the freeze.
- **Audit traceability**: `python -m casemgmt.audit` must report an unbroken chain, every item
  traceable and state equal to the replayed log; the final fingerprint is written into the
  results report (ADR 0010).
- Sanctions hits: confirmed and cleared, against the planted truth.

## 6. Limits stated in advance

- Call answers are simplified: real calls are messier, and a coached victim can sound convincing
  in ways a one-line answer can't show. Martins' 15 holds are a small sample.
- The simulated analyst's rules are deliberately simple; they are a baseline, not a claim about how
  well real analysts work.
- Planted sanctions matches use the step 3 alterations only.
