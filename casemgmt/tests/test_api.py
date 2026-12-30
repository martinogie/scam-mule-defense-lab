from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import psycopg
import pytest
from fastapi.testclient import TestClient

from casemgmt import api, calls, fill
from casemgmt.queue import NewItem

T0 = datetime(2025, 1, 1, tzinfo=UTC)


@pytest.fixture
def client(db: psycopg.Connection, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    @contextmanager
    def same() -> Iterator[psycopg.Connection]:
        yield db

    monkeypatch.setattr(api, "connection", same)
    items = [
        fill.Prepared(
            NewItem("held_payment", "p-1", "A-1", T0, "Held $1.00", 100, T0 + timedelta(days=1)),
            truth="scammers",
            answer=calls.answer("scammers", "1", scam_type="romance", coached=False),
            analyst_outcome="stopped",
        ),
        fill.Prepared(
            NewItem("mule_freeze", "m-1", "A-2", T0, "Mule review"),
            truth="mule",
            analyst_outcome="frozen",
        ),
        fill.Prepared(
            NewItem("sanctions_hit", "s-1", "N-1", T0, "Sanctions hit"),
            truth="namesake",
            analyst_outcome="cleared",
        ),
    ]
    fill.write(db, items)
    db.execute(
        "insert into simulation.assignments (item_id, kind, reviewer)"
        " select item_id, kind, 'martins' from fraud_ops.items where kind <> 'sanctions_hit'"
    )
    return TestClient(api.app)


def test_the_page_is_served(client: TestClient) -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert "Fraud-ops queue" in r.text
    assert "http" not in r.text.split("<script>")[0].replace("http-equiv", "")  # no outside links


def test_my_items_and_all_items(client: TestClient) -> None:
    assert [r["kind"] for r in client.get("/api/items").json()] == ["held_payment", "mule_freeze"]
    assert len(client.get("/api/items?mine=false").json()) == 3
    assert len(client.get("/api/items?mine=false&kind=sanctions_hit").json()) == 1
    assert client.get("/api/items?kind=sar").status_code == 422


def test_a_held_payment_worked_end_to_end(client: TestClient) -> None:
    it = client.get("/api/items/1").json()
    assert it["outcomes"] == ["released", "stopped"]
    assert [e["action"] for e in it["history"]] == ["raised"]
    assert "answer" not in str(it["history"])  # the answer appears only after the call
    client.post("/api/items/1/open")
    after_call = client.post("/api/items/1/call").json()
    assert "safe account" not in after_call["history"][-1]["details"]["answer"]
    assert "online" in after_call["history"][-1]["details"]["answer"]
    client.post("/api/items/1/note", json={"text": "Customer described a romance scam."})
    done = client.post("/api/items/1/decide", json={"outcome": "stopped", "note": "scam"}).json()
    assert done["status"] == "decided"
    assert done["decided_by"] == "martins"
    assert [e["action"] for e in done["history"]] == ["raised", "opened", "call", "note", "decided"]
    again = client.post("/api/items/1/note", json={"text": "late"})
    assert again.status_code == 409
    assert "already decided" in again.json()["detail"]
    audit = client.get("/api/audit").json()
    assert audit["ok"]
    assert (audit["items"], audit["decided"]) == (3, 1)


def test_bad_requests_are_refused(client: TestClient) -> None:
    assert client.get("/api/items/99").status_code == 404
    assert client.post("/api/items/2/call").status_code == 409  # mule reviews have no call
    assert client.post("/api/items/2/decide", json={"outcome": "released"}).status_code == 409
    assert client.post("/api/items/2/decide", json={"outcome": "maybe"}).status_code == 422
    assert client.post("/api/items/2/note", json={"text": ""}).status_code == 422
    assert client.post("/api/items/2/note", json={"text": "x", "extra": 1}).status_code == 422


def test_the_reviewer_name_comes_from_the_environment(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FRAUD_OPS_REVIEWER", "someone")
    assert client.get("/api/items").json() == []
    done = client.post("/api/items/3/decide", json={"outcome": "cleared"}).json()
    assert done["decided_by"] == "someone"
