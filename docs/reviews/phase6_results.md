# Phase 6 results: the real-time path

*23 December 2026. Every payment here comes from the **calibrated simulation** (synthetic
customers, scammers and payments), not a real bank. Run on Martins' PC (2 cores, 7.7 GB of memory,
Docker Desktop). The design is in [ADR 0008](../adr/0008-real-time-path.md); how to run everything
is in the [runbook](../runbooks/realtime.md).*

## In one paragraph

Three months of the full-size simulated bank (30.8 million events) were replayed in time order into
Kafka, read by a stream processor that kept every customer's live features in Redis and scored
4.85 million payments with the frozen Phase 3 model, the Phase 4 calibration and the Phase 4 cost
policy. **Every one of those payments got exactly the features, score and action the offline
training code gives** (25 features identical to the last digit, inside the Linux service image). The scoring service (FastAPI) then answered **50 payments a second for 10
minutes with a caller-side p99 of 40.8 ms** (target: under 100 ms; 30,000 requests, no failures),
returning score, action, top-3 reasons and model version every time. Its ceiling on this PC is about
95 payments a second; beyond that, requests queue. **The official load test on the PC did not pass
in three attempts** (target p99 311, 529 and 660 ms): each time the service's own p99 stayed under
50 ms, but the 2-core PC kept freezing briefly for Windows' own work. The official pass/fail test
moves to the Oracle VM in Phase 10 (Martins, 24 Dec 2026).

## Limits (read these first)

- **Simulated bank.** All events are synthetic; the volumes follow the simulation (about 340,000
  events a day at full size), not a real bank's peaks.
- **One PC.** Locust (the load generator) and the service shared 2 cores; the VM and a real server
  would differ. The figures are a conservative single-machine measurement, not a capacity plan.
