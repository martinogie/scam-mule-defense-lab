# Runbook: the real-time path (Kafka -> Redis -> scoring service)

Phase 6. Everything here runs on Martins' PC with Docker Desktop, from the repository root, in Git
Bash. All payments are from the calibrated simulation (synthetic data). Design: [ADR 0008](../adr/0008-real-time-path.md).

**What the pieces are**
- **Kafka** (`kafka`): the event stream. The replay sends every bank event of a simulated run, in time
  order, to the topic `dev.bank-events.<tag>`. One partition, so the order is exact.
- **Redis** (`redis`): the live feature store. Each customer's recent payments, payees and so on.
- **Stream processor** (`stream`): reads the topic, updates Redis, scores every payment with the frozen
  model and the cost policy, and publishes each decision to `dev.decisions.<tag>`.
- **Scoring service** (`scoring`): FastAPI on http://127.0.0.1:18000 (PC only). `POST /score` scores
  one payment against the live features; `GET /health` shows whether it is healthy.

**Before you start**
- Close heavy programs; the PC has 7.7 GB of memory. Nothing else heavy runs during load tests.
- No Windows Update restart pending (Settings > Windows Update).
- `.env` has `REDIS_PASSWORD` (you add it yourself; never paste it anywhere).
- The frozen model files exist in `data/models/scam/full-seed20261129-24m-timing/` and the service
  refuses to start if their SHA-256 differs from `docs/model_cards/` (that is on purpose).

## 1. Start

```bash
DC="docker compose -f docker-compose.yaml -f docker-compose.dev.yaml --profile realtime"
$DC up -d --wait kafka redis           # the data services
$DC build scoring                      # the real-time image (once, or after dependency changes)
```

The stream processor and the scoring service only start with `--profile realtime`, so an ordinary
`up` never starts them by accident.

## 2. Replay a run into Kafka

```bash
uv run python -m streaming.kafka replay data/sim/dev-seed20261129-2m --tag dev-2m
uv run python -m streaming.kafka readback --tag dev-2m     # reads it back, compares fingerprints
```

For the full-size check, months 1-3 only: `replay data/sim/full-seed20261129-24m --tag full-m01-03
--months 1-3` (about 31 million events, about 12 minutes). `--speed 60` would replay one simulated
minute per real second instead of as fast as possible. Output: `data/stream/<tag>/replay.json`.

## 3. Load the bank's own records into an empty Redis database

```bash
$DC run --rm --no-deps stream python -m streaming.processor setup \
    --features data/features/dev-seed20261129-2m --db 3
```

This loads the accounts' opening dates and the payees customers had set up before the run. It
refuses a database that already holds a run (pick another `--db`, 0-15).

## 4. Start the scoring service on that database and run the processor

```bash
REDIS_DB=3 $DC up -d --wait --no-deps scoring
curl -s http://127.0.0.1:18000/health
$DC run --rm --no-deps stream python -m streaming.processor run --tag dev-2m --db 3 \
    --until-end --record --http-every 15
```

- `--until-end` stops at the end of the topic (without it, it keeps waiting for new events).
- `--record` writes every scored payment to `data/stream/<tag>/decisions/` (for the parity check).
- `--http-every 15` also sends every 15th payment on a rail the bank acts on to the scoring service,
  and checks the service's answer equals the processor's.
- Progress is printed every 30 seconds (events, simulated day, Redis memory). The summary goes to
  `data/stream/<tag>/processor.json`. It is safe to stop and restart: it resumes from the saved position.

## 5. Live-vs-offline check (inside the Linux image)

Windows and Linux can differ in the last binary digit of `log()`, so run the check inside the same
Linux image the service uses (ADR 0008):

```bash
P=$(pwd -W)
MSYS_NO_PATHCONV=1 docker run --rm -m 3g --cpus 2 \
  -v "$P/data/sim:/app/data/sim:ro" -v "$P/data/features:/app/data/features:ro" \
  -v "$P/data/stream:/app/data/stream:ro" -v "$P/data/models:/app/data/models:ro" \
  -v "$P/docs/experiments:/app/docs/experiments" -v "$P/streaming:/app/streaming:ro" \
  scam-mule-realtime:0.6.0 python -m streaming.parity --tag dev-2m \
  --run data/sim/dev-seed20261129-2m --features data/features/dev-seed20261129-2m --months 1-2 --whole-table
```

