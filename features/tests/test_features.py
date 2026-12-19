"""Phase 3 step 2: the shared features, live and offline, agree and use nothing from the future."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq
import pytest

import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
from features.build import FeatureSink, bank_accounts, concat, main
from features.definitions import ADDED_CAP, FEATURES, NAMES, ROW_COLUMNS
from features.offline import compute
from features.online import Accounts, OnlineFeatures
from scamsim.config import load_config
from scamsim.engine import MemorySink, Simulation, TeeSink
from scamsim.events import EventType, Rail
from scamsim.labels import BANK_EVENT_COLUMNS, Pseudonyms, bank_events
from scamsim.schedule_guard import CHICAGO

SMALL = replace(load_config("dev"), customers=3_000, businesses=150, months=1)
TOLERANCE = 1e-6  # running sums vs cumulative sums differ only by floating-point rounding
TUESDAY_MORNING = datetime(2026, 12, 1, 9, tzinfo=CHICAGO)


@pytest.fixture(scope="module")
def run() -> dict[str, Any]:
    sim = Simulation(SMALL)
    memory, sink = MemorySink(), FeatureSink(sim, None)
    world = sim.run(TeeSink(memory, sink))
    ids = Pseudonyms(SMALL.seed)
    events = concat([bank_events(r, ids) for r in memory.days])
    accounts, table = bank_accounts(world, ids)
    return {
        "sim": sim,
        "live": concat(sink.days),
        "events": events,
        "accounts": accounts,
        "table": table,
        "sink": sink,
    }


def test_live_and_offline_features_match(run: dict[str, Any]) -> None:
    live = run["live"]
    offline = compute(run["events"], run["accounts"], SMALL.start_date)
    assert len(live["event_id"]) > 1_000
    assert np.array_equal(live["event_id"], offline["event_id"])
    for name in NAMES:
        assert np.allclose(live[name], offline[name], atol=TOLERANCE, rtol=0), name


def test_the_table_has_the_shared_columns_in_order(run: dict[str, Any]) -> None:
    assert tuple(run["live"]) == (*ROW_COLUMNS, *NAMES)
    assert len(FEATURES) == len(NAMES) == 25
    assert not any("age_band" in n or n == "age" for n in NAMES)  # age is not a model input


def test_features_use_no_future(run: dict[str, Any]) -> None:
    """Features for the first 10 days are the same whether or not the next days exist."""
    events = run["events"]
    cutoff = 10 * 86_400
    early = {k: v[events["ts"] < cutoff] for k, v in events.items()}
    full = compute(events, run["accounts"], SMALL.start_date)
    part = compute(early, run["accounts"], SMALL.start_date)
    n = len(part["event_id"])
    for name in NAMES:
        assert np.allclose(full[name][:n], part[name], atol=TOLERANCE, rtol=0), name


def _events(rows: list[tuple[int, int, int, int, int, int, int]]) -> dict[str, np.ndarray]:
    """rows: (ts, type, account, counterparty, cents, rail, device)"""
    cols = list(zip(*rows, strict=True))
    n = len(rows)
    out: dict[str, np.ndarray] = {
        "event_id": np.arange(n, dtype=np.int64),
        "ts": np.array(cols[0], dtype=np.int64),
        "event_type": np.array(cols[1], dtype=np.int8),
        "account": np.array(cols[2], dtype=np.int64),
        "counterparty": np.array(cols[3], dtype=np.int64),
        "amount_cents": np.array(cols[4], dtype=np.int64),
        "rail": np.array(cols[5], dtype=np.int8),
        "device": np.array(cols[6], dtype=np.int64),
        "ip": np.full(n, -1, dtype=np.int64),
        "claim": np.where(np.array(cols[1]) == EventType.REPORT, 1, -1).astype(np.int8),
        "reported_type": np.where(np.array(cols[1]) == EventType.REPORT, 0, -1).astype(np.int8),
    }
    for name in ("on_call", "remote_access", "confirm_s", "pasted"):
        out[name] = np.full(n, -1, dtype=np.int16 if name == "confirm_s" else np.int8)
    assert set(out) == set(BANK_EVENT_COLUMNS)
    return out


def test_hand_built_story_gives_the_expected_features() -> None:
    me, other, payee, crook = 1, 2, 9, 7
    pay, new, login, report = (
        int(EventType.PAYMENT),
        int(EventType.NEW_PAYEE),
        int(EventType.LOGIN),
        int(EventType.REPORT),
    )
    p2p, rtp = int(Rail.P2P), int(Rail.RTP)
    e = _events(
        [
            (100, login, me, -1, 0, -1, 55),  # first time this device is seen
            (200, pay, other, payee, 10_000, p2p, -1),  # someone else pays the payee
            (300, report, other, crook, 5_000, p2p, -1),  # crook reported
            (1_000, new, me, payee, 0, -1, -1),
            (1_600, pay, me, payee, 10_000, rtp, -1),  # $100: first payment, new payee
            (1_600, pay, me, payee, 40_000, rtp, -1),  # same second: doesn't see the one above
            (2_000, pay, me, payee, 80_000, rtp, -1),  # escalation over the last ($400)
            (2_100, pay, me, crook, 1_000, p2p, -1),  # payee reported before
        ]
    )
    accounts = Accounts({me: -100, other: -50})
    for f in (
        compute(e, accounts, date(2025, 1, 6)),
        OnlineFeatures(accounts, date(2025, 1, 6)).day(e),
    ):
        assert f["event_id"].tolist() == [1, 4, 5, 6, 7]  # the other customer's payment too
        assert f["payee_new_24h"].tolist() == [0, 1, 1, 1, 0]
        assert f["secs_since_payee_added"].tolist() == [-1, 600, 600, 1_000, -1]
        assert f["first_payment_to_payee"].tolist() == [1, 1, 1, 0, 1]
        assert f["prior_payments_to_payee"].tolist() == [0, 0, 0, 2, 0]
        assert f["escalation"][3] == pytest.approx(np.log(800 / 400))
        assert f["payer_count_1h"].tolist() == [0, 0, 0, 2, 3]
        assert f["payee_distinct_payers"].tolist() == [0, 1, 1, 2, 0]  # this customer paid it too
        assert f["payee_reported_before"].tolist() == [0, 0, 0, 0, 1]
        assert f["new_device_login_24h"].tolist() == [0, 1, 1, 1, 1]
        assert f["payer_account_age_days"].tolist() == [50, 100, 100, 100, 100]
        assert f["payee_at_bank"].tolist() == [0, 0, 0, 0, 0]
        assert f["weekend"].tolist() == [0, 0, 0, 0, 0]  # 6 Jan 2025 was a Monday


def test_payees_set_up_before_the_run_count_as_added_long_ago() -> None:
    """Timing fix (11 Dec 2026): a payee on file from before the history starts reads as added at
    the cap, not "never added"; a payee added during the run still reads its real gap."""
    pay, new, p2p = int(EventType.PAYMENT), int(EventType.NEW_PAYEE), int(Rail.P2P)
    e = _events(
        [
            (100, pay, 1, 7, 5_000, p2p, -1),  # set up before the run
            (200, pay, 1, 8, 5_000, p2p, -1),  # never set up (e.g. not on file)
            (300, new, 1, 7, 0, -1, -1),  # set up again during the run
            (900, pay, 1, 7, 5_000, p2p, -1),
        ]
    )
    accounts = Accounts({1: 0}, frozenset({(1, 7)}))
    for f in (
        compute(e, accounts, date(2025, 1, 6)),
        OnlineFeatures(accounts, date(2025, 1, 6)).day(e),
    ):
        assert f["secs_since_payee_added"].tolist() == [ADDED_CAP, -1, 600]
        assert f["payee_new_24h"].tolist() == [0, 0, 1]


def test_only_our_customers_non_card_payments_are_scored() -> None:
    e = _events(
        [
            (10, int(EventType.PAYMENT), 1, 9, 5_000, int(Rail.CARD), -1),
            (20, int(EventType.PAYMENT), 3, 1, 5_000, int(Rail.ACH), -1),  # an outside payer
            (30, int(EventType.PAYMENT), 1, 9, 5_000, int(Rail.WIRE), -1),
        ]
    )
    f = compute(e, Accounts({1: 0}), date(2025, 1, 1))
    assert f["event_id"].tolist() == [2]
    assert f["payee_distinct_payers"].tolist() == [0]


def test_the_build_writes_bank_and_truth_apart(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "f"
    argv = ["--size", "dev", "--months", "1", "--seed", "7", "--out", str(out)]
    assert main(argv, now=TUESDAY_MORNING) == 0
    days = sorted((out / "bank" / "features").rglob("*.parquet"))
    assert len(days) == 31
    assert tuple(pq.read_schema(days[0]).names) == (*ROW_COLUMNS, *NAMES)
    truth = pq.read_table(out / "truth" / "scored" / "month=01.parquet")
    assert set(truth.column_names) == {"event_id", "kind", "case", "scam_type"}
    assert set(truth["kind"].to_pylist()) <= {1, 2, 3}
    reports = pq.read_table(out / "bank" / "reports" / "month=01.parquet")
    kinds = pq.read_table(out / "truth" / "accounts.parquet")
    assert set(kinds.column_names) == {"account", "kind", "owner"}
    assert "report_ts" in reports.column_names
    accounts = pq.read_table(out / "bank" / "accounts.parquet")
    assert accounts.num_rows > 10_000
    m = json.loads((out / "manifest.json").read_text("utf-8"))
    assert m["scored_payments"] == sum(pq.read_metadata(d).num_rows for d in days)
    assert m["config"]["seed"] == 7  # a fresh period: the seed can be chosen
    with pytest.raises(FileExistsError):
        FeatureSink(Simulation(SMALL), out)
    assert "scored payments written" in capsys.readouterr().out


def test_truth_marks_scam_victim_payments(run: dict[str, Any]) -> None:
    truth = concat(run["sink"].truth)
    assert len(truth["event_id"]) > 0
    scams = truth["kind"] == 1
    assert (truth["case"][scams] >= 0).all()
    assert set(np.unique(truth["event_id"])) <= set(run["live"]["event_id"].tolist())


def test_the_build_skips_in_quiet_windows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "q"
    wednesday = datetime(2026, 12, 2, 9, tzinfo=CHICAGO)
    assert main(["--size", "dev", "--months", "1", "--out", str(out)], now=wednesday) == 0
    assert not out.exists()
    assert "quiet" in capsys.readouterr().out.lower()
