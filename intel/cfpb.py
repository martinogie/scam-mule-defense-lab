"""CFPB complaint stories: download the official archive and keep the scam-relevant ones.

Why the archive, not the live API: on 14 August 2026 the CFPB stopped publishing complaint
narratives (the consumer's own story) in its live Consumer Complaint Database and API. It posted
every previously published story in its FOIA Reading Room as the "Consumer Complaint Database
Narratives Archive": ZIP files, each holding one CSV with a "Consumer complaint narrative" column.
No new stories will be added, so the stories end on 14 August 2026.

What this loader does:

1. Downloads exports 5 to 21 (complaints received 1 September 2023 to 14 August 2026, about
   0.83 GB) through `intel.download`, so each file gets a receipt and quiet windows are respected.
2. Streams each CSV without loading it into memory and keeps a complaint only if it
   - has a story,
   - was received inside the window, and
   - is in a scam-relevant product and issue (see SCOPE below).
3. Removes duplicates (the same complaint ID in two exports; the later export wins).
4. Writes `data/clean/cfpb/cfpb_scam_complaints.csv.gz` (git-ignored: the stories are never
   committed) and `summary.json` (counts only, no story text).

Run it:  uv run python -m intel.cfpb   (add --refresh to download again)
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
import sys
import zipfile
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from intel.download import DATA_DIR, Fetch, SourceRecord, download, https_chunks
from scamsim.schedule_guard import run_heavy_job

SOURCE = "cfpb"
ARCHIVE_PAGE = (
    "https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/"
    "cfpb-consumer-complaint-database-narratives-archive/"
)
LICENCE = (
    "CFPB Consumer Complaint Database: CC0 (as stated by the CFPB complaint API, _meta.license). "
    "Narratives from the CFPB Narratives Archive, FOIA Electronic Reading Room: previously "
    "published, personal details already removed by the CFPB (shown as XXXX). " + ARCHIVE_PAGE
)
_BASE = "https://files.consumerfinance.gov/f/documents/"
# The archive is frozen (publication ended 14 Aug 2026), so this list will not change.
EXPORTS: tuple[str, ...] = (
    "CCDB_Export_5_September_2023_through_March_2024.zip",
    "CCDB_Export_6_April_2024_through_July_2024.zip",
    "CCDB_Export_7_August_2024_through_October_2024.zip",
    "CCDB_Export_8_November_2024_through_December_2024.zip",
    "CCDB_Export_9_January_2025_through_February_2025.zip",
    "CCDB_Export_10_March_2025_through_April_2025.zip",
    "CCDB_Export_11_May_2025_through_June_2025.zip",
    "CCDB_Export_12_July_2025_through_August_2025.zip",
    "CCDB_Export_13_September_2025_through_October_2025.zip",
    "CCDB_Export_14_November_2025_through_December_2025.zip",
    "CCDB_Export_15_January_2026_through_February_2026.zip",
    "CCDB_Export_16_March_2026.zip",
    "CCDB_Export_17_April_2026.zip",
    "CCDB_Export_18_May_2026.zip",
    "CCDB_Export_19_June_2026.zip",
    "CCDB_Export_20_July_2026.zip",
    "CCDB_Export_21_August_2026.zip",
)
WINDOW_START = date(2023, 9, 1)
WINDOW_END = date(2026, 8, 14)  # last day stories were published

# Which complaints can be about a scam (or its contrast cases). None = every issue in the product.
# Money transfers and prepaid cards are where authorised push payment scams land; checking
# accounts hold both scams and unauthorised transfers; for credit cards only purchase disputes
# and unrecognised charges matter (interest, rewards and credit-report issues are left out).
SCOPE: dict[str, frozenset[str] | None] = {
    "Money transfer, virtual currency, or money service": None,
    "Checking or savings account": frozenset(
        {
            "Managing an account",
            "Problem with a lender or other company charging your account",
            "Opening an account",
            "Closing an account",
        }
    ),
    "Prepaid card": None,
    "Credit card": frozenset({"Problem with a purchase shown on your statement"}),
}

# The CFPB's column names -> ours. Only these are kept (no ZIP code: state is enough).
COLUMNS: dict[str, str] = {
    "Complaint ID": "complaint_id",
    "Date received": "date_received",
    "Product": "product",
    "Sub-product": "sub_product",
    "Issue": "issue",
    "Sub-issue": "sub_issue",
    "Consumer complaint narrative": "narrative",
    "Company": "company",
    "State": "state",
    "Submitted via": "submitted_via",
    "Tags": "tags",
    "Company response to consumer": "company_response",
}
OUTPUT_COLUMNS: tuple[str, ...] = (*COLUMNS.values(), "source_export", "template", "template_group")

# Complaint campaigns: thousands of people sometimes submit the same template letter (January 2025
# brought one Cash App letter 10,012 times and one Zelle letter 4,320 times). They are real
# complaints, so they are kept, but marked: a story is a "template" if 20 or more stories share its
# text, or share its first 200 characters (which also catches lightly edited copies). Later steps
# count each template once for the classifier and the labelling sample, and show trends with and
# without them. Measured on the real data, 10 vs 50 copies changes the flagged share only from
# 14.7% to 13.8%, so the exact threshold matters little.
TEMPLATE_MIN_COPIES = 20
TEMPLATE_OPENING_CHARS = 200
_MASKS = re.compile(r"[\dX]{2,}|\{\$[\d.,]+\}")  # digits, the CFPB's XXXX masks, {$1,234.00}
_SPACES = re.compile(r"\s+")
CLEAN_DIR = Path("clean") / SOURCE
CLEAN_FILE = "cfpb_scam_complaints.csv.gz"
SUMMARY_FILE = "summary.json"

# Stories can be long; the csv module's default 128 KB field limit is too small for a few.
csv.field_size_limit(2**31 - 1)


class ArchiveFormatError(ValueError):
    """An export doesn't look like the CFPB archive this loader was written for."""