Pass = every payment present once, all 25 features identical, scores within 1e-9, actions identical,
the HTTP sample all matched. Result: `docs/experiments/phase6_parity_<tag>.json`. For the full-size
months 1-3, leave out `--whole-table` (it holds every event in memory) and stop Kafka first
(`$DC stop kafka`) to free memory.

## 6. The load test (official run: on the VM in Phase 10)

The service must answer **50 scored payments a second for 10 minutes with p99 under 100 ms**, measured
by the caller. Only the scoring service, Redis and the load generator run; stop the processor and Kafka,
and close other programs (VS Code, browsers).

**On the PC this is a development check, not the official test.** Three official attempts on the PC
(23-24 Dec 2026) failed because the 2-core PC freezes briefly for Windows' own work (backups, Defender
updates, Windows Update), even with VS Code closed; the service's own p99 stayed under 50 ms
([results](../reviews/phase6_results.md#the-official-load-test-on-the-pc-three-attempts-none-passed)).
Martins decided (24 Dec 2026) that the official pass/fail test runs on the Oracle VM in Phase 10,
inside the VM's memory budget and outside the quiet windows (ADR 0004). On the PC, check first that
File History is off and the CPU is idle (Task Manager), and run it from Git Bash with VS Code closed.

Redis keeps nothing on disk, so after a restart of Redis (or the PC) the full-size live features
must be rebuilt first: steps 2-4 above with `--tag full-m01-03 --db 2` (replay months 1-3 about 12
minutes if the topic is gone, setup, then the processor about 65 minutes).

```bash
DC="docker compose -f docker-compose.yaml -f docker-compose.dev.yaml --profile realtime --profile load"
$DC stop kafka stream
REDIS_DB=2 $DC up -d --wait --no-deps scoring        # the database holding the full-size months 1-3
$DC build loadtest                                   # once: Locust in its own image
$DC run --rm --no-deps stream python -m serving.load.summary \
    --decisions data/stream/full-m01-03/decisions    # picks 5,000 real payments
for shape in target stepup burst; do
  $DC run --rm --no-deps -e LOAD_SHAPE=$shape loadtest
done
```

- Locust runs in its own Linux container and calls the service over the project's network
  (`http://scoring:8000`), like a payment system inside the bank. Running it from Windows measured
  Windows' networking and Locust's scheduling there, not the service.
- `target`: 30 s warm-up, then 10 minutes at 50 a second. **Pass/fail is in `data/stream/load/target.json`
  (`"passed"`).**
- `stepup`: 25 -> 400 a second, 90 s each; `highest_rate_with_p99_under_limit` shows the ceiling.
- `burst`: 50 a second, 30 s at 200 a second, 50 again (no warm-up: its first second is the
  start-up of all callers).
- Each caller has its own random slot in the second, so payments arrive spread out, as real ones
  do. (Locust's own `constant_throughput` kept all callers in step: 50 payments at once, every
  second.) `-e LOAD_RAW=data/stream/load/raw.json` also keeps every request's time.
- Locust and the service share the PC's 2 cores, so the result is a conservative figure.
- Copy the summaries to `docs/experiments/phase6_load_<shape>.json` if they replace the recorded ones.

## 7. The live map (local draft; publishing is Phase 10 and Martins' decision)

The map page (`site/map/`) can follow the stream live: every payment the replay sends, with the
live model's decision, a few seconds after it happens. The page never talks to Kafka or Redis.
They have no idea of a visitor, so a page that could read them would carry their password and anyone
could copy it. Instead a small **feed** service (`mapfeed`, `streaming/mapfeed.py`) reads the two
topics inside the project's network and sends the page only what it draws: time, payer and payee
(as positions on the map, never account numbers), amount, rail, scam or mule flag, and the
action. It is read-only, has no Redis password, and is published on 127.0.0.1 only.

"Live" means the replay sends the run's later months at a chosen speed (60 = one simulated hour
per real minute; a day takes 24 minutes) and the processor scores each payment as it arrives. The
payments were made by the simulator earlier; the scoring is live.

**Once per run** (about 2 minutes; the simulator's setup only, on the PC):

```bash
uv run python -m streaming.mapfeed nodes data/sim/full-seed20261129-24m --on-pc
uv run python -m streaming.mapfeed day data/sim/full-seed20261129-24m \
  --decisions data/stream/full-m01-03/decisions   # the recorded day shown when the feed is off
```

`nodes` writes the map's points to `site/map/data/` (865,278 at full size) and two private lookups
to `data/stream/map/` (account number -> map point; which payments were scams or mule forwards,
from the run's truth tree, which the map has always shown and no model reads). Both folders are
git-ignored. `site/map/data/states-10m.json` is the public us-atlas outline, downloaded once.

**Start** (Redis db 2 must hold the months 1-3 features: section 4; run the load test first, because
this carries db 2 on past month 3):

```bash
uv run python -m streaming.kafka replay data/sim/full-seed20261129-24m --tag full-live \
  --months 4-24 --speed 60 > data/stream/live-replay.log 2>&1 &
# the first time only: --new-topic carries the features on onto the new topic, from its start
$DC run -d --name scam-mule-dev-live --no-deps stream \
  python -m streaming.processor run --tag full-live --db 2 --new-topic
STREAM_TAG=full-live $DC --profile live up -d --wait --no-deps mapfeed
uv run python -m http.server 8765 --bind 127.0.0.1 --directory site
```

Open http://127.0.0.1:8765/map/. The banner says LIVE; `?day` shows the recorded day instead,
and if the feed is not running the page falls back to the recorded day by itself and says so.
`curl -s http://127.0.0.1:18100/health` shows the feed's newest simulated second, payments seen,
decisions joined and viewers. After a restart, run the processor without `--new-topic`; it refuses
to switch topics without it, so the features are never carried on by accident.

**Limits:** Redis grows with the customer-payee pairs it remembers (358 MB after months 1-3): the
80% alert (section 8) fires after several more simulated months on the PC's 1,280 MB cap. Then
stop and rebuild from month 1. The events topic keeps at most 3 GB (about two real days at speed 60).

**Stop:** `$DC stop mapfeed`, `docker stop scam-mule-dev-live`, then stop the replay (`kill %1` in
the same shell, or close it).

## 8. Health and alerts

`GET /health` returns `ok` or `degraded` with: the run, events applied, the stream position, Redis
memory used and its cap, the model version and any alert. It returns HTTP 503 if Redis is down.

| Alert / symptom | Meaning | What to do |
|---|---|---|
| `"alert": "redis memory above 80% of the cap"` | Redis is filling up | Stop the processor; raise the cap (PC only) or use a shorter run. Never switch to an eviction policy: evicted keys would give wrong scores with no error (ADR 0008). |
| Processor stops with `OOM command not allowed` | Redis is full and refused the write (by design) | As above. Nothing was half-written: the batch and its position are saved together, so a restart resumes cleanly. |
| Service exits with `ModelChanged` | A model file differs from the frozen record | Do not edit the record to make it start; restore the frozen file. |
| `422` from `/score` | The payment is on a rail the bank does not act on, or the payer is not a customer | Expected for those payments. |
| Stream container "unhealthy" | No heartbeat for 5 minutes | Look at `$DC logs stream`. |

## 9. Stop

```bash
$DC stop stream scoring
$DC down          # stops everything; Redis and Kafka data are kept in their volumes
```

Topics and Redis databases are not deleted by these commands. Deleting a topic or a database is a
"hard to undo" step: Martins decides.

**Memory on the PC:** Kafka up to 1.5 GB, Redis 1.28 GB cap on the PC (384 MB on the VM, ADR 0004),
scoring 1 GB, stream 512 MB. The 1.28 GB Redis cap is only for the full-size months 1-3 check on the PC.
