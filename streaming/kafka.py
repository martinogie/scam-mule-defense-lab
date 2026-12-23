"""Kafka plumbing for the real-time path (Phase 6 step 1): topic names, topic set-up, the replayer
and the read-back check.

    uv run python -m streaming.kafka replay data/sim/dev-seed20261129-2m --tag dev-2m
    uv run python -m streaming.kafka readback --tag dev-2m

**One partition per topic, on purpose.** The live features mix accounts ("how many different
people have paid this payee", "has anyone reported this payee"), so every event must be applied in
exactly the order it happened. One partition is the only way Kafka promises one order for the
whole topic. At this bank's volume (about 6 scored payments a second in the busiest simulated
hour) one partition is plenty. ADR 0008 says what a real bank would change to scale.

**Topics are named, never created by accident** (Kafka's auto-create is off, Phase 0):
`<env>.bank-events.<tag>` carries one replayed run, `<env>.decisions.<tag>` the scores and
actions for it. A tag per replay keeps runs apart without deleting anything; Kafka itself
drops old events after the retention time.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from streaming.events import (
    SCHEMA_VERSION,
    Event,
    Fingerprint,
    day_files,
    encode,
    month_range,
    read_events,
)

BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "127.0.0.1:19092")
ENV = os.environ.get("SCAM_ENV", "dev")
STREAM_DIR = Path("data/stream")
# Room for three full-size months (about 32 million events, roughly 2 GB compressed) with margin.
# The broker-wide default (1 GB) would silently drop the oldest events of a long replay before
# the processor had read them.
RETENTION_BYTES = 3 * 1024**3
RETENTION_MS = 14 * 24 * 3600 * 1000


def client_config(bootstrap: str = BOOTSTRAP) -> dict[str, Any]:
    """IPv4 only: on Windows "localhost" can mean the IPv6 address first, and the PC's Kafka is
    published on 127.0.0.1 only (Phase 0: nothing reachable from the network)."""
    return {"bootstrap.servers": bootstrap, "broker.address.family": "v4"}


def events_topic(tag: str) -> str:
    return f"{ENV}.bank-events.{tag}"


def decisions_topic(tag: str) -> str:
    return f"{ENV}.decisions.{tag}"


def ensure_topics(tag: str, bootstrap: str = BOOTSTRAP) -> None:  # pragma: no cover - needs Kafka
    """Create the run's two topics (one partition each) if they don't exist yet."""
    from confluent_kafka import admin as kafka_admin

    AdminClient = kafka_admin.AdminClient
    NewTopic = kafka_admin.NewTopic  # type: ignore[attr-defined]  # not re-exported in the stubs

    admin = AdminClient(client_config(bootstrap))
    have = set(admin.list_topics(timeout=10).topics)
    config = {"retention.bytes": str(RETENTION_BYTES), "retention.ms": str(RETENTION_MS)}
    new = [
        NewTopic(name, num_partitions=1, replication_factor=1, config=config)
        for name in (events_topic(tag), decisions_topic(tag))
        if name not in have
    ]
    for name, future in admin.create_topics(new).items() if new else []:
        future.result()
        print(f"created topic {name}")


@dataclass
class Pacer:
    """Holds events back to a chosen speed: `speed` simulated seconds per real second
    (0 = as fast as possible, for checks; 60 = one simulated minute a second, for the demo)."""

    speed: float
    clock: Any = time.monotonic
    sleep: Any = time.sleep
    _start: tuple[float, int] | None = None

    def wait(self, ts: int) -> None:
        if self.speed <= 0:
            return
        if self._start is None:
            self._start = (self.clock(), ts)
            return
        due = self._start[0] + (ts - self._start[1]) / self.speed
        delay = due - self.clock()
        if delay > 0:
            self.sleep(delay)


def replay(
    run: Path, months: range, producer: Any, topic: str, pacer: Pacer, report_every: int = 1_000_000
) -> dict[str, Any]:
    """Send the run's events to `topic` in time order; return what was sent (count, fingerprint)."""
    fp = Fingerprint()
    started = time.monotonic()
    first_ts = last_ts = None
    for event in read_events(run, months):
        pacer.wait(event.ts)
        payload = encode(event)
        while True:
            try:
                producer.produce(topic, payload, headers={"schema": SCHEMA_VERSION})
                break
            except BufferError:  # the local send buffer is full: let it drain, then retry
                producer.poll(0.5)
        producer.poll(0)
        fp.add(payload)
        first_ts = event.ts if first_ts is None else first_ts
        last_ts = event.ts
        if fp.count % report_every == 0:
            rate = fp.count / max(time.monotonic() - started, 1e-9)
            print(f"{fp.count:,} events sent ({rate:,.0f} a second)", flush=True)
    left = producer.flush(120)
    if left:
        raise RuntimeError(f"{left} events were not confirmed by Kafka")
    return {
        "run": run.name,
        "months": sorted({int(f.parent.name.split("=")[1]) for f in day_files(run, months)}),
        "topic": topic,
        "events": fp.count,
        "fingerprint": fp.hexdigest(),
        "first_ts": first_ts,
        "last_ts": last_ts,
        "seconds": round(time.monotonic() - started, 1),
    }


