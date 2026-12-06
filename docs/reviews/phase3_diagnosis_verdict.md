# Phase 3: verdict on the high AUC, and a proposed Phase 2 correction

6 Dec 2026. Evidence: `docs/reviews/phase3_diagnosis.md` (months 1-18 only; the test months 19-24
were never read) and `docs/reviews/phase3_leakage_checks.md`. All figures come from the **calibrated
simulation** (full size, seed 20261129). Nothing in the simulator has been changed; the fixes below
are proposals for Martins' approval.

## Short answer

**Yes: the simulator makes scams too easy to tell apart from genuine payments.** On the tune months
the LightGBM candidate puts 957 of 965 scam cases inside the top 0.1% of payments, and four in ten
of those alerts are real scams or fraud. Real bank scam models are far from that. The model itself
is not cheating: the leakage checks find no future data, no truth and no identifiers in training.
It is honestly learning patterns that the simulated world makes too clean.

No single pattern is to blame. Retraining without the payee fan-in, without the customer's payment
count, without the rail or without the session signals each still catches 889-964 of 965 cases at
0.1%. Even without fan-in **and** rail together, it catches 844. The simulated world hands the
model several independent giveaways at once, so each one has to be made realistic.

## What the numbers say on Martins' four questions

1. **New payee (95% of reported scam payments go to a payee added in the last 24 h).** This is mostly
   a labelling-mix effect, plus fast short scams, and is largely realistic:
   - First payments in a case: 91% to a payee added in the last 24 h. Later payments: 58% (2nd),
     48% (3rd), 33% (4th or later), and only 6-22% of them are a *first* payment to that payee. So
     escalation to the same payee does happen; the payee is just still "new" because short scams
     (impersonation, purchase, job) finish within hours.
   - Labels are not first-payment-only: 38% of first payments and 17-31% of later ones are labelled;
     inside cases that were reported, 82% of payments are labelled.
   - The labels lean to short scams: impersonation, tech support, job and purchase payments are
     44-51% labelled; investment and romance only 13% (victims report after 45-60+ days). Short
     scams have 78-96% new-payee payments, so the labelled set is 76% new payee.
2. **Payee fan-in.** This is **unrealistic**. Scam payees have a median of 1 earlier payer here
   (82% have 2 or fewer). Genuine first payments to a *person at another bank* have a median of 17
   earlier payers here, and 72% have 10 or more. In real life a friend, a private seller or a
   landlord at another bank is paid by one or two of a bank's customers, not seventeen. Cause:
   every customer's friends, own accounts elsewhere, new payees and "stranger" senders are drawn
   from one shared pool of 52,500 outside people (`customers // 4`, scamsim/population.py), so each
   outside person is shared by many customers. Only payments to other customers here look like
   scam payees (median 2).
3. **Rail.** This is **unrealistic in both directions.** Scams choose their rail by scam type only,
   not by size, so 23% of scam payments under $500 are wires. Genuine first payments to a new payee
   are almost never wires (0% under $10,000, 3% above) and rarely instant, because every genuine new
   payee is a ~$90 P2P payment (scamsim/behaviour.py), and the larger first payments are mostly checks.
   (The rail alone adds little once fan-in is known, but it becomes a giveaway as soon as fan-in is fixed.)
4. **Precision and PR-AUC (tune months, reported labels):** at 0.1% / 0.5% / 1% of payments,
   LightGBM alerts 5.0 / 38 / 79 genuine payments per reported payment caught (precision 11.9% /
   2.4% / 1.2%); PR-AUC 0.354 on reported labels, 0.950 on the hidden truth. The low bank-visible
   precision mostly reflects *unreported* scams counted as false alarms: against the truth, 40% of
   the top 0.1% are real scams or fraud, which is the ceiling (there are only ~2,600 scam payments
   to find). AUC is also flattered by millions of easy business payments (payroll, suppliers): the
   customer's payment count is the model's top feature because it separates businesses from people.

## Two smaller findings

- **Session signals and rail add nothing on top:** removing them slightly *raises* PR-AUC, so they
  are not the cause. The giveaways are payee-side (fan-in) and who is paying (people, not businesses).
- **The label-shuffle check gave 0.617, not ~0.5.** The check shuffles labels in 14 equal blocks
  of the training sample, not in calendar months, so a little time trend (account age, history
  counts) survives. That is a weakness of the check, not a leak; fix: shuffle within exact months.

## Proposed Phase 2 correction (for approval; nothing changed yet)

Fix behaviour, not model scores: each fix gets a realism target to approve, and **no target is set
on model performance**, so the simulator is never tuned to make the model look bad or good.

1. **People at other banks are individuals, not a shared pool.** Each customer gets their own
   friends, family and own accounts elsewhere (a pool of about 2-3 outside people per customer),
   with a small set of genuinely popular outside payees (online sellers, event organisers, local
   trades). Proposed assumption target: *at least half of genuine first payments to a person at
   another bank go to someone with 2 or fewer earlier payers here* (range 40-75%).
2. **Genuine new payees look like real life.** Besides ~$90 P2P to friends: contractors and trades,
   private car sales, rent deposits, family support, tuition, with amounts from about $500 to
   $20,000 on P2P, RTP/FedNow, ACH and wire depending on size. Proposed assumption targets: the
   share of genuine first payments of $2,000+ by wire or instant (e.g. 30%, range 15-50%), and the
   genuine new-payee rate stays near today's.
3. **Scam rails depend on size.** Small scam payments go mostly by P2P or instant; wires mostly
   above about $1,000; keep each type's published rail and dollar shares (FTC / IC3 targets). Check:
   scam wires under $500 become rare (e.g. under 5%).
4. **Keep:** the short-scam timing (realistic: an impersonation call happens in one sitting),
   investment and romance escalation to the same payee, and the session-signal rates you approved.
5. **Measurement fix (Phase 3 code, not the simulator):** shuffle labels within exact calendar
   months, and lead the results with precision, genuine alerts per scam caught and PR-AUC, with
   AUC only as a side figure, and also show results for personal customers only.

**Then:** rerun the Phase 2 calibration (5 seeds, plus 20 seeds for the tail-driven targets: every
published target must still pass), rebuild the features, rerun this diagnosis on months 1-18, and
only then tune, freeze and run the one-time test on months 19-24 (still untouched).

**Cost:** about a day of building plus PC runs: the calibration (~1-2 h), the 24-month feature build
(~6-10 h; best run with the PC kept awake) and the diagnosis (~20 min).
