"""The Census loader: adults by age band, metro areas, checked sums, quiet windows."""

from __future__ import annotations

import csv
import io
import json
import zipfile
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest

from intel import census
from scamsim.schedule_guard import CHICAGO

TUESDAY = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
MONDAY_MORNING = datetime(2026, 11, 30, 9, 0, tzinfo=CHICAGO)
HEADER = "SEX,AGE,ESTIMATESBASE2020,POPESTIMATE2024,POPESTIMATE2025"
NL = chr(10)


def fake_file(people_per_age: int = 100, *, total_off: int = 0, drop_age: int | None = None) -> str:
    """Every age 0-100 has the same number of people; men and women rows are noise to skip."""
    ages = [a for a in range(101) if a != drop_age]
    rows = [HEADER]
    rows += [f"0,{a},1,1,{people_per_age}" for a in ages]
    rows += [f"1,{a},1,1,7" for a in ages]  # SEX=1 rows must be ignored
    rows.append(f"0,999,1,1,{people_per_age * len(ages) + total_off}")
    return NL.join(rows) + NL


FAKE_CBSA = (
    NL.join(
        [
            "CBSA,MDIV,STCOU,NAME,LSAD,POPESTIMATE2024,POPESTIMATE2025",
            '10000,,,"Big City, TX",Metropolitan Statistical Area,1,900',
            "10000,,48001,Some County,County or equivalent,1,500",  # county rows are skipped
            '20000,,,"Small Town, OK",Micropolitan Statistical Area,1,100',
        ]
    )
    + NL
)
GAZ_HEADER = (
    "CSAFP|GEOID|GEOIDFQ|NAME|CBSA_TYPE|ALAND|AWATER|ALAND_SQMI|AWATER_SQMI|INTPTLAT|INTPTLONG"
)
GAZ_ROWS = ["|10000|x|Big City|1|1|1|1|1|32.5|-97.0", "|20000|x|Small Town|2|1|1|1|1|35.0|-96.0"]


def fake_zip(rows: list[str] = GAZ_ROWS) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("2025_Gaz_cbsa_national.txt", NL.join([GAZ_HEADER, *rows]) + NL)
    return buffer.getvalue()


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
        ("SEX,AGE,POPESTIMATE2024" + NL + "0,0,1" + NL, "no POPESTIMATE2025"),
        (fake_file(drop_age=50), "single years of age"),
        (fake_file(total_off=5), "don't add up"),
    ],
)
def test_a_changed_file_is_refused(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(census.SourceFormatError, match=message):
        census.adult_bands(write(tmp_path, text))


def test_metro_areas_join_population_and_position(tmp_path: Path) -> None:
    cbsa = tmp_path / "cbsa.csv"
    cbsa.write_text(FAKE_CBSA, encoding="latin-1")
    gaz = tmp_path / "gaz.zip"
    gaz.write_bytes(fake_zip())
    rows = census.metro_areas(cbsa, gaz)
    assert [r["name"] for r in rows] == ["Big City, TX", "Small Town, OK"]  # biggest first
    assert [r["kind"] for r in rows] == ["metro", "micro"]
    assert rows[0]["lat"] == "32.5000"
    gaz.write_bytes(fake_zip(GAZ_ROWS[:1]))
    with pytest.raises(census.SourceFormatError, match="no position for area 20000"):
        census.metro_areas(cbsa, gaz)
    cbsa.write_text("CBSA,MDIV,STCOU,NAME,LSAD" + NL + "1,,,x,y" + NL, encoding="latin-1")
    with pytest.raises(census.SourceFormatError, match="no POPESTIMATE2025"):
        census.metro_areas(cbsa, gaz)


def test_the_committed_reference_has_every_area() -> None:
    with census.REFERENCE_FILE.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 925
    assert sum(int(r["population"]) for r in rows) == 323_789_874
    assert rows[0]["name"].startswith("New York")


def fake_net(url: str) -> Iterator[bytes]:
    if url == census.URL:
        yield fake_file().encode("utf-8")
    elif url == census.METRO_URL:
        yield FAKE_CBSA.encode("latin-1")
    else:
        assert url == census.GAZETTEER_URL
        yield fake_zip()


def test_load_writes_the_clean_tables_and_receipts(tmp_path: Path) -> None:
    summary = census.load(tmp_path, now=TUESDAY, fetch=fake_net, reference=tmp_path / "ref.csv")
    clean = tmp_path / "clean" / "census"
    with (clean / "adult_population_by_age.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 7
    assert rows[0]["estimate_date"] == "2025-07-01"
    assert summary["adults"] == 8300
    assert summary["metro_areas"] == 2
    assert "10100" in (clean / "us_population.csv").read_text(encoding="utf-8")
    assert "Big City" in (tmp_path / "ref.csv").read_text(encoding="utf-8")
    saved = json.loads((clean / "summary.json").read_text(encoding="utf-8"))
    assert saved["source"]["url"] == census.URL
    assert len(list((tmp_path / "raw" / "census").glob("*/*.source.json"))) == 3


def test_command_line_and_quiet_windows(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert census.main(["--data-dir", str(tmp_path)], now=MONDAY_MORNING, fetch=fake_net) == 0
    assert "not started" in capsys.readouterr().out
    assert census.main(["--data-dir", str(tmp_path)], now=TUESDAY, fetch=fake_net) == 0
    out = capsys.readouterr().out
    assert "Census: 8,300 adults; 18-29 14.5%" in out
    assert "2 metro and micro areas" in out