@dataclass(frozen=True)
class LoadSummary:
    rows_read: int
    rows_kept: int
    duplicates_dropped: int
    by_product: dict[str, int]
    by_issue: dict[str, int]
    by_month: dict[str, int]
    by_month_without_templates: dict[str, int]
    template_rows: int
    template_groups: int
    by_export: dict[str, int]
    window: tuple[str, str]
    sources: tuple[SourceRecord, ...]

    def to_json(self) -> str:
        data = {
            "rows_read": self.rows_read,
            "rows_kept": self.rows_kept,
            "duplicates_dropped": self.duplicates_dropped,
            "window": {"from": self.window[0], "to": self.window[1]},
            "by_product": self.by_product,
            "by_issue": self.by_issue,
            "by_month": self.by_month,
            "by_month_without_templates": self.by_month_without_templates,
            "templates": {
                "rule": f"{TEMPLATE_MIN_COPIES}+ stories share the text or its first "
                f"{TEMPLATE_OPENING_CHARS} characters",
                "rows": self.template_rows,
                "groups": self.template_groups,
            },
            "by_export": self.by_export,
            "sources": [
                {"file": s.file, "sha256": s.sha256, "url": s.url, "retrieved_at": s.retrieved_at}
                for s in self.sources
            ],
        }
        return json.dumps(data, indent=2) + "\n"


def in_scope(product: str, issue: str) -> bool:
    if product not in SCOPE:
        return False
    issues = SCOPE[product]
    return issues is None or issue in issues


def read_export(zip_path: Path) -> Iterator[dict[str, str]]:
    """Stream the rows of one archive export, renamed to our column names."""
    with zipfile.ZipFile(zip_path) as archive:
        members = [n for n in archive.namelist() if n.lower().endswith(".csv")]
        if len(members) != 1:
            raise ArchiveFormatError(f"{zip_path.name}: expected one CSV inside, found {members}")
        with archive.open(members[0]) as raw:
            reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", newline=""))
            missing = set(COLUMNS) - set(reader.fieldnames or [])
            if missing:
                raise ArchiveFormatError(f"{zip_path.name}: missing columns {sorted(missing)}")
            for row in reader:
                yield {ours: (row.get(theirs) or "").strip() for theirs, ours in COLUMNS.items()}


def keep(row: dict[str, str]) -> bool:
    """True for a scam-relevant complaint, with a story, received inside the window."""
    if not row["narrative"] or not in_scope(row["product"], row["issue"]):
        return False
    try:
        received = date.fromisoformat(row["date_received"][:10])
    except ValueError:
        return False
    return WINDOW_START <= received <= WINDOW_END


def build(exports: Iterable[tuple[str, Path]]) -> tuple[list[dict[str, str]], int, int]:
    """Filter and de-duplicate. Returns (rows kept, rows read, duplicates dropped)."""
    kept: dict[str, dict[str, str]] = {}
    read = duplicates = 0
    for export_name, path in exports:
        for row in read_export(path):
            read += 1
            if not keep(row):
                continue
            if row["complaint_id"] in kept:
                duplicates += 1  # later exports win: they carry the latest company response
            kept[row["complaint_id"]] = {**row, "source_export": export_name}
    rows = sorted(kept.values(), key=lambda r: (r["date_received"], r["complaint_id"]))
    return rows, read, duplicates


