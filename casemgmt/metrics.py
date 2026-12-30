"""Phase 7 step 7: what the fraud-ops queue achieved, and whether its audit trail holds.

Measures fixed in docs/experiments/phase7_queue_plan.md section 5 before the queue was filled:
- time to decision on held payments: only from items a person worked (real handling time);
- share of holds released and stopped, and how many stopped holds were really bad, for the
  simulated analyst and for the person separately (the simulation's truth scores them here);
- dollars stopped by mule freezes (money a frozen mule would have forwarded after the freeze);
- sanctions hits confirmed and cleared, against the planted truth;
- the audit traceability check, and the final fingerprint of the chain.

Run: `python -m casemgmt.metrics [--out docs/reviews/phase7_queue_metrics.json]`.
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import psycopg
import pyarrow.parquet as pq

from casemgmt import audit

BAD_PAYERS = ("scammers", "fraudsters", "mules")  # who really made a held payment
FORWARDS = Path("data/features/mule-full-seed20261129-24m-forwards.parquet")
RUN_START = datetime(2025, 1, 1, tzinfo=UTC)  # the run's first midnight (fill.run_start)


def _rows(conn: psycopg.Connection, kind: str) -> list[dict[str, Any]]:
    cur = conn.execute(
        "select i.item_id, i.customer_ref, i.amount_cents, i.raised_at, s.outcome, s.decided_by,"
        " s.decided_at, s.first_touched_at, t.truth, t.detail,"
        " extract(epoch from i.raised_at - %s)::bigint as sim_ts"
        " from fraud_ops.items i join fraud_ops.item_state s using (item_id)"
        " join simulation.item_truth t using (item_id)"
        " where i.kind = %s and s.status = 'decided' order by i.item_id",
        (RUN_START, kind),
    )
    names = [d.name for d in cur.description or []]
    return [dict(zip(names, r, strict=True)) for r in cur.fetchall()]


def _by_actor(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        out["person" if r["decided_by"] != "simulated-analyst" else "simulated analyst"].append(r)
    return dict(out)


def handling_minutes(conn: psycopg.Connection, kind: str) -> list[float]:
    """Minutes from a person opening an item to their decision (real time, not simulated)."""
    rows = conn.execute(
        "select extract(epoch from s.decided_at - s.first_touched_at) / 60"
        " from fraud_ops.item_state s join fraud_ops.items i using (item_id)"
        " where i.kind = %s and s.status = 'decided' and s.decided_by <> 'simulated-analyst'",
        (kind,),
    ).fetchall()
    return [round(float(r[0]), 2) for r in rows]


def held(rows: list[dict[str, Any]]) -> dict[str, Any]:
    stopped = [r for r in rows if r["outcome"] == "stopped"]
    released = [r for r in rows if r["outcome"] == "released"]
    bad_stopped = [r for r in stopped if r["truth"] in BAD_PAYERS]
    bad_released = [r for r in released if r["truth"] in BAD_PAYERS]
    return {
        "decided": len(rows),
        "released": len(released),
        "stopped": len(stopped),
        "released_share": round(len(released) / len(rows), 4) if rows else None,
        "stopped_really_bad": len(bad_stopped),
        "stopped_genuine": len(stopped) - len(bad_stopped),
        "bad_released": len(bad_released),
        "bad_released_by_who": dict(Counter(r["truth"] for r in bad_released)),
        "bad_released_coached": sum(1 for r in bad_released if r["detail"].get("coached")),
        "dollars_stopped_bad": round(sum(r["amount_cents"] for r in bad_stopped) / 100),
        "dollars_released_bad": round(sum(r["amount_cents"] for r in bad_released) / 100),
    }


def forwarded_after(frozen: dict[int, int], forwards: Path = FORWARDS) -> tuple[float, float]:
    """(dollars frozen mules forwarded before their freeze, dollars they would have forwarded
    after it), from the simulation's record of every mule forward."""
    f = pq.read_table(forwards)
    acc = f["account"].to_numpy().astype(np.int64)
    ts = f["ts"].to_numpy().astype(np.int64)
    cents = f["cents"].to_numpy().astype(np.int64)
    when = np.array([frozen.get(int(a), np.iinfo(np.int64).max) for a in acc], dtype=np.int64)
    known = np.isin(acc, np.fromiter(frozen, dtype=np.int64, count=len(frozen)))
    before = float(cents[known & (ts < when)].sum()) / 100
    after = float(cents[known & (ts >= when)].sum()) / 100
    return before, after


