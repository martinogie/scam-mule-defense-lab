# Scam & Mule Defense Lab

Stopping scam payments before the money leaves, finding the accounts that receive it, and
screening names against sanctions lists, on instant payments.

> **Status: Phases 1-5 signed off; Phase 6 (real-time path) built and awaiting review.**
> Built so far: real public data and calibration targets (Phase 1), the simulated bank `scamsim`
> (Phase 2), the scam model (Phase 3), the warning experiment, uplift and cost policy (Phase 4), mule
> detection (Phase 5), and the live path: Kafka event stream, Redis live features and a FastAPI
> scoring service (Phase 6). All model results come from the calibrated simulation.

## What it is

A **simulated** mid-sized US bank, built from small computer "people" (agents) who behave like
real customers, scammers and money mules. The bank is defended along the whole chain:

| Part | What it does |
|---|---|
| Sending side | Scores each outgoing payment in under 100 ms and picks the cheapest sensible action: allow, warn, confirm payee, hold and call, or block |
| Warning experiment | A fair randomised A/B test of warnings, then an uplift model that shows each warning only where it changes behaviour |
| Refund rules simulator | Cost under today's US rules, a voluntary refund policy, and a UK-style 50/50 split between sending and receiving banks |
| Receiving side | Finds mule accounts on a payment network, measured by money stopped before it moves on |
| Fraud operations | A small review queue for held payments (hold-and-call outcomes) and mule-account freezes, with a full audit trail |
| Sanctions screening | Name matching against the real OFAC and OpenSanctions lists, measuring misses and false alarms |
| Threat intelligence | Real public data (CFPB, FTC, FBI IC3, FinCEN) on which scams are growing |

![Architecture](docs/architecture.png)

### How this differs from my AML projects

This lab works in **real time**: it decides on each payment before the money leaves, and finds the
mule accounts that receive scam money. My **AML Transaction Monitoring Lab** is the overnight
counterpart: the batch monitoring a bank's anti-money-laundering team runs, with rule scenarios,
alert scoring and tuning, case management and SAR decisions, benchmarked on IBM AMLworld. It will
later use this project's simulated bank, with laundering agents added, as its nightly data feed
([ADR 0006](docs/adr/0006-scope-boundary-with-the-aml-lab.md)). My older live repository,
[martinogie/aml-transaction-monitoring](https://github.com/martinogie/aml-transaction-monitoring), is
a compact earlier version of that idea on one synthetic dataset: rules, an alert-triage model and
network analysis that finds mules the rules miss.

## What's real and what's simulated

No real bank transactions with scam labels are public anywhere: privacy law protects them, and
disclosing suspicious activity reports is a federal crime. So this project is honest about its
sources, and every output says which kind each result comes from.

| Layer | Real or simulated | Source |
|---|---|---|
| Scam complaints | Real | CFPB Consumer Complaint Database |
| Fraud loss, internet crime and SAR statistics | Real (totals) | FTC Consumer Sentinel, FBI IC3, FinCEN SAR Stats |
| Payment volumes | Real (totals) | Federal Reserve Payments Study, FedNow / RTP |
| Sanctions lists | Real | OFAC, OpenSanctions (non-commercial use) |
| Customers, accounts, payments, scams, mules | **Simulated** | `scamsim` (this repository), calibrated to the real totals above |

All people in the simulation are fake (generated names). Sanctions lists are only ever matched
against synthetic names. Nothing here explains how to get around fraud or AML controls. Rules
summaries are dated and are not legal advice.

## Repository layout

```
scamsim/     the agent-based simulated bank
intel/       real public data: downloads and cleaning
features/    feature definitions shared by batch and live code
models/      scam, mule, screening, policy, refunds, uplift
serving/     scoring service and demo endpoint
streaming/   stream processors (Kafka -> Redis)
casemgmt/    fraud-ops queue: held payments, mule freezes, audit trail
common/      shared helpers (dev / ci / prod settings)
airflow/  databricks/  dbt/  site/  scripts/
docs/adr/    architecture decision records
```

## Run it locally

You need [uv](https://docs.astral.sh/uv/) and Docker Desktop.

```bash
uv sync                      # create .venv with Python 3.12 and the dev tools
uv run pre-commit install    # run the checks on every commit
uv run pytest                # tests

cp .env.example .env         # then set your own POSTGRES_PASSWORD in .env
docker compose -f docker-compose.yaml -f docker-compose.dev.yaml up -d --wait
docker compose -f docker-compose.yaml -f docker-compose.dev.yaml ps   # all three "(healthy)"
```

The real-time path (stream processor and scoring service) starts only on purpose, with
`--profile realtime`; see [docs/runbooks/realtime.md](docs/runbooks/realtime.md).

See [CONTRIBUTING.md](CONTRIBUTING.md) for the dev / prod set-up and how changes get merged.

## Design decisions

- [ADR 0001: Simulated data, with scamsim as an agent-based model](docs/adr/0001-simulated-data-and-agent-based-scamsim.md)
- [ADR 0002: Streaming stack: Apache Kafka and Redis](docs/adr/0002-streaming-stack-kafka-and-redis.md)
- [ADR 0003: PostgreSQL versus Snowflake](docs/adr/0003-postgresql-vs-snowflake.md)
- [ADR 0004: Oracle VM memory budget alongside Bank Health](docs/adr/0004-oracle-vm-memory-budget.md)
- [ADR 0005: CFPB stories come from the frozen Narratives Archive](docs/adr/0005-cfpb-stories-from-the-narratives-archive.md)
- [ADR 0006: Scope boundary with the AML Transaction Monitoring Lab](docs/adr/0006-scope-boundary-with-the-aml-lab.md)
- [ADR 0007: scamsim engine: bulk customers, individual rare agents, plug-ins](docs/adr/0007-scamsim-engine-bulk-customers-and-plug-in-agents.md)
- [ADR 0008: Real-time path: one Kafka partition, Redis live features, one scoring code](docs/adr/0008-real-time-path.md)
- [ADR 0009: Sanctions screening: four ways to match a name, best one wins](docs/adr/0009-sanctions-name-matching.md)
- [ADR 0010: Fraud-ops queue: append-only audit log with a fingerprint chain](docs/adr/0010-fraud-ops-queue-and-audit-trail.md)

## Licence and credits

MIT licence ([LICENSE](LICENSE)). Built with AI-assisted coding; the design, analysis and review
are my own.
