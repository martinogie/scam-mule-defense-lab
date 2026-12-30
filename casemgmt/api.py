"""The fraud-ops queue's web page and API (Phase 7 step 6). Local only.

    uvicorn casemgmt.api:app --host 127.0.0.1 --port 8100

Never published: it listens on 127.0.0.1, so only this PC can open it (hard rule: only the demo
endpoint ever faces the internet). There is one reviewer, set by FRAUD_OPS_REVIEWER (default
"martins"); every action is written to the audit log under that name with the real time.

- `GET /`: the page (casemgmt/static/queue.html).
- `GET /api/items?mine=true&kind=...`: open items, most urgent first.
- `GET /api/items/{id}`: one item, its state and its full audit history. The simulated call answer
  appears only after the reviewer has recorded the call.
- `POST /api/items/{id}/open | /call | /note | /decide`: the reviewer's actions.
- `GET /api/audit`: the traceability check (casemgmt/audit.py).

The simulation's truth (simulation.item_truth) is never read here.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field

from casemgmt import audit, queue

PAGE = Path(__file__).parent / "static" / "queue.html"
NOTE_MAX = 2_000


def reviewer() -> str:
    return os.environ.get("FRAUD_OPS_REVIEWER", "martins")


@contextmanager
def connection() -> Iterator[psycopg.Connection]:
    """A short-lived connection per request: a handful of requests a minute, from one person."""
    from casemgmt.db import connect

    with connect() as conn:
        yield conn


def now() -> datetime:
    return datetime.now(UTC)


class Note(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=NOTE_MAX)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    outcome: Literal["released", "stopped", "frozen", "cleared", "confirmed"]
    note: str | None = Field(default=None, max_length=NOTE_MAX)


app = FastAPI(title="Fraud-ops queue (local)", docs_url=None, redoc_url=None)


@app.get("/", response_class=HTMLResponse)
def page() -> str:
    return PAGE.read_text(encoding="utf-8")


@app.get("/api/items")
def items(mine: bool = True, kind: str | None = None) -> list[dict[str, Any]]:
    if kind is not None and kind not in queue.KINDS:
        raise HTTPException(422, f"unknown kind {kind!r}")
    with connection() as conn:
        rows = queue.open_items(conn, kind, limit=500)
        if mine:
            assigned = {
                r[0]
                for r in conn.execute(
                    "select item_id from simulation.assignments where reviewer = %s",
                    (reviewer(),),
                ).fetchall()
            }
            rows = [r for r in rows if r["item_id"] in assigned]
    return rows


def _one(conn: psycopg.Connection, item_id: int) -> dict[str, Any]:
    found = queue.item(conn, item_id)
    if found is None:
        raise HTTPException(404, f"no item {item_id}")
    found["history"] = queue.history(conn, item_id)
    found["outcomes"] = list(queue.OUTCOMES[found["kind"]])
    return found


@app.get("/api/items/{item_id}")
def one(item_id: int) -> dict[str, Any]:
    with connection() as conn:
        return _one(conn, item_id)


def _act(item_id: int, action: str, **kw: Any) -> dict[str, Any]:
    with connection() as conn:
        _one(conn, item_id)  # 404 if missing
        try:
            with conn.transaction():
                if action == "call":
                    row = conn.execute(
                        "select answer from simulation.call_answers where item_id = %s",
                        (item_id,),
                    ).fetchone()
                    if row is None:
                        raise HTTPException(409, "only held payments have a call to make")
                    kw["details"] = {"answer": row[0]}
                queue.record(conn, item_id, action, reviewer(), now(), **kw)
        except psycopg.errors.RaiseException as refused:
            raise HTTPException(409, refused.diag.message_primary or "refused") from None
        return _one(conn, item_id)


@app.post("/api/items/{item_id}/open")
def open_item(item_id: int) -> dict[str, Any]:
    return _act(item_id, "opened")


@app.post("/api/items/{item_id}/call")
def call(item_id: int) -> dict[str, Any]:
    return _act(item_id, "call")


@app.post("/api/items/{item_id}/note")
def note(item_id: int, body: Note) -> dict[str, Any]:
    return _act(item_id, "note", details={"text": body.text})


@app.post("/api/items/{item_id}/decide")
def decide(item_id: int, body: Decision) -> dict[str, Any]:
    details = {"note": body.note} if body.note else None
    return _act(item_id, "decided", outcome=body.outcome, details=details)


@app.get("/api/audit")
def audit_check() -> dict[str, Any]:
    with connection() as conn:
        report = audit.verify(conn)
    return {
        "items": report.items,
        "events": report.events,
        "decided": report.decided,
        "ok": report.ok,
        "problems": report.problems[:50],
    }
