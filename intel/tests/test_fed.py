"""Fed payments loader: Payments Study Table 1, FedNow tables, cited RTP totals. Offline."""

from __future__ import annotations

import csv
import json
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest
import yaml
from openpyxl import Workbook

from intel import fed
from scamsim.schedule_guard import CHICAGO

TUESDAY = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
MONDAY_MORNING = datetime(2026, 11, 30, 9, 0, tzinfo=CHICAGO)


def make_frps(path: Path, years: tuple[int, ...] = fed.FRPS_YEARS, sheet: str = "Table 1") -> Path:
    wb = Workbook()
    ws = wb.worksheets[0]
    ws.title = sheet
    ws.append([None, "Table 1. Noncash payments"])
    header: list[object] = [None, "Noncash payment type"]
    for y in years:
        header += [y, None, None]
    ws.append(header)
    ws.append([None, None] + ["Number", "Value", "Average"] * len(years))
    ws.append([None, None] + ["(billions)", "($ trillions)", "($)"] * len(years))
    ws.append(
        [
            None,
            "Total",
            142.4,
            84.0,
            589.8,
            172.6,
            96.3,
            557.6,
            204.8,
            129.6,
            633.0,
            236.6,
            140.0,
            591.7,
        ]
    )
    ws.append(
        [None, "Credit cards", 33.8, 3.2, 94.0, 40.8, 3.8, 93.0, 51.0, 4.8, 94.0, 67.1, 6.5, 96.9]
    )
    ws.append([None, "Prepaid", "ND", "ND", "ND", 1.0, 0.1, 25.0, 1.1, 0.1, 26.0, 1.2, 0.1, 27.0])
    ws.append([None, None])  # blank spacer row
    wb.save(path)
    return path


FEDNOW_PAGE = """
<table><tr><th>Year</th>
<th>Total Settled Payments</th>
<th>Annual Volume Growth</th>
<th>Value of Settled Payments ($)</th>
<th>g</th>
<th>Av&shy;er&shy;age Value per Payment ($)</th></tr>
<tr><td>2025</td>
<td>8,413,402</td>
<td>458.9</td>
<td>853,411,108,511</td>
<td>2134.2</td>
<td>101,435</td></tr>
<tr><td>2023 <sup>1</sup></td>
<td>47,262</td>
<td></td>
<td>18,433,363</td>
<td></td>
<td>390</td></tr>
<tr><td>2023 <sup>1</sup></td>
<td>47,262</td>
<td></td>
<td>18,433,363</td>
<td></td>
<td>390</td></tr></table>
<table><tr><th>Quarter</th>
<th>Total Settled Payments</th>
<th>g</th>
<th>Value</th>
<th>g</th>
<th>Avg</th></tr>
<tr><td>2026:Q3</td>
<td>6,376,467</td>
<td>27.6</td>
<td>370,862,703,867</td>
<td>35.0</td>
<td>58,161</td></tr>
<tr><td>2023:Q3 <sup>2</sup></td>
<td>5,564</td>
<td></td>
<td>4,776,756</td>
<td></td>
<td>859</td></tr></table>
<table><tr><td>Unrelated</td>
<td>table</td></tr></table>
"""


def test_frps_rows_read_every_year_and_skip_no_data(tmp_path: Path) -> None:
    rows = fed.frps_rows(make_frps(tmp_path / "frps.xlsx"))
    total_2024 = next(r for r in rows if r["payment_type"] == "Total" and r["year"] == "2024")
    assert (total_2024["number_billions"], total_2024["value_trillions_usd"]) == ("236.6", "140.0")
    assert total_2024["sheet_row"] == "5"
    prepaid_years = {r["year"] for r in rows if r["payment_type"] == "Prepaid"}
    assert prepaid_years == {"2018", "2021", "2024"}  # 2015 was "ND": left out, not zero


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"sheet": "Sheet9"}, "no 'Table 1' sheet"),
        ({"years": (2015, 2018, 2021, 2023)}, "expected years"),
    ],
)
def test_frps_layout_changes_are_reported(
    tmp_path: Path, kwargs: dict[str, object], message: str
) -> None:
    with pytest.raises(fed.SourceFormatError, match=message):
        fed.frps_rows(make_frps(tmp_path / "frps.xlsx", **kwargs))  # type: ignore[arg-type]


