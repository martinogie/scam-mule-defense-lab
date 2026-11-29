"""FBI IC3 Internet Crime Report 2025: crime-type tables and headline figures, with page numbers.

The report is a PDF (ic3.gov). This loader downloads it through `intel.download`, finds each table
by its heading (not a fixed page number, so a re-paginated report still works), and writes:

- data/clean/ic3/ic3_crime_types.csv: one row per crime type x group (all / 60+) x year
  (2023-2025) x measure (complaints / losses_usd), with the page it came from.
- data/clean/ic3/ic3_headlines.csv: headline figures (total complaints and losses, 60+ totals,
  people 60+ who lost over $100,000, cryptocurrency totals), each with page and the exact sentence.
- data/clean/ic3/summary.json: the source receipt and simple consistency checks.

The crime-type names are the report's own; the 60+ tables spell two of them differently
("Business Email Compromise", "Confidence Fraud/Romance"), so both the printed name and the main
name are kept. IC3 data are complaints, not all crime: see the report's Appendix C.

Run it:  uv run python -m intel.ic3
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pdfplumber

from intel.download import DATA_DIR, Fetch, SourceRecord, download, https_chunks
from scamsim.schedule_guard import run_heavy_job

SOURCE = "ic3"
URL = "https://www.ic3.gov/AnnualReport/Reports/2025_IC3Report.pdf"
FILE = "2025_IC3Report.pdf"
REPORT = "FBI IC3 2025 Internet Crime Report (published April 2026)"
LICENCE = "US government work (FBI Internet Crime Complaint Center): public domain in the US."
CLEAN_DIR = Path("clean") / SOURCE

# 60+ tables spell two crime types differently; map them to the main tables' names.
ALIASES = {"Business Email Compromise": "BEC", "Confidence Fraud/Romance": "Confidence/Romance"}
# Rows in the 60+ tables that are descriptors (tools or themes), not crime types.
DESCRIPTORS = {"Cryptocurrency", "AI Related"}

# (group, measure, heading that identifies the page)
TABLES: tuple[tuple[str, str, str], ...] = (
    ("all", "complaints", "Three Year Complaint Count Comparison"),
    ("all", "losses_usd", "Three Year Complaint Loss Comparison"),
    ("60+", "complaints", "60+ Complaint Count"),
    ("60+", "losses_usd", "60+ Complaint Losses"),
)
YEARS = (2025, 2024, 2023)
_CELL = r"(\$?[\d,]+|\*)"
# A count with thousands separators (201,266), so a page number like "44" never matches.
COUNT = r"(\d{1,3}(?:,\d{3})+)"
_ROW = re.compile(rf"^(?P<name>[A-Za-z][A-Za-z/ ,&.\-]*?) {_CELL} {_CELL} {_CELL}$")


@dataclass(frozen=True)
class Headline:
    figure: str
    description: str
    page_marker: str  # text that identifies the page
    pattern: str  # regex with one group: the number
    unit: str  # "count", "usd", or "usd_billions"


HEADLINES: tuple[Headline, ...] = (
    Headline("complaints_total", "Complaints received in 2025", "2025 complaint highlights",
             COUNT + r" complaints;", "count"),
    Headline("losses_total", "Reported losses in 2025", "2025 complaint highlights",
             r"\$([\d.]+) billion in losses", "usd_billions"),
    Headline("average_loss", "Average loss per complaint, 2025", "2025 complaint highlights",
             r"\$([\d,]+) Average Loss", "usd"),
    Headline("complaints_60plus", "Complaints from people aged 60+", "IC3 Elder Fraud",
             COUNT + r" Complaints", "count"),
    Headline("losses_60plus", "Losses reported by people aged 60+", "IC3 Elder Fraud",
             r"\$([\d.]+) Billion in Losses", "usd_billions"),
    Headline("average_loss_60plus", "Average loss, people aged 60+", "IC3 Elder Fraud",
             r"\$([\d,]+) Average Loss", "usd"),
    Headline("complainants_60plus_lost_over_100k", "People aged 60+ who lost more than $100,000",
             "IC3 Elder Fraud", COUNT + r" Complainants Lost > \$100K", "count"),
    Headline("complaints_crypto", "Complaints involving cryptocurrency",
             "Complaints Involving Cryptocurrency", COUNT + r" Complaints", "count"),
    Headline("losses_crypto", "Losses involving cryptocurrency",
             "Complaints Involving Cryptocurrency", r"\$([\d.]+) Billion in Losses",
             "usd_billions"),
)  # fmt: skip


class ReportFormatError(ValueError):
    """The PDF doesn't contain a table or figure this loader expects."""


def page_texts(pdf_path: Path) -> list[str]:
    with pdfplumber.open(pdf_path) as pdf:
        return [page.extract_text() or "" for page in pdf.pages]


def find_page(pages: Sequence[str], marker: str) -> int:
    """The 1-based page number of the first page containing `marker`."""
    for number, text in enumerate(pages, start=1):
        if marker in text:
            return number
    raise ReportFormatError(f"no page contains {marker!r}")


