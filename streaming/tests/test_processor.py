"""Phase 6 steps 2 and 4: the processor cuts the stream between seconds, writes every decision,
checks a sample against the service, and warns before Redis is full."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq
import pytest

from features.definitions import NAMES
from scamsim.events import EventType, Rail
from serving.scoring import Scorer
from streaming import processor as proc_mod
from streaming.events import Event
from streaming.processor import Processor, Recorder, follow, payment_request, split_at_sample, take
from streaming.state import META, Reference, features_now, load_reference
from streaming.tests.fake_redis import FakeRedis

PAY, LOGIN = int(EventType.PAYMENT), int(EventType.LOGIN)


def ev(
    i: int, ts: int, kind: int = PAY, a: int = 1, b: int = 2, rail: int = int(Rail.WIRE)
) -> Event:
    return Event(i, ts, kind, a, b, 10_000 + i, rail, -1, -1, -1, -1, -1, -1, -1, -1)


def test_take_never_splits_a_second() -> None:
    events = [ev(i, ts) for i, ts in enumerate([1, 1, 2, 2, 2, 3, 4, 4])]
    assert take(events, 3, final=False) == 5  # extends to the end of second 2
    assert take(events, 100, final=False) == 6  # holds back the newest second (4)
    assert take(events, 100, final=True) == 8
    assert take([ev(0, 5), ev(1, 5)], 100, final=False) == 0


def test_split_at_sample_starts_a_batch_at_the_sampled_second() -> None:
    events = [ev(i, ts) for i, ts in enumerate([1, 1, 2, 3, 3, 3, 4])]
    assert split_at_sample(events, lambda e: e.event_id == 4) == 3
    assert split_at_sample(events, lambda e: e.event_id == 1) == 7  # already in the first second
    assert split_at_sample(events, lambda e: False) == 7


@pytest.fixture
def setup(frozen: tuple[Path, Path]) -> tuple[FakeRedis, Reference, Scorer]:
    r = FakeRedis()
    load_reference(r, {1: 0, 3: 0}, [], "t", date(2025, 1, 1))
    r.maxmemory, r.used_memory = 100, 10
    return r, Reference.read(r), Scorer(*frozen)


def stream_of(n: int = 400) -> list[Event]:
    out = []
    for i in range(n):
        if i % 10 == 0:
            out.append(ev(i, 100 + i, LOGIN, a=1)._replace(device=i % 30))
        else:
            rail = int(Rail.ACH) if i % 3 == 0 else int(Rail.WIRE)
            out.append(ev(i, 100 + i // 2, a=1 + 2 * (i % 2), b=50 + i % 7, rail=rail))
    return out


def test_follow_handles_everything_and_records_decisions(
    setup: tuple[FakeRedis, Reference, Scorer], tmp_path: Path
) -> None:
    r, ref, scorer = setup
    events = stream_of()
    sent: list[bytes] = []
    proc = Processor(r, ref, scorer, publish=sent.append, recorder=Recorder(tmp_path / "d"))
    chunks: Iterator[list[tuple[int, Event]]] = iter(
        [list(enumerate(events[:150])), list(enumerate(events))[150:]]
    )
    reports: list[str] = []
    follow(proc, lambda: next(chunks, []), lambda: True, reports.append)
    proc.recorder.flush()
    scored = [e for e in events if e.event_type == PAY]
    assert proc.stats["events"] == len(events)
    assert proc.stats["scored"] == len(scored)
    assert int(r.hget(META, "offset") or b"-2") == len(events) - 1
    assert len(sent) == len(scored)
    msg = json.loads(sent[0])
    assert set(msg) == {"payment_id", "ts", "probability", "action", "reasons", "model_version"}
    table = pq.read_table(next((tmp_path / "d").glob("*.parquet")))
    assert table.num_rows == len(scored)
    assert table.column_names == [
        "event_id",
        "ts",
        "payer",
        "payee",
        "amount_cents",
        *NAMES,
        "p",
        "action",
    ]
    assert sum(proc.stats["actions"].values()) == len(scored)


def test_http_sample_sees_exactly_the_stream_features(
    setup: tuple[FakeRedis, Reference, Scorer],
) -> None:
    """The stand-in service reads Redis when called, as the real one does: it only matches the
    stream if the batch was cut so Redis held exactly the memory the payment should see."""
    r, ref, scorer = setup

    def service(e: Event) -> dict[str, Any]:
        row = features_now(r, ref, e)
        x = np.array([[*row, -1, -1, -1, -1]], np.float64)
        d = scorer.decide(x, np.array([e.amount_cents]), np.array([e.rail]))[0]
        return {
            "features": dict(zip(NAMES, x[0].tolist(), strict=True)),
            "probability": d.probability,
            "action": d.action,
            "model_version": scorer.version,
        }

    proc = Processor(r, ref, scorer, http=service, http_every=5)
    events = stream_of()
    chunks = iter([list(enumerate(events))])
    follow(proc, lambda: next(chunks, []), lambda: True)
    s = proc.stats["http_sample"]
    assert s["checked"] > 10
    assert s["matched"] == s["checked"], s["mismatches"][:2]


def test_a_mismatch_is_recorded(setup: tuple[FakeRedis, Reference, Scorer]) -> None:
    r, ref, scorer = setup

    def wrong(e: Event) -> dict[str, Any]:
        return {"features": {}, "probability": -1.0, "action": "x", "model_version": "?"}

    proc = Processor(r, ref, scorer, http=wrong, http_every=2)
    chunks = iter([list(enumerate(stream_of(60)))])
    follow(proc, lambda: next(chunks, []), lambda: True)
    s = proc.stats["http_sample"]
    assert s["checked"] > 0
    assert s["matched"] == 0
    assert s["mismatches"]


def test_memory_warning_near_the_cap(
    setup: tuple[FakeRedis, Reference, Scorer], capsys: pytest.CaptureFixture[str]
) -> None:
    r, ref, scorer = setup
    proc = Processor(r, ref, scorer)
    r.used_memory = 85
    proc.handle([ev(0, 100)], 0)
    assert "WARNING: Redis uses" in capsys.readouterr().out
    assert r.hget(META, "alert") is not None
    r.used_memory = 20
    proc.handle([ev(1, 101)], 1)
    assert r.hget(META, "alert") is None


def test_payment_request_carries_what_the_service_needs() -> None:
    body = payment_request(ev(5, 9))
    assert body["payment_id"] == 5
    assert body["rail"] == int(Rail.WIRE)
    assert "device" not in body


def test_heartbeat_is_touched(
    setup: tuple[FakeRedis, Reference, Scorer], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    beat = tmp_path / "beat"
    monkeypatch.setattr(proc_mod, "HEARTBEAT", beat)
    r, ref, scorer = setup
    chunks = iter([list(enumerate(stream_of(20)))])
    follow(Processor(r, ref, scorer), lambda: next(chunks, []), lambda: True)
    assert beat.exists()


def test_carrying_on_onto_another_topic_happens_only_on_purpose() -> None:
    r = FakeRedis()
    r.hset(META, mapping={"offset": 41})
    assert proc_mod.start_offset_for(r, "dev.bank-events.a") == 42  # old state: adopts the topic
    assert proc_mod.start_offset_for(r, "dev.bank-events.a") == 42
    with pytest.raises(SystemExit, match="--new-topic"):
        proc_mod.start_offset_for(r, "dev.bank-events.live")
    assert proc_mod.start_offset_for(r, "dev.bank-events.live", new_topic=True) == 0
    assert r.hget(META, "offset") == b"-1"
    with pytest.raises(SystemExit, match="drop --new-topic"):
        proc_mod.start_offset_for(r, "dev.bank-events.live", new_topic=True)
    r.hset(META, "offset", 9)
    assert proc_mod.start_offset_for(r, "dev.bank-events.live") == 10
