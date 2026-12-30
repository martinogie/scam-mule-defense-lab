from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
import pytest

from casemgmt import db as dbmod
from casemgmt.queue import NewItem, add_item, history, item, open_items, record
from common.environment import PlaceholderSecret, current

T0 = datetime(2026, 12, 30, 9, 0, tzinfo=UTC)


def held(ref: str = "evt-1", minutes_due: int = 60, **kw: Any) -> NewItem:
    return NewItem(
        kind="held_payment",
        source_ref=ref,
        customer_ref="C-000001",
        raised_at=T0,
        due_by=T0 + timedelta(minutes=minutes_due),
        summary="Held $2,400.00 by RTP to a new payee; customer on a phone call",
        amount_cents=240_000,
        details={"rail": "rtp"},
        **kw,
    )


# --- migrations and connecting --------------------------------------------------------------------


def test_migrate_applies_each_file_once(empty_db: psycopg.Connection) -> None:
    assert dbmod.migrate(empty_db) == [p.name for p in dbmod.migration_files()]
    assert dbmod.migrate(empty_db) == []


def test_migrate_stops_if_an_applied_file_was_edited(
    empty_db: psycopg.Connection, tmp_path: Path
) -> None:
    f = tmp_path / "0001_x.sql"
    f.write_text("create table t (x int);", encoding="utf-8")
    dbmod.migrate(empty_db, tmp_path)
    f.write_text("create table t (x int, y int);", encoding="utf-8")
    with pytest.raises(dbmod.MigrationChanged):
        dbmod.migrate(empty_db, tmp_path)


def test_connect_uses_the_environments_database(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}
    monkeypatch.setattr(psycopg, "connect", lambda **kw: seen.update(kw))
    dbmod.connect({"SCAM_MULE_ENV": "dev", "POSTGRES_PASSWORD": "x", "POSTGRES_PORT": "1"})
    assert seen["dbname"] == "scam_mule_dev"
    assert (seen["host"], seen["port"], seen["user"]) == ("127.0.0.1", 1, "scam_mule")
    assert seen["autocommit"] is True


def test_prod_refuses_a_placeholder_password() -> None:
    with pytest.raises(PlaceholderSecret):
        dbmod.connect({"SCAM_MULE_ENV": "prod", "POSTGRES_PASSWORD": "change-me"})


