# ADR 0004: Oracle VM memory budget, alongside Bank Health

- **Status:** proposed (Phase 0, 19 Nov 2026). At-rest figures measured 27 Nov 2026. Accepted once
  the Monday-peak figure is filled in and the conclusion below is written.
- **Deciders:** Martins Ogiekpolor

## Context

The always-on demo (the scoring service, the "try a payment" endpoint and the data services
behind them) will run on Martins' Oracle Cloud VM: an Arm machine (Ampere A1) with **4 cores, 24 GB
of memory (23 GB visible to Linux, measured) and a 4 GB swap file**.

The "try a payment" demo is **live**: a visitor's synthetic payment goes through Cloudflare to the
public demo endpoint on the VM, which calls the real scoring service and returns the score, action,
reasons, model version and speed. Requests are rate-limited per visitor and overall. Only two
things use a **recorded replay** instead: the live decision stream panel, and the fallback the
website switches to when the VM is down or slower than 2 seconds.

That VM already runs **Bank Health in production**:

- The Airflow stack that runs Bank Health (and the CECL Lifetime Loss Lab) measured about
  **1.1 GB** at rest on 27 Nov 2026, well under its own 3-4 GB estimate. Its containers have
  **no memory limits** today.
- Its weekly run starts **every Monday at 06:00 Chicago time**. Its promise (service level
  objective) is that the week's data is ready by **Monday 12:00**. The VM is busy for about 30
  minutes a week.
- **Bank Health comes first:** this project must never disturb Bank Health's Monday run.

The risk isn't average use; it's a **peak at the wrong moment**. If this project's containers
and Bank Health's Monday run together exceed memory, Linux's "out-of-memory killer" stops a
process, and it might pick Bank Health's. Heavy swapping would slow everything down instead.

## What matters

1. Bank Health's Monday run, the CECL Lab's Wednesday run and the nightly runs of the AML Lab
   and the CECL Lab are never slowed or stopped by this project.
2. This project's memory use has a **hard ceiling**, enforced by Docker, not just intended.
3. If memory does run short anyway, **this project's containers die first**.
4. The demo still works the rest of the week, within its 100 ms p99 target.
5. Simple enough for one person to check in a minute.

## Budget

### Measured on the VM, 27 Nov 2026, at rest (Martins)

| What | Measured |
|---|---|
| Whole VM | 23 GB total, about **2.6 GB used**, about **20 GB available** (`free -h`) |
| Shared Airflow stack (Bank Health, CECL Lab) | about **1.1 GB**: scheduler 350 MB, dag-processor 338 MB, apiserver 300 MB, PostgreSQL 85 MB (`docker stats --no-stream`) |
| Everything else (operating system, Docker, SSH) | about 1.5 GB (2.6 GB used minus the 1.1 GB Airflow stack) |
| Bank Health Monday-run peak | **still to measure** (`docker stats` during the Monday 06:00 run) |

### Plan

| Slice | Planned | Measured / notes |
|---|---|---|
| Operating system, Docker, SSH | 2 GB | about 1.5 GB |
| Shared Airflow stack, normal week | (inside the reserve below) | about 1.1 GB at rest |
| Shared Airflow stack, Monday-run peak, with room to grow | reserve **8 GB** | still to measure |
| Unallocated safety margin | at least **6 GB** | |
| **Scam & Mule Defense Lab, hard ceiling** | **6 GB** in total | |
| of which: Kafka + Redis + PostgreSQL (Phase 0) | 3 GB (1.5 + 0.5 + 1) | about 0.45 GB at rest, measured on the PC (Kafka about 400 MB, PostgreSQL 40-70 MB, Redis under 10 MB) |
| of which: scoring service (Phase 6) | 1 GB | |
| of which: stream processor (Phase 6) | 0.5 GB | |
| of which: public demo endpoint (Phase 10) | 0.5 GB | |
| of which: spare | 1 GB | |

Kafka's slice is its container cap: a fixed 512 MB Java heap inside a 1.5 GB limit
([ADR 0002](0002-streaming-stack-kafka-and-redis.md)). The 3 GB data-services slice is unchanged
by the move from Redpanda.

### Headroom that remains

| Case | Adds up to | Left of 23 GB |
|---|---|---|
| Planned worst case: OS 2 + Airflow peak reserve 8 + this project's full 6 GB cap | 16 GB | **7 GB**, above the 6 GB safety margin |
| Today, at rest: 2.6 GB measured + this project's full 6 GB cap | 8.6 GB | **about 14 GB** |

The 6 GB cap for this project stays. The extra headroom is kept as margin, not spent: the
Monday peak hasn't been measured yet, and the Airflow containers have no memory limits, so a
runaway task there could take far more than 1.1 GB. If memory still runs short, this project's
containers are stopped first (protection 2 below).

