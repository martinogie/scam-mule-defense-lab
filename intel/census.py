"""US adult population by age: the age profile of the simulated bank's customers.

Source: US Census Bureau, Population Estimates Program, Vintage 2025, "Annual Estimates of the
Resident Population by Single Year of Age and Sex for the United States"
(nc-est2025-agesex-res.csv), estimates for 1 July 2025. Ages run 0 to 100 (100 means 100 and over).

What it gives the simulator (Phase 2 step 2): the share of US adults (18+) in each age band. The
bands are chosen so they line up with the FBI IC3 report (which reports "60 and over") and the FTC
Data Book (which splits 60-69, 70-79 and 80+), so Phase 4 can check friction by age against both:

    18-29, 30-39, 40-49, 50-59, 60-69, 70-79, 80+

-> data/clean/census/adult_population_by_age.csv

Where people live (Phase 2 step 3): every metropolitan and micropolitan area ("metro" and "micro"
areas, 925 in all) with its 1 July 2025 population (cbsa-est2025-alldata.csv) and its map
position (Census Gazetteer 2025, 2025_Gaz_cbsa_national.zip). They hold about 95% of Americans;
the simulator spreads the rest across the micro areas (small towns).

-> data/clean/census/metro_areas.csv, and the committed copy scamsim/reference/metro_areas.csv
   that the simulator reads (so it runs without downloaded data, e.g. in CI)

Run it:  uv run python -m intel.census
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import zipfile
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
METRO_URL = (
    "https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/metro/totals/"
    "cbsa-est2025-alldata.csv"
)
METRO_FILE = "cbsa-est2025-alldata.csv"
GAZETTEER_URL = (
    "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/"
    "2025_Gaz_cbsa_national.zip"
)
GAZETTEER_FILE = "2025_Gaz_cbsa_national.zip"
REFERENCE_FILE = Path(__file__).resolve().parents[1] / "scamsim" / "reference" / "metro_areas.csv"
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


def us_total(path: Path) -> int:
    """All US residents, every age (the AGE=999 row)."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return next(
            int(r[COLUMN]) for r in csv.DictReader(handle) if r["SEX"] == "0" and r["AGE"] == "999"
        )


def metro_areas(cbsa_csv: Path, gazetteer_zip: Path) -> list[dict[str, str]]:
    """Every metro and micro area: code, name, kind, 2025 population, latitude, longitude."""
    with cbsa_csv.open(encoding="latin-1", newline="") as handle:  # the Census file isn't UTF-8
        rows = [r for r in csv.DictReader(handle) if not r["STCOU"] and not r["MDIV"]]
    if not rows or COLUMN not in rows[0]:
        raise SourceFormatError(f"{cbsa_csv.name}: no {COLUMN} column")
    with zipfile.ZipFile(gazetteer_zip) as z:
        text = z.read(z.namelist()[0]).decode("utf-8")
    where = {}
    for line in text.splitlines()[1:]:
        cols = line.split("|")
        where[cols[1].strip()] = (cols[9].strip(), cols[10].strip())
    out = []
    for r in rows:
        if r["CBSA"] not in where:
            raise SourceFormatError(f"{gazetteer_zip.name}: no position for area {r['CBSA']}")
        lat, lon = where[r["CBSA"]]
        out.append(
            {
                "cbsa": r["CBSA"],
                "name": r["NAME"],
                "kind": "metro" if r["LSAD"].startswith("Metropolitan") else "micro",
                "population": r[COLUMN],
                "lat": f"{float(lat):.4f}",
                "lon": f"{float(lon):.4f}",
            }
        )
    out.sort(key=lambda r: (-int(r["population"]), r["cbsa"]))
    return out


def write_csv(rows: Sequence[dict[str, str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def load(
    data_dir: Path = DATA_DIR,
    *,
    refresh: bool = False,
    now: datetime | None = None,
    fetch: Fetch = https_chunks,
    reference: Path | None = None,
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
    write_csv(bands, out / "adult_population_by_age.csv")
    write_csv(
        [{"date": "2025-07-01", "population": str(us_total(data_dir / record.file))}],
        out / "us_population.csv",
    )
    metro_rec, gaz_rec = (
        download(
            "census",
            url,
            name,
            LICENCE,
            data_dir=data_dir,
            refresh=refresh,
            now=now or datetime.now(UTC),
            fetch=fetch,
        )
        for url, name in ((METRO_URL, METRO_FILE), (GAZETTEER_URL, GAZETTEER_FILE))
    )
    metros = metro_areas(data_dir / metro_rec.file, data_dir / gaz_rec.file)
    write_csv(metros, out / "metro_areas.csv")
    if reference is not None:
        write_csv(metros, reference)
    summary: dict[str, object] = {
        "source": {"file": record.file, "sha256": record.sha256, "url": record.url},
        "adults": sum(int(b["people"]) for b in bands),
        "shares": {b["age_band"]: float(b["share_of_adults"]) for b in bands},
        "metro_areas": len(metros),
        "people_in_metro_areas": sum(int(m["population"]) for m in metros),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main(
    argv: Sequence[str] | None = None, now: datetime | None = None, fetch: Fetch = https_chunks
) -> int:
    parser = argparse.ArgumentParser(description="US adult population by age (Census, 2025).")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument(
        "--update-reference", action="store_true", help=f"also rewrite {REFERENCE_FILE.name}"
    )
    args = parser.parse_args(argv)

    def work() -> None:
        reference = REFERENCE_FILE if args.update_reference else None
        s = load(args.data_dir, refresh=args.refresh, now=now, fetch=fetch, reference=reference)
        shares = ", ".join(f"{k} {v:.1%}" for k, v in s["shares"].items())  # type: ignore[attr-defined]
        print(f"Census: {s['adults']:,} adults; {shares}")
        print(f"  {s['metro_areas']} metro and micro areas, {s['people_in_metro_areas']:,} people")

    return run_heavy_job("Census population loader", work, now)


if __name__ == "__main__":  # pragma: no cover - thin command-line wrapper
    sys.exit(main())
