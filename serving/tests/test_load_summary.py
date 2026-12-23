"""Phase 6 step 6: the load test's shapes, sample payments and pass rule."""

from __future__ import annotations

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from features.definitions import NAMES
from scamsim.events import Rail
from serving.load.summary import (
    P99_LIMIT_MS,
    SHAPES,
    percentile,
    sample_payments,
    stage_at,
    summarise,
)


def test_shapes() -> None:
    target = SHAPES["target"]
    assert [s.rate for s in target] == [50, 50]
    assert target[1].seconds == 600
    assert stage_at(target, 10).name == "warm-up"  # type: ignore[union-attr]
    assert stage_at(target, 31).name == "target 50/s"  # type: ignore[union-attr]
    assert stage_at(target, 631) is None
    assert max(s.rate for s in SHAPES["burst"]) == 200
    assert SHAPES["burst"][1].seconds == 30


def test_percentile_nearest_rank() -> None:
    values = [float(v) for v in range(1, 101)]
    assert percentile(values, 99) == 99.0
    assert percentile(values, 50) == 50.0
    assert percentile([5.0], 99) == 5.0


def test_target_pass_rule() -> None:
    fast = [(31.0 + i / 50, "target 50/s", 20.0, True, 5.0) for i in range(600 * 50)]
    s = summarise(fast, "target")
    assert s["passed"] is True
    assert s["stages"][1]["caller_ms"]["p99"] == 20.0
    assert s["stages"][1]["achieved_rate"] == 50.0
    slow = fast[:-400] + [(600.0, "target 50/s", 150.0, True, 5.0)] * 400
    assert summarise(slow, "target")["passed"] is False  # over 1% of requests above 100 ms
    failing = [*fast[:-1], (600.0, "target 50/s", 20.0, False, None)]
    assert summarise(failing, "target")["passed"] is False


def test_stepup_reports_the_highest_rate_under_the_limit() -> None:
    records = []
    for s in SHAPES["stepup"]:
        ms = 30.0 if s.rate <= 150 else P99_LIMIT_MS * 2
        records += [(0.0, s.name, ms, True, 4.0)] * (s.rate * s.seconds)
    out = summarise(records, "stepup")
    assert out["highest_rate_with_p99_under_limit"] == 150


def test_sample_payments_are_real_acted_on_payments_after_the_run(tmp_path: Path) -> None:
    n = 40
    rails = [int(Rail.WIRE), int(Rail.ACH)] * (n // 2)
    cols: dict[str, list[float | int]] = {
        "event_id": list(range(n)),
        "ts": [1_000 + i for i in range(n)],
        "payer": [7] * n,
        "payee": list(range(100, 100 + n)),
        "amount_cents": [5_000 + i for i in range(n)],
        **{name: [0.0] * n for name in NAMES},
    }
    cols["rail"] = [float(r) for r in rails]
    pq.write_table(pa.table(cols), tmp_path / "part-00000.parquet")
    got = sample_payments(tmp_path, n=100)
    assert len(got) == n // 2
    assert all(p["rail"] == int(Rail.WIRE) for p in got)
    assert min(p["ts"] for p in got) > 1_000 + n - 1
    assert set(got[0]) == {
        "payment_id",
        "ts",
        "payer",
        "payee",
        "amount_cents",
        "rail",
        "on_call",
        "remote_access",
        "confirm_s",
        "pasted",
    }
