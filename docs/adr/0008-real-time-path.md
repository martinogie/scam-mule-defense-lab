# ADR 0008: Real-time path: one Kafka partition, Redis live features, one scoring code

- **Status:** accepted (29 Dec 2026). Proposed 23 Dec 2026.
- **Deciders:** Martins Ogiekpolor
- **Builds on:** ADR 0002 (Kafka as the event stream), ADR 0004 (VM memory budget), Phase 3 features
  (`features/online.py`), Phase 3 frozen model, Phase 4 calibration and cost policy

All results here come from the calibrated simulation (scamsim), not from a real bank.

## Context

Phase 6 turns the batch work of Phases 3 and 4 into a live path: every bank event is replayed into
Kafka in time order, a stream processor keeps each customer's live features in Redis, and a scoring
service (FastAPI) scores a payment in milliseconds with the frozen Phase 3 model, the Phase 4
calibration and the Phase 4 cost policy, returning a score, an action, reasons and the model version.

The live scores must match the offline scores exactly. If the live path computed a feature even
slightly differently, the model would be scored on numbers it was never trained on, and nobody would
notice from the outside.

## What matters

1. **Same answer live and offline.** Same features, same score, same action for the same payment.
2. **Exact order.** Features like "first payment to this payee" and "third transfer in 10 minutes"
   depend on the order of events. Reordering changes the answer.
3. **No silent wrong answers.** A failure must be loud (an error or an alert), never a quietly wrong
   score.
