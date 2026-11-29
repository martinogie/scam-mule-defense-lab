"""FTC Consumer Sentinel: figures from the 2024 Data Book and the June 2026 imposter-scams release.

Both files are saved by hand (ftc.gov refuses scripts; see intel/by_hand.py) and registered with
"by hand" receipts. No 2025 Data Book exists yet (checked 29 Nov 2026), so category names and
2022-2024 report counts come from the 2024 edition (released March 2025); the June 2026 press
release adds 2025 imposter-scam figures.

Writes to data/clean/ftc/ (page numbers are the PRINTED page numbers, the ones a reader sees):
- ftc_top_fraud_categories_2024.csv: Top 10 fraud categories with reports, % reporting a loss,
  total $ loss and median $ loss (Data Book p. 8).
- ftc_categories_2022_2024.csv: every report category (Appendix B2) and subcategory (Appendix B3)
  with report counts for 2022, 2023 and 2024.
- ftc_identity_theft_types_2024.csv: identity theft types and subtypes (p. 14).
- ftc_release_2025.csv: the release's figures, each with its qualifier ("nearly", "about") and
  the exact sentence. It gives no bank-only figure: bank impersonators had the largest share of
  the ~$1 billion lost to business impersonators, and that is recorded as a statement, not a number.

Run it:  uv run python -m intel.ftc
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pdfplumber

from intel.download import DATA_DIR, SourceRecord
from scamsim.schedule_guard import run_heavy_job

SOURCE = "ftc"
DATA_BOOK = "ftc_csn_data_book_2024.pdf"
RELEASE = "ftc_imposter_scams_2025_release.html"
CLEAN_DIR = Path("clean") / SOURCE
REFERENCE_FILE = Path(__file__).with_name("reference") / "ftc_2024_names.txt"
YEARS = ("2022", "2023", "2024")

_FOOTER = re.compile(r"ftc\.gov/data (\d+)\s*$")
_N = r"([\d,]+)"
_PCT = r"([\d.]+)%"
_TOP10 = re.compile(rf"^(\d{{1,2}}) (.+?) {_N} (\d+)% \$([\d,]+)M \$([\d,]+)$")
_THREE_YEARS = re.compile(rf"^(.+?) {_N} {_PCT} {_N} {_PCT} {_N} {_PCT}$")
_ID_THEFT = re.compile(r"^(.+?) ([\d,]+) ([+-]\d+%)$")
_MARKERS = re.compile(r"^[*§†‡� ]+|[*§†‡� ]+$")  # footnote marks: * § daggers


class SourceFormatError(ValueError):
    """A file doesn't have the layout this loader expects."""


def latest_hand_file(data_dir: Path, name: str) -> SourceRecord:
    """The newest registered copy of a hand-saved file (run intel.by_hand first)."""
    receipts = sorted((data_dir / "raw" / SOURCE).glob(f"*/{name}.source.json"))
    if not receipts:
        raise FileNotFoundError(
            f"{name} is not registered yet: run `uv run python -m intel.by_hand`"
        )
    return SourceRecord.from_json(receipts[-1].read_text(encoding="utf-8"))


def pages_with_numbers(pdf_path: Path) -> list[tuple[int, list[str]]]:
    """(printed page number, text lines) for every page; running headers and rules removed."""
    out = []
    with pdfplumber.open(pdf_path) as pdf:
        for index, page in enumerate(pdf.pages):
            lines = [
                line.strip()
                for line in (page.extract_text() or "").splitlines()
                if line.strip()
                and "DATA BOOK 2024" not in line
                and not set(line.strip()) <= set("_")
            ]
            printed = next(
                (int(m.group(1)) for line in lines if (m := _FOOTER.search(line))), index
            )
            out.append((printed, lines))
    return out


def _int(text: str) -> int:
    return int(text.replace(",", ""))


def _clean_name(text: str) -> str:
    return _MARKERS.sub("", text.strip()).strip()


def _page(pages: Sequence[tuple[int, list[str]]], heading: str) -> list[tuple[int, list[str]]]:
    # A contents-page entry repeats the heading followed by a page number; skip those.
    found = [
        (n, lines)
        for n, lines in pages
        if any(line.startswith(heading) and not line[-1].isdigit() for line in lines)
    ]
    if not found:
        raise SourceFormatError(f"no page starts a line with {heading!r}")
    return found


