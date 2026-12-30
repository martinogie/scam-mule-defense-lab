# ADR 0010: Fraud-ops queue: append-only audit log with a fingerprint chain

- **Status:** proposed (30 Dec 2026)
- **Deciders:** Martins Ogiekpolor
- **Builds on:** ADR 0003 (PostgreSQL for decisions and the audit trail), ADR 0006 (a small
  fraud-ops queue here; AML case management and SARs belong to the AML Lab), Phase 7 plan
  (approved 29 Dec 2026)

All items in the queue come from the simulation: simulated customers, payments and accounts, and
sanctions hits on made-up names. No real person's case is ever stored.

## Context

Phase 7 adds a small work queue for three kinds of item:
- **held payments**, from Phase 6's "hold and call": release the payment or stop it;
- **mule-freeze reviews**, from Phase 5's daily review list: freeze the account or clear it;
- **sanctions hits**, from the screening in this phase: confirm the match or clear it.

Phase 7 is done when "every held payment and freeze is traceable in the audit trail". A bank's
examiners ask the same thing: for any decision, who made it, when, on what information, and can
you show the record hasn't been changed since. An ordinary table with a `status` column that gets
updated can't answer that: the old values are gone, and nothing shows whether a row was edited.

## What matters

1. **Nothing is lost.** Every step on an item (raised, opened, call, note, decision) is kept, in
   order, with who did it and when.
2. **Changes are visible.** If an old record is changed or deleted, by mistake or on purpose, a
   check finds it, and says where.
3. **Current state can be rebuilt** from the record alone and compared with what the queue shows.
4. **Simple:** PostgreSQL only (already in the stack), no new service, readable by an interviewer.
5. **Small:** a few thousand items, one or two reviewers; it must fit the VM's PostgreSQL slice.

## Options considered

- **A status table that is updated, plus a history table filled by a trigger.** Common, but the
  history table can itself be edited without trace, and the two can drift apart.
- **Append-only audit log, protected by triggers, with a fingerprint chain (chosen).** Every
  event is a new row; triggers refuse UPDATE, DELETE and TRUNCATE for every user. Each row stores
  the SHA-256 hash of its own fields together with the previous row's hash, like a ledger whose
  pages are numbered and each stamped with a fingerprint of the page before. Changing any old row
  breaks the fingerprints from that row on.
- **A ready-made audit or ledger product** (an immutable ledger database, or pgaudit). Stronger in
  places, but a new service or extension to run and explain, for a few thousand rows.
- **Events only, no state table** (state worked out from the log on every read). The purest form,
  but every queue view would replay the log; a state table kept only by the log is simpler to read
  and the traceability check compares the two.

## Decision

Schema `fraud_ops` (`casemgmt/migrations/0001_fraud_ops_queue.sql`):
- **`items`**: the facts of each item, written once: kind, what it came from (`source_ref`, unique
  per kind so filling twice adds nothing), the simulated customer's neutral id, amount, when it was
  raised, when it is due, and the template case summary.
- **`audit_events`**: append-only. Numbered 1, 2, 3, ... with no gaps; one writer at a time (a
  lock), so each row links to the one before. Adding an item writes its first event ("raised")
  automatically, carrying a fingerprint of the item's facts, so the facts are covered by the chain
  too. A decision must be an allowed outcome for that kind (held payment: released / stopped; mule:
  frozen / cleared; sanctions: confirmed / cleared). Nothing can be recorded after a decision, and
  an item's events must be in time order.
- **`item_state`**: where each item stands (open, in review, decided; outcome; who decided and
  when; first reviewer action). Only the audit log's trigger may write to it.
- **Triggers** refuse UPDATE, DELETE and TRUNCATE on all of these tables, for every user, the
  owner included.
- **Migrations** are plain SQL files run in order by `casemgmt/db.py`; each file's SHA-256 is
  recorded, and an applied file that was later edited stops the run (changes go in a new file).

The traceability check (`python -m casemgmt.audit`, used for Phase 7's metrics in step 7) trusts
nothing in the database: it recomputes every fingerprint in Python, checks the numbering and the
links, checks that each item starts with exactly one "raised" event whose fingerprint matches the
item's facts as stored now, and replays the log to rebuild `item_state`, which must match exactly.

## Consequences

- Tested on a real PostgreSQL 17 (`casemgmt/tests`): every forbidden change is refused; when the
  guards are switched off (which only a superuser can do), a changed event, a changed item, a
  deleted event, a rewritten chain and a changed state are each caught and named.
- **Limit: a superuser can rewrite the whole chain** from the changed row to the end, recomputing
  every fingerprint. The check would then pass. Real ledgers stop this by copying the latest
  fingerprint somewhere the database's owner can't change (another system, a printed report, a
  signed log). Here the final fingerprint is written into the Phase 7 results report, which is
  committed to git: a later rewrite would no longer match it. This is noted as a limit, not hidden.
- One writer at a time is fine for a few reviewers; a busy bank queue would need a design that
  chains per item or per batch instead.
- Corrections are new events (a note, or a new item), never edits: the record shows the mistake
  and its correction, which is what an examiner expects.
- The demo on the VM never exposes PostgreSQL (hard rule; ADR 0004 memory slice unchanged).

## Conclusion

_To be written by Martins in his own words._
