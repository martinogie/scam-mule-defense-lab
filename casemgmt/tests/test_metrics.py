from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psycopg
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from casemgmt import calls, fill, metrics
from casemgmt.queue import NewItem, record

T0 = datetime(2025, 1, 1, tzinfo=UTC)
DAY = 86_400


def held(i: int, who: str, coached: bool = False) -> fill.Prepared:
    answer = calls.answer(who, str(i), scam_type="romance", coached=coached)
    return fill.Prepared(
        NewItem("held_payment", f"p-{i}", f"A-{i}", T0, f"held {i}", 1_000_00 * i),
        truth=who,
        truth_detail={"coached": coached} if who == "scammers" else {},
        answer=answer,
        analyst_outcome=fill.hold_outcome(answer),
    )


def mule(account: int, day: int, truth: str, outcome: str) -> fill.Prepared:
    return fill.Prepared(
        NewItem(
            "mule_freeze",
            f"account-{account}-day-{day}",
            f"A-{account}",
            T0 + timedelta(days=day),
            "mule",
        ),
        truth=truth,
        analyst_outcome=outcome,
    )


def hit(i: int, truth: str, outcome: str) -> fill.Prepared:
    return fill.Prepared(
        NewItem("sanctions_hit", f"s-{i}", f"N-{i}", T0, "hit"),
        truth=truth,
        analyst_outcome=outcome,
    )


@pytest.fixture
def forwards(tmp_path: Path) -> Path:
    # mule 50 forwards on day 1 (before its noon freeze on day 2) and on day 5 (after it)
    path = tmp_path / "forwards.parquet"
    pq.write_table(
        pa.table(
            {
                "account": pa.array([50, 50, 60], pa.int64()),
                "ts": pa.array([1 * DAY, 5 * DAY, 3 * DAY], pa.int64()),
                "cents": pa.array([300_00, 700_00, 900_00], pa.int64()),
            }
        ),
        path,
    )
    return path


def test_the_measures(db: psycopg.Connection, forwards: Path) -> None:
    fill.write(
        db,
        [
            held(1, "customers"),
            held(2, "scammers", coached=True),  # insists: released
            held(3, "scammers", coached=False),  # tells: stopped
            held(4, "fraudsters"),  # stopped
            held(5, "customers"),  # worked by the person
            mule(50, 2, "mule", "frozen"),
            mule(70, 2, "honest", "cleared"),
            mule(60, 4, "mule", "cleared"),
            hit(1, "planted", "confirmed"),
            hit(2, "namesake", "cleared"),
        ],
    )
    db.execute(
        "insert into simulation.assignments (item_id, kind, reviewer)"
        " select item_id, kind, 'martins' from fraud_ops.items where source_ref = 'p-5'"
    )
    fill.work_the_rest(db)
    person = db.execute("select item_id from fraud_ops.items where source_ref = 'p-5'").fetchone()
    assert person is not None
    start = datetime(2026, 12, 30, 10, tzinfo=UTC)
    record(db, person[0], "opened", "martins", start)
    record(db, person[0], "decided", "martins", start + timedelta(minutes=4), outcome="stopped")

    m = metrics.measure(db, forwards)
    assert m["audit"]["ok"]
    assert m["audit"]["last_seq"] == m["audit"]["events"]
    assert len(m["audit"]["final_fingerprint"]) == 64
    a = m["held_payment"]["simulated analyst"]
    assert (a["decided"], a["released"], a["stopped"]) == (4, 2, 2)
    assert a["stopped_really_bad"] == 2
    assert a["bad_released"] == 1
    assert a["bad_released_coached"] == 1
    assert a["dollars_stopped_bad"] == 3_000 + 4_000
    assert a["dollars_released_bad"] == 2_000
    p = m["held_payment"]["person"]
    assert (p["stopped"], p["stopped_genuine"]) == (1, 1)
    assert m["held_payment"]["person_minutes_to_decide"] == {"n": 1, "median": 4.0, "max": 4.0}
    mu = m["mule_freeze"]["simulated analyst"]
    assert (mu["frozen_real_mules"], mu["frozen_honest"], mu["cleared_real_mules"]) == (1, 0, 1)
    assert mu["dollars_forwarded_before_freeze"] == 300
    assert mu["dollars_stopped_by_freezes"] == 700
    s = m["sanctions_hit"]["simulated analyst"]
    assert (s["planted"], s["planted_confirmed"], s["namesakes_confirmed"]) == (1, 1, 0)


def test_the_command_writes_the_file(
    db: psycopg.Connection,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    forwards: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from casemgmt import db as dbmod

    class Same:
        def __enter__(self) -> psycopg.Connection:
            return db

        def __exit__(self, *a: object) -> None:
            return None

    monkeypatch.setattr(dbmod, "connect", lambda: Same())
    monkeypatch.setattr(metrics, "FORWARDS", forwards)
    out = tmp_path / "m.json"
    assert metrics.main(["--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["audit"]["items"] == 0
    assert "final_fingerprint" in capsys.readouterr().out
