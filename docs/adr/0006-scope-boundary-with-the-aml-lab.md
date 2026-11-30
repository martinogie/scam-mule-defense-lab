# ADR 0006: Scope boundary with the AML Transaction Monitoring Lab

- **Status:** proposed (29 Nov 2026). Accepted once the conclusion below is written.
- **Deciders:** Martins Ogiekpolor
- **Changes:** Phase 7 and Phase 8 of the roadmap; supersedes the AML parts of the blueprint
  (9 Nov 2026), ADR 0001 (outside benchmark) and ADR 0003 (case management).

## Context

Martins runs two portfolio projects on financial crime:

- **This project, the Scam & Mule Defense Lab:** a simulated bank (scamsim) defended in real time
  against scam payments, with mule detection on the receiving side.
- **The AML Transaction Monitoring Lab** (`../aml-transaction-monitoring-lab`): the nightly system
  a bank's BSA/AML team runs, with a rule library, an alert-scoring model, tuning, case management
  and SAR decisions, benchmarked on IBM AMLworld.

The original blueprint for this project (9 Nov 2026) also planned an AML rules engine, ML alert
prioritisation, below-the-line testing, AML case management and an IBM AMLworld benchmark
(Phases 7 and 8). Building them here would duplicate the AML Lab, split the AML story across two
repositories, and add work that doesn't serve this project's question: can a bank stop a scam
payment before the money leaves?

## What matters

1. **No duplication:** each skill is shown once, in the project built for it.
2. **A clear story for each project:** real-time fraud decisions here; overnight AML there.
3. **The projects still connect,** so the shared simulated bank is built once and used twice.

## Decision

| | Scam & Mule Defense Lab (this project) | AML Transaction Monitoring Lab |
|---|---|---|
| **Timing** | Real time: a decision in under 100 ms, before an instant payment leaves | Batch: a nightly run, because laundering patterns build up over days and weeks |
| **Owns** | Sending-side scam scoring and decision policy; the warning experiment and uplift; refund-rules simulator; receiving-side mule detection; **sanctions screening**; a small **fraud-ops queue** (held payments and mule-freeze reviews); scamsim | Overnight AML monitoring; AML rule scenarios; ML alert prioritisation and tuning (above- and below-the-line); AML case management; **SAR decisions**; the **IBM AMLworld** benchmark |
| **Does not do** | AML rules, alert tuning, AML cases, SARs, IBM AMLworld | Real-time payment scoring, scam warnings, sanctions screening |

**How they connect:** the AML Lab will later add **laundering agents** to scamsim and use scamsim
as its nightly data feed (it starts on an IBM AMLworld replay until scamsim exists). scamsim must
therefore let new agent types be added as plug-ins without rewriting its core (a Phase 2 design
requirement). Mule detection stays here: mules receive scam money in real time, and catching them
before they forward it is part of stopping the scam.

## Consequences

- **Phase 7 becomes "Fraud operations and sanctions screening":**
  - sanctions screening against OFAC and OpenSanctions (exact, fuzzy, sound-alike and
    transliteration matching; altered-name tests; recall versus false alarms), matched only against
    synthetic names;
  - a small fraud-ops queue in PostgreSQL: held payments (the outcome of each hold-and-call) and
    mule-freeze reviews, with a complete audit trail. **No SARs.**
- **Phase 8 keeps** adaptive criminals, drift monitoring, shadow mode and champion/challenger;
  **the IBM AMLworld benchmark moves to the AML Lab.** This project's outside check of realism is
  the calibration against real published figures (docs/calibration.md) and Martins' review of
  100 journeys.
- **Phase 2:** scamsim's agents (customers, businesses, scammers, mules) are plug-ins behind one
  interface, so a laundering agent can be added later by the AML Lab without changing the core.
- PostgreSQL (ADR 0003) now holds the fraud-ops queue, decisions and audit trail, not AML cases.
- FinCEN SAR statistics stay here as **context** for the threat report and mule detection (for
  example funnel-account reports); this project never writes or decides SARs.
- The empty `models/aml/` package is removed; the metrics drop "cases per analyst hour" and add
  fraud-ops measures (time to decision on a held payment, share of holds released or confirmed,
  dollars stopped by mule freezes).
- If the AML Lab is ever stopped, these items could return here; this ADR would be revisited.

## Conclusion

*To be written by Martins, in his own words.*
