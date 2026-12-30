# Runbook: the fraud-ops queue (Phase 7)

The queue holds three kinds of work: held payments (hold and call), mule-freeze reviews and
sanctions hits. Everything in it comes from the calibrated simulation, plus made-up names
screened against the real sanctions lists. Tables and audit trail: ADR 0010. What goes in and how
it is measured: `docs/experiments/phase7_queue_plan.md`.

It runs on the PC only. The page is published on 127.0.0.1 and never on the internet.

## Before you start

- Docker Desktop is running, and `.env` has `SCAM_MULE_ENV=dev`, `COMPOSE_FILE` and
  `POSTGRES_PASSWORD` (you set these yourself; never paste the password anywhere).
- The simulation output is on the PC: `data/sim/full-seed20261129-24m`, `data/stream/full-m01-03`,
  the Phase 5 mule files in `data/models/mule` and `data/features`, and `data/clean/sanctions`.

## 1. Start PostgreSQL and build the image (once)

```
docker compose up -d --wait postgres
docker compose --profile fraudops build fraudops
```

## 2. Fill the queue (once; about 5 minutes)

```
docker compose --profile fraudops run --rm fraudops python -m casemgmt.fill --on-pc
```

This sets up the tables, adds every item, sets aside your 30 items (15 held payments, 10 mule
reviews, 5 sanctions hits; a fixed random draw) and lets the simulated analyst decide all the
others. Running it again adds nothing new.

## 3. Work your 30 items

```
docker compose --profile fraudops up -d --wait fraudops
```

Open http://127.0.0.1:18200 in your browser. "Only my items" shows your 30. For each item:

1. **Start review.** This starts your clock (time to decision is measured from here).
2. For a held payment, **Call the customer**: the simulated answer appears. Coached victims may
   insist the payment is genuine; that is part of the test.
3. Add a **note** if you like (notes are kept in the audit trail and can't be edited).
4. **Decide.** Held payment: released or stopped. Mule review: frozen or cleared. Sanctions hit:
   confirmed or cleared. A decision can't be changed afterwards; a mistake is corrected by a note.

You never see the simulation's truth while you work. The header shows whether the audit trail
checks out.

## 4. Measure

```
docker compose --profile fraudops run --rm fraudops python -m casemgmt.metrics --out docs/reviews/phase7_queue_metrics.json
docker compose --profile fraudops run --rm fraudops python -m casemgmt.audit
```

`casemgmt.audit` recomputes every fingerprint in the audit trail, checks every item is traceable
from its first event and rebuilds the current state from the log. It prints "audit trail OK" or
lists each problem and where it is.

## 5. Stop

```
docker compose --profile fraudops stop fraudops
docker compose stop postgres
```

The queue's data stays in PostgreSQL's volume. Nothing in the queue can be changed or deleted
through the database (ADR 0010); to start again from empty, ask before removing anything.