def mules(rows: list[dict[str, Any]], forwards: Path = FORWARDS) -> dict[str, Any]:
    from models.mule.features import HOUR
    from models.mule.review import REVIEW_HOUR

    frozen_rows = [r for r in rows if r["outcome"] == "frozen"]
    frozen: dict[int, int] = {}
    for r in frozen_rows:
        if r["truth"] != "mule":
            continue
        account = int(r["customer_ref"].removeprefix("A-"))  # set by casemgmt.fill
        frozen.setdefault(account, int(r["sim_ts"]) + REVIEW_HOUR * HOUR)
    before, after = forwarded_after(frozen, forwards) if frozen else (0.0, 0.0)
    return {
        "decided": len(rows),
        "frozen": len(frozen_rows),
        "frozen_real_mules": sum(1 for r in frozen_rows if r["truth"] == "mule"),
        "frozen_honest": sum(1 for r in frozen_rows if r["truth"] != "mule"),
        "cleared_real_mules": sum(
            1 for r in rows if r["outcome"] == "cleared" and r["truth"] == "mule"
        ),
        "dollars_forwarded_before_freeze": round(before),
        "dollars_stopped_by_freezes": round(after),
    }


def sanctions(rows: list[dict[str, Any]]) -> dict[str, Any]:
    planted = [r for r in rows if r["truth"] == "planted"]
    return {
        "decided": len(rows),
        "planted": len(planted),
        "planted_confirmed": sum(1 for r in planted if r["outcome"] == "confirmed"),
        "namesakes": len(rows) - len(planted),
        "namesakes_confirmed": sum(
            1 for r in rows if r["truth"] != "planted" and r["outcome"] == "confirmed"
        ),
    }


def measure(conn: psycopg.Connection, forwards: Path = FORWARDS) -> dict[str, Any]:
    report = audit.verify(conn)
    last = conn.execute(
        "select seq, hash from fraud_ops.audit_events order by seq desc limit 1"
    ).fetchone()
    out: dict[str, Any] = {
        "note": "All figures come from the calibrated simulation (synthetic data); sanctions hits"
        " are made-up names screened against the real lists, with planted altered listed names.",
        "audit": {
            "items": report.items,
            "events": report.events,
            "decided": report.decided,
            "ok": report.ok,
            "problems": report.problems[:20],
            "last_seq": last[0] if last else 0,
            "final_fingerprint": last[1] if last else audit.GENESIS,
        },
    }
    measures = {"held_payment": held, "sanctions_hit": sanctions}
    for kind in ("held_payment", "mule_freeze", "sanctions_hit"):
        groups = _by_actor(_rows(conn, kind))
        out[kind] = {
            who: (mules(rows, forwards) if kind == "mule_freeze" else measures[kind](rows))
            for who, rows in groups.items()
        }
        times = handling_minutes(conn, kind)
        if times:
            out[kind]["person_minutes_to_decide"] = {
                "n": len(times),
                "median": statistics.median(times),
                "max": max(times),
            }
    return out


def main(argv: list[str] | None = None) -> int:
    from casemgmt.db import connect

    parser = argparse.ArgumentParser(description="Phase 7 fraud-ops measures.")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    with connect() as conn:
        result = measure(conn, FORWARDS)
    text = json.dumps(result, indent=2, default=str) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0 if result["audit"]["ok"] else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
