"""FinCEN SAR Stats loader, tested on a small workbook shaped like FinCEN's. Runs offline."""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

from intel import fincen
from intel.download import register_by_hand
from scamsim.schedule_guard import CHICAGO

TUESDAY = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
MONDAY_MORNING = datetime(2026, 11, 30, 9, 0, tzinfo=CHICAGO)
YEARS = [str(y) for y in range(2014, 2025)]


def _title(ws: object, text: str) -> None:
    for line in (
        "FinCEN Suspicious Activity Report (Form 111)",
        text,
        "January 1, 2014 through December 31, 2024",
    ):
        ws.append([line])  # type: ignore[attr-defined]
    ws.append([])  # type: ignore[attr-defined]


def make_workbook(path: Path, *, years: list[str] = YEARS, drop: str | None = None) -> Path:
    wb = Workbook()
    e1 = wb.worksheets[0]
    e1.title = "Exhibit 1"
    _title(e1, "Exhibit 1: Filings by Year & Month from Depository Institution Industry*")
    e1.append(["Month", *years])
    e1.append(["January", *[100 + i for i in range(len(years))]])
    e1.append(["Subtotal", *[1000 * (i + 1) for i in range(len(years))]])
    e1.append(["Total Filings", None, None, None, None, None, 66000])

    e5 = wb.create_sheet("Exhibit 5")
    _title(e5, "Exhibit 5: Number of Filings by Suspicious Activity Category and Type")
    e5.append(["Suspicious Activity Category", "Suspicious Activity Type", *years])
    e5.append(["Fraud", "ACH", *range(10, 10 + len(years))])
    e5.append(
        [None, "Advance fee*", *(["-"] * 4 + list(range(1, len(years) - 3)))]
    )  # not collected early
    e5.append([None, "Subtotal", *range(20, 20 + len(years))])
    e5.append(["Cyber Eventàà", "Unauthorized electronic intrusion†", *range(5, 5 + len(years))])
    e5.append(["Money Laundering", "Funnel account*", *range(30, 30 + len(years))])
    e5.append(
        ["Other Suspicious Activities", "Elder financial exploitation", *range(40, 40 + len(years))]
    )
    e5.append([None, "Account takeover", *range(50, 50 + len(years))])
    e5.append(["Structuring", "Transaction(s) below CTR threshold", *range(60, 60 + len(years))])
    e5.append([None, None])  # blank spacer
    e5.append([None, "Total", *range(900, 900 + len(years))])

    e8 = wb.create_sheet("Exhibit 8")
    _title(e8, "Exhibit 8: Number of Filings by Product Type")
    e8.append(["Product Type", *years])
    e8.append(["Deposit account", *range(70, 70 + len(years))])
    e8.append(["Prepaid access", *(["-"] * len(years))])
    e8.append(["Total", *range(80, 80 + len(years))])
    if drop:
        del wb[drop]
    wb.save(path)
    return path


def test_filings_by_year_reads_the_subtotal_row(tmp_path: Path) -> None:
    wb = load_workbook(make_workbook(tmp_path / "f.xlsx"), read_only=True)
    rows = fincen.filings_by_year(wb)
    assert [r["year"] for r in rows] == YEARS
    assert rows[-1] == {"year": "2024", "filings": "11000", "sheet": "Exhibit 1", "sheet_row": "7"}


def test_filings_by_activity_fill_down_clean_names_and_skip_gaps(tmp_path: Path) -> None:
    wb = load_workbook(make_workbook(tmp_path / "f.xlsx"), read_only=True)
    rows = fincen.filings_by_activity(wb)
    advance = [r for r in rows if r["activity_type"] == "Advance fee"]
    assert advance[0]["category"] == "Fraud"  # filled down from the row above
    assert {r["year"] for r in advance} == set(YEARS[4:])  # "-" years left out, not zero
    cyber = next(r for r in rows if r["category"] == "Cyber Event")  # "àà" daggers removed
    assert cyber["activity_type"] == "Unauthorized electronic intrusion"
    elder = [
        r
        for r in rows
        if r["activity_type"] == "Elder financial exploitation" and r["year"] == "2024"
    ]
    assert elder[0]["filings"] == "50"
    assert {r["kind"] for r in rows if r["activity_type"] == "Subtotal"} == {"subtotal"}
    total = next(r for r in rows if r["kind"] == "total")
    assert total["category"] == "All"


