from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import psycopg
import pytest

from casemgmt import audit
from casemgmt.queue import NewItem, add_item, record

T0 = datetime(2026, 12, 30, 9, 0, 0, 123456, tzinfo=UTC)


def fill(db: psycopg.Connection) -> tuple[int, int]:
    """Two items: one decided, one still open. Includes non-Latin text and a non-UTC clock."""
    a, _ = add_item(
        db,
        NewItem(
            "sanctions_hit",
            "hit-1",
            "C-000042",
            T0,
            "Payee name «Иван Петров» matched a listed name at 0.97",
            details={"listed": "ПЕТРОВ Иван", "score": 0.97},
        ),
    )
    b, _ = add_item(
        db,
        NewItem("held_payment", "evt-7", "C-000007", T0, "Held $950.00", amount_cents=95_000),
    )
    chicago = timezone(timedelta(hours=-6))
    record(db, a, "opened", "martins", (T0 + timedelta(minutes=3)).astimezone(chicago))
    record(db, a, "decided", "martins", T0 + timedelta(minutes=8), outcome="cleared")
    record(db, b, "note", "martins", T0 + timedelta(minutes=9), details={"text": "called twice"})
    return a, b


def tamper(db: psycopg.Connection, table: str, sql: str, *params: object) -> None:
    """What only a superuser could do: switch the guards off, change a row, switch them on."""
    db.execute(f"alter table fraud_ops.{table} disable trigger user")
    db.execute(sql, params)
    db.execute(f"alter table fraud_ops.{table} enable trigger user")


# --- without a database ---------------------------------------------------------------------------


def test_fields_and_times_are_written_the_same_way_as_the_database() -> None:
    assert audit.fingerprint_field(None) == "-"
    assert audit.fingerprint_field("") == "0:"
    assert audit.fingerprint_field("Иван") == "4:Иван"  # characters, not bytes
    assert audit.utc_text(None) is None
    later = datetime(2026, 12, 30, 3, 0, 0, 5, tzinfo=timezone(timedelta(hours=-6)))
    assert audit.utc_text(later) == "2026-12-30T09:00:00.000005Z"


def test_replay_ignores_events_for_items_never_raised() -> None:
    e = audit.Event(1, 5, "note", "x", T0, T0, None, "{}", audit.GENESIS, "h")
    assert audit.replay([e]) == {}


# --- on a real database ---------------------------------------------------------------------------


def test_python_and_the_database_agree_on_every_fingerprint(db: psycopg.Connection) -> None:
    fill(db)
    report = audit.verify(db)
    assert report.ok, report.problems
    assert (report.items, report.events, report.decided) == (2, 5, 1)
    db_hashes = [
        r[0]
        for r in db.execute(
            "select fraud_ops.event_hash(e) = e.hash from fraud_ops.audit_events e"
        ).fetchall()
    ]
    assert all(db_hashes)


def test_a_changed_event_is_caught(db: psycopg.Connection) -> None:
    fill(db)
    tamper(
        db,
        "audit_events",
        "update fraud_ops.audit_events set outcome = 'confirmed' where seq = %s",
        4,
    )
    problems = audit.verify(db).problems
    assert "row 4: its contents do not match its hash (changed)" in problems
    assert any("state table says" in p for p in problems)  # the state was not replayed


def test_a_rewritten_chain_still_fails_on_the_link(db: psycopg.Connection) -> None:
    fill(db)
    tamper(
        db,
        "audit_events",
        "update fraud_ops.audit_events set actor = 'someone', hash = fraud_ops.event_hash("
        "row(seq, item_id, action, 'someone', occurred_at, recorded_at, outcome, details,"
        " prev_hash, hash)::fraud_ops.audit_events) where seq = 2",
    )
    assert "row 3: does not link to the row before it" in audit.verify(db).problems


def test_a_deleted_event_is_caught(db: psycopg.Connection) -> None:
    fill(db)
    tamper(db, "audit_events", "delete from fraud_ops.audit_events where seq = 3")
    assert "row 4: expected row 3 here (a row is missing)" in audit.verify(db).problems


def test_a_changed_item_is_caught(db: psycopg.Connection) -> None:
    _, b = fill(db)
    tamper(db, "items", "update fraud_ops.items set amount_cents = 1 where item_id = %s", b)
    problems = audit.verify(db).problems
    assert problems == [f"item {b}: its facts do not match the fingerprint it was raised with"]


def test_a_changed_state_is_caught(db: psycopg.Connection) -> None:
    _, b = fill(db)
    tamper(
        db, "item_state", "update fraud_ops.item_state set status = 'decided' where item_id = %s", b
    )
    problems = audit.verify(db).problems
    assert len(problems) == 1
    assert problems[0].startswith(f"item {b}: state table says")


def test_items_without_a_proper_start_are_caught(db: psycopg.Connection) -> None:
    _, b = fill(db)
    tamper(db, "audit_events", "delete from fraud_ops.audit_events where item_id = %s", b)
    assert f"item {b}: must start with exactly one raised event" in audit.verify(db).problems


def test_events_for_an_unknown_item_are_caught() -> None:
    # The database's foreign key makes this impossible there; the check doesn't rely on it.
    e = audit.Event(1, 5, "raised", "system", T0, T0, None, "{}", audit.GENESIS, "h")
    assert audit.check_items([], [e]) == ["item 5: has audit events but no item row"]


def test_the_command_line_report(
    db: psycopg.Connection, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from casemgmt import db as dbmod

    class Same:
        def __enter__(self) -> psycopg.Connection:
            return db

        def __exit__(self, *a: object) -> None:
            return None

    monkeypatch.setattr(dbmod, "connect", lambda: Same())
    fill(db)
    assert audit.main([]) == 0
    assert "audit trail OK" in capsys.readouterr().out
    tamper(db, "audit_events", "update fraud_ops.audit_events set actor = 'x' where seq = 1")
    assert audit.main([]) == 1
    assert "PROBLEM: row 1" in capsys.readouterr().out
