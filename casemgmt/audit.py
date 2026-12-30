"""The audit traceability check: is the fraud-ops audit log complete and untouched?

It works without trusting the database's own functions:
1. The chain. Rows are numbered 1, 2, 3, ... with no gaps; each row's prev_hash is the row
   before's hash; each hash is recomputed here, in Python, from the row's fields.
2. The items. Every item has exactly one "raised" event, it comes first, and the fingerprint it
   carries matches the item's facts as stored now (so an edited amount or summary shows up).
3. The state. Replaying the log from the start must give exactly the item_state table.

Any change to an old row (even by someone who switched the protective triggers off) breaks
check 1 or 2; a changed state table breaks check 3.

Run: `python -m casemgmt.audit` (prints a short report, exits 1 if anything is wrong).
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime

import psycopg

GENESIS = "0" * 64


def fingerprint_field(value: str | None) -> str:
    """Same as fraud_ops.field(): "<length>:<text>", or "-" when empty."""
    return "-" if value is None else f"{len(value)}:{value}"


def utc_text(t: datetime | None) -> str | None:
    """Same as fraud_ops.utc_text(): 2026-12-30T14:05:00.000000Z."""
    return None if t is None else t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _sha256(parts: Iterable[str | None]) -> str:
    text = "".join(fingerprint_field(p) for p in parts)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Item:
    item_id: int
    kind: str
    source_ref: str
    customer_ref: str
    amount_cents: int | None
    raised_at: datetime
    due_by: datetime | None
    summary: str
    details_text: str  # exactly as the database prints it (jsonb text), not re-encoded here

    def digest(self) -> str:
        return _sha256(
            [
                str(self.item_id),
                self.kind,
                self.source_ref,
                self.customer_ref,
                None if self.amount_cents is None else str(self.amount_cents),
                utc_text(self.raised_at),
                utc_text(self.due_by),
                self.summary,
                self.details_text,
            ]
        )


@dataclass(frozen=True)
class Event:
    seq: int
    item_id: int
    action: str
    actor: str
    occurred_at: datetime
    recorded_at: datetime
    outcome: str | None
    details_text: str
    prev_hash: str
    hash: str

    def expected_hash(self) -> str:
        return _sha256(
            [
                str(self.seq),
                str(self.item_id),
                self.action,
                self.actor,
                utc_text(self.occurred_at),
                utc_text(self.recorded_at),
                self.outcome,
                self.details_text,
                self.prev_hash,
            ]
        )


@dataclass
class State:
    """Where an item stands: the same columns as fraud_ops.item_state."""

    status: str
    outcome: str | None
    decided_by: str | None
    decided_at: datetime | None
    first_touched_at: datetime | None
    events: int
    last_seq: int
    last_at: datetime


def replay(events: Iterable[Event]) -> dict[int, State]:
    """Rebuild every item's state from the log, with the same rules as the database trigger."""
    states: dict[int, State] = {}
    for e in events:
        if e.action == "raised":
            states[e.item_id] = State("open", None, None, None, None, 1, e.seq, e.occurred_at)
            continue
        s = states.get(e.item_id)
        if s is None:  # reported by check_items; nothing to apply it to
            continue
        if e.action == "decided":
            s.status, s.outcome, s.decided_by, s.decided_at = (
                "decided",
                e.outcome,
                e.actor,
                e.occurred_at,
            )
        else:
            s.status = "in_review"
        if s.first_touched_at is None:
            s.first_touched_at = e.occurred_at
        s.events += 1
        s.last_seq = e.seq
        s.last_at = e.occurred_at
    return states


def check_chain(events: list[Event]) -> list[str]:
    problems: list[str] = []
    prev = GENESIS
    for expected_seq, e in enumerate(events, start=1):
        if e.seq != expected_seq:
            problems.append(f"row {e.seq}: expected row {expected_seq} here (a row is missing)")
            break  # every later row would be reported again
        if e.prev_hash != prev:
            problems.append(f"row {e.seq}: does not link to the row before it")
        if e.hash != e.expected_hash():
            problems.append(f"row {e.seq}: its contents do not match its hash (changed)")
        prev = e.hash
    return problems


def check_items(items: list[Item], events: list[Event]) -> list[str]:
    problems: list[str] = []
    first: dict[int, Event] = {}
    raised: dict[int, int] = {}
    for e in events:
        first.setdefault(e.item_id, e)
        if e.action == "raised":
            raised[e.item_id] = raised.get(e.item_id, 0) + 1
    known = {i.item_id for i in items}
    for item_id in sorted(set(first) - known):
        problems.append(f"item {item_id}: has audit events but no item row")
    for i in items:
        head = first.get(i.item_id)
        if head is None or head.action != "raised" or raised.get(i.item_id) != 1:
            problems.append(f"item {i.item_id}: must start with exactly one raised event")
            continue
        try:
            carried = json.loads(head.details_text).get("item_digest")
        except (ValueError, AttributeError):
            carried = None
        if carried != i.digest():
            problems.append(
                f"item {i.item_id}: its facts do not match the fingerprint it was raised with"
            )
    return problems


def check_state(replayed: dict[int, State], stored: dict[int, State]) -> list[str]:
    problems: list[str] = []
    for item_id in sorted(set(replayed) | set(stored)):
        want, got = replayed.get(item_id), stored.get(item_id)
        if want != got:
            problems.append(f"item {item_id}: state table says {got}, the log says {want}")
    return problems


@dataclass
class Report:
    items: int
    events: int
    decided: int
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def read_items(conn: psycopg.Connection) -> list[Item]:
    rows = conn.execute(
        "select item_id, kind, source_ref, customer_ref, amount_cents, raised_at, due_by, summary,"
        " details::text from fraud_ops.items order by item_id"
    ).fetchall()
    return [Item(*r) for r in rows]


def read_events(conn: psycopg.Connection) -> list[Event]:
    rows = conn.execute(
        "select seq, item_id, action, actor, occurred_at, recorded_at, outcome, details::text,"
        " prev_hash, hash from fraud_ops.audit_events order by seq"
    ).fetchall()
    return [Event(*r) for r in rows]


def read_state(conn: psycopg.Connection) -> dict[int, State]:
    rows = conn.execute(
        "select item_id, status, outcome, decided_by, decided_at, first_touched_at, events,"
        " last_seq, last_at from fraud_ops.item_state"
    ).fetchall()
    return {r[0]: State(*r[1:]) for r in rows}


def verify(conn: psycopg.Connection) -> Report:
    """Run all three checks on one consistent snapshot of the database."""
    with conn.transaction():
        conn.execute("set transaction isolation level repeatable read, read only")
        items, events, stored = read_items(conn), read_events(conn), read_state(conn)
    replayed = replay(events)
    report = Report(
        items=len(items),
        events=len(events),
        decided=sum(1 for s in replayed.values() if s.status == "decided"),
    )
    report.problems += check_chain(events)
    report.problems += check_items(items, events)
    report.problems += check_state(replayed, stored)
    return report


def main(argv: list[str] | None = None) -> int:
    from casemgmt.db import connect

    parser = argparse.ArgumentParser(description="Check the fraud-ops audit trail.")
    parser.parse_args(argv)
    with connect() as conn:
        report = verify(conn)
    print(f"{report.items} items, {report.events} audit events, {report.decided} decided")
    if report.ok:
        print("audit trail OK: chain unbroken, every item traceable, state matches the log")
        return 0
    for p in report.problems:
        print("PROBLEM:", p)
    return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
