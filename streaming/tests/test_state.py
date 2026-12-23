"""Phase 6 step 2: the Redis version of the live features gives exactly the numbers of the code
that built the training data (features/online.py), however the stream is cut into batches."""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from typing import Any

import numpy as np
import pytest

import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
from features.build import FeatureSink, bank_accounts, concat, preset_payees
from features.definitions import NAMES
from scamsim.config import load_config
from scamsim.engine import MemorySink, Simulation, TeeSink
from scamsim.labels import Pseudonyms, bank_events
from streaming.events import FIELDS, Event
from streaming.state import META, Batch, Reference, features_now, is_scored, load_reference
from streaming.tests.fake_redis import FakeRedis

SMALL = replace(load_config("dev"), customers=1_500, businesses=80, months=1)


@pytest.fixture(scope="module")
def run() -> dict[str, Any]:
    sim = Simulation(SMALL)
    memory, sink = MemorySink(), FeatureSink(sim, None)
    world = sim.run(TeeSink(memory, sink))
    ids = Pseudonyms(SMALL.seed)
    table = concat([bank_events(r, ids) for r in memory.days])
    events = [Event(*v) for v in zip(*(table[f].tolist() for f in FIELDS), strict=True)]
    accounts, _ = bank_accounts(world, ids)
    payer, payee = preset_payees(world, ids)
    return {
        "events": events,
        "opened": accounts.opened_day,
        "preset": list(zip(payer.tolist(), payee.tolist(), strict=True)),
        "reference": concat(sink.days),
    }


def fresh(run: dict[str, Any]) -> tuple[FakeRedis, Reference]:
    r = FakeRedis()
    load_reference(r, run["opened"], run["preset"], "small", SMALL.start_date)
    return r, Reference.read(r)


def cut(events: Sequence[Event], sizes: Any) -> list[Sequence[Event]]:
    """Batches of the given sizes, each ending between two seconds."""
    out, i = [], 0
    while i < len(events):
        j = min(i + next(sizes), len(events))
        while j < len(events) and events[j].ts == events[j - 1].ts:
            j += 1
        out.append(events[i:j])
        i = j
    return out


def stream(r: FakeRedis, ref: Reference, batches: list[Sequence[Event]]) -> dict[int, list[float]]:
    rows: dict[int, list[float]] = {}
    done = 0
    for b in batches:
        batch = Batch(r, ref, b)
        for e, row in batch.run():
            rows[e.event_id] = row
        done += len(b)
        batch.write(done - 1, len(b))
    return rows


def as_matrix(rows: dict[int, list[float]], ids: np.ndarray) -> np.ndarray:
    return np.array([rows[i] for i in ids.tolist()], np.float64)


def test_redis_features_equal_the_training_features_exactly(run: dict[str, Any]) -> None:
    r, ref = fresh(run)
    rng = random.Random(1)  # noqa: S311 - batch sizes, not secrets
    sizes = iter(lambda: rng.choice((1, 7, 300, 5_000)), None)
    rows = stream(r, ref, cut(run["events"], sizes))
    want = run["reference"]
    ids = want["event_id"]
    assert len(rows) == len(ids) > 1_000
    got = as_matrix(rows, ids)
    expected = np.column_stack([want[n] for n in NAMES[:-4]])
    assert np.array_equal(got, expected)
    assert int(r.hget(META, "events") or b"-1") == len(run["events"])


def test_a_restart_continues_exactly(run: dict[str, Any]) -> None:
    """Stop half-way, read everything back from Redis as a restarted processor would."""
    r, ref = fresh(run)
    events = run["events"]
    half = len(events) // 2
    while events[half].ts == events[half - 1].ts:
        half += 1
    first = stream(r, ref, cut(events[:half], iter(lambda: 2_000, None)))
    restarted = Reference.read(r)
    assert int(r.hget(META, "offset") or b"-2") == half - 1
    second = stream(r, restarted, cut(events[half:], iter(lambda: 3_000, None)))
    ids = run["reference"]["event_id"]
    got = as_matrix({**first, **second}, ids)
    expected = np.column_stack([run["reference"][n] for n in NAMES[:-4]])
    assert np.array_equal(got, expected)


def test_the_service_view_matches_the_stream(run: dict[str, Any]) -> None:
    """Before a batch, `features_now` (the service's view) gives a payment of the batch's first
    second the same features the stream gives it."""
    r, ref = fresh(run)
    events = run["events"]
    cut_at = len(events) // 3
    while not is_scored(events[cut_at], ref.opened) or events[cut_at].ts == events[cut_at - 1].ts:
        cut_at += 1
    stream(r, ref, cut(events[:cut_at], iter(lambda: 4_000, None)))
    e = events[cut_at]
    now = features_now(r, ref, e)
    rows = dict((x.event_id, row) for x, row in Batch(r, ref, events[cut_at : cut_at + 50]).run())
    assert now == rows[e.event_id]
    with pytest.raises(ValueError, match="not a scored payment"):
        features_now(r, ref, e._replace(rail=0))


def test_reference_data_loads_once() -> None:
    r = FakeRedis()
    load_reference(r, {1: 0, 2: 5}, [(1, 9), (1, 8)], "x", date(2025, 1, 1))
    ref = Reference.read(r)
    assert ref.opened == {1: 0, 2: 5}
    assert ref.start == date(2025, 1, 1)
    assert r.hget("q:1", "s:9") == b"1"
    with pytest.raises(RuntimeError, match="already holds a run"):
        load_reference(r, {}, [], "y", date(2025, 1, 1))
    with pytest.raises(RuntimeError, match="no run loaded"):
        Reference.read(FakeRedis())