CPU: this project's caps add up to at most 2.5 of the 4 cores for the Phase 0 services, at half
the normal CPU priority.

## Options considered: where the batch work runs

| Option | Strengths | Weaknesses |
|---|---|---|
| **A. No scam-mule Airflow on the VM.** Batch work (simulation, training, downloads) runs on the PC and on Databricks; the VM only serves the demo. | Smallest footprint on the VM; no scheduled jobs that could collide with the other projects' runs | Batch runs need the PC or Databricks; the VM can score live demo payments but can't simulate new days, so the stream panel replays a recorded day |
| B. A second Airflow on the VM, for this project | Fully automated pipeline on the VM | Another 3-4 GB; two schedulers on one machine; more collision risk |
| C. Share Bank Health's Airflow | No extra memory | Ties the two projects together: a scam-mule bug or deploy could break Bank Health, which must always come first. |

The draft leans towards **A** for the always-on demo, with the heavy 24-month simulation and graph
training on Databricks, where the project plan already puts them.

## Protections for the other projects' runs

1. **Hard caps in Docker** (`mem_limit`, with `memswap_limit` equal to it, so no swap use) on every
   container, checked by a test (`common/tests/test_compose_files.py`) so a cap can't silently
   disappear.
2. **Die first:** `oom_score_adj: 500` on every container, so the kernel stops these before Bank
   Health's.
3. **Lower CPU priority:** `cpu_shares: 512` (Docker's normal is 1024), so Bank Health wins when
   both are busy.
4. **Quiet windows (America/Chicago), on both the Oracle VM and Databricks.** This project does
   no heavy work during:

   | Window | Protects |
   |---|---|
   | Monday 00:00 to 13:00 | Bank Health's weekly run (starts 06:00; data promised by 12:00) |
   | Wednesday 00:00 to 18:00 | the CECL Lifetime Loss Lab's run |
   | Every night 01:00 to 04:00 | the AML Transaction Monitoring Lab's nightly release (01:00-02:30) and the CECL Lab's night slot (02:30-04:00); added 29 Nov 2026 |

   "Heavy work" means simulation runs, feature builds, training, graph jobs and big downloads.
   Databricks is included because the Free Edition's daily compute quota is shared between the
   projects: a heavy job here could leave another project's run without compute. The live demo
   endpoint is not heavy work and stays up during every window, inside its memory cap.
5. **Images built elsewhere** (in CI) and pulled, not built on the VM. Bank Health's runbook notes
   that image builds cause memory peaks.
6. **A one-line stop switch:** `docker compose -p scam-mule stop` frees all of this project's
   memory at once; it goes in the runbook.
7. **Watch it:** a memory alarm (for example, VM memory above 80%) is added with the monitoring
   work in Phase 8.

## Consequences

- `docker-compose.yaml` (prod) carries the Phase 0 caps today; later phases must fit inside the
  6 GB ceiling or come back to this ADR.
- The "try a payment" demo is live: it calls the real scoring service on the VM, so the scoring
  service (1 GB) and demo endpoint (0.5 GB) slices above are always-on costs, not optional ones.
- The full simulator never runs on the VM. The live decision stream panel replays a recorded day,
  and the fallback (VM down, or slower than 2 seconds) is a recorded replay served with the
  static website, so it works with the VM off and uses no VM memory.
- Before the first deploy to the VM (Phase 6 or 10), Martins measures the real Bank Health figures
  and fills in the table above.
- The quiet windows are enforced in code by `scamsim/schedule_guard.py` (`is_quiet_window`), with
  tests for the edges of each window and for daylight-saving changes. Anything that starts heavy
  work, on the VM or on Databricks, checks it first.

## Conclusion

Bank Health and the CECL Lab are live projects, and their weekly runs come first: Bank Health runs on Monday mornings and the CECL Lab on Wednesdays, both using Databricks. So this project does no heavy work (simulation runs, feature builds, model training, graph jobs or large downloads) on Monday before 1pm or Wednesday before 6pm (Denton time), on either the Oracle VM or Databricks. The code enforces this automatically with a quiet-window check before any heavy job starts, rather than relying on me to remember. I measured the VM on 27 November 2026: 23 GB of memory, about 2.6 GB in use and about 20 GB available, with the shared Airflow stack using about 1.1 GB. This project gets a hard 6 GB memory cap, including Kafka, which still leaves roughly 13 GB of headroom even allowing for a Monday peak. If memory ever runs short, this project's containers are stopped first. The live "try a payment" demo stays up at all times inside its cap, because it is small and doesn't touch Databricks. I would revisit this after measuring the VM during a real Monday run, if either project's schedule changes, or if Bank Health's containers grow, since they currently have no memory limits of their own.
