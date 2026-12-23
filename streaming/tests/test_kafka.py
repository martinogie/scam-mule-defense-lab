"""Phase 6 step 1: the event format, the replayer and the read-back check (without a broker)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from streaming.events import (
    FIELDS,
    SCHEMA_VERSION,
    Event,
    Fingerprint,
    decode,
    encode,
    month_range,
    read_events,
)
from streaming.kafka import Pacer, decisions_topic, events_topic, read_back, replay


def write_run(root: Path) -> list[Event]:
    events: list[Event] = []
    for m, day in ((1, "2025-01-01"), (1, "2025-01-02"), (2, "2025-02-01")):
        rows = [
            Event(
                len(events) + k,
                100 * (len(events) + k),
                0,
                1,
                2,
                500,
                4,
                -1,
                -1,
                -1,
                -1,
                0,
                1,
                3,
                0,
            )
            for k in range(3)
        ]
        events += rows
        folder = root / "bank" / "events" / f"month={m:02d}"
        folder.mkdir(parents=True, exist_ok=True)
        cols = list(zip(*rows, strict=True))
        pq.write_table(
            pa.table({f: list(c) for f, c in zip(FIELDS, cols, strict=True)}),
            folder / f"{day}.parquet",
        )
    return events


def test_encode_decode_round_trip() -> None:
    e = Event(1, 2, 0, -5, 9_000_000_000_000_000_000, 100, 4, -1, -1, -1, -1, 1, 0, 12, 1)
    assert decode(encode(e)) == e
    assert encode(e).startswith(b"[1,2,0")


def test_month_range() -> None:
    assert list(month_range("1-3")) == [1, 2, 3]
    assert list(month_range("2")) == [2]


def test_fingerprint_depends_on_order() -> None:
    a, b = Fingerprint(), Fingerprint()
    for x in (b"1", b"2"):
        a.add(x)
    for x in (b"2", b"1"):
        b.add(x)
    assert a.count == b.count == 2
    assert a.hexdigest() != b.hexdigest()


class FakeProducer:
    def __init__(self, full_once: bool = True) -> None:
        self.sent: list[tuple[str, bytes, dict[str, bytes]]] = []
        self.full_once = full_once

    def produce(self, topic: str, payload: bytes, headers: dict[str, bytes]) -> None:
        if self.full_once:
            self.full_once = False
            raise BufferError
        self.sent.append((topic, payload, headers))

    def poll(self, timeout: float) -> int:
        return 0

    def flush(self, timeout: float) -> int:
        return 0


def test_replay_sends_every_event_in_order(tmp_path: Path) -> None:
    events = write_run(tmp_path)
    assert list(read_events(tmp_path, range(1, 3))) == events
    producer = FakeProducer()
    sent = replay(tmp_path, range(1, 2), producer, "t", Pacer(0))
    assert sent["events"] == 6
    assert sent["months"] == [1]
    assert [decode(p) for _, p, _ in producer.sent] == events[:6]
    assert all(h == {"schema": SCHEMA_VERSION} for _, _, h in producer.sent)
    fp = Fingerprint()
    for _, p, _ in producer.sent:
        fp.add(p)
    assert sent["fingerprint"] == fp.hexdigest()


def test_pacer_holds_events_to_the_chosen_speed() -> None:
    now = [0.0]
    slept: list[float] = []
    pacer = Pacer(10.0, clock=lambda: now[0], sleep=slept.append)
    pacer.wait(1_000)
    pacer.wait(1_050)  # 50 simulated seconds at 10x = 5 real seconds
    assert slept == [5.0]
    Pacer(0).wait(5)  # as fast as possible: never waits


class Msg:
    def __init__(self, payload: bytes) -> None:
        self.payload = payload

    def error(self) -> None:
        return None

    def value(self) -> bytes:
        return self.payload


class FakeConsumer:
    def __init__(self, payloads: list[bytes]) -> None:
        self.batches = [[Msg(p) for p in payloads[:4]], [Msg(p) for p in payloads[4:]]]

    def assign(self, parts: Any) -> None:
        self.parts = parts

    def consume(self, n: int, timeout: float) -> list[Msg]:
        return self.batches.pop(0) if self.batches else []


def test_read_back_counts_and_fingerprints(tmp_path: Path) -> None:
    events = write_run(tmp_path)
    payloads = [encode(e) for e in events]
    got = read_back(FakeConsumer(payloads), "t", idle_s=0.05)
    fp = Fingerprint()
    for p in payloads:
        fp.add(p)
    assert got["events"] == len(events)
    assert got["fingerprint"] == fp.hexdigest()
    assert got["event_ids_increasing"] is True
    backwards = read_back(FakeConsumer(payloads[::-1]), "t", idle_s=0.05)
    assert backwards["event_ids_increasing"] is False


@pytest.mark.parametrize("tag", ["dev-2m", "full-m01-03"])
def test_topic_names(tag: str) -> None:
    assert events_topic(tag).endswith(f".bank-events.{tag}")
    assert decisions_topic(tag).endswith(f".decisions.{tag}")
