"""The live map's feed: lookups, the recorded day, joining payments to decisions, the stream."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from fastapi.testclient import TestClient

from scamsim.events import EventType, Rail
from scamsim.labels import Pseudonyms
from scamsim.viz import MULE_FORWARD, ORDINARY, SCAM, Nodes
from streaming import mapfeed
from streaming.events import Event
from streaming.mapfeed import GROUP_CODE, NOT_SCORED, Feed, Lookup

CUSTOMER, ELSEWHERE, SCAM_ACCT, MULE = (
    GROUP_CODE[g] for g in ("customer", "person_elsewhere", "scam_account", "mule")
)


def lookup() -> Lookup:
    # neutral 10 -> point 0 (customer), 20 -> 1 (elsewhere), 30 -> 2 (scam account), 40 -> 3 (mule)
    return Lookup(
        neutral=np.array([10, 20, 30, 40], dtype=np.int64),
        point=np.array([0, 1, 2, 3], dtype=np.int32),
        group=np.array([CUSTOMER, ELSEWHERE, SCAM_ACCT, MULE], dtype=np.uint8),
        flag_ids=np.array([5, 7], dtype=np.int64),
        flags=np.array([SCAM, MULE_FORWARD], dtype=np.uint8),
    )


def event(
    eid: int, payer: int, payee: int, ts: int = 100, kind: int = EventType.PAYMENT, rail: int = 3
) -> Event:
    return Event(eid, ts, int(kind), payer, payee, 5_000, rail, -1, -1, 0, -1, 0, 0, 0, 0)


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_known_accounts_map_to_their_point_and_flags_to_their_payment() -> None:
    lk = lookup()
    assert lk.point_of(30) == 2
    assert lk.flag_of(5) == SCAM
    assert lk.flag_of(7) == MULE_FORWARD
    assert lk.flag_of(6) == ORDINARY
    assert lk.flag_of(99) == ORDINARY


def test_unknown_accounts_get_a_stable_stand_in_of_their_kind() -> None:
    lk = lookup()
    assert lk.point_of(12345) == 1  # someone at another bank
    assert lk.point_of(12345, scam_payee=True) == 2  # a scam gang's fresh account
    assert lk.point_of(12345) == lk.point_of(12345)
    none = np.empty(0, np.int64)
    empty = Lookup(none, none.astype(np.int32), none.astype(np.uint8), none, none.astype(np.uint8))
    assert empty.point_of(1) == 0


def test_lookup_survives_a_save_and_load(tmp_path: Path) -> None:
    lookup().save(tmp_path)
    back = Lookup.load(tmp_path)
    assert back.point_of(40) == 3
    assert back.flag_of(7) == MULE_FORWARD


def test_population_numbers_join_the_runs_neutral_numbers() -> None:
    nodes = Nodes(
        [{"g": "customer", "m": 0}, {"g": "person_elsewhere", "m": 1}, {"g": "mule", "m": 2}],
        {101: 0, 202: 1, 303: 2},
    )
    ids = Pseudonyms(7)
    neutral, point, group = mapfeed.lookup_from_nodes(nodes, ids)
    assert list(neutral) == sorted(neutral)
    for account, p in nodes.index.items():
        k = int(np.searchsorted(neutral, ids([account])[0]))
        assert point[k] == p
    assert list(group) == [CUSTOMER, ELSEWHERE, MULE]


def test_scams_and_mule_forwards_are_told_apart_by_the_payer() -> None:
    truth = pa.table(
        {"event_id": [1, 2, 3, 4], "source": ["customers", "scammers", "mules", "mules"]}
    )
    bank = pa.table(
        {
            "event_id": [1, 2, 3, 4],
            "event_type": pa.array([0, 0, 0, 0], pa.int8()),
            "account": [10, 10, 20, 40],
        }
    )
    groups = {10: CUSTOMER, 20: ELSEWHERE, 40: MULE}
    ids, flags = mapfeed.scam_flags([truth], [bank], lambda a: groups.get(a, -1))
    assert dict(zip(ids.tolist(), flags.tolist(), strict=True)) == {
        2: SCAM,  # a victim here pays the scammer
        3: SCAM,  # a victim at another bank pays a mule here
        4: MULE_FORWARD,  # the mule passes it on
    }
    quiet = pa.table({"event_id": [9], "source": ["customers"]})
    none_ids, _ = mapfeed.scam_flags([quiet], [bank], lambda a: 0)
    assert len(none_ids) == 0


def test_public_files_carry_points_and_fake_details_only() -> None:
    nodes = Nodes(
        [
            {"g": "customer", "id": "C-000001", "name": "Ann Lee", "age": 70, "band": 5,
             "acct_days": 400, "digital": True, "usual": 4_000, "m": 3},
            {"g": "business", "id": "B-000001", "name": "Lee Bakery", "staff": 4,
             "acct_days": 900, "m": 3},
            {"g": "merchant", "m": 1},
        ],
        {},
    )  # fmt: skip
    cols, people = mapfeed.public_nodes(nodes)
    assert cols == {"g": [CUSTOMER, GROUP_CODE["business"], GROUP_CODE["merchant"]], "m": [3, 3, 1]}
    assert people["customer"] == [[0, "C-000001", "Ann Lee", 70, 5, 400, 1, 4_000]]
    assert people["business"] == [[1, "B-000001", "Lee Bakery", 4, 900]]


def test_a_recorded_day_carries_the_live_models_decisions(tmp_path: Path) -> None:
    lk = lookup()
    day = pa.table(
        {
            "event_id": [5, 6, 8],
            "ts": [86_400 + 60, 86_400 + 120, 86_400 + 130],
            "event_type": pa.array([0, 0, 1], pa.int8()),  # 8 is a login
            "account": [10, 20, 10],
            "counterparty": [777, 10, -1],
            "amount_cents": [90_000, 1_500, 0],
            "rail": pa.array([4, 1, 0], pa.int8()),
        }
    )
    folder = tmp_path / "decisions"
    folder.mkdir()
    pq.write_table(
        pa.table({"event_id": [5], "ts": [86_460], "action": ["hold and call"]}),
        folder / "part-00000.parquet",
    )
    pq.write_table(
        pa.table({"event_id": [3], "ts": [100], "action": ["allow"]}),
        folder / "part-00001.parquet",
    )
    decisions = mapfeed.read_decisions(folder, 86_400, 2 * 86_400)
    assert decisions == {5: "hold and call"}
    rows = mapfeed.day_rows(day, decisions, lk, 86_400)
    hold = mapfeed.action_code("hold and call")
    assert rows == [
        [60, 0, 2, 90_000, 4, SCAM, hold],  # unknown payee of a scam -> a scam account
        [120, 1, 0, 1_500, 1, ORDINARY, NOT_SCORED],  # arriving from another bank
    ]
    assert mapfeed.read_decisions_days(folder) == {0, 1}


def test_the_busiest_scam_day_is_picked(tmp_path: Path) -> None:
    lk = lookup()
    quiet, busy = tmp_path / "a.parquet", tmp_path / "b.parquet"
    pq.write_table(pa.table({"event_id": [1, 2]}), quiet)
    pq.write_table(pa.table({"event_id": [5, 6]}), busy)
    assert mapfeed.busiest_scam_day(lk, {0: quiet, 1: busy}, [0, 1, 2]) == 1


def test_payments_out_wait_for_their_decision_and_keep_the_streams_order() -> None:
    clock = Clock()
    feed = Feed(lookup(), clock)
    feed.event(event(1, payer=10, payee=20))  # a customer pays out: scored, so it waits
    feed.event(event(2, payer=20, payee=10, ts=101))  # money arriving: not scored
    feed.event(event(3, payer=10, payee=-1, kind=EventType.LOGIN))  # not a payment
    assert feed.release() == 0
    assert feed.latest_ts == 101
    feed.decision(1, "warn B")
    assert feed.release() == 2
    seq, rows = feed.since(-1)
    assert seq == 2
    assert rows == [
        [100, 0, 1, 5_000, 3, ORDINARY, mapfeed.action_code("warn B")],
        [101, 1, 0, 5_000, 3, ORDINARY, NOT_SCORED],
    ]
    assert feed.since(seq) == (2, [])


def test_card_payments_are_never_scored_so_they_never_wait() -> None:
    feed = Feed(lookup(), Clock())
    feed.event(event(1, payer=10, payee=20, rail=int(Rail.CARD)))  # a customer pays by card
    feed.event(event(2, payer=10, payee=20, ts=101))  # then by P2P: scored, so it waits
    assert feed.release() == 1
    assert feed.since(-1)[1][0][6] == NOT_SCORED


def test_a_decision_that_comes_first_is_kept_and_a_missing_one_times_out() -> None:
    clock = Clock()
    feed = Feed(lookup(), clock)
    feed.decision(5, "hold and call")  # before its payment
    feed.decision(999, "allow")
    feed.event(event(5, payer=10, payee=30))
    assert feed.release() == 1
    assert feed.since(-1)[1][0][5:] == [SCAM, mapfeed.action_code("hold and call")]
    feed.event(event(6, payer=10, payee=20, ts=200))
    assert feed.release() == 0
    clock.now = mapfeed.WAIT_FOR_DECISION_S + 1
    assert feed.release() == 1
    assert feed.stats["timed_out"] == 1
    assert feed.since(1)[1][0][6] == NOT_SCORED
    assert feed.stats["payments"] == 2
    assert feed.stats["decided"] == 0


def test_the_service_streams_rows_and_reports_its_health() -> None:
    feed = Feed(lookup(), Clock())
    feed.event(event(2, payer=20, payee=10))
    feed.release()
    client = TestClient(mapfeed.make_app(feed, rounds=1))
    health = client.get("/health").json()
    assert health["latest_ts"] == 100
    assert health["viewers"] == 0
    with client.stream("GET", "/feed") as r:
        assert r.headers["content-type"].startswith("text/event-stream")
        text = "".join(r.iter_text())
    data = json.loads(text.split("data: ", 1)[1].split("\n", 1)[0])
    assert data == {"t": 100, "rows": [[100, 1, 0, 5_000, 3, ORDINARY, NOT_SCORED]]}
    assert client.get("/health").json()["viewers"] == 0
    assert client.post("/feed").status_code == 405  # read-only


def test_the_service_refuses_when_full_or_not_ready(monkeypatch: pytest.MonkeyPatch) -> None:
    assert TestClient(mapfeed.make_app(Feed(lookup()))).get("/health").status_code == 200
    monkeypatch.setattr(mapfeed, "MAX_VIEWERS", 0)
    assert TestClient(mapfeed.make_app(Feed(lookup()))).get("/feed").status_code == 503


def test_the_population_job_respects_quiet_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[bool] = []
    monkeypatch.setattr(mapfeed, "build", lambda *a: called.append(True))
    wednesday_morning = datetime(2026, 12, 23, 9, 0, tzinfo=ZoneInfo("America/Chicago"))
    assert mapfeed.main(["nodes", "run"], now=wednesday_morning) == 0
    assert called == []
    assert mapfeed.main(["nodes", "run", "--on-pc"], now=wednesday_morning) == 0
    assert called == [True]


def test_the_day_command_writes_the_fallback_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = tmp_path / "run"
    (run / "bank" / "events" / "month=01").mkdir(parents=True)
    (run / "manifest.json").write_text(
        json.dumps({"config": {"start_date": "2025-01-01"}}), encoding="utf-8"
    )
    pq.write_table(
        pa.table(
            {
                "event_id": [5],
                "ts": [86_400 + 3_600],
                "event_type": pa.array([0], pa.int8()),
                "account": [10],
                "counterparty": [30],
                "amount_cents": [50_000],
                "rail": pa.array([4], pa.int8()),
            }
        ),
        run / "bank" / "events" / "month=01" / "2025-01-02.parquet",
    )
    decisions = tmp_path / "decisions"
    decisions.mkdir()
    pq.write_table(
        pa.table({"event_id": [5], "ts": [90_000], "action": ["warn B"]}),
        decisions / "part-00000.parquet",
    )
    private = tmp_path / "private"
    lookup().save(private)
    monkeypatch.setattr(mapfeed, "PRIVATE", private)
    out = tmp_path / "site"
    assert mapfeed.main(["day", str(run), "--decisions", str(decisions), "--out", str(out)]) == 0
    rows = json.loads((out / "events.json").read_text(encoding="utf-8"))
    assert rows == [[3_600, 0, 2, 50_000, 4, SCAM, mapfeed.action_code("warn B")]]
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    assert meta["day"] == "Thursday 2 January 2025"
    assert meta["day_index"] == 1
    assert meta["events"] == 1
    assert meta["events_source"] == "simulated"


def test_actions_are_coded_in_the_policys_order() -> None:
    assert mapfeed.action_code("allow (rail not acted on)") == mapfeed.action_code("allow") == 0
    assert mapfeed.action_code("hold and call") == 5
    assert mapfeed.action_code(None) == NOT_SCORED
    assert mapfeed.action_code("something new") == NOT_SCORED