def test_filings_by_product_skip_totals_and_gaps(tmp_path: Path) -> None:
    wb = load_workbook(make_workbook(tmp_path / "f.xlsx"), read_only=True)
    rows = fincen.filings_by_product(wb)
    assert {r["product_type"] for r in rows} == {"Deposit account"}  # all-"-" and Total left out
    assert len(rows) == len(YEARS)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"drop": "Exhibit 5"}, "no sheet 'Exhibit 5'"),
        ({"years": YEARS[:-1]}, "expected years 2014-2024"),
    ],
)
def test_layout_changes_are_reported(
    tmp_path: Path, kwargs: dict[str, object], message: str
) -> None:
    wb = load_workbook(make_workbook(tmp_path / "f.xlsx", **kwargs), read_only=True)  # type: ignore[arg-type]
    with pytest.raises(fincen.SourceFormatError, match=message):
        fincen.filings_by_activity(wb)


def test_missing_header_subtotal_or_categories_are_reported(tmp_path: Path) -> None:
    wb = Workbook()
    for name in ("Exhibit 1", "Exhibit 5"):
        ws = wb.create_sheet(name)
        ws.append(["nothing useful"])
    wb.save(tmp_path / "empty.xlsx")
    empty = load_workbook(tmp_path / "empty.xlsx", read_only=True)
    with pytest.raises(fincen.SourceFormatError, match="no header row starting with 'Month'"):
        fincen.filings_by_year(empty)

    wb = Workbook()
    e1 = wb.worksheets[0]
    e1.title = "Exhibit 1"
    e1.append(["Month", *YEARS])
    e1.append(["January", *range(len(YEARS))])
    e5 = wb.create_sheet("Exhibit 5")
    e5.append(["Suspicious Activity Category", "Suspicious Activity Type", *YEARS])
    e5.append(["Fraud", "ACH", *range(len(YEARS))])
    wb.save(tmp_path / "thin.xlsx")
    thin = load_workbook(tmp_path / "thin.xlsx", read_only=True)
    with pytest.raises(fincen.SourceFormatError, match="no 'Subtotal' row"):
        fincen.filings_by_year(thin)
    with pytest.raises(fincen.SourceFormatError, match="too few suspicious activity categories"):
        fincen.filings_by_activity(thin)


def _register(data: Path, tmp_path: Path) -> None:
    saved = make_workbook(tmp_path / fincen.WORKBOOK)
    register_by_hand(
        "fincen", saved, "https://www.fincen.gov/x", "US gov", data_dir=data, now=TUESDAY
    )


def test_load_end_to_end(tmp_path: Path) -> None:
    data = tmp_path / "data"
    _register(data, tmp_path)
    summary = fincen.load(data)
    assert summary["filings_2024"] == "11000"
    out = data / fincen.CLEAN_DIR
    for name in (
        "sar_filings_by_year.csv",
        "sar_filings_by_activity.csv",
        "sar_filings_by_product.csv",
    ):
        assert list(csv.DictReader((out / name).open(encoding="utf-8")))
    saved = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert saved["source"]["method"] == "by hand"


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = tmp_path / "data"
    assert fincen.main(["--data-dir", str(data)], now=MONDAY_MORNING) == 0
    assert "FinCEN extraction not started" in capsys.readouterr().out
    assert fincen.main(["--data-dir", str(data)], now=TUESDAY) == 1  # not registered yet
    assert "intel.by_hand" in capsys.readouterr().out
    _register(data, tmp_path)
    assert fincen.main(["--data-dir", str(data)], now=TUESDAY) == 0
    assert "SAR filings in 2024" in capsys.readouterr().out