def _number(cell: str) -> int | None:
    return None if cell == "*" else int(cell.replace("$", "").replace(",", ""))


def parse_table(text: str) -> list[tuple[str, tuple[int | None, int | None, int | None]]]:
    """Rows of a three-year table: (printed name, (2025, 2024, 2023)); '*' = not collected."""
    rows = []
    for line in text.splitlines():
        match = _ROW.match(line.strip())
        if match and not line.startswith("Crime Type"):
            values = (_number(match.group(2)), _number(match.group(3)), _number(match.group(4)))
            rows.append((match.group("name").strip(), values))
    return rows


def crime_type_rows(pages: Sequence[str]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for group, measure, heading in TABLES:
        page = find_page(pages, heading)
        rows = parse_table(pages[page - 1])
        if len(rows) < 20:
            raise ReportFormatError(f"page {page} ({heading!r}): only {len(rows)} rows read")
        for printed, values in rows:
            kind = "descriptor" if printed in DESCRIPTORS else "crime_type"
            for year, value in zip(YEARS, values, strict=True):
                if value is None:
                    continue
                out.append(
                    {"crime_type": ALIASES.get(printed, printed), "printed_as": printed,
                     "kind": kind, "group": group, "year": str(year), "measure": measure,
                     "value": str(value), "page": str(page)}
                )  # fmt: skip
    return out


def headline_rows(pages: Sequence[str]) -> list[dict[str, str]]:
    out = []
    for h in HEADLINES:
        # The heading can also appear elsewhere (contents page, other sections), so use the first
        # page that has both the heading and the figure.
        found = [
            (number, joined, match)
            for number, page_text in enumerate(pages, start=1)
            if h.page_marker in page_text
            for joined in [" ".join(page_text.split())]
            for match in [re.search(h.pattern, joined)]
            if match
        ]
        if not found:
            raise ReportFormatError(f"{h.figure} not found ({h.page_marker!r}, {h.pattern!r})")
        page, text, match = found[0]
        start, end = max(0, match.start() - 60), min(len(text), match.end() + 20)
        out.append(
            {"figure": h.figure, "description": h.description,
             "value": match.group(1).replace(",", ""), "unit": h.unit, "page": str(page),
             "quote": text[start:end].strip()}
        )  # fmt: skip
    return out


def checks(
    crime_rows: Sequence[dict[str, str]], headlines: Sequence[dict[str, str]]
) -> dict[str, object]:
    """Simple sanity checks recorded in the summary (not hidden corrections)."""
    by_figure = {h["figure"]: h for h in headlines}
    losses_2025 = sum(
        int(r["value"]) for r in crime_rows
        if r["group"] == "all" and r["year"] == "2025" and r["measure"] == "losses_usd"
    )  # fmt: skip
    total = float(by_figure["losses_total"]["value"]) * 1e9
    types_2025 = sorted(
        {r["crime_type"] for r in crime_rows if r["group"] == "all" and r["year"] == "2025"}
    )
    return {
        "crime_types_2025": len(types_2025),
        "sum_of_crime_type_losses_2025_usd": losses_2025,
        "headline_losses_2025_usd": round(total),
        # One complaint can name several crime types, so the sum can differ from the total.
        "sum_over_headline": round(losses_2025 / total, 3),
    }


def write_csv(rows: Sequence[dict[str, str]], path: Path) -> None:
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
    record: SourceRecord = download(
        SOURCE,
        URL,
        FILE,
        LICENCE,
        data_dir=data_dir,
        refresh=refresh,
        now=now or datetime.now(UTC),
        fetch=fetch,
    )
    pages = page_texts(data_dir / record.file)
    crime_rows, headlines = crime_type_rows(pages), headline_rows(pages)
    out = data_dir / CLEAN_DIR
    write_csv(crime_rows, out / "ic3_crime_types.csv")
    write_csv(headlines, out / "ic3_headlines.csv")
    summary: dict[str, object] = {
        "report": REPORT,
        "source": {"file": record.file, "sha256": record.sha256, "url": record.url},
        "pages": len(pages),
        "crime_type_rows": len(crime_rows),
        "checks": checks(crime_rows, headlines),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main(
    argv: Sequence[str] | None = None, now: datetime | None = None, fetch: Fetch = https_chunks
) -> int:
    parser = argparse.ArgumentParser(description="Download and extract the FBI IC3 2025 report.")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)

    def work() -> None:
        s = load(args.data_dir, refresh=args.refresh, now=now, fetch=fetch)
        print(
            f"IC3: {s['crime_type_rows']} crime-type figures and headlines "
            f"-> {args.data_dir / CLEAN_DIR}"
        )
        print(f"Checks: {s['checks']}")

    return run_heavy_job("IC3 loader", work, now)


if __name__ == "__main__":  # pragma: no cover - thin command-line wrapper
    sys.exit(main())