def top_fraud_categories(pages: Sequence[tuple[int, list[str]]]) -> list[dict[str, str]]:
    page, lines = _page(pages, "Top 10 Fraud Categories")[0]
    start = lines.index("Top 10 Fraud Categories")
    rows = []
    for line in lines[start:]:
        if m := _TOP10.match(line):
            rows.append(
                {
                    "rank": m.group(1),
                    "category": m.group(2),
                    "reports": str(_int(m.group(3))),
                    "pct_reporting_loss": m.group(4),
                    "total_loss_usd_millions": str(_int(m.group(5))),
                    "median_loss_usd": str(_int(m.group(6))),
                    "year": "2024",
                    "page": str(page),
                }
            )
        if len(rows) == 10:
            break
    if len(rows) != 10:
        raise SourceFormatError(f"p. {page}: read {len(rows)} of the Top 10 fraud categories")
    return rows


def categories(pages: Sequence[tuple[int, list[str]]], pdf_path: Path) -> list[dict[str, str]]:
    """Appendix B2 (categories, read as text) and B3 (subcategories, read by position)."""
    rows: list[dict[str, str]] = []
    b2_page, b2_lines = _page(pages, "Appendix B2:")[0]
    names: list[str] = []
    for line in b2_lines:
        if (m := _THREE_YEARS.match(line)) and not line.startswith("Category"):
            names.append(_clean_name(m.group(1)))
            rows += _three_years(
                _values(m), category=names[-1], subcategory="", page=b2_page, table="B2"
            )
    if len(names) < 25:
        raise SourceFormatError(f"p. {b2_page}: only {len(names)} categories read from Appendix B2")
    b3 = b3_rows(pdf_path, set(names))
    if len(b3) < 60:
        raise SourceFormatError(f"only {len(b3)} subcategories read from Appendix B3")
    for category, subcategory, values, page in b3:
        rows += _three_years(
            values, category=category, subcategory=subcategory, page=page, table="B3"
        )
    return rows


_NUMBER = re.compile(r"^[\d,]+$|^[\d.]+%$")


def b3_rows(pdf_path: Path, category_names: set[str]) -> list[tuple[str, str, list[str], int]]:
    """Read Appendix B3 by word position: (category, subcategory, six values, printed page).

    As plain text this table is ambiguous: a category's name can wrap over several lines and sit
    centred beside its group, and some subcategory names start with their category's words
    ("Health Care Billing"). Positions settle it: words left of the "Subcategory" header are the
    category column, words right of it the subcategory column; horizontal rules mark where each
    category's group of rows starts and ends; a line with six numbers anchors each row.
    """
    out: list[tuple[str, str, list[str], int]] = []
    current = ""
    with pdfplumber.open(pdf_path) as pdf:
        for index, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            if "Appendix B3:" not in text:
                continue
            printed = int(m.group(1)) if (m := _FOOTER.search(text.strip())) else index
            words = page.extract_words()
            sub_x = next(w["x0"] for w in words if w["text"] == "Subcategory") - 2
            # The numbers' column headers ("# of Reports") mark where the figures begin. Only
            # count headers right of the subcategory column: a footnote can start with "Reports".
            num_x = min(w["x0"] for w in words if w["text"] == "Reports" and w["x0"] > sub_x) - 6
            # Read each column from its own strip of the page: the PDF sometimes glues the last
            # word of a category to the first word of its subcategory ("SoftwareComputer"), and
            # cutting the page first splits such words at the column edge.
            cat_words = page.crop((0, 0, sub_x, page.height)).extract_words()
            sub_words = page.crop((sub_x, 0, num_x, page.height)).extract_words()
            num_words = page.crop((num_x, 0, page.width, page.height)).extract_words()
            # Anchors: lines holding exactly six numbers (3 years x count and percentage).
            lines: dict[int, list[dict[str, Any]]] = {}
            for w in num_words:
                if _NUMBER.match(w["text"]):
                    lines.setdefault(round(w["top"]), []).append(w)
            anchors = sorted(
                (top, sorted(ws, key=lambda w: w["x0"]))
                for top, ws in lines.items()
                if len(ws) == 6
            )
            rules = sorted(
                {ln["top"] for ln in page.lines if ln["x0"] < sub_x and ln["x1"] - ln["x0"] > 200}
            )
            for i, (top, nums) in enumerate(anchors):
                low = (anchors[i - 1][0] + top) / 2 if i else top - 12
                high = (top + anchors[i + 1][0]) / 2 if i + 1 < len(anchors) else top + 12
                sub = _join(w for w in sub_words if low <= w["top"] < high)
                group_top = max((r for r in rules if r <= top), default=0.0)
                group_end = min((r for r in rules if r > top), default=float("inf"))
                label = _clean_name(
                    _join(w for w in cat_words if group_top <= w["top"] < group_end)
                )
                if label:
                    if label not in category_names:
                        raise SourceFormatError(
                            f"p. {printed}: B3 category {label!r} is not in Appendix B2"
                        )
                    current = label
                if not current:
                    raise SourceFormatError(f"p. {printed}: B3 row before any category")
                out.append((current, _clean_name(sub), [w["text"] for w in nums], printed))
    return out


