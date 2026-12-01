"""US adult population by age: the age profile of the simulated bank's customers.

Source: US Census Bureau, Population Estimates Program, Vintage 2025, "Annual Estimates of the
Resident Population by Single Year of Age and Sex for the United States"
(nc-est2025-agesex-res.csv), estimates for 1 July 2025. Ages run 0 to 100 (100 means 100 and over).

What it gives the simulator (Phase 2 step 2): the share of US adults (18+) in each age band. The
bands are chosen so they line up with the FBI IC3 report (which reports "60 and over") and the FTC
Data Book (which splits 60-69, 70-79 and 80+), so Phase 4 can check friction by age against both:

    18-29, 30-39, 40-49, 50-59, 60-69, 70-79, 80+

-> data/clean/census/adult_population_by_age.csv

Run it:  uv run python -m intel.census
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from intel.download import DATA_DIR, Fetch, SourceRecord, download, https_chunks
from scamsim.schedule_guard import run_heavy_job

LICENCE = "US government work (US Census Bureau): public domain in the US."
URL = (
    "https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/national/asrh/"
    "nc-est2025-agesex-res.csv"
)
FILE = "nc-est2025-agesex-res.csv"
COLUMN = "POPESTIMATE2025"  # 1 July 2025
CLEAN_DIR = Path("clean") / "census"
# (label, first age, last age); 100 in the file means "100 and over".
AGE_BANDS: tuple[tuple[str, int, int], ...] = (
    ("18-29", 18, 29),
    ("30-39", 30, 39),
    ("40-49", 40, 49),
    ("50-59", 50, 59),
    ("60-69", 60, 69),
    ("70-79", 70, 79),
    ("80+", 80, 100),
)


class SourceFormatError(ValueError):
    """The Census file doesn't look the way this loader expects."""


def adult_bands(path: Path) -> list[dict[str, str]]:
    """Adults per age band and their share of all adults (both sexes, 1 July 2025)."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows or COLUMN not in rows[0]:
        raise SourceFormatError(f"{path.name}: no {COLUMN} column")
    by_age = {int(r["AGE"]): int(r[COLUMN]) for r in rows if r["SEX"] == "0" and r["AGE"] != "999"}
    if sorted(by_age) != list(range(101)):
        raise SourceFormatError(f"{path.name}: expected single years of age 0-100")
    total = next(int(r[COLUMN]) for r in rows if r["SEX"] == "0" and r["AGE"] == "999")
    if sum(by_age.values()) != total:
        raise SourceFormatError(f"{path.name}: ages don't add up to the total")
    adults = sum(v for age, v in by_age.items() if age >= 18)
    out = []
    for label, first, last in AGE_BANDS:
        people = sum(by_age[a] for a in range(first, last + 1))
        out.append(
            {
                "age_band": label,
                "people": str(people),
                "share_of_adults": f"{people / adults:.6f}",
                "estimate_date": "2025-07-01",
            }
        )
    return out


def load(
    data_dir: Path = DATA_DIR,
    *,
    refresh: bool = False,
    now: datetime | None = None,
    fetch: Fetch = https_chunks,
) -> dict[str, object]:
    record: SourceRecord = download(
        "census",
        URL,
        FILE,
        LICENCE,
        data_dir=data_dir,
        refresh=refresh,
        now=now or datetime.now(UTC),
        fetch=fetch,
    )
    bands = adult_bands(data_dir / record.file)
    out = data_dir / CLEAN_DIR
    out.mkdir(parents=True, exist_ok=True)
    with (out / "adult_population_by_age.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(bands[0]))
        writer.writeheader()
        writer.writerows(bands)
    summary: dict[str, object] = {
        "source": {"file": record.file, "sha256": record.sha256, "url": record.url},
        "adults": sum(int(b["people"]) for b in bands),
        "shares": {b["age_band"]: float(b["share_of_adults"]) for b in bands},
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main(
    argv: Sequence[str] | None = None, now: datetime | None = None, fetch: Fetch = https_chunks
) -> int:
    parser = argparse.ArgumentParser(description="US adult population by age (Census, 2025).")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)

    def work() -> None:
        s = load(args.data_dir, refresh=args.refresh, now=now, fetch=fetch)
        shares = ", ".join(f"{k} {v:.1%}" for k, v in s["shares"].items())  # type: ignore[attr-defined]
        print(f"Census: {s['adults']:,} adults; {shares}")

    return run_heavy_job("Census population loader", work, now)


if __name__ == "__main__":  # pragma: no cover - thin command-line wrapper
    sys.exit(main())
