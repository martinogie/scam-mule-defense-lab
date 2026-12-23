"""The stream processor (Phase 6 steps 2 and 4): reads every bank event from Kafka in order, keeps
the live features in Redis, scores each scored payment and publishes the decision.

    # once per run: load the bank's own records into an empty Redis database
    python -m streaming.processor setup --features data/features/dev-seed20261129-2m --db 1
    # then follow the event topic (in the stream container; see docker-compose.yaml)
    python -m streaming.processor run --tag dev-2m --db 1 --until-end --record

How it stays exact and safe:
- **Batches end between seconds,** never inside one: every payment at a second must be scored
  before any of them is remembered, so a second is never split across two batches.
- **Exactly once:** each batch's Redis changes and "the last event applied" are written in one
  transaction. A restart continues after that event, so nothing is counted twice or skipped.
- **Memory:** after each batch it reads Redis's memory use. At 80% of the cap it warns (log line,
  and `alert` in the run's Redis record, which /health reports). Redis itself refuses writes
  when full (noeviction, ADR 0008); the processor then stops with that error, loudly.
- **The HTTP sample** (live-vs-offline check, `--http-every N`): every Nth payment on a rail the
  bank acts on is also sent to the scoring service at the moment it is scored. A batch is
  started at that payment's second, so Redis holds exactly the memory the payment should see.
"""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from features.definitions import NAMES
from scamsim.bank import FINAL_RAILS
from serving.scoring import Decision, Scorer
from streaming.events import SCHEMA_VERSION, Event, decode
from streaming.state import META, Batch, Reference, is_scored, load_reference

STREAM_DIR = Path("data/stream")
BATCH = 5_000
WARN_SHARE = 0.80
RECORD_EVERY = 20_000  # rows held before writing: keeps the processor well inside its 512 MB cap
HEARTBEAT = Path("/tmp/stream-heartbeat")  # noqa: S108 - read by the container health check
_FINAL = frozenset(FINAL_RAILS)


def redis_client(db: int) -> Any:  # pragma: no cover - needs Redis
    import redis

    return redis.Redis(
        host=os.environ.get("REDIS_HOST", "redis"),
        port=int(os.environ.get("REDIS_PORT", "6379")),
        password=os.environ.get("REDIS_PASSWORD"),
        db=db,
    )


# --- cutting the stream into batches --------------------------------------------------------------


def take(events: Sequence[Event], size: int, final: bool) -> int:
    """How many of the waiting events form the next batch: about `size`, ending between two
    seconds. The newest second is held back (more events at it may still be on the way) unless
    the stream has gone quiet (`final`)."""
    n = min(size, len(events))
    while 0 < n < len(events) and events[n].ts == events[n - 1].ts:
        n += 1
    if n < len(events) or final:
        return n
    while n > 0 and events[n - 1].ts == events[-1].ts:
        n -= 1
    return n


def split_at_sample(events: Sequence[Event], sampled: Callable[[Event], bool]) -> int:
    """Cut the batch just before the second of the first sampled payment that is not already in
    the batch's first second, so each sampled payment sees Redis exactly as it should."""
    first_ts = events[0].ts if events else None
    for k, e in enumerate(events):
        if e.ts != first_ts and sampled(e):
            g = k
            while g > 0 and events[g - 1].ts == e.ts:
                g -= 1
            return g
    return len(events)


# --- the work -------------------------------------------------------------------------------------


@dataclass
class Recorder:
    """Writes every decision with its features to Parquet, for the live-vs-offline check."""

    folder: Path | None
    rows: list[list[Any]] = field(default_factory=list)
    part: int = 0

    def add(self, e: Event, x: list[float], d: Decision) -> None:
        if self.folder is not None:
            self.rows.append(
                [
                    e.event_id,
                    e.ts,
                    e.account,
                    e.counterparty,
                    e.amount_cents,
                    *x,
                    d.probability,
                    d.action,
                ]
            )
            if len(self.rows) >= RECORD_EVERY:
                self.flush()

    def flush(self) -> None:
        if self.folder is None or not self.rows:
            return
        cols = list(zip(*self.rows, strict=True))
        names = ["event_id", "ts", "payer", "payee", "amount_cents", *NAMES, "p", "action"]
        self.folder.mkdir(parents=True, exist_ok=True)
        pq.write_table(
            pa.table({n: pa.array(c) for n, c in zip(names, cols, strict=True)}),
            self.folder / f"part-{self.part:05d}.parquet",
            compression="zstd",
        )
        self.part += 1
        self.rows = []