def test_main_reports_what_it_applied(
    db: psycopg.Connection, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    class Same:
        def __enter__(self) -> psycopg.Connection:
            return db

        def __exit__(self, *a: object) -> None:
            return None

    monkeypatch.setattr(dbmod, "connect", lambda: Same())
    assert dbmod.main([]) == 0
    assert "already up to date" in capsys.readouterr().out
    assert current({"SCAM_MULE_ENV": "ci"}).postgres_database == "scam_mule_ci"


# --- adding and deciding --------------------------------------------------------------------------


def test_adding_an_item_raises_it_and_twice_adds_nothing(db: psycopg.Connection) -> None:
    item_id, added = add_item(db, held())
    assert added
    assert add_item(db, held()) == (item_id, False)
    events = history(db, item_id)
    assert [e["action"] for e in events] == ["raised"]
    assert events[0]["actor"] == "system"
    assert "item_digest" in events[0]["details"]
    got = item(db, item_id)
    assert got is not None
    assert (got["status"], got["events"]) == ("open", 1)


def test_a_review_from_open_to_decided(db: psycopg.Connection) -> None:
    item_id, _ = add_item(db, held())
    record(db, item_id, "opened", "martins", T0 + timedelta(minutes=5))
    record(db, item_id, "call", "martins", T0 + timedelta(minutes=9), details={"answer": "genuine"})
    seq = record(db, item_id, "decided", "martins", T0 + timedelta(minutes=12), outcome="released")
    got = item(db, item_id)
    assert got is not None
    assert got["status"] == "decided"
    assert got["outcome"] == "released"
    assert got["decided_by"] == "martins"
    assert got["first_touched_at"] == T0 + timedelta(minutes=5)
    assert got["events"] == 4
    assert [e["seq"] for e in history(db, item_id)][-1] == seq
    assert open_items(db) == []


@pytest.mark.parametrize(
    ("action", "outcome", "message"),
    [
        ("decided", "frozen", "is not an outcome for a held_payment"),
        ("decided", None, "is not an outcome"),
        ("note", "released", "only a decision has an outcome"),
    ],
)
def test_the_database_refuses_bad_events(
    db: psycopg.Connection, action: str, outcome: str | None, message: str
) -> None:
    item_id, _ = add_item(db, held())
    with pytest.raises(psycopg.errors.RaiseException, match=message):
        record(db, item_id, action, "martins", T0, outcome=outcome)


def test_nothing_is_recorded_after_a_decision(db: psycopg.Connection) -> None:
    item_id, _ = add_item(db, held())
    record(db, item_id, "decided", "martins", T0, outcome="stopped")
    with pytest.raises(psycopg.errors.RaiseException, match="already decided"):
        record(db, item_id, "note", "martins", T0)


def test_events_must_be_in_time_order(db: psycopg.Connection) -> None:
    item_id, _ = add_item(db, held())
    with pytest.raises(psycopg.errors.RaiseException, match="time order"):
        record(db, item_id, "opened", "martins", T0 - timedelta(seconds=1))


def test_unknown_items_kinds_and_actions(db: psycopg.Connection) -> None:
    with pytest.raises(psycopg.errors.RaiseException, match="does not exist"):
        record(db, 999, "opened", "martins", T0)
    with pytest.raises(ValueError, match="unknown item kind"):
        add_item(db, NewItem("sar", "x", "C-1", T0, "no SARs here (ADR 0006)"))
    with pytest.raises(ValueError, match="unknown action"):
        record(db, 1, "raised", "martins", T0)


def test_raised_events_come_only_from_adding_an_item(db: psycopg.Connection) -> None:
    item_id, _ = add_item(db, held())
    with pytest.raises(psycopg.errors.RaiseException, match="only when an item is added"):
        db.execute(
            "insert into fraud_ops.audit_events (item_id, action, actor, occurred_at)"
            " values (%s, 'raised', 'x', %s)",
            (item_id, T0),
        )


# --- append-only ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "sql",
    [
        "update fraud_ops.items set amount_cents = 1",
        "delete from fraud_ops.items",
        "truncate fraud_ops.items cascade",
        "update fraud_ops.audit_events set actor = 'someone else'",
        "delete from fraud_ops.audit_events",
        "truncate fraud_ops.audit_events cascade",
        "update fraud_ops.outcomes set description = ''",
        "delete from fraud_ops.item_kinds where kind = 'mule_freeze'",
        "update fraud_ops.item_state set status = 'decided'",
        "delete from fraud_ops.item_state",
        "truncate fraud_ops.item_state",
    ],
)
def test_nothing_can_be_changed_or_deleted(db: psycopg.Connection, sql: str) -> None:
    add_item(db, held())
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute(sql)


def test_state_cannot_be_written_directly(db: psycopg.Connection) -> None:
    item_id, _ = add_item(db, held())
    with pytest.raises(psycopg.errors.RaiseException, match="kept by the audit log"):
        db.execute(
            "insert into fraud_ops.item_state (item_id, status, events, last_seq, last_at)"
            " values (%s, 'open', 1, 1, now())",
            (item_id,),
        )


# --- the reviewer's list --------------------------------------------------------------------------


def test_open_items_most_urgent_first_and_by_kind(db: psycopg.Connection) -> None:
    late, _ = add_item(db, held("evt-late", minutes_due=120))
    soon, _ = add_item(db, held("evt-soon", minutes_due=30))
    mule, _ = add_item(
        db, NewItem("mule_freeze", "acct-9", "C-000009", T0, "Mule review: 6 senders in 2 days")
    )
    assert [r["item_id"] for r in open_items(db)] == [soon, late, mule]
    assert [r["item_id"] for r in open_items(db, "mule_freeze")] == [mule]
    record(db, soon, "opened", "martins", T0)
    assert open_items(db)[0]["status"] == "in_review"
    assert item(db, 12345) is None