def _join(words: Iterable[dict[str, Any]]) -> str:
    """Words in reading order (top to bottom, then left to right), joined with spaces."""
    ordered = sorted(words, key=lambda w: (round(w["top"]), w["x0"]))
    return " ".join(w["text"] for w in ordered)


def _values(m: re.Match[str]) -> list[str]:
    return [m.group(k) for k in range(2, 8)]


def _three_years(
    values: Sequence[str], *, category: str, subcategory: str, page: int, table: str
) -> list[dict[str, str]]:
    """values = [count 2022, % 2022, count 2023, % 2023, count 2024, % 2024]."""
    return [
        {
            "category": category,
            "subcategory": subcategory,
            "year": year,
            "reports": str(_int(values[2 * i])),
            "pct_of_reports": values[2 * i + 1].rstrip("%"),
            "table": table,
            "page": str(page),
        }
        for i, year in enumerate(YEARS)
    ]


def identity_theft_types(pages: Sequence[tuple[int, list[str]]]) -> list[dict[str, str]]:
    page, lines = _page(pages, "Identity Theft Reports by Type")[0]
    known = (
        "Bank Account",
        "Credit Card",
        "Employment or Tax-Related",
        "Government Documents or",
        "Loan or Lease",
        "Other Identity Theft",
        "Phone or Utilities",
    )
    full = {"Government Documents or": "Government Documents or Benefits"}
    rows, theft_type = [], ""
    for line in lines:
        m = _ID_THEFT.match(line)
        if not m:
            continue
        label = m.group(1)
        head = next((k for k in known if label.startswith(k + " ")), None)
        if head:
            theft_type, label = full.get(head, head), label[len(head) + 1 :]
        rows.append(
            {
                "theft_type": theft_type,
                "theft_subtype": label.strip(),
                "reports": str(_int(m.group(2))),
                "change_from_previous_year": m.group(3),
                "year": "2024",
                "page": str(page),
            }
        )
    if len({r["theft_type"] for r in rows}) < 6:
        raise SourceFormatError(f"p. {page}: identity theft types not read")
    return rows


# (figure, qualifier pattern, value pattern, unit, description). The qualifier ("nearly", "about")
# is kept: the release gives rounded figures and says so.
RELEASE_FIGURES = (
    (
        "imposter_losses_2025",
        r"losing (a staggering )?\$([\d.]+) billion to imposter scams in 2025",
        "usd_billions",
        "Reported losses to imposter scams, 2025",
    ),
    (
        "business_impersonation_losses_2025",
        r"losing (nearly )?\$([\d.]+) billion to business impersonators",
        "usd_billions",
        "Reported losses to business impersonators, 2025",
    ),
    (
        "government_impersonation_losses_2025",
        r"(about )?\$([\d.]+) million to government impersonators",
        "usd_millions",
        "Reported losses to government impersonators, 2025",
    ),
    (
        "business_impersonation_losses_2024",
        r"up from ()\$([\d.]+) million and",
        "usd_millions",
        "Reported losses to business impersonators, 2024",
    ),
    (
        "government_impersonation_losses_2024",
        r"million and ()\$([\d.]+) million respectively in 2024",
        "usd_millions",
        "Reported losses to government impersonators, 2024",
    ),
    (
        "fraud_losses_2025",
        r"(about )?\$([\d.]+) billion was reported lost in 2025",
        "usd_billions",
        "Reported losses to all fraud, 2025",
    ),
)
BANK_STATEMENT = "highest reported losses to bank impersonators"


def release_figures(page_html: str) -> list[dict[str, str]]:
    """The release's figures, each with its qualifier and the sentence it came from."""
    paragraphs = [
        " ".join(html.unescape(re.sub(r"<[^>]+>", " ", body)).split())
        for _, body in re.findall(r"<(p|li)[^>]*>(.*?)</\1>", page_html, re.S)
    ]
    text = "\n".join(p for p in paragraphs if not p.startswith("window."))
    published = re.search(r'article:published_time" content="(\d{4}-\d{2}-\d{2})', page_html)
    date = published.group(1) if published else ""
    rows = []
    for figure, pattern, unit, description in RELEASE_FIGURES:
        m = re.search(pattern, text)
        if not m:
            raise SourceFormatError(f"release: {figure} not found ({pattern!r})")
        rows.append(
            _release_row(
                figure,
                m.group(2),
                (m.group(1) or "").strip().replace("a staggering", "").strip()
                or "exact as printed",
                unit,
                description,
                _sentence(text, m.start()),
                date,
            )
        )
    m = re.search(BANK_STATEMENT, text)
    if not m:
        raise SourceFormatError("release: bank impersonation statement not found")
    rows.append(
        _release_row(
            "bank_impersonation_2025",
            "largest share of ~$1bn business impersonation losses",
            "statement (no bank-only figure published)",
            "qualitative",
            "Outside check for impersonation_bank: largest share of ~$1bn business impersonation "
            "(FTC, June 2026)",
            _sentence(text, m.start()),
            date,
        )
    )
    return rows