def session(e: Event) -> list[float]:
    return [float(e.on_call), float(e.remote_access), float(e.confirm_s), float(e.pasted)]


def payment_request(e: Event) -> dict[str, Any]:
    """The scoring service's input for one payment (what a payment system would send)."""
    return {
        "payment_id": e.event_id,
        "ts": e.ts,
        "payer": e.account,
        "payee": e.counterparty,
        "amount_cents": e.amount_cents,
        "rail": e.rail,
        "on_call": e.on_call,
        "remote_access": e.remote_access,
        "confirm_s": e.confirm_s,
        "pasted": e.pasted,
    }


def call_service(url: str, e: Event) -> dict[str, Any]:  # pragma: no cover - needs the service
    req = urllib.request.Request(  # noqa: S310 - our own service, always http
        f"{url}/score?features=true",
        data=json.dumps(payment_request(e)).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310 - as above
        result: dict[str, Any] = json.loads(resp.read())
        return result


@dataclass
class Processor:
    r: Any
    ref: Reference
    scorer: Scorer
    publish: Callable[[bytes], None] | None = None
    recorder: Recorder = field(default_factory=lambda: Recorder(None))
    http: Callable[[Event], dict[str, Any]] | None = None
    http_every: int = 0
    stats: dict[str, Any] = field(
        default_factory=lambda: {
            "events": 0,
            "scored": 0,
            "acted_on": 0,
            "batches": 0,
            "seconds_in_batches": 0.0,
            "actions": {},
            "http_sample": {"checked": 0, "matched": 0, "mismatches": []},
            "memory": {"peak_used_mb": 0.0, "max_mb": 0.0, "warned": False},
        }
    )
    _final_seen: int = 0
    _sampled: set[int] = field(default_factory=set)

    def is_sample(self, e: Event) -> bool:
        """Every `http_every`th scored payment on a rail the bank acts on (decided once each)."""
        if not self.http_every or not is_scored(e, self.ref.opened) or e.rail not in _FINAL:
            return False
        if e.event_id in self._sampled:
            return True
        self._final_seen += 1
        if self._final_seen % self.http_every == 0:
            self._sampled.add(e.event_id)
            return True
        return False

    def handle(self, events: Sequence[Event], offset: int) -> None:
        """One batch: (sampled payments to the service first), features, scores, decisions,
        then all changes and `offset` to Redis in one transaction."""
        started = time.perf_counter()
        answers: dict[int, dict[str, Any]] = {}
        if self.http is not None:
            first = events[0].ts
            for e in events:
                if e.ts != first:
                    break
                if e.event_id in self._sampled:
                    answers[e.event_id] = self.http(e)
        batch = Batch(self.r, self.ref, events)
        scored = batch.run()
        if scored:
            x = np.array([row + session(e) for e, row in scored], np.float64)
            cents = np.array([e.amount_cents for e, _ in scored], np.int64)
            rails = np.array([e.rail for e, _ in scored], np.int64)
            decisions = self.scorer.decide(x, cents, rails, reasons_for="actions")
            for (e, _), xi, d in zip(scored, x.tolist(), decisions, strict=True):
                self.recorder.add(e, xi, d)
                self._count(d)
                if self.publish is not None:
                    self.publish(self._message(e, d))
                if e.event_id in answers:
                    self._compare(e, xi, d, answers[e.event_id])
        batch.write(offset, len(events))
        self.stats["events"] += len(events)
        self.stats["batches"] += 1
        self.stats["seconds_in_batches"] += time.perf_counter() - started
        self._check_memory()

    def _message(self, e: Event, d: Decision) -> bytes:
        return json.dumps(
            {
                "payment_id": e.event_id,
                "ts": e.ts,
                "probability": d.probability,
                "action": d.action,
                "reasons": d.reasons,
                "model_version": self.scorer.version,
            },
            separators=(",", ":"),
        ).encode()

    def _count(self, d: Decision) -> None:
        self.stats["scored"] += 1
        self.stats["acted_on"] += int(d.acted_on)
        acts = self.stats["actions"]
        acts[d.action] = acts.get(d.action, 0) + 1

    def _compare(self, e: Event, x: list[float], d: Decision, got: dict[str, Any]) -> None:
        s = self.stats["http_sample"]
        s["checked"] += 1
        same = (
            got["features"] == dict(zip(NAMES, x, strict=True))
            and got["probability"] == d.probability
            and got["action"] == d.action
            and got["model_version"] == self.scorer.version
        )
        if same:
            s["matched"] += 1
        elif len(s["mismatches"]) < 20:
            s["mismatches"].append(
                {"payment_id": e.event_id, "service": got, "stream": d.probability}
            )

    def _check_memory(self) -> None:
        info = self.r.info("memory")
        used, cap = float(info["used_memory"]), float(info.get("maxmemory") or 0)
        m = self.stats["memory"]
        m["peak_used_mb"] = max(m["peak_used_mb"], used / 2**20)
        m["max_mb"] = cap / 2**20
        if cap and used >= WARN_SHARE * cap:
            if not m["warned"]:
                print(
                    f"WARNING: Redis uses {used / 2**20:.0f} MB of its {cap / 2**20:.0f} MB cap"
                    f" ({used / cap:.0%}); at 100% it refuses writes and the stream stops",
                    flush=True,
                )
                m["warned"] = True
            self.r.hset(META, "alert", f"Redis memory {used / cap:.0%} of cap")
        elif m["warned"]:
            m["warned"] = False
            self.r.hdel(META, "alert")


def start_offset_for(r: Any, topic: str, new_topic: bool = False) -> int:
    """Where in `topic` to carry on. The features in Redis were built from one stream; carrying on
    onto another topic (the live map replays the later months on their own topic) happens only on
    purpose, with `new_topic`: that topic is read from its start and every feature is kept."""
    raw = r.hget(META, "topic")
    stored = raw.decode() if isinstance(raw, bytes) else raw
    if new_topic:
        if stored == topic:
            raise SystemExit(f"Redis already follows {topic}; drop --new-topic to carry on")
        r.hset(META, mapping={"topic": topic, "offset": -1})
        return 0
    if stored is None:  # state from before topics were recorded: it belongs to this one
        r.hset(META, "topic", topic)
    elif stored != topic:
        raise SystemExit(
            f"Redis holds the features of {stored}; to carry them on onto {topic} use --new-topic"
        )
    return int(r.hget(META, "offset")) + 1


def follow(
    proc: Processor,
    poll: Callable[[], list[tuple[int, Event]]],
    until_end: Callable[[], bool],
    report: Callable[[str], None] = print,
    idle_rounds: int = 3,
) -> None:
    """Read messages, cut them into batches between seconds, handle each. Stops when the topic
    has been read to its end (if `until_end` says so) after `idle_rounds` empty polls."""
    waiting: list[tuple[int, Event]] = []
    idle = 0
    last_report = time.monotonic()
    while True:
        got = poll()
        waiting += got
        idle = 0 if got else idle + 1
        final = idle >= idle_rounds
        while waiting:
            events = [e for _, e in waiting]
            n = take(events, BATCH, final)
            if n == 0:
                break
            if proc.http is not None:
                n = split_at_sample(events[:n], proc.is_sample) or n
            proc.handle(events[:n], waiting[n - 1][0])
            waiting = waiting[n:]
            if time.monotonic() - last_report > 30:
                last_report = time.monotonic()
                s = proc.stats
                rate = s["events"] / max(s["seconds_in_batches"], 1e-9)
                report(
                    f"{s['events']:,} events, {s['scored']:,} scored ({rate:,.0f} events/s),"
                    f" simulated day {events[n - 1].ts // 86_400},"
                    f" Redis {s['memory']['peak_used_mb']:.0f} MB"
                )
            if HEARTBEAT.parent.exists():
                HEARTBEAT.touch(exist_ok=True)
        if final and not waiting and until_end():
            return


def main(argv: list[str] | None = None) -> int:  # pragma: no cover - needs Kafka and Redis
    from confluent_kafka import Consumer, Producer, TopicPartition

    from streaming.kafka import consumer_config, decisions_topic, events_topic, producer_config

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("setup", help="load the bank's own records into an empty Redis database")
    st.add_argument("--features", type=Path, required=True)
    st.add_argument("--db", type=int, required=True)
    rn = sub.add_parser("run", help="follow the event topic")
    rn.add_argument("--tag", required=True)
    rn.add_argument("--db", type=int, required=True)
    rn.add_argument("--until-end", action="store_true", help="stop at the end of the topic")
    rn.add_argument("--record", action="store_true", help="write every decision to Parquet")
    rn.add_argument(
        "--new-topic",
        action="store_true",
        help="carry the features on onto this run's topic from its start (the live map)",
    )
    rn.add_argument("--http-every", type=int, default=0)
    rn.add_argument("--service", default=os.environ.get("SCORING_URL", "http://scoring:8000"))
    args = parser.parse_args(argv)
    r = redis_client(args.db)
    if args.cmd == "setup":
        from scamsim.config import load_config

        acc = pq.read_table(args.features / "bank" / "accounts.parquet")
        pay = pq.read_table(args.features / "bank" / "payees.parquet")
        manifest = json.loads((args.features / "manifest.json").read_text(encoding="utf-8"))
        opened = dict(zip(acc["account"].to_pylist(), acc["opened_day"].to_pylist(), strict=True))
        preset = zip(pay["payer"].to_pylist(), pay["payee"].to_pylist(), strict=True)
        start = load_config(manifest["config"]["name"]).start_date
        load_reference(r, opened, preset, args.features.name, start)
        print(
            f"loaded {len(opened):,} accounts and {pay.num_rows:,} payees into Redis db {args.db}"
        )
        return 0

    ref = Reference.read(r)
    out = STREAM_DIR / args.tag
    # Small buffers: the processor's container is capped at 512 MB (ADR 0004).
    producer = Producer({**producer_config(), "queue.buffering.max.kbytes": 32_768})
    topic_out = decisions_topic(args.tag)

    def publish(payload: bytes) -> None:
        while True:
            try:
                producer.produce(topic_out, payload)
                producer.poll(0)
                return
            except BufferError:
                producer.poll(0.5)

    proc = Processor(
        r,
        ref,
        Scorer(),
        publish=publish,
        recorder=Recorder(out / "decisions" if args.record else None),
        http=(lambda e: call_service(args.service, e)) if args.http_every else None,
        http_every=args.http_every,
    )
    start_offset = start_offset_for(r, events_topic(args.tag), args.new_topic)
    consumer = Consumer(
        {
            **consumer_config(f"processor-{args.tag}"),
            "fetch.max.bytes": 8_388_608,
            "queued.max.messages.kbytes": 16_384,
        }
    )
    tp = TopicPartition(events_topic(args.tag), 0, start_offset)
    consumer.assign([tp])
    print(f"following {tp.topic} from offset {start_offset} (Redis db {args.db}, {ref.run})")
    begun = time.monotonic()

    def poll() -> list[tuple[int, Event]]:
        msgs = consumer.consume(10_000, timeout=1.0)
        out_: list[tuple[int, Event]] = []
        for m in msgs:
            if m.error():
                raise RuntimeError(str(m.error()))
            headers = dict(m.headers() or [])
            if headers.get("schema") != SCHEMA_VERSION:
                raise RuntimeError(f"unknown event schema {headers.get('schema')!r}")
            offset, value = m.offset(), m.value()
            if offset is None or value is None:
                raise RuntimeError("a Kafka message without an offset or a value")
            out_.append((offset, decode(value)))
        return out_

    def at_end() -> bool:
        _, high = consumer.get_watermark_offsets(tp, timeout=10)
        done: bool = int(r.hget(META, "offset")) + 1 >= high
        return done

    try:
        follow(proc, poll, at_end if args.until_end else (lambda: False))
    finally:
        proc.recorder.flush()
        producer.flush(60)
        consumer.close()
        s = proc.stats
        s["wall_seconds"] = round(time.monotonic() - begun, 1)
        s["events_per_second"] = round(s["events"] / max(s["seconds_in_batches"], 1e-9))
        s["model_version"] = proc.scorer.version
        s["redis_db"] = args.db
        out.mkdir(parents=True, exist_ok=True)
        (out / "processor.json").write_text(json.dumps(s, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({k: v for k, v in s.items() if k != "http_sample"}, indent=2))
        print(
            f"HTTP sample: {s['http_sample']['matched']:,}"
            f" of {s['http_sample']['checked']:,} matched"
        )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