4. **Fast enough.** p99 under 100 ms at 50 scored payments per second (Martins' target).
5. **Fits the budget.** Runs on the PC for development and within the ADR 0004 memory slice on the VM.

## Options considered

### Partitions
- **One partition per topic (chosen).** Kafka keeps exact order inside a partition, so one partition
  gives one total order for the whole bank. At this volume (about 340,000 events a day in the full
  simulation, about 4 a second on average, bursts of a few hundred a second) one partition is far
  more than enough: the full-size replay pushed 30.8 million events in about 12 minutes on the PC.
- **Partition by customer (what a real bank would do to scale).** See "What would change" below.

### Where live features live
- **Redis (chosen).** Already in the stack (ADR 0002/0004), fast, simple data types (hashes, sets,
  sorted sets), and transactions (MULTI/EXEC) so a batch of feature updates and the stream position
  are saved together.
- Kafka Streams / Flink state stores: more machinery, a JVM, and no Python feature code to share.

### How the live features are computed
- **The same Python logic as `features/online.py` (chosen),** mirrored step by step: all events of
  one second are scored before any of them is remembered, exactly as the offline code does. Batches
  are cut only between seconds. Floats are stored with full precision (`repr`); Redis does no
  arithmetic, so no rounding can creep in.
- A separate re-implementation (e.g. Lua scripts inside Redis): faster per call, but a second copy of
  the logic that could drift from the training code.

### Scoring code
- **One `Scorer` class shared by the stream processor and the API (chosen).** It loads the frozen
  model and calibration, checks their sha256 fingerprints against the frozen model card files, and
  refuses to start if either file changed (`ModelChanged`).

## Decision

- **Kafka:** topics `<env>.bank-events.<tag>` and `<env>.decisions.<tag>`, one partition each,
  14-day / 3 GB retention, every message carries a schema version header (`schema=1`).
- **Exactly once:** the processor saves the Kafka offset (stream position) in Redis inside the same
  transaction as the feature updates. After a crash it resumes from the saved offset, so no event is
  counted twice or skipped. Kafka's own consumer offsets are not used.
- **Redis must refuse, not forget.** Redis is set to `maxmemory-policy noeviction`. With an eviction
  policy, a full Redis would quietly delete old keys (for example a customer's list of known payees),
  and the next payment would be scored as "first payment to a new payee" with **no error anywhere**:
  wrong scores, silently. With `noeviction` a full Redis refuses writes, the processor stops with an
  error, and the problem is visible. The processor warns at 80% of the memory cap and writes the alert
  to Redis so `GET /health` shows it ("degraded"). Caps: 384 MB on the VM (ADR 0004 slice); 1,280 MB on
  the PC for the full-size months 1-3 check only.
- **Reasons:** the API always returns the top three reasons (LightGBM's per-feature contributions).
  The stream processor computes reasons only for payments that get an action other than "allow",
  because reasons cost about 2 ms per payment and nobody reads reasons for allowed payments in bulk.
- **Which payments get actions:** only final rails (wire, P2P, RTP, FedNow), as in Phase 4. ACH and
  checks are scored and recorded as "allow (rail not acted on)". Live actions: allow, warn (arm B),
  confirm payee, hold and call, block (no arms A or C, Martins' 20 Dec decision).
- **Model version** in every response: `scam-lgbm-<model sha>+cal-<calibration sha>+policy-<policy sha>`.

## What would change for a real bank partitioned by customer

One partition keeps exact order, and at this simulation's volume it is enough. A real bank with
millions of customers would partition the events topic by **paying customer**, so several processors
work in parallel and each customer's events stay in order inside their partition. That would need:

1. **Per-customer features stay easy.** "Payments by this customer in the last hour", "first payment
   to this payee from this customer" only need that customer's events, which stay in one partition.
2. **Cross-customer features break.** Some features look at the payee across all customers: how many
   different customers paid this payee recently (`payee_payers`), the payee's recent payment times,
   and whether the payee was named in a scam report. With payer partitions, those events are spread
   over all partitions. Options: (a) a second stage keyed by payee that keeps the payee counts and
   publishes them to a shared table, read by the payer stage (the counts then lag by a moment, so
   live-vs-offline matching needs a stated tolerance or an as-of rule); or (b) keep payee state in a
   shared store that all processors write to, which needs atomic updates and loses the strict
   "same second" ordering across partitions.
3. **Offsets per partition.** The exactly-once trick (offset saved with the features) must save one
   offset per partition, and each processor owns only its partitions' keys.
4. **Redis cluster.** Keys must be grouped so each customer's keys sit on the same Redis shard (hash
   tags like `{payer}`), so one transaction can still update them together.
5. **Reports and notices** (scam reports, other banks' notices) would go on their own topic read by
   every processor, since they change payee risk for everyone.
6. **The offline training code** would have to compute the cross-customer features the same lagged way,
   or the live-vs-offline match test would fail by design.

## Consequences

- The live-vs-offline check (`streaming/parity.py`) compares every scored payment's 21 live features
  with the Phase 3 offline features, and every live score and action with the offline model.
- **Platform note:** on Windows, Python's `math.log` can differ from Linux in the last binary digit
  (up to about 2e-15). Running the check on Windows showed 997 such rows in the dev run; inside the
  Linux service image the match is exact. The check therefore runs inside the Linux image, which is
  also what the service runs on. Phase 3's own whole-table tolerance (1e-6) is unchanged.
- One partition means one processor: the throughput ceiling is one CPU core (about 6,000-8,000 events
  a second on the PC, far above the simulation's needs).
- Redis memory grows with the number of customer-payee pairs remembered: at full size, months
  1-3 peaked at 358 MB, just under the VM's 384 MB cap, so the VM demo replays the dev-size bank
  (96 MB) and the PC used a 1,280 MB cap for the full-size check.
- **Serving choices found by the load test** (Phase 6 results report): one thread per LightGBM
  prediction (`OMP_NUM_THREADS=1`), and an `async` handler so each of the 2 workers answers
  requests one after another instead of a pool of threads fighting over Python's lock. At 50
  payments a second for 10 minutes the caller-side p99 was 40.8 ms; the PC's ceiling is about 95
  a second (about 20 ms of CPU per request, a quarter of it the reasons).
- **The official load test runs on the VM** (added 24 Dec 2026). Three official attempts on the
  2-core PC failed (caller p99 311-660 ms) while the service's own p99 stayed at 44-47 ms: brief
  freezes for Windows' own work were enough. Martins decided the official pass/fail test runs on the
  Oracle VM in Phase 10; the PC runs stay development checks.
- Locust (the load test tool) is its own dependency group and its own container
  (`scam-mule-load`), never in the service image. It calls the service over the project network,
  and each simulated caller keeps its own slot in the second, so payments arrive spread out.
- **The live map reads a feed, never the stores** (added 23 Dec 2026). The map page can follow
  the stream live, but browsers never connect to Kafka or Redis: those have no idea of a visitor,
  so a page that could read them would have to carry their password. A small read-only service
  (`streaming/mapfeed.py`) joins each payment with its decision inside the project network and
  pushes only map positions, amount, rail, flag and action to the page (Server-Sent Events, one
  way). It holds no Redis password and is published on 127.0.0.1 only; whether it ever faces the
  internet is a Phase 10 decision.

## Conclusion

I keep the real-time path simple and exact: one Kafka partition gives one order for the whole bank, Redis holds each customer's live features, and the stream processor and the scoring service share one piece of scoring code. It works: across 4.85 million full-size payments, the live features, scores and actions matched the offline ones exactly, and every answer carries the model version and three reasons. Redis is set to refuse rather than forget, because a quietly deleted key would give wrong scores with no error anywhere. The service itself is fast (its own p99 stayed under 50 ms), but on my 2-core PC the caller's p99 passed only when nothing else was running, so the official load test moves to the Oracle VM in Phase 10. The trade-offs are that one partition caps the stream at one CPU core (far above this simulation's needs), that Redis keeps nothing on disk so the features are rebuilt from Kafka after a restart, and that the full-size bank needs more Redis memory than the VM's slice, so the VM demo runs the dev-size bank. I would revisit this if the volume outgrew one core, which means partitioning by customer and the cross-customer feature changes listed above, or if the official load test fails on the VM.
