"""Adding work to the fraud-ops queue, and recording what reviewers do with it.

The database does the checking (casemgmt/migrations/0001_fraud_ops_queue.sql): an item gets its
first audit event when it is added; a decision must be one of the outcomes allowed for its kind;
nothing can be recorded on a decided item; nothing is ever changed or deleted.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

KINDS = ("held_payment", "mule_freeze", "sanctions_hit")
ACTIONS = ("opened", "call", "note", "decided")  # "raised" is written by the database itself
OUTCOMES = {
    "held_payment": ("released", "stopped"),
    "mule_freeze": ("frozen", "cleared"),
    "sanctions_hit": ("confirmed", "cleared"),
}


@dataclass(frozen=True)
class NewItem:
    kind: str
    source_ref: str
    customer_ref: str
    raised_at: datetime
    summary: str
    amount_cents: int | None = None
    due_by: datetime | None = None
    details: dict[str, Any] | None = None


def add_item(conn: psycopg.Connection, item: NewItem) -> tuple[int, bool]:
    """Add an item. Returns (item_id, added). Adding the same (kind, source_ref) again adds nothing
    and returns the existing id, so filling the queue can safely be run twice."""
    if item.kind not in KINDS:
        raise ValueError(f"unknown item kind {item.kind!r}")
    row = conn.execute(
        "insert into fraud_ops.items"
        " (kind, source_ref, customer_ref, amount_cents, raised_at, due_by, summary, details)"
        " values (%s, %s, %s, %s, %s, %s, %s, %s)"
        " on conflict (kind, source_ref) do nothing returning item_id",
        (
            item.kind,
            item.source_ref,
            item.customer_ref,
            item.amount_cents,
            item.raised_at,
            item.due_by,
            item.summary,
            Jsonb(item.details or {}),
        ),
    ).fetchone()
    if row is not None:
        return int(row[0]), True
    existing = conn.execute(
        "select item_id from fraud_ops.items where kind = %s and source_ref = %s",
        (item.kind, item.source_ref),
    ).fetchone()
    if existing is None:  # pragma: no cover - the conflict means it exists
        raise RuntimeError(f"{item.kind} {item.source_ref} vanished while being added")
    return int(existing[0]), False


def record(
    conn: psycopg.Connection,
    item_id: int,
    action: str,
    actor: str,
    occurred_at: datetime,
    *,
    outcome: str | None = None,
    details: dict[str, Any] | None = None,
) -> int:
    """Write one audit event for an item. Returns its sequence number."""
    if action not in ACTIONS:
        raise ValueError(f"unknown action {action!r}; expected one of {', '.join(ACTIONS)}")
    row = conn.execute(
        "insert into fraud_ops.audit_events (item_id, action, actor, occurred_at, outcome, details)"
        " values (%s, %s, %s, %s, %s, %s) returning seq",
        (item_id, action, actor, occurred_at, outcome, Jsonb(details or {})),
    ).fetchone()
    if row is None:  # pragma: no cover - an insert ... returning always returns a row
        raise RuntimeError("the audit event was not written")
    return int(row[0])


def open_items(
    conn: psycopg.Connection, kind: str | None = None, limit: int = 50
) -> list[dict[str, Any]]:
    """Items not yet decided, the most urgent first (earliest due time, then oldest)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select * from fraud_ops.queue where (%(kind)s::text is null or kind = %(kind)s)"
            " order by due_by nulls last, raised_at, item_id limit %(limit)s",
            {"kind": kind, "limit": limit},
        )
        return cur.fetchall()


def item(conn: psycopg.Connection, item_id: int) -> dict[str, Any] | None:
    """One item with its current state."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select i.*, s.status, s.outcome, s.decided_by, s.decided_at, s.first_touched_at,"
            " s.events from fraud_ops.items i join fraud_ops.item_state s using (item_id)"
            " where item_id = %s",
            (item_id,),
        )
        return cur.fetchone()


def history(conn: psycopg.Connection, item_id: int) -> list[dict[str, Any]]:
    """Everything recorded for one item, in order."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "select seq, action, actor, occurred_at, recorded_at, outcome, details, hash"
            " from fraud_ops.audit_events where item_id = %s order by seq",
            (item_id,),
        )
        return cur.fetchall()
