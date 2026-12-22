"""Phase 5 step 1: the label-timeline report on a small written run."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
from models.mule.timeline import RunInfo, age_band_giveaway, analyse, main, mule_forwards
from scamsim.config import load_config
from scamsim.engine import Simulation
from scamsim.output import ParquetSink

SMALL = replace(load_config("dev"), customers=3_000, businesses=150, months=2)


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("run") / "small"
    sim = Simulation(SMALL)
    sim.run(ParquetSink(sim, folder))
    return folder


def test_run_info_reads_the_manifest(run: Path) -> None:
    info = RunInfo.load(run)
    assert info.months == 2
    assert info.seed == SMALL.seed
    assert 59 <= info.days <= 62
    months = info.month_of_day(np.array([0, info.days - 1]))
    assert months.tolist() == [0, 1]


def test_forwards_are_mule_payments_only(run: Path) -> None:
    mules = pq.read_table(run / "truth" / "mules.parquet")["account"].to_numpy()
    acc, ts, cents = mule_forwards(run, mules)
    assert len(acc) == len(ts) == len(cents)
    assert len(acc) > 0
    assert np.isin(acc, mules).all()
    assert (cents > 0).all()
    empty, _, _ = mule_forwards(run, np.array([-5], dtype=np.int64))
    assert len(empty) == 0


def test_analysis_adds_up(run: Path) -> None:
    r = analyse(run)
    m, k = r["mules"], r["known_list"]
    assert m["total"] == sum(m["by_kind"].values())
    assert (
        k["true_mules_learned_in_run"] + k["true_mules_not_learned_in_run"] == m["with_scam_money"]
    )
    assert k["total"] == sum(k["how"].values())
    assert (
        0 <= r["dollars"]["forwarded_before_the_bank_learned"] <= r["dollars"]["forwarded_by_mules"]
    )
    assert sum(r["by_month"]["first_scam_money"]) == m["with_scam_money"]
    assert set(r["roles"]) <= {
        "landlord",
        "online seller",
        "event organiser",
        "partner banking here",
        "partner sharing a device",
        "partner sharing a phone",
    }


def test_age_band_giveaway_is_measured(tmp_path: Path) -> None:
    assert age_band_giveaway(tmp_path) is None
    (tmp_path / "bank").mkdir()
    (tmp_path / "truth").mkdir()
    pq.write_table(
        pa.table({"account": [1, 2, 3, 4], "kind": [0, 1, 0, 2]}), tmp_path / "truth/mules.parquet"
    )
    pq.write_table(pa.table({"account": [1, 2, 3, 4, 5]}), tmp_path / "bank/accounts.parquet")
    assert age_band_giveaway(tmp_path) is None  # no age band column
    pq.write_table(
        pa.table({"account": [1, 2, 3, 4, 5], "age_band": [-1, 2, -1, 3, -1]}),
        tmp_path / "bank/accounts.parquet",
    )
    g = age_band_giveaway(tmp_path)
    assert g is not None
    assert g["new_mule_accounts"] == 1.0
    assert g["other_accounts"] == pytest.approx(1 / 3)
    assert g["new_mule_count"] == 2


def test_command_line_writes_the_report(run: Path, tmp_path: Path) -> None:
    out, js = tmp_path / "report.md", tmp_path / "r.json"
    assert (
        main(
            [
                "--run",
                str(run),
                "--slim-run",
                str(tmp_path / "none"),
                "--out",
                str(out),
                "--json",
                str(js),
            ]
        )
        == 0
    )
    text = out.read_text(encoding="utf-8")
    assert "calibrated simulation" in text
    assert "age band" in text
    assert js.exists()
