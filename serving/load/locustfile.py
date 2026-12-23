"""The Locust load test for the scoring service (Phase 6 step 6). Run it from the runbook
(docs/runbooks/realtime.md):

    LOAD_SHAPE=target LOAD_OUT=data/stream/load/target.json \\
      uv run locust -f serving/load/locustfile.py --headless --host http://127.0.0.1:18000

`LOAD_SHAPE` is target, stepup or burst (serving/load/summary.py). Each simulated caller sends one
payment a second, so the number of callers is the rate. Payments are real ones from the recorded
stream (`LOAD_PAYMENTS`), sent as if made just after the replayed period.
"""

from __future__ import annotations

import json
import os
import random
import time
from pathlib import Path
from typing import Any

from locust import LoadTestShape, constant_throughput, events, task
from locust.contrib.fasthttp import FastHttpUser
from locust.env import Environment

from serving.load.summary import SHAPES, stage_at, summarise, write

SHAPE_NAME = os.environ.get("LOAD_SHAPE", "target")
SHAPE = SHAPES[SHAPE_NAME]
OUT = Path(os.environ.get("LOAD_OUT", f"data/stream/load/{SHAPE_NAME}.json"))
PAYMENTS: list[dict[str, Any]] = json.loads(
    Path(os.environ.get("LOAD_PAYMENTS", "data/stream/load/payments.json")).read_text(
        encoding="utf-8"
    )
)
RECORDS: list[tuple[float, str, float, bool, float | None]] = []
START = [0.0]


class Stages(LoadTestShape):
    def tick(self) -> tuple[int, float] | None:
        if not START[0]:
            START[0] = time.monotonic()
        stage = stage_at(SHAPE, self.get_run_time())  # type: ignore[no-untyped-call]
        return None if stage is None else (stage.rate, max(stage.rate, 10))


class PaymentSystem(FastHttpUser):
    """A payment system asking about one payment a second."""

    wait_time = constant_throughput(1)

    def __init__(self, environment: Environment) -> None:
        super().__init__(environment)
        self.rng = random.Random(id(self))  # noqa: S311 - picks test payments, not secrets
        if not START[0]:
            START[0] = time.monotonic()

    @task
    def score(self) -> None:
        body = self.rng.choice(PAYMENTS)
        t = time.monotonic() - START[0]
        stage = stage_at(SHAPE, t)
        began = time.perf_counter()
        with self.client.post("/score", json=body, catch_response=True) as resp:
            caller_ms = (time.perf_counter() - began) * 1000
            ok = resp.status_code == 200
            served: float | None = None
            if ok:
                served = float(resp.json()["latency_ms"])
                resp.success()
            else:
                resp.failure(f"HTTP {resp.status_code}")
        if stage is not None:
            RECORDS.append((t, stage.name, caller_ms, ok, served))


@events.test_stop.add_listener  # type: ignore[untyped-decorator]
def _write_summary(environment: Environment, **_: Any) -> None:
    summary = summarise(RECORDS, SHAPE_NAME)
    write(summary, OUT)
    print(json.dumps(summary, indent=2))