- **The 40.8 ms pass is not the official run.** It was my run, overnight on an idle PC. The
  official run from the runbook failed three times on the PC (see "The official load test on the
  PC"), so the official pass/fail test moves to the VM in Phase 10. The pass rule is unchanged.
- **The first load test failed**, for reasons found and fixed below. The passing run is the
  third 10-minute target run (with shorter diagnostic runs in between); the fixes changed how requests are handled and how the
  test sends them, not the model, the features or the pass rule.
- **One Kafka partition.** Enough at this volume and it keeps exact order, but a real bank would
  partition by customer; ADR 0008 lists what would have to change.
- **Months 1-3 only** at full size for the live-vs-offline check (Martins' decision): about 13% of
  the 24-month run. The dev run (2 months, 10,000 customers) was checked end to end, including the
  whole-table training code.
- **Redis keeps nothing on disk.** After a restart the live features are rebuilt from Kafka (about
  65 minutes for months 1-3 at full size on the PC).

## Did Phase 6 meet its "done when" tests?

| Test (roadmap) | Result |
|---|---|
| p99 under 100 ms at the target rate | **Shown, not yet officially.** My overnight run on an idle PC: 50 a second for 10 minutes, caller-side p50 11.2 ms, p95 26.5 ms, **p99 40.8 ms**, max 213 ms; 30,000 requests, 0 failures. The three official attempts on the PC failed (p99 311 / 529 / 660 ms) because of Windows' background work on 2 cores; the service's own p99 stayed at 44-47 ms. **The official test moves to the Oracle VM in Phase 10** (Martins, 24 Dec 2026). |
| Model version and reasons in every response | **Yes.** Every response carries `model_version` and the top three reasons; the service tests check both, and every one of 9,820 payments the processor also sent to the service got the same features, score, action and version. |
| Live features equal the offline ones (Phase 6 plan) | **Yes, exactly.** Full size, months 1-3: 4,846,731 payments, 0 differences in features, scores or actions. Dev run: the same, plus the whole-table training code within its 1e-6 tolerance. |

## What was built (steps 1-7)

1. **Kafka feed** (`streaming/kafka.py`): a run's bank-visible events replayed in time order, one
   partition per topic, each message stamped with a schema version. Read back and compared by
   fingerprint.
2. **Live features in Redis** (`streaming/state.py`): the same arithmetic as the training code
   (`features/online.py`), step by step; all events of one second scored before any is
   remembered; feature updates and the stream position saved in one transaction, so a crash
   never counts an event twice or skips one.
3. **Scoring service** (`serving/`): one `Scorer` shared with the processor; it refuses to start
   if the model or calibration file differs from the frozen record (SHA-256). `POST /score`,
   `GET /health`.
4. **Stream processor and the live-vs-offline check** (`streaming/processor.py`, `parity.py`).
5. **Containers**: one image for the processor and the service; memory and CPU caps; started only
   on purpose (`realtime` profile).
6. **Load test** (`serving/load/`): Locust in its own container; target, step-up and burst shapes.
7. **This report and ADR 0008.**

## The replay and the stream processor

| | Dev (2 months, 10,000 customers) | Full size, months 1-3 (210,000 customers) |
|---|---|---|
| Events replayed into Kafka | 1,017,958 | 30,844,421 (715.7 s, about 43,000 a second) |
| Read back identical (fingerprint, ids rising) | yes | yes |
| Payments scored | 160,428 | 4,846,731 |
| On rails the bank acts on (wire, P2P, RTP, FedNow) | 51,532 | 1,545,443 |
| allow | 50,985 | 1,530,547 |
| warn (arm B) | 435 | 11,982 |
| hold and call | 112 | 2,914 |
| scored, rail not acted on (ACH, check) | 108,896 | 3,301,288 |
| Processor speed | 6,385 events/s | 9,541 events/s (64 minutes) |
| Redis memory, peak | 96 MB | 358 MB |
| HTTP sample: service answer = processor answer | 3,410 of 3,410 | 9,820 of 9,820 |

No payment got "confirm payee" or "block" in these months: at the approved Phase 4 costs, the
policy reaches for warnings and holds first.

**Redis memory.** The full-size bank's live features for three months peaked at 358 MB, under the
VM's 384 MB cap, but with little room: a longer replay at full size on the VM would hit the cap.
Redis is set to refuse writes when full (not to drop old keys silently, which would give wrong
scores with no error, ADR 0008), the processor warns at 80%, and the VM's demo replays the
dev-size bank (96 MB). The PC used a 1,280 MB cap for this check only.

## Live versus offline (the parity check)

For every scored payment, the stream's recorded features, score and action were compared with what
the training code (`features/online.py`, the code that built the model's training data) gives for
the same payment, recomputed from the run's bank-visible events.

| | Dev (months 1-2) | Full size (months 1-3) |
|---|---|---|
| Payments: offline / live / only one side / twice in the stream | 160,428 / 160,428 / 0 / 0 | 4,846,731 / 4,846,731 / 0 / 0 |
| 25 features, exact match: payments with any difference | 0 (largest difference 0.0) | 0 (largest difference 0.0) |
| Whole-table training code (`features/offline.py`), tolerance 1e-6 | 0 differences (largest 5.9e-9) | not run (holds every event in memory) |
| Scores (tolerance 1e-9) | 0 differences (largest 0.0) | 0 differences (largest 0.0) |
| Actions | 0 differences | 0 differences |
| HTTP sample (service answer = processor answer) | 3,410 of 3,410 | 9,820 of 9,820 |
| Where it ran | Linux image (Python 3.12.16) | Linux image (Python 3.12.16), 519 s |

Files: `docs/experiments/phase6_parity_dev-2m.json`, `docs/experiments/phase6_parity_full-m01-03.json`.
The full-size check first ran out of memory holding a month at a time; it now works a day at a
time (same result on the dev run as the all-at-once version).

**Platform note.** On Windows, Python's `log()` can differ from Linux in the last binary digit
(about 2e-15). Run on Windows, the dev check found 997 such rows; inside the Linux service image the
match is exact. The checks above ran inside the Linux image, which is also what the service runs on.

## The load test

Run on the PC with the full-size live features (months 1-3) in Redis, 5,000 real payments from the
recorded stream (rails the bank acts on), sent as if made just after the replayed period. Every
request's time is measured by the caller and kept (not Locust's rounded percentiles).

**Target (pass rule: 50 a second for 10 minutes, caller-side p99 under 100 ms, no failures):**

| Stage | Requests | Achieved rate | Failures | p50 | p95 | p99 | max | Service's own p99 |
|---|---|---|---|---|---|---|---|---|
| warm-up (30 s, not judged) | 1,532 | 51.1/s | 0 | 11.8 ms | 54.8 ms | 439.7 ms | 572.0 ms | 28.3 ms |
| **target 50/s (10 min)** | **30,000** | **50.0/s** | **0** | **11.2 ms** | **26.5 ms** | **40.8 ms** | 213.1 ms | 21.1 ms |

**Passed.**

**Step-up (90 s each):**

| Rate asked | Achieved | p50 | p95 | p99 | p99 under 100 ms? |
|---|---|---|---|---|---|
| 25/s | 25.2/s | 9.5 ms | 23.2 ms | 54.9 ms | yes |
| 50/s | 50.2/s | 10.5 ms | 31.3 ms | 59.3 ms | yes |
| 100/s | 95.6/s | 225.7 ms | 992.8 ms | 1,155.9 ms | no |
| 150/s | 96.5/s | 1,047.8 ms | 1,880.1 ms | 2,183.9 ms | no |
| 200/s | 95.4/s | 1,607.3 ms | 2,127.8 ms | 2,330.2 ms | no |
| 300/s | 94.7/s | 2,336.7 ms | 4,313.6 ms | 6,290.4 ms | no |
| 400/s | 93.8/s | 3,660.5 ms | 4,453.7 ms | 5,148.4 ms | no |

The service tops out at about **95 payments a second** on this PC. A request costs about 20 ms
of CPU in all (about 8 ms in the handler: 1.5 ms live features from Redis, 2.5 ms the score, about
5 ms the reasons; the rest is the web framework checking the input and building the answer), and
the 2 workers share 2 cores with Locust. No request failed at any rate: past the ceiling they
wait.

**Burst (50 a second, then 200 a second for 30 s, then 50 again):**

| Stage | Achieved | p50 | p95 | p99 |
|---|---|---|---|---|
| before, 50/s (60 s; includes the start-up second) | 50.7/s | 9.6 ms | 29.9 ms | 360.3 ms |
| burst, 200/s (30 s) | 94.2/s | 1,651.7 ms | 2,464.3 ms | 2,591.5 ms |
| after, 50/s (60 s; includes clearing the queue) | 49.3/s | 9.5 ms | 31.4 ms | 1,175.8 ms |

A burst of 200 a second (like a batch file landing) is more than this PC can score in time: the
queue builds for the 30 seconds and clears within a few seconds after; the median is back to
about 10 ms at once. To absorb such bursts: more workers or cores, cheaper reasons (computed only
when an action is not "allow", or from a smaller explainer), or shedding load to a simple rule
when the queue is long. Each is a decision for later phases (VM sizing is ADR 0004).

### Why the first load test failed, and what changed

The first 10-minute run at 50 a second failed: caller-side p99 464 ms, although a single request
took 8 ms. Four causes, each measured before it was changed:

1. **LightGBM threads.** For every one-row prediction LightGBM started a thread per CPU; with many
   requests at once those threads fought over 2 cores. Now one thread per prediction
   (`OMP_NUM_THREADS=1`).
2. **The handler's thread pool.** FastAPI ran each request on a pool of threads that fought over
   Python's lock. The handler is now `async`, so each worker answers requests one after another
   (service-side p99 at 50 a second, same in-container test: 128-367 ms before, 68 ms after; 21-28 ms
   in the final Locust runs).
3. **Callers in step.** Locust started all 50 callers together and its `constant_throughput` kept
   them in step: 83% of requests left in the same tenth of a second, so the service got 50
   payments at once, every second, and the last waited about 200 ms. That is a burst, not 50 a
   second. Each caller now keeps its own random slot in the second.
4. **Windows.** Run from Windows, Locust's times included Windows' networking and scheduling.
   Locust now runs in its own Linux container on the project network, as a payment system inside
   the bank would call the service.

With the service fixed, a plain Python load generator (threads, kept-open connections, callers
spread over the second) from the same container at the same rate measured 8-10 ms at p50, while
Locust's original set-up still measured about 200 ms against the same service: that is how causes 3
and 4 were told apart from the service.

## The official load test on the PC (three attempts, none passed)

Martins' official run used the same commands, files and pass rule as above (runbook section 6), with
the full-size live features rebuilt in Redis db 2 first (30,844,421 events, 61 minutes). It was tried
three times on 23-24 December 2026. No request failed in any attempt. All files:
[`docs/experiments/phase6_load_official_attempts.json`](../experiments/phase6_load_official_attempts.json).

| | Attempt 1 | Attempt 2 | Attempt 3 |
|---|---|---|---|
| When (Chicago) | 23 Dec 09:21 | 23 Dec 14:18 | 23 Dec 23:37 |
| What else was running | Windows File History backup (about a third of the CPU), VS Code | VS Code drawing its window (about half of one core) | Nothing of ours: VS Code closed, run from Git Bash. Windows installed a Defender update during the target run |
| **Target 50/s, 10 min: caller p99** | **310.7 ms (fail)** | **529.4 ms (fail)** | **659.6 ms (fail)** |
| Target: p50 / p95 | 21.0 / 177.5 ms | 14.5 / 100.5 ms | 9.7 / 38.3 ms |
| Target: service's own p99 | 46.5 ms | 44.2 ms | 47.0 ms |
| Step-up: 50/s stage p99 | 1,011 ms | 99.3 ms | **38.5 ms** |
| Step-up: highest rate reached | 61/s | 87/s | 100/s |
| Burst: rate reached when asked for 200/s | 59/s | 89/s | 95/s |

**What this shows.**

- **The service was never the slow part.** Its own p99 was 44-47 ms in every attempt. The rest of
  each slow request was spent waiting for a free CPU core, before the service saw it.
- **Background work on 2 cores is enough to fail the test.** Taking work off the PC helped step by
  step: by attempt 3 the step-up's 50-a-second stage passed easily (38.5 ms) and the ceiling was
  back to about 100 a second, as in the overnight run.
- **Attempt 3 failed on a few short freezes, not on speed.** 95% of requests took under 38 ms, but a
  handful of pauses of about a second each (max 1.7 s) held up everything sent during them. At 50
  a second, a few such pauses put more than 1% of requests over 100 ms. Windows logged a Defender
  definition update (23:45) and Windows Update and licensing service events (23:36-23:45) during the
  run. The run did not record each request's time, so the freezes cannot be matched to those events
  one by one.
- **So a pass on this PC depends on Windows doing nothing for 10 minutes**, as it happened to
  overnight. That is luck, not evidence.

**Decision (Martins, 24 Dec 2026):** record all three attempts here and **run the official pass/fail
test on the Oracle VM (4 cores) in Phase 10**, when the demo service goes there. That run must keep
to the VM's memory budget and quiet windows (ADR 0004; Bank Health comes first).

## Sign-off

**Phase 6 signed off by Martins on 29 December 2026**, with the official load test moved to the
Oracle VM in Phase 10. ADR 0008 accepted the same day.

## What Martins needs to do

- Review and merge the Phase 6 PRs in order (after PR #63, which brings Phase 5 steps 2-8 into
  `main`).
- ~~Run the official load test on the PC~~: done 23-24 Dec 2026, three attempts, none passed (see
  above); the official test moves to the Oracle VM in Phase 10.
- ~~Write the conclusion of ADR 0008~~: done 29 Dec 2026.
- Decide later (not needed for sign-off): whether the VM demo stays at dev size (Redis 384 MB),
  and whether the service should be made cheaper per request before Phase 10's public demo.
