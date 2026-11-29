"""Take in the files that must be downloaded by hand (FTC, FinCEN), with receipts.

Why by hand: on 29 Nov 2026 ftc.gov refused every scripted request (even its home page), the
FTC's Tableau dashboards have data download switched off, and sarstats.fincen.gov refused the
connection. The project does not disguise its requests to get around a site's rules, so a person
saves these files in a browser and puts them in data/hand/<source>/ under the names below.

This module registers each file through `intel.download.register_by_hand` (copied into data/raw/,
SHA-256 fingerprint, licence, method "by hand") and reports what is still missing. Reading the
figures out of these files is done once they are in, so the parser fits the real layout.

Run it:  uv run python -m intel.by_hand
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from intel.download import DATA_DIR, HAND_DIR, register_by_hand

US_GOV = "US government work: public domain in the US."


@dataclass(frozen=True)
class HandFile:
    source: str
    name: str  # the exact file name to save it as
    what: str
    url: str  # where to get it (the page a person opens)
    required: bool = True
    or_instead: str | None = None  # another expected file that also satisfies this one


HAND_FILES: tuple[HandFile, ...] = (
    HandFile(
        "ftc", "ftc_csn_data_book_2025.pdf",
        "FTC Consumer Sentinel Network Data Book 2025 (PDF). If no 2025 edition exists yet, save "
        "the 2024 Data Book instead as ftc_csn_data_book_2024.pdf.",
        "https://www.ftc.gov/enforcement/consumer-sentinel-network/reports",
        or_instead="ftc_csn_data_book_2024.pdf",
    ),
    HandFile(
        "ftc", "ftc_csn_data_book_2024.pdf",
        "FTC Consumer Sentinel Network Data Book 2024 (PDF): only needed if there is no 2025 one.",
        "https://www.ftc.gov/reports/consumer-sentinel-network-data-book-2024", required=False,
    ),
    HandFile(
        "ftc", "ftc_imposter_scams_2025_release.pdf",
        "FTC press release (June 2026), 'FTC Data Show People Reported Losing $3.5 Billion to "
        "Imposter Scams in 2025', saved as PDF: the outside check for bank impersonation.",
        "https://www.ftc.gov/news-events/news/press-releases/2026/06/"
        "ftc-data-show-people-reported-losing-3-point-5-billion-imposter-scams-2025",
    ),
    HandFile(
        "ftc", "ftc_category_definitions.pdf",
        "FTC Tableau 'Category & Subcategory Definitions', downloaded as PDF: the official "
        "category and subcategory names used to check intel/taxonomy.yaml.",
        "https://public.tableau.com/app/profile/federal.trade.commission/viz/"
        "CategorySubcategoryDefinitions/ByCategory",
    ),
    HandFile(
        "fincen", "fincen_sar_stats_depository_institutions.csv",
        "FinCEN SAR Stats, Filing Trend Data for Depository Institutions, exported as CSV.",
        "https://sarstats.fincen.gov/SARStats/",
    ),
)  # fmt: skip


@dataclass(frozen=True)
class HandStatus:
    registered: list[dict[str, str]]  # file, sha256, source
    missing: list[dict[str, str]]  # source, save_as, what, from


def status(data_dir: Path = DATA_DIR, now: datetime | None = None) -> HandStatus:
    """Register every expected file that is present; list what is missing."""
    registered: list[dict[str, str]] = []
    missing: list[dict[str, str]] = []
    for f in HAND_FILES:
        path = data_dir / HAND_DIR / f.source / f.name
        if path.is_file():
            record = register_by_hand(f.source, path, f.url, US_GOV, data_dir=data_dir, now=now)
            registered.append({"file": record.file, "sha256": record.sha256, "source": f.source})
        elif f.required and not (
            f.or_instead and (data_dir / HAND_DIR / f.source / f.or_instead).is_file()
        ):
            missing.append(
                {"source": f.source, "save_as": str(path), "what": f.what, "from": f.url}
            )
    out = data_dir / "clean" / "by_hand_status.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    checked_at = (now or datetime.now(UTC)).isoformat(timespec="seconds")
    payload = {"checked_at": checked_at, "registered": registered, "missing": missing}
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return HandStatus(registered, missing)


def main(argv: Sequence[str] | None = None, now: datetime | None = None) -> int:
    """Not heavy work (local copies only), so no quiet-window check; always exits cleanly."""
    parser = argparse.ArgumentParser(description="Register files downloaded by hand.")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)
    s = status(args.data_dir, now)
    for r in s.registered:
        print(f"Registered {r['file']}")
    for m in s.missing:
        print(f"Still missing: {m['save_as']}\n  {m['what']}\n  From: {m['from']}")
    if not s.missing:
        print("All by-hand files are in.")
    return 0


if __name__ == "__main__":  # pragma: no cover - thin command-line wrapper
    sys.exit(main())
