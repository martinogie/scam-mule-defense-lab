"""Payment volumes: Federal Reserve Payments Study, FedNow statistics, and cited RTP totals.

What each gives the simulator (calibrated in step 6): how many payments go through each rail and
how big they are on average, so scamsim's mix of card, ACH, check and instant payments looks real.

- Federal Reserve Payments Study (FRPS), Initial Data Release July 2026: Excel "Table 1",
  noncash payments by type for 2015, 2018, 2021 and 2024 (number in billions, value in trillions
  of dollars, average in dollars). -> data/clean/fed/noncash_payments.csv
- FedNow Service volume and value statistics (frbservices.org): the annual and quarterly tables on
  the page. -> data/clean/fed/fednow_volume.csv
- RTP (The Clearing House, private): cited totals from intel/reference/rtp_totals.yaml, never a
  downloaded file. -> data/clean/fed/rtp_totals.csv (marked "cited")

Run it:  uv run python -m intel.fed
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from openpyxl import load_workbook

from intel.download import DATA_DIR, Fetch, SourceRecord, download, https_chunks
from scamsim.schedule_guard import run_heavy_job

LICENCE = (
    "US government work (Board of Governors of the Federal Reserve System / Federal Reserve "
    "Banks): public domain in the US."
)
FRPS_URL = "https://www.federalreserve.gov/publications/images/FRPS_CY2024_IDR_data.xlsx"
FRPS_FILE = "FRPS_CY2024_IDR_data.xlsx"
FEDNOW_URL = (
    "https://www.frbservices.org/resources/financial-services/fednow-service-resources/"
    "fednow-service-volume-value-statistics/"
)
FEDNOW_FILE = "fednow-volume-value-statistics.html"
RTP_FILE = Path(__file__).with_name("reference") / "rtp_totals.yaml"
CLEAN_DIR = Path("clean") / "fed"
FRPS_YEARS = (2015, 2018, 2021, 2024)


class SourceFormatError(ValueError):
    """A source file doesn't have the layout this loader expects."""


def _float(value: object) -> float | None:
    try:
        return float(str(value).replace(",", ""))
    except ValueError:
        return None


def frps_rows(xlsx: Path) -> list[dict[str, str]]:
    """Table 1: one row per payment type x year, with the sheet row it came from."""
    workbook = load_workbook(xlsx, read_only=True, data_only=True)
    if "Table 1" not in workbook.sheetnames:
        raise SourceFormatError(f"{xlsx.name}: no 'Table 1' sheet")
    rows = list(workbook["Table 1"].iter_rows(values_only=True))
    year_row = next((i for i, r in enumerate(rows) if "Noncash payment type" in r), None)
    if year_row is None:
        raise SourceFormatError(f"{xlsx.name}: Table 1 has no 'Noncash payment type' header row")
    year_cols = {int(v): c for c, v in enumerate(rows[year_row]) if isinstance(v, int)}
    if set(year_cols) != set(FRPS_YEARS):
        raise SourceFormatError(
            f"{xlsx.name}: expected years {FRPS_YEARS}, found {sorted(year_cols)}"
        )
    label_col = next(c for c, v in enumerate(rows[year_row]) if v == "Noncash payment type")
    out = []
    for sheet_row, r in enumerate(rows[year_row + 3 :], start=year_row + 4):
        label = r[label_col] if label_col < len(r) else None
        if not label or not isinstance(label, str):
            continue
        for year, col in year_cols.items():
            number, value, average = (_float(r[col + k]) for k in range(3))
            if number is None:
                continue  # blank or "ND" (no data) cells are left out, not set to zero
            out.append(
                {"payment_type": label.strip(), "year": str(year),
                 "number_billions": str(number), "value_trillions_usd": str(value or ""),
                 "average_usd": str(average or ""), "sheet": "Table 1", "sheet_row": str(sheet_row)}
            )  # fmt: skip
    if not out:
        raise SourceFormatError(f"{xlsx.name}: no figures read from Table 1")
    return out


_TABLE = re.compile(r"<table.*?</table>", re.S | re.I)
_ROW = re.compile(r"<tr.*?</tr>", re.S | re.I)
_CELL = re.compile(r"<t[hd][^>]*>(.*?)</t[hd]>", re.S | re.I)


def _cells(row_html: str) -> list[str]:
    cells = []
    for raw in _CELL.findall(row_html):
        text = html.unescape(re.sub(r"<[^>]+>", " ", raw)).replace("­", "")  # soft hyphens
        cells.append(" ".join(text.split()))
    return cells