def read_back(consumer: Any, topic: str, idle_s: float = 10.0) -> dict[str, Any]:
    """Read the whole topic from the start: count, fingerprint, and the order of event ids."""
    from confluent_kafka import TopicPartition

    consumer.assign([TopicPartition(topic, 0, 0)])
    fp = Fingerprint()
    last_id = -1
    in_order = True
    last_seen = time.monotonic()
    started = last_seen
    while time.monotonic() - last_seen < idle_s:
        batch = consumer.consume(10_000, timeout=1.0)
        if not batch:
            continue
        last_seen = time.monotonic()
        for msg in batch:
            if msg.error():
                raise RuntimeError(str(msg.error()))
            payload = msg.value()
            fp.add(payload)
            event_id = Event(*json.loads(payload)).event_id
            in_order = in_order and event_id > last_id
            last_id = event_id
    return {
        "topic": topic,
        "events": fp.count,
        "fingerprint": fp.hexdigest(),
        "event_ids_increasing": in_order,
        "seconds": round(last_seen - started, 1),
    }


def producer_config(bootstrap: str = BOOTSTRAP) -> dict[str, Any]:
    """Safe and quick: Kafka confirms every message (acks=all), retries can't duplicate or reorder
    (idempotence), and messages are sent in compressed batches."""
    return {
        **client_config(bootstrap),
        "acks": "all",
        "enable.idempotence": True,
        "compression.type": "lz4",
        "linger.ms": 50,
        "batch.size": 1_000_000,
        "queue.buffering.max.kbytes": 262_144,
    }


def consumer_config(group: str, bootstrap: str = BOOTSTRAP) -> dict[str, Any]:
    """Offsets are kept by the reader itself (in Redis, with the features), not by Kafka."""
    return {
        **client_config(bootstrap),
        "group.id": group,
        "enable.auto.commit": False,
        "auto.offset.reset": "earliest",
        "fetch.max.bytes": 52_428_800,
    }


def main(argv: list[str] | None = None) -> int:  # pragma: no cover - needs Kafka
    from confluent_kafka import Consumer, Producer

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    rp = sub.add_parser("replay", help="send a run's events to Kafka")
    rp.add_argument("run", type=Path)
    rp.add_argument("--tag", required=True, help="names the topics, e.g. dev-2m")
    rp.add_argument("--months", default="1-99", help='e.g. "1-3"')
    rp.add_argument("--speed", type=float, default=0.0, help="simulated seconds per real second")
    rb = sub.add_parser("readback", help="read a replayed topic back and compare")
    rb.add_argument("--tag", required=True)
    args = parser.parse_args(argv)
    out = STREAM_DIR / args.tag
    out.mkdir(parents=True, exist_ok=True)
    if args.cmd == "replay":
        ensure_topics(args.tag)
        sent = replay(
            args.run,
            month_range(args.months),
            Producer(producer_config()),
            events_topic(args.tag),
            Pacer(args.speed),
        )
        (out / "replay.json").write_text(json.dumps(sent, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(sent, indent=2))
        return 0
    sent = json.loads((out / "replay.json").read_text(encoding="utf-8"))
    consumer = Consumer(consumer_config(f"readback-{args.tag}-{time.time_ns()}"))
    got = read_back(consumer, events_topic(args.tag))
    consumer.close()
    got["matches_replay"] = (got["events"], got["fingerprint"]) == (
        sent["events"],
        sent["fingerprint"],
    )
    (out / "readback.json").write_text(json.dumps(got, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(got, indent=2))
    return 0 if got["matches_replay"] and got["event_ids_increasing"] else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
