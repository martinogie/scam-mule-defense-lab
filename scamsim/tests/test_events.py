"""Event columns: building batches and catching rule breaks."""

from __future__ import annotations

import numpy as np
import pytest

from scamsim.events import NO_ACCOUNT, NO_RAIL, Event, EventBatch, EventType, Rail

PAYMENT = Event(100, EventType.PAYMENT, 1, 2, 5_000, Rail.RTP)
LOGIN = Event(50, EventType.LOGIN, 1)
NEW_PAYEE = Event(60, EventType.NEW_PAYEE, 1, 2)


def test_events_become_columns_of_the_right_type() -> None:
    batch = EventBatch.from_events([PAYMENT, LOGIN, NEW_PAYEE])
    assert len(batch) == 3
    assert batch.amount_cents.dtype == np.int64
    assert batch.rail.dtype == np.int8
    assert list(batch.counterparty_id) == [2, NO_ACCOUNT, 2]
    assert set(batch.columns()) == {
        "ts",
        "event_type",
        "account_id",
        "counterparty_id",
        "amount_cents",
        "rail",
        "device",
        "ip",
        "claim",
        "reported_type",
        "on_call",
        "remote_access",
        "confirm_s",
        "pasted",
    }
    assert list(batch.device) == [-1, -1, -1]  # left out, so unknown


def test_concat_take_and_empty() -> None:
    a = EventBatch.from_events([PAYMENT])
    b = EventBatch.from_events([LOGIN])
    both = EventBatch.concat([a, b])
    assert list(both.ts) == [100, 50]
    assert both.take(np.array([1, 0])).same_as(EventBatch.concat([b, a]))
    assert len(EventBatch.empty()) == 0
    assert len(EventBatch.concat([])) == 0
    assert not a.same_as(b)


def test_columns_of_different_lengths_or_types_are_refused() -> None:
    good = EventBatch.from_events([PAYMENT]).columns()
    with pytest.raises(ValueError, match="different lengths"):
        EventBatch(**{**good, "ts": np.array([1, 2], dtype=np.int64)})
    with pytest.raises(TypeError, match="must be int64"):
        EventBatch(**{**good, "ts": np.array([1.0])})
    with pytest.raises(ValueError, match="missing columns"):
        EventBatch.of(ts=[1])


def test_a_valid_day_has_no_problems() -> None:
    assert EventBatch.from_events([PAYMENT, LOGIN, NEW_PAYEE]).problems(day=0) == []


@pytest.mark.parametrize(
    ("event", "problem"),
    [
        (Event(86_400, EventType.LOGIN, 1), "times outside day 0"),
        (Event(-1, EventType.LOGIN, 1), "times outside day 0"),
        (Event(10, 9, 1), "unknown event type"),  # type: ignore[arg-type]
        (Event(10, EventType.LOGIN, -1), "event without an account"),
        (Event(10, EventType.PAYMENT, 1, 2, 0, Rail.ACH), "no positive amount"),
        (Event(10, EventType.PAYMENT, 1, 2, 100, NO_RAIL), "without a valid rail"),
        (Event(10, EventType.PAYMENT, 1, NO_ACCOUNT, 100, Rail.ACH), "without a counterparty"),
        (Event(10, EventType.NEW_PAYEE, 1), "without a counterparty"),
        (Event(10, EventType.PAYMENT, 1, 1, 100, Rail.ACH), "account paying itself"),
        (Event(10, EventType.LOGIN, 1, NO_ACCOUNT, 100), "isn't a payment"),
        (Event(10, EventType.NEW_PAYEE, 1, 2, 0, Rail.CARD), "isn't a payment"),
        (Event(10, EventType.LOGIN, 1, 2), "login with a counterparty"),
    ],
)
def test_each_rule_break_is_reported(event: Event, problem: str) -> None:
    found = EventBatch.from_events([event]).problems(day=0)
    assert any(problem in p for p in found), found


def test_later_days_use_their_own_time_range() -> None:
    day_two = Event(2 * 86_400 + 5, EventType.LOGIN, 1)
    assert EventBatch.from_events([day_two]).problems(day=2) == []
    assert EventBatch.from_events([day_two]).problems(day=1) == ["times outside day 1"]
