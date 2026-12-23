"""Phase 6 step 3: the FastAPI service returns score, action, reasons, version and latency, checks
its inputs strictly, and reports its health."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from features.definitions import NAMES
from scamsim.events import Rail
from serving.app import Live, create_app
from serving.scoring import Scorer
from streaming.state import META, Reference, load_reference
from streaming.tests.fake_redis import FakeRedis

PAYER, PAYEE = 11, 99


@pytest.fixture
def redis() -> FakeRedis:
    r = FakeRedis()
    load_reference(r, {PAYER: 3, 12: 0}, [(PAYER, 55)], "test-run", date(2025, 1, 1))
    r.maxmemory, r.used_memory = 100 * 2**20, 10 * 2**20
    return r


@pytest.fixture
def client(frozen: tuple[Path, Path], redis: FakeRedis) -> Iterator[TestClient]:
    scorer = Scorer(*frozen)
    app = create_app(lambda: Live(redis, Reference.read(redis), scorer))
    with TestClient(app) as c:
        yield c


def payment(**change: Any) -> dict[str, Any]:
    body = {
        "payment_id": 7,
        "ts": 10 * 86_400 + 3_600,
        "payer": PAYER,
        "payee": PAYEE,
        "amount_cents": 250_000,
        "rail": int(Rail.WIRE),
        "on_call": 1,
        "remote_access": 0,
        "confirm_s": 4,
        "pasted": 1,
    }
    return {**body, **change}


def test_score_returns_everything_promised(client: TestClient) -> None:
    resp = client.post("/score", json=payment())
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {
        "payment_id",
        "probability",
        "action",
        "acted_on",
        "reasons",
        "model_version",
        "latency_ms",
    }
    assert body["payment_id"] == 7
    assert body["acted_on"] is True
    assert 0.0 <= body["probability"] <= 1.0
    assert body["model_version"].startswith("scam-lgbm-")
    assert body["latency_ms"] > 0


def test_features_on_request(client: TestClient) -> None:
    body = client.post("/score?features=true", json=payment()).json()
    f = body["features"]
    assert list(f) == list(NAMES)
    assert f["payee_at_bank"] == 0.0
    assert f["first_payment_to_payee"] == 1.0
    assert f["on_call"] == 1.0
    assert f["payer_account_age_days"] == 7.0


def test_ach_is_scored_but_not_acted_on(client: TestClient) -> None:
    body = client.post("/score", json=payment(rail=int(Rail.ACH))).json()
    assert body["acted_on"] is False
    assert body["action"].startswith("allow")


@pytest.mark.parametrize(
    "change",
    [
        {"amount_cents": 0},
        {"amount_cents": "100"},
        {"ts": -1},
        {"on_call": 3},
        {"surprise": 1},
        {"rail": int(Rail.CARD)},
        {"payer": 123456},
    ],
)
def test_bad_input_is_refused(client: TestClient, change: dict[str, Any]) -> None:
    assert client.post("/score", json=payment(**change)).status_code == 422


def test_health_reports_run_progress_and_memory(client: TestClient, redis: FakeRedis) -> None:
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["run"] == "test-run"
    assert body["redis_memory"]["share"] == 0.1
    assert body["redis_memory"]["warning"] is None
    redis.used_memory = 90 * 2**20
    redis.hset(META, "alert", "Redis memory 90% of cap")
    body = client.get("/health").json()
    assert body["status"] == "degraded"
    assert body["redis_memory"]["warning"]
    assert body["alert"] == "Redis memory 90% of cap"


def test_health_is_503_when_redis_is_down(client: TestClient, redis: FakeRedis) -> None:
    def down() -> bool:
        raise ConnectionError("gone")

    redis.ping = down  # type: ignore[method-assign]
    assert client.get("/health").status_code == 503
