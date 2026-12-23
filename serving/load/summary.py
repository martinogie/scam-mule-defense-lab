"""Load-test shapes, sample payments and the latency summary (Phase 6 step 6).

The pass rule (Martins, 23 Dec 2026): **50 scored payments a second for 10 minutes, and the
caller-side p99 under 100 ms.** p99 means 99 of every 100 requests were answered within that
time, measured by the load generator (what a payment system calling the service would see), not
the service's own timing. Two more runs show the limits:
- **step-up:** 25, 50, 100, 150, 200, 300 and 400 a second, 90 s each: where p99 crosses 100 ms;
- **burst:** 50 a second, then 200 a second for 30 s (like a batch file landing), then 50 again.

Every request's time is kept (not Locust's rounded percentiles) and summarised per stage here.
"""

from __future__ import annotations

import argparse
import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from features.definitions import NAMES
from scamsim.bank import FINAL_RAILS

P99_LIMIT_MS = 100.0
TARGET_RATE = 50


@dataclass(frozen=True)
class Stage:
    name: str
    seconds: int
    rate: int  # requests a second


SHAPES: dict[str, tuple[Stage, ...]] = {
    "target": (Stage("warm-up", 30, TARGET_RATE), Stage("target 50/s", 600, TARGET_RATE)),
    "stepup": tuple(Stage(f"{r}/s", 90, r) for r in (25, 50, 100, 150, 200, 300, 400)),
    "burst": (
        Stage("before 50/s", 60, 50),
        Stage("burst 200/s", 30, 200),
        Stage("after 50/s", 60, 50),
    ),
}
WARM_UP = {"warm-up"}


def stage_at(shape: tuple[Stage, ...], t: float) -> Stage | None:
    """The stage running `t` seconds after the start (None once the shape is over)."""
    end = 0.0
    for s in shape:
        end += s.seconds
        if t < end:
            return s
    return None


def sample_payments(decisions: Path, n: int = 5_000, seed: int = 0) -> list[dict[str, Any]]:
    """Real payments from the recorded stream (payers that bank here, rails the bank acts on),
    sent as if made just after the replayed period: the next minutes of the bank's day."""
    keep = ["payer", "payee", "amount_cents", "ts", "rail", *NAMES[-4:]]
    # Only the columns needed: a full-size recording has millions of rows and 30+ columns.
    t = pa.concat_tables(
        [pq.read_table(f, columns=keep) for f in sorted(decisions.glob("*.parquet"))]
    )
    cols = {c: t[c].to_numpy() for c in ("payer", "payee", "amount_cents", "ts", *NAMES[-4:])}
    rail = t["rail"].to_numpy().astype(np.int64)  # the recorded feature is the rail code
    final = np.flatnonzero(np.isin(rail, FINAL_RAILS))
    rng = np.random.default_rng(seed)
    pick = rng.choice(final, size=min(n, len(final)), replace=False)
    end = int(cols["ts"].max())
    return [
        {
            "payment_id": -1,
            "ts": end + 1 + k,
            "payer": int(cols["payer"][i]),
            "payee": int(cols["payee"][i]),
            "amount_cents": int(cols["amount_cents"][i]),
            "rail": int(rail[i]),
            "on_call": int(cols["on_call"][i]),
            "remote_access": int(cols["remote_access"][i]),
            "confirm_s": int(cols["confirm_s"][i]),
            "pasted": int(cols["pasted"][i]),
        }
        for k, i in enumerate(pick.tolist())
    ]


def percentile(values: list[float], q: float) -> float:
    """Nearest-rank percentile: the smallest value with at least q% of values at or below it."""
    if not values:
        return math.nan
    ordered = sorted(values)
    k = max(1, math.ceil(q / 100 * len(ordered)))
    return ordered[k - 1]


def summarise(
    records: Sequence[tuple[float, str, float, bool, float | None]], shape_name: str
) -> dict[str, Any]:
    """records: (seconds since start, stage, caller ms, ok, service ms) for every request."""
    shape = SHAPES[shape_name]
    out: dict[str, Any] = {
        "shape": shape_name,
        "p99_limit_ms": P99_LIMIT_MS,
        "note": "All figures come from the calibrated simulation (synthetic data).",
        "stages": [],
    }
    for s in shape:
        rows = [r for r in records if r[1] == s.name]
        ok = [r[2] for r in rows if r[3]]
        served = [r[4] for r in rows if r[3] and r[4] is not None]
        p99 = percentile(ok, 99)
        out["stages"].append(
            {
                "stage": s.name,
                "target_rate": s.rate,
                "seconds": s.seconds,
                "requests": len(rows),
                "achieved_rate": round(len(rows) / s.seconds, 1),
                "failures": sum(1 for r in rows if not r[3]),
                "caller_ms": {
                    "p50": round(percentile(ok, 50), 2),
                    "p95": round(percentile(ok, 95), 2),
                    "p99": round(p99, 2),
                    "max": round(max(ok), 2) if ok else math.nan,
                },
                "service_ms_p99": round(percentile(served, 99), 2),
                "p99_under_limit": bool(ok) and p99 < P99_LIMIT_MS,
                "warm_up": s.name in WARM_UP,
            }
        )
    scored = [s for s in out["stages"] if not s["warm_up"]]
    if shape_name == "target":
        t = scored[0]
        out["passed"] = bool(
            t["p99_under_limit"] and t["failures"] == 0 and t["achieved_rate"] >= 0.98 * TARGET_RATE
        )
    else:
        under = [s["target_rate"] for s in scored if s["p99_under_limit"] and s["failures"] == 0]
        out["highest_rate_with_p99_under_limit"] = max(under) if under else 0
    return out


def write(summary: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:  # pragma: no cover - reads a full recording
    parser = argparse.ArgumentParser(description="Pick the load test's sample payments.")
    parser.add_argument("--decisions", type=Path, required=True, help="data/stream/<tag>/decisions")
    parser.add_argument("--out", type=Path, default=Path("data/stream/load/payments.json"))
    parser.add_argument("--n", type=int, default=5_000)
    args = parser.parse_args(argv)
    payments = sample_payments(args.decisions, args.n)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payments) + "\n", encoding="utf-8")
    print(f"wrote {len(payments):,} payments to {args.out}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
