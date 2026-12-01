"""The Census loader: adults by age band, checked sums, quiet windows."""

from __future__ import annotations

import csv
import json
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest

from intel import census
from scamsim.schedule_guard import CHICAGO

TUESDAY = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
MONDAY_MORNING = datetime(2026, 11, 30, 9, 0, tzinfo=CHICAGO)
HEADER = "SEX,AGE,ESTIMATESBASE2020,POPESTIMATE2024,POPESTIMATE2025"


def fake_file(people_per_age: int = 100, *, total_off: int = 0, drop_age: int | None = None) -> str:
    """Every age 0-100 has the same number of people; men and women rows are noise to skip."""
    ages = [a for a in range(101) if a != drop_age]
    rows = [HEADER]
    rows += [f"0,{a},1,1,{people_per_age}" for a in ages]
    rows += [f"1,{a},1,1,7" for a in ages]  # SEX=1 rows must be ignored
    rows.append(f"0,999,1,1,{people_per_age * len(ages) + total_off}")
    return "\n".join(rows) + "\n"


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / census.FILE
    path.write_text(text, encoding="utf-8")
    return path


def test_adult_bands_add_up_and_skip_children(tmp_path: Path) -> None:
    bands = census.adult_bands(write(tmp_path, fake_file()))
    assert [b["age_band"] for b in bands] == [
        "18-29",
        "30-39",
        "40-49",
        "50-59",
        "60-69",
        "70-79",
        "80+",
    ]
    people = {b["age_band"]: int(b["people"]) for b in bands}
    assert people["18-29"] == 12 * 100
    assert people["80+"] == 21 * 100  # 80 to 100 (100 = 100 and over)
    assert sum(people.values()) == 83 * 100  # ages 18-100
    assert sum(float(b["share_of_adults"]) for b in bands) == pytest.approx(1, abs=1e-5)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("SEX,AGE,POPESTIMATE2024\n0,0,1\n", "no POPESTIMATE2025"),
        (fake_file(drop_age=50), "single years of age"),
        (fake_file(total_off=5), "don't add up"),
    ],
)
def test_a_changed_file_is_refused(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(census.SourceFormatError, match=message):
        census.adult_bands(write(tmp_path, text))


def fake_net(url: str) -> Iterator[bytes]:
    assert url == census.URL
    yield fake_file().encode("utf-8")


def test_load_writes_the_clean_table_and_a_receipt(tmp_path: Path) -> None:
    summary = census.load(tmp_path, now=TUESDAY, fetch=fake_net)
    clean = tmp_path / "clean" / "census" / "adult_population_by_age.csv"
    with clean.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 7
    assert rows[0]["estimate_date"] == "2025-07-01"
    assert summary["adults"] == 8300
    saved = json.loads((tmp_path / "clean" / "census" / "summary.json").read_text(encoding="utf-8"))
    assert saved["source"]["url"] == census.URL
    assert list((tmp_path / "raw" / "census").glob("*/*.source.json"))


def test_command_line_and_quiet_windows(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert census.main(["--data-dir", str(tmp_path)], now=MONDAY_MORNING, fetch=fake_net) == 0
    assert "not started" in capsys.readouterr().out
    assert census.main(["--data-dir", str(tmp_path)], now=TUESDAY, fetch=fake_net) == 0
    assert "Census: 8,300 adults; 18-29 14.5%" in capsys.readouterr().out
