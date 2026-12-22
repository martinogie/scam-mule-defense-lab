"""Step 7: the run written to Parquet (bank and truth apart), the live feed, and repeatability."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import pytest

import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
from scamsim.config import load_config
from scamsim.engine import Simulation
from scamsim.labels import (
    ACCOUNT_COLUMNS,
    BANK_DECISION_COLUMNS,
    BANK_EVENT_COLUMNS,
    KNOWN_MULE_COLUMNS,
)
from scamsim.output import ROLES, OutputExistsError, ParquetSink, default_folder, read_events
from scamsim.repeat import main as repeat_main
from scamsim.repeat import written_run
from scamsim.replay import main as replay_main
from scamsim.replay import replay
from scamsim.run import main as run_main
from scamsim.schedule_guard import CHICAGO

SMALL = replace(load_config("dev"), customers=3_000, businesses=150, months=2)
TUESDAY_MORNING = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
WEDNESDAY_MORNING = datetime(2026, 12, 2, 9, 0, tzinfo=CHICAGO)


@pytest.fixture(scope="module")
def written(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Simulation]:
    folder = tmp_path_factory.mktemp("run") / "small"
    sim = Simulation(SMALL)
    sim.run(ParquetSink(sim, folder), days=40)  # stops part-way through the second month
    return folder, sim


def test_each_day_goes_into_its_month_folder(written: tuple[Path, Simulation]) -> None:
    folder, _ = written
    days = sorted((folder / "bank" / "events").rglob("*.parquet"))
    assert len(days) == 40
    assert {p.parent.name for p in days} == {"month=01", "month=02"}
    assert days[0].name == f"{SMALL.start_date}.parquet"
    assert len(list((folder / "truth" / "events").rglob("*.parquet"))) == 40


def test_bank_tables_have_only_the_allowed_columns(written: tuple[Path, Simulation]) -> None:
    folder, _ = written
    one_day = next((folder / "bank" / "events").rglob("*.parquet"))
    assert tuple(pq.read_schema(one_day).names) == BANK_EVENT_COLUMNS
    decisions = sorted((folder / "bank" / "decisions").glob("*.parquet"))
    for d in decisions:
        assert tuple(pq.read_schema(d).names) == BANK_DECISION_COLUMNS
    known = pq.read_table(folder / "bank" / "known_mules.parquet")
    assert tuple(known.column_names) == KNOWN_MULE_COLUMNS
    for path in (folder / "bank").rglob("*.parquet"):
        assert "source" not in pq.read_schema(path).names


def test_the_accounts_table_gives_no_mule_away(written: tuple[Path, Simulation]) -> None:
    """Phase 5: the bank's account records hold nothing that is missing or different only for
    mules (no age band; every account has a phone and an opening day)."""
    folder, sim = written
    accounts = pq.read_table(folder / "bank" / "accounts.parquet")
    assert tuple(accounts.column_names) == ACCOUNT_COLUMNS
    a = accounts.to_pydict()
    assert set(a["kind"]) == {"customer", "business"}
    assert min(a["phone"]) >= 0
    mules = pq.read_table(folder / "truth" / "mules.parquet")["account"].to_numpy()
    ours = np.array(a["account"])
    here = mules[np.isin(mules, ours)]
    assert len(here) > 0  # the mules' own accounts are the bank's accounts too
    raw = set(sim.world.accounts.ids().tolist())
    assert not set(a["account"]) & raw  # neutral numbers only


def test_the_roles_table_names_the_honest_lookalikes(written: tuple[Path, Simulation]) -> None:
    folder, _ = written
    roles = pq.read_table(folder / "truth" / "roles.parquet").to_pydict()
    assert set(roles["role"]) <= set(ROLES)
    for role in ("landlord", "online seller", "partner banking here"):
        assert role in roles["role"]
    ours = set(pq.read_table(folder / "bank" / "accounts.parquet")["account"].to_pylist())
    assert set(roles["account"]) <= ours


def test_the_partial_last_month_keeps_its_decisions(written: tuple[Path, Simulation]) -> None:
    folder, sim = written
    assert sim.bank is not None
    files = sorted((folder / "bank" / "decisions").glob("*.parquet"))
    total = sum(pq.read_metadata(f).num_rows for f in files)
    assert total == len(sim.bank.decisions)


def test_truth_tables_use_the_same_neutral_numbers(written: tuple[Path, Simulation]) -> None:
    folder, sim = written
    raw = set(sim.world.accounts.ids().tolist())
    for name in ("scam_cases", "fraud_cases"):
        victims = pq.read_table(folder / "truth" / f"{name}.parquet")["victim"].to_numpy()
        assert not set(victims.tolist()) & raw
    bank_accounts = set(read_events(folder)["account"].to_numpy().tolist())
    fraud_victims = pq.read_table(folder / "truth" / "fraud_cases.parquet")["victim"].to_numpy()
    started = pq.read_table(folder / "truth" / "fraud_cases.parquet")["start_day"].to_numpy()
    early = fraud_victims[started < 30]
    if len(early):  # a fraud victim from early in the run appears in the bank's own events
        assert set(early.tolist()) & bank_accounts


def test_truth_events_join_the_bank_events_one_to_one(written: tuple[Path, Simulation]) -> None:
    folder, _ = written
    bank, truth = read_events(folder, "bank"), read_events(folder, "truth")
    assert np.array_equal(bank["event_id"].to_numpy(), truth["event_id"].to_numpy())
    assert set(truth["source"].to_pylist()) <= {
        "customers",
        "businesses",
        "outside",
        "scammers",
        "mules",
        "fraudsters",
    }


def test_the_manifest_counts_rows_and_holds_the_fingerprint(
    written: tuple[Path, Simulation],
) -> None:
    folder, _ = written
    m = json.loads((folder / "manifest.json").read_text("utf-8"))
    assert m["rows"]["bank/events"] == read_events(folder).num_rows
    assert len(m["fingerprint"]) == 64
    assert m["bytes"] > 0
    assert m["config"]["seed"] == SMALL.seed


def test_a_run_is_never_written_over_another(written: tuple[Path, Simulation]) -> None:
    folder, _ = written
    with pytest.raises(OutputExistsError):
        ParquetSink(Simulation(SMALL), folder)


def test_the_live_feed_is_in_time_order_and_bank_only(written: tuple[Path, Simulation]) -> None:
    folder, _ = written
    ts = [e["ts"] for e in replay(folder)]
    assert ts == sorted(ts)
    first = next(replay(folder))
    assert tuple(first) == BANK_EVENT_COLUMNS


def test_the_feed_prints_json_lines(
    written: tuple[Path, Simulation], capsys: pytest.CaptureFixture[str]
) -> None:
    folder, _ = written
    assert replay_main([str(folder), "--limit", "3"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 3
    assert json.loads(lines[0])["event_type"] in {"PAYMENT", "LOGIN", "NEW_PAYEE"}


def test_same_seed_same_output_and_another_seed_differs(tmp_path: Path) -> None:
    tiny = replace(SMALL, months=1)
    a = written_run(tiny, tmp_path / "a")
    b = written_run(tiny, None)  # fingerprint only: must match the written run
    c = written_run(replace(tiny, seed=tiny.seed + 1), None)
    assert a["fingerprint"] == b["fingerprint"]
    assert a["rows"] == b["rows"]
    assert a["fingerprint"] != c["fingerprint"]


def test_the_repeat_check_passes_and_skips_in_quiet_windows(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert repeat_main(["--size", "dev", "--months", "1", "--no-files"], now=TUESDAY_MORNING) == 0
    assert "Same seed, same output: YES" in capsys.readouterr().out
    assert repeat_main(["--size", "dev", "--months", "1"], now=WEDNESDAY_MORNING) == 0
    assert "quiet" in capsys.readouterr().out.lower()


def test_the_run_command_writes_parquet(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "out"
    args = ["--size", "dev", "--months", "1", "--out", str(out)]
    assert run_main(args, now=TUESDAY_MORNING) == 0
    assert "written to" in capsys.readouterr().out
    assert (out / "manifest.json").exists()


def test_the_default_folder_names_size_seed_and_months() -> None:
    assert default_folder(SMALL).as_posix() == f"data/sim/dev-seed{SMALL.seed}-2m"
