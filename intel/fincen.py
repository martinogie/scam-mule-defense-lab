"""FinCEN SAR Stats: suspicious activity report filings by depository institutions, 2014-2024.

The workbook is FinCEN's official "Filing Trend Data" for the Depository Institution industry,
saved by hand from https://www.fincen.gov/reports/sar-stats/sar-filings-industry (the interactive
sarstats.fincen.gov site refused the connection) and registered by intel/by_hand.py.

Writes to data/clean/fincen/, each row with its sheet and row number:
- sar_filings_by_year.csv: total filings per year (Exhibit 1, "Subtotal" row).
- sar_filings_by_activity.csv: filings by suspicious activity category and type per year
  (Exhibit 5): fraud types (ACH, check, wire, card), money laundering, structuring, elder
  financial exploitation, account takeover, and more.
- sar_filings_by_product.csv: filings by product type per year (Exhibit 8).

A cell of "-" means FinCEN did not collect that type in that year: it is left out, never zero.
One SAR can name several activity types, so type counts add up to more than the filings.

Run it:  uv run python -m intel.fincen
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from intel.download import DATA_DIR, SourceRecord
from scamsim.schedule_guard import run_heavy_job

SOURCE = "fincen"
WORKBOOK = "fincen_sar_stats_depository_institutions.xlsx"
CLEAN_DIR = Path("clean") / SOURCE
YEARS = tuple(str(y) for y in range(2014, 2025))
_MARKS = re.compile(r"[*§†‡�]+")  # footnote marks: * § daggers �
_TRAILING_NON_ASCII = re.compile(r"[^\x00-\x7f]+$")


class SourceFormatError(ValueError):
    """The workbook doesn't have the layout this loader expects."""


def latest_workbook(data_dir: Path) -> SourceRecord:
    receipts = sorted((data_dir / "raw" / SOURCE).glob(f"*/{WORKBOOK}.source.json"))
    if not receipts:
        raise FileNotFoundError(
            f"{WORKBOOK} is not registered yet: run `uv run python -m intel.by_hand`"
        )
    return SourceRecord.from_json(receipts[-1].read_text(encoding="utf-8"))


def _rows(workbook: Any, sheet: str) -> list[tuple[Any, ...]]:
    if sheet not in workbook.sheetnames:
        raise SourceFormatError(f"no sheet {sheet!r}")
    return list(workbook[sheet].iter_rows(values_only=True))


def _header(rows: Sequence[tuple[Any, ...]], first: str, sheet: str) -> tuple[int, dict[str, int]]:
    """The header row (0-based) whose first cell is `first`, and the column of each year."""
    for i, row in enumerate(rows):
        if row and str(row[0] or "").strip() == first:
            years = {str(v).strip(): c for c, v in enumerate(row) if str(v).strip() in YEARS}
            if set(years) != set(YEARS):
                raise SourceFormatError(
                    f"{sheet}: expected years {YEARS[0]}-{YEARS[-1]}, found {sorted(years)}"
                )
            return i, years
    raise SourceFormatError(f"{sheet}: no header row starting with {first!r}")


def _count(value: Any) -> int | None:
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value or "").strip().replace(",", "")
    return int(text) if text.isdigit() else None  # "-" (not collected) and blanks -> None


def _name(value: Any) -> str:
    """Tidy a label: no footnote marks, single spaces.

    The workbook shows some footnote daggers as other characters ("Cyber Eventàà"), so any
    non-ASCII characters at the end of a label are removed too.
    """
    text = " ".join(_MARKS.sub("", str(value or "")).split())
    return _TRAILING_NON_ASCII.sub("", text).strip()


def filings_by_year(workbook: Any) -> list[dict[str, str]]:
    rows = _rows(workbook, "Exhibit 1")
    head, years = _header(rows, "Month", "Exhibit 1")
    for i, row in enumerate(rows[head + 1 :], start=head + 2):
        if str(row[0] or "").strip() == "Subtotal":
            return [
                {
                    "year": y,
                    "filings": str(_count(row[c])),
                    "sheet": "Exhibit 1",
                    "sheet_row": str(i),
                }
                for y, c in years.items()
                if _count(row[c]) is not None
            ]
    raise SourceFormatError("Exhibit 1: no 'Subtotal' row of yearly totals")


def filings_by_activity(workbook: Any) -> list[dict[str, str]]:
    rows = _rows(workbook, "Exhibit 5")
    head, years = _header(rows, "Suspicious Activity Category", "Exhibit 5")
    out, category = [], ""
    for i, row in enumerate(rows[head + 1 :], start=head + 2):
        if row[0]:
            category = _name(row[0])  # the category is printed only on its first row
        activity = _name(row[1]) if len(row) > 1 else ""
        if not activity or not category:
            continue
        kind = {"Subtotal": "subtotal", "Total": "total"}.get(activity, "type")
        for year, col in years.items():
            n = _count(row[col])
            if n is not None:
                out.append(
                    {"category": "All" if kind == "total" else category, "activity_type": activity,
                     "kind": kind, "year": year, "filings": str(n), "sheet": "Exhibit 5",
                     "sheet_row": str(i)}
                )  # fmt: skip
    if len({r["category"] for r in out}) < 5:
        raise SourceFormatError("Exhibit 5: too few suspicious activity categories read")
    return out


def filings_by_product(workbook: Any) -> list[dict[str, str]]:
    rows = _rows(workbook, "Exhibit 8")
    head, years = _header(rows, "Product Type", "Exhibit 8")
    out = []
    for i, row in enumerate(rows[head + 1 :], start=head + 2):
        product = _name(row[0])
        if not product or product.lower().startswith(("total", "subtotal")):
            continue
        for year, col in years.items():
            n = _count(row[col])
            if n is not None:
                out.append(
                    {"product_type": product, "year": year, "filings": str(n),
                     "sheet": "Exhibit 8", "sheet_row": str(i)}
                )  # fmt: skip
    return out


def _write(rows: Sequence[dict[str, str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load(data_dir: Path = DATA_DIR) -> dict[str, object]:
    record = latest_workbook(data_dir)
    workbook = load_workbook(data_dir / record.file, read_only=True, data_only=True)
    yearly, activity, product = (
        filings_by_year(workbook),
        filings_by_activity(workbook),
        filings_by_product(workbook),
    )
    out = data_dir / CLEAN_DIR
    _write(yearly, out / "sar_filings_by_year.csv")
    _write(activity, out / "sar_filings_by_activity.csv")
    _write(product, out / "sar_filings_by_product.csv")
    summary: dict[str, object] = {
        "source": {
            "file": record.file,
            "sha256": record.sha256,
            "url": record.url,
            "method": record.method,
        },
        "rows": {"by_year": len(yearly), "by_activity": len(activity), "by_product": len(product)},
        "filings_2024": next(r["filings"] for r in yearly if r["year"] == "2024"),
        "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main(argv: Sequence[str] | None = None, now: datetime | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract FinCEN SAR Stats (depository institutions)."
    )
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)

    def work() -> None:
        s = load(args.data_dir)
        print(
            f"FinCEN: {s['rows']}; {s['filings_2024']} SAR filings in 2024 "
            f"-> {args.data_dir / CLEAN_DIR}"
        )

    try:
        return run_heavy_job("FinCEN extraction", work, now)
    except FileNotFoundError as missing:
        print(missing)
        return 1


if __name__ == "__main__":  # pragma: no cover - thin command-line wrapper
    sys.exit(main())