def _release_row(
    figure: str, value: str, qualifier: str, unit: str, description: str, quote: str, date: str
) -> dict[str, str]:
    return {
        "figure": figure,
        "value": value,
        "qualifier": qualifier,
        "unit": unit,
        "description": description,
        "quote": quote,
        "published": date,
    }


def _sentence(text: str, position: int) -> str:
    start = max(text.rfind(". ", 0, position) + 2, text.rfind("\n", 0, position) + 1, 0)
    end_candidates = [i for i in (text.find(". ", position), text.find("\n", position)) if i != -1]
    end = min(end_candidates) + 1 if end_candidates else len(text)
    return text[start:end].strip()


def official_names(
    category_rows: Sequence[dict[str, str]], theft_rows: Sequence[dict[str, str]]
) -> list[str]:
    """'Category' and 'Category | Subcategory' names, plus 'Identity Theft | <theft type>'."""
    names = {r["category"] for r in category_rows}
    names |= {f"{r['category']} | {r['subcategory']}" for r in category_rows if r["table"] == "B3"}
    names |= {f"Identity Theft | {r['theft_type']}" for r in theft_rows}
    return sorted(names)


def write_reference(names: Sequence[str], path: Path = REFERENCE_FILE) -> None:
    header = (
        "# FTC Consumer Sentinel report categories and subcategories, as printed in the Data Book\n"
        "# 2024 (released March 2025; no 2025 edition yet): Appendix B2 (p. 85), Appendix B3\n"
        "# (pp. 86-89) and identity theft types (p. 14). 'Category' or 'Category | Subcategory'.\n"
        "# Used by intel/tests/test_taxonomy.py to check every FTC name in intel/taxonomy.yaml.\n"
    )
    path.write_text(header + "\n".join(names) + "\n", encoding="utf-8", newline="\n")


def _write(rows: Sequence[dict[str, str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load(data_dir: Path = DATA_DIR, *, update_reference: bool = False) -> dict[str, object]:
    book, release = latest_hand_file(data_dir, DATA_BOOK), latest_hand_file(data_dir, RELEASE)
    pages = pages_with_numbers(data_dir / book.file)
    top10, cats, theft = (
        top_fraud_categories(pages),
        categories(pages, data_dir / book.file),
        identity_theft_types(pages),
    )
    release_rows = release_figures((data_dir / release.file).read_text(encoding="utf-8"))
    out = data_dir / CLEAN_DIR
    _write(top10, out / "ftc_top_fraud_categories_2024.csv")
    _write(cats, out / "ftc_categories_2022_2024.csv")
    _write(theft, out / "ftc_identity_theft_types_2024.csv")
    _write(release_rows, out / "ftc_release_2025.csv")
    names = official_names(cats, theft)
    if update_reference:
        write_reference(names, REFERENCE_FILE)  # looked up now, so tests can point it elsewhere
    summary: dict[str, object] = {
        "sources": [
            {"file": r.file, "sha256": r.sha256, "url": r.url, "method": r.method}
            for r in (book, release)
        ],
        "rows": {
            "top10": len(top10),
            "categories": len(cats),
            "identity_theft": len(theft),
            "release": len(release_rows),
        },
        "official_names": len(names),
        "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main(argv: Sequence[str] | None = None, now: datetime | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract FTC Data Book 2024 and 2025 release figures."
    )
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument(
        "--update-reference",
        action="store_true",
        help="rewrite intel/reference/ftc_2024_names.txt from the Data Book",
    )
    args = parser.parse_args(argv)

    def work() -> None:
        s = load(args.data_dir, update_reference=args.update_reference)
        print(f"FTC: {s['rows']} -> {args.data_dir / CLEAN_DIR}")

    try:
        return run_heavy_job("FTC extraction", work, now)
    except FileNotFoundError as missing:
        print(missing)
        return 1


if __name__ == "__main__":  # pragma: no cover - thin command-line wrapper
    sys.exit(main())