def fednow_rows(page: Path) -> list[dict[str, str]]:
    """The annual and quarterly tables on the FedNow statistics page."""
    text = page.read_text(encoding="utf-8", errors="replace")
    out = []
    for table in _TABLE.findall(text):
        rows = [_cells(r) for r in _ROW.findall(table)]
        if not rows or rows[0][:2] not in (
            ["Year", "Total Settled Payments"],
            ["Quarter", "Total Settled Payments"],
        ):
            continue
        kind = "annual" if rows[0][0] == "Year" else "quarterly"
        for cells in rows[1:]:
            # "2023 1" and "2023:Q3 2": a footnote number follows the period; drop it.
            period = cells[0].split(" ")[0]
            out.append(
                {"period": period, "period_type": kind,
                 "settled_payments": cells[1].replace(",", ""),
                 "value_usd": cells[3].replace(",", ""),
                 "average_usd": cells[5].replace(",", "")}
            )  # fmt: skip
    if not {r["period_type"] for r in out} >= {"annual", "quarterly"}:
        raise SourceFormatError(f"{page.name}: annual and quarterly FedNow tables not both found")
    unique = {(r["period_type"], r["period"]): r for r in out}  # the page repeats some rows
    return sorted(unique.values(), key=lambda r: (r["period_type"], r["period"]))


def rtp_rows(path: Path = RTP_FILE) -> list[dict[str, str]]:
    data: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    for key in ("source", "url", "read_on", "years"):
        if key not in data:
            raise SourceFormatError(f"{path.name}: missing {key!r}")
    return [
        {"year": str(y["year"]), "settled_payments": str(y["settled_payments"]),
         "value_usd": str(y["value_usd"]), "average_usd": str(y["average_usd"]),
         "partial_year": "yes" if y.get("partial_year") else "no", "method": "cited",
         "source": data["source"], "url": data["url"], "read_on": str(data["read_on"])}
        for y in data["years"]
    ]  # fmt: skip


def _write(rows: Sequence[dict[str, str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load(
    data_dir: Path = DATA_DIR,
    *,
    refresh: bool = False,
    now: datetime | None = None,
    fetch: Fetch = https_chunks,
) -> dict[str, object]:
    now = now or datetime.now(UTC)
    frps: SourceRecord = download(
        "fed-payments",
        FRPS_URL,
        FRPS_FILE,
        LICENCE,
        data_dir=data_dir,
        refresh=refresh,
        now=now,
        fetch=fetch,
    )
    fednow: SourceRecord = download(
        "fednow",
        FEDNOW_URL,
        FEDNOW_FILE,
        LICENCE,
        data_dir=data_dir,
        refresh=refresh,
        now=now,
        fetch=fetch,
    )
    payments, instant, rtp = (
        frps_rows(data_dir / frps.file),
        fednow_rows(data_dir / fednow.file),
        rtp_rows(),
    )
    out = data_dir / CLEAN_DIR
    _write(payments, out / "noncash_payments.csv")
    _write(instant, out / "fednow_volume.csv")
    _write(rtp, out / "rtp_totals.csv")
    summary: dict[str, object] = {
        "sources": [
            {"file": r.file, "sha256": r.sha256, "url": r.url, "retrieved_at": r.retrieved_at}
            for r in (frps, fednow)
        ],
        "rtp": {"method": "cited", "url": rtp[0]["url"], "read_on": rtp[0]["read_on"]},
        "rows": {"noncash_payments": len(payments), "fednow": len(instant), "rtp": len(rtp)},
        "latest_fednow_quarter": max(
            r["period"] for r in instant if r["period_type"] == "quarterly"
        ),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main(
    argv: Sequence[str] | None = None, now: datetime | None = None, fetch: Fetch = https_chunks
) -> int:
    parser = argparse.ArgumentParser(
        description="Payment volumes: Fed Payments Study, FedNow, RTP."
    )
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)

    def work() -> None:
        s = load(args.data_dir, refresh=args.refresh, now=now, fetch=fetch)
        print(f"Fed payments: {s['rows']} rows; FedNow up to {s['latest_fednow_quarter']}.")

    return run_heavy_job("Fed payments loader", work, now)


if __name__ == "__main__":  # pragma: no cover - thin command-line wrapper
    sys.exit(main())