def test_frps_without_a_year_row_or_figures_is_reported(tmp_path: Path) -> None:
    wb = Workbook()
    wb.worksheets[0].title = "Table 1"
    wb.worksheets[0].append(["nothing here"])
    wb.save(tmp_path / "empty.xlsx")
    with pytest.raises(fed.SourceFormatError, match="header row"):
        fed.frps_rows(tmp_path / "empty.xlsx")
    wb = Workbook()
    ws = wb.worksheets[0]
    ws.title = "Table 1"
    ws.append(
        [None, "Noncash payment type", 2015, None, None, 2018, None, None, 2021, None, None, 2024]
    )
    wb.save(tmp_path / "header_only.xlsx")
    with pytest.raises(fed.SourceFormatError, match="no figures"):
        fed.frps_rows(tmp_path / "header_only.xlsx")


def test_fednow_rows_strip_footnotes_soft_hyphens_and_repeats(tmp_path: Path) -> None:
    page = tmp_path / "fednow.html"
    page.write_text(FEDNOW_PAGE, encoding="utf-8")
    rows = fed.fednow_rows(page)
    assert [(r["period_type"], r["period"]) for r in rows] == [
        ("annual", "2023"), ("annual", "2025"), ("quarterly", "2023:Q3"), ("quarterly", "2026:Q3"),
    ]  # fmt: skip
    q3 = rows[-1]
    assert (q3["settled_payments"], q3["value_usd"], q3["average_usd"]) == (
        "6376467",
        "370862703867",
        "58161",
    )


def test_fednow_page_without_both_tables_is_reported(tmp_path: Path) -> None:
    page = tmp_path / "fednow.html"
    page.write_text(FEDNOW_PAGE.split("<table><tr><th>Quarter")[0], encoding="utf-8")
    with pytest.raises(fed.SourceFormatError, match="not both found"):
        fed.fednow_rows(page)


def test_rtp_rows_are_marked_as_cited_with_source_and_date() -> None:
    rows = fed.rtp_rows()
    row_2025 = next(r for r in rows if r["year"] == "2025")
    assert row_2025["settled_payments"] == "447207091"
    assert row_2025["method"] == "cited"
    assert row_2025["url"].startswith("https://www.theclearinghouse.org/")
    assert next(r for r in rows if r["year"] == "2026")["partial_year"] == "yes"


def test_rtp_file_missing_a_citation_field_is_refused(tmp_path: Path) -> None:
    data = yaml.safe_load(fed.RTP_FILE.read_text(encoding="utf-8"))
    del data["read_on"]
    bad = tmp_path / "rtp.yaml"
    bad.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(fed.SourceFormatError, match="missing 'read_on'"):
        fed.rtp_rows(bad)


class FakeNet:
    def __init__(self, tmp_path: Path) -> None:
        self.files = {
            fed.FRPS_URL: make_frps(tmp_path / "src.xlsx").read_bytes(),
            fed.FEDNOW_URL: FEDNOW_PAGE.encode("utf-8"),
        }

    def __call__(self, url: str) -> Iterator[bytes]:
        yield self.files[url]


def test_load_end_to_end(tmp_path: Path) -> None:
    summary = fed.load(tmp_path / "data", now=TUESDAY, fetch=FakeNet(tmp_path))
    out = tmp_path / "data" / fed.CLEAN_DIR
    for name in ("noncash_payments.csv", "fednow_volume.csv", "rtp_totals.csv"):
        assert list(csv.DictReader((out / name).open(encoding="utf-8")))
    assert summary["latest_fednow_quarter"] == "2026:Q3"
    saved = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert saved["rtp"]["method"] == "cited"
    assert len(saved["sources"]) == 2


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert fed.main(["--data-dir", str(tmp_path)], now=MONDAY_MORNING) == 0
    assert "Fed payments loader not started" in capsys.readouterr().out
    assert (
        fed.main(["--data-dir", str(tmp_path / "data")], now=TUESDAY, fetch=FakeNet(tmp_path)) == 0
    )
    assert "FedNow up to 2026:Q3" in capsys.readouterr().out