def _normalise(text: str) -> str:
    """Lower case, no digits or CFPB masks, single spaces: so copies compare equal."""
    return _SPACES.sub(" ", _MASKS.sub("", text.lower())).strip()


def _fingerprint(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8"), usedforsecurity=False).hexdigest()[:12]


def mark_templates(rows: Sequence[dict[str, str]]) -> None:
    """Add 'template' (yes/no) and 'template_group' (shared id, or empty) to every row."""
    texts = [_normalise(r["narrative"]) for r in rows]
    full = [_fingerprint(t) for t in texts]
    opening = [
        _fingerprint(t[:TEMPLATE_OPENING_CHARS]) if len(t) >= TEMPLATE_OPENING_CHARS else ""
        for t in texts
    ]
    full_counts, opening_counts = Counter(full), Counter(o for o in opening if o)
    for row, f, o in zip(rows, full, opening, strict=True):
        if full_counts[f] >= TEMPLATE_MIN_COPIES:
            row["template"], row["template_group"] = "yes", "t" + f
        elif o and opening_counts[o] >= TEMPLATE_MIN_COPIES:
            row["template"], row["template_group"] = "yes", "o" + o
        else:
            row["template"], row["template_group"] = "no", ""


def write_clean(rows: Sequence[dict[str, str]], out_file: Path) -> None:
    out_file.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_file.with_name(out_file.name + ".part")
    with gzip.open(tmp, "wt", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(out_file)


def summarise(
    rows: Sequence[dict[str, str]], read: int, duplicates: int, sources: Sequence[SourceRecord]
) -> LoadSummary:
    def counts(key: str) -> dict[str, int]:
        return dict(Counter(r[key] for r in rows).most_common())

    months = Counter(r["date_received"][:7] for r in rows)
    months_plain = Counter(r["date_received"][:7] for r in rows if r["template"] == "no")
    templated = [r for r in rows if r["template"] == "yes"]
    return LoadSummary(
        rows_read=read,
        rows_kept=len(rows),
        duplicates_dropped=duplicates,
        by_product=counts("product"),
        by_issue=counts("issue"),
        by_month=dict(sorted(months.items())),
        by_month_without_templates={m: months_plain.get(m, 0) for m in sorted(months)},
        template_rows=len(templated),
        template_groups=len({r["template_group"] for r in templated}),
        by_export=counts("source_export"),
        window=(WINDOW_START.isoformat(), WINDOW_END.isoformat()),
        sources=tuple(sources),
    )


def load(
    data_dir: Path = DATA_DIR,
    *,
    refresh: bool = False,
    now: datetime | None = None,
    fetch: Fetch = https_chunks,
    exports: Sequence[str] = EXPORTS,
) -> LoadSummary:
    """Download (or reuse) the exports, filter them, and write the clean file and summary."""
    now = now or datetime.now(UTC)
    sources = [
        download(
            SOURCE,
            _BASE + name,
            name,
            LICENCE,
            data_dir=data_dir,
            refresh=refresh,
            now=now,
            fetch=fetch,
        )
        for name in exports
    ]
    rows, read, duplicates = build(
        (record.file.rsplit("/", 1)[-1], data_dir / record.file) for record in sources
    )
    mark_templates(rows)
    clean_dir = data_dir / CLEAN_DIR
    write_clean(rows, clean_dir / CLEAN_FILE)
    summary = summarise(rows, read, duplicates, sources)
    (clean_dir / SUMMARY_FILE).write_text(summary.to_json(), encoding="utf-8")
    return summary


def main(
    argv: Sequence[str] | None = None,
    now: datetime | None = None,
    fetch: Fetch = https_chunks,
) -> int:
    parser = argparse.ArgumentParser(description="Download and filter CFPB complaint stories.")
    parser.add_argument("--refresh", action="store_true", help="download again even if cached")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)

    def work() -> None:
        s = load(args.data_dir, refresh=args.refresh, now=now, fetch=fetch)
        print(
            f"CFPB: read {s.rows_read:,} complaints, kept {s.rows_kept:,} scam-relevant ones "
            f"with a story ({s.window[0]} to {s.window[1]}), "
            f"dropped {s.duplicates_dropped:,} duplicates."
        )
        print(
            f"Marked {s.template_rows:,} stories as campaign templates "
            f"({s.template_groups:,} distinct templates); they are kept, not deleted."
        )
        print(f"Wrote {args.data_dir / CLEAN_DIR / CLEAN_FILE} and {SUMMARY_FILE} (counts only).")

    return run_heavy_job("CFPB loader", work, now)


if __name__ == "__main__":  # pragma: no cover - thin command-line wrapper
    sys.exit(main())
