"""The scoring service (Phase 6 step 3): one payment in; score, action, reasons, model version and
latency out.

    uvicorn serving.app:app --host 0.0.0.0 --port 8000   (in the scoring container)

- `POST /score`: a payment about to be sent. The features come from the live memory in Redis
  (kept up to date by the stream processor) as it stands now, plus the payment's own details.
  Add `?features=true` to see the features too (used by the live-vs-offline check).
- `GET /health`: is Redis reachable, which run it holds, how far the stream has got, Redis memory
  against its cap, and the model version. "degraded" when Redis is near its memory cap.

Inputs are checked strictly: unknown fields, wrong types and impossible values are refused
(HTTP 422), never guessed. Every response carries the model version and the time the service
took. All figures come from the calibrated simulation (synthetic data).
"""

from __future__ import annotations

import os
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

import numpy as np
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from features.definitions import NAMES, SCORED_RAILS
from scamsim.events import EventType
from serving.scoring import Scorer
from streaming.events import Event
from streaming.state import META, Reference, features_now

MEMORY_WARN = 0.80


class Payment(BaseModel):
    """A payment the bank's systems ask about before sending it."""

    model_config = ConfigDict(extra="forbid", strict=True)

    payment_id: int = Field(default=-1, description="the payment's id, if it has one")
    ts: int = Field(ge=0, description="simulated time, seconds since the run started")
    payer: int = Field(description="the paying account (the run's neutral id)")
    payee: int
    amount_cents: int = Field(gt=0, le=10_000_000_000)
    rail: int = Field(description="1 ACH, 2 wire, 3 check, 4 P2P, 5 RTP, 6 FedNow")
    on_call: int = Field(default=-1, ge=-1, le=1, description="-1 not recorded")
    remote_access: int = Field(default=-1, ge=-1, le=1)
    confirm_s: int = Field(default=-1, ge=-1, le=86_400)
    pasted: int = Field(default=-1, ge=-1, le=1)

    def event(self) -> Event:
        return Event(
            self.payment_id,
            self.ts,
            int(EventType.PAYMENT),
            self.payer,
            self.payee,
            self.amount_cents,
            self.rail,
            -1,
            -1,
            -1,
            -1,
            self.on_call,
            self.remote_access,
            self.confirm_s,
            self.pasted,
        )


class Reason(BaseModel):
    feature: str
    meaning: str
    value: float
    push: float


class ScoreResponse(BaseModel):
    payment_id: int
    probability: float = Field(description="chance of a scam report within 60 days (calibrated)")
    action: str
    acted_on: bool = Field(description="false on rails the bank does not act on (ACH, check)")
    reasons: list[Reason]
    model_version: str
    latency_ms: float = Field(description="time spent inside the service")
    features: dict[str, float] | None = None


@dataclass
class Live:
    r: Any
    ref: Reference
    scorer: Scorer


def redis_from_env() -> Any:  # pragma: no cover - needs Redis
    import redis

    return redis.Redis(
        host=os.environ.get("REDIS_HOST", "redis"),
        port=int(os.environ.get("REDIS_PORT", "6379")),
        password=os.environ.get("REDIS_PASSWORD"),
        db=int(os.environ.get("REDIS_DB", "0")),
        socket_timeout=2.0,
    )


def create_app(make: Any = None) -> FastAPI:
    """`make()` returns the Live parts (Redis, the run's reference data, the scorer); tests pass
    their own. The service refuses to start if the model files are not the frozen ones."""
    state: dict[str, Live] = {}

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> Any:
        if make is None:  # pragma: no cover - the real service
            r = redis_from_env()
            state["live"] = Live(r, Reference.read(r), Scorer())
        else:
            state["live"] = make()
        yield

    app = FastAPI(title="Scam & Mule Defense Lab: payment scoring", lifespan=lifespan)

    @app.post("/score", response_model=ScoreResponse, response_model_exclude_none=True)
    async def score(payment: Payment, features: bool = Query(default=False)) -> ScoreResponse:
        # Deliberately `async` with blocking calls inside: one request takes ~10 ms of CPU (a
        # local Redis round trip and the model), so each worker answers them one after another.
        # A plain `def` would run them on a pool of threads that fight over Python's lock and
        # stretch an 8 ms answer to hundreds of ms under load (Phase 6 load test, 23 Dec 2026).
        started = time.perf_counter()
        live = state["live"]
        if payment.rail not in SCORED_RAILS:
            raise HTTPException(
                422, "rail must be a non-card rail (1-6); card payments aren't scored"
            )
        if payment.payer not in live.ref.opened:
            raise HTTPException(422, "payer is not one of this bank's accounts")
        e = payment.event()
        row = features_now(live.r, live.ref, e)
        x = np.array([[*row, e.on_call, e.remote_access, e.confirm_s, e.pasted]], np.float64)
        d = live.scorer.decide(
            x, np.array([e.amount_cents], np.int64), np.array([e.rail], np.int64)
        )[0]
        return ScoreResponse(
            payment_id=payment.payment_id,
            probability=d.probability,
            action=d.action,
            acted_on=d.acted_on,
            reasons=[Reason(**r) for r in d.reasons],
            model_version=live.scorer.version,
            latency_ms=round((time.perf_counter() - started) * 1000, 3),
            features=dict(zip(NAMES, x[0].tolist(), strict=True)) if features else None,
        )

    @app.get("/health")
    def health() -> dict[str, Any]:
        live = state["live"]
        try:
            live.r.ping()
            meta = {
                (k.decode() if isinstance(k, bytes) else k): (
                    v.decode() if isinstance(v, bytes) else v
                )
                for k, v in live.r.hgetall(META).items()
            }
            info = live.r.info("memory")
        except Exception as exc:
            raise HTTPException(503, f"Redis unreachable: {type(exc).__name__}") from exc
        used, cap = float(info["used_memory"]), float(info.get("maxmemory") or 0)
        share = used / cap if cap else 0.0
        near = share >= MEMORY_WARN
        return {
            "status": "degraded" if near or "alert" in meta else "ok",
            "run": meta.get("run"),
            "events_applied": int(meta.get("events", 0)),
            "last_offset": int(meta.get("offset", -1)),
            "redis_memory": {
                "used_mb": round(used / 2**20, 1),
                "cap_mb": round(cap / 2**20, 1),
                "share": round(share, 3),
                "warning": "near the memory cap: Redis will refuse writes at 100%"
                if near
                else None,
            },
            "alert": meta.get("alert"),
            "model_version": live.scorer.version,
        }

    return app


app = create_app()
