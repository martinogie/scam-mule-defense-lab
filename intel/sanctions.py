"""Sanctions lists: the US Treasury's OFAC SDN list and OpenSanctions' sanctions lists.

Phase 7 screens the simulated bank's customers and payees against these lists. They are real public
lists of people and organisations nobody may do business with. They are matched only against the
simulator's made-up names (Faker), never against real private people (CLAUDE.md rule 6).

- OFAC Specially Designated Nationals (SDN) list, from OFAC's Sanctions List Service: `SDN.CSV`
  (one row per listed entry) and `ALT.CSV` (its other names, "a.k.a."). US government work: public
  domain in the US.
- OpenSanctions "sanctions" collection, `targets.simple.csv`: sanctions lists from many countries
  in one file, with names in their original alphabets. Licence CC BY-NC 4.0: free for
  non-commercial use, which this portfolio project is (Martins, 29 Dec 2026). The data is never
  committed or republished; only counts appear in the docs, with the source credited.

Only people and organisations are kept (no ships or aircraft: the bank's customers and payees are
people and businesses). Sanctions lists only: no lists of politically exposed people and no crime
lists.

Output (git-ignored): data/clean/sanctions/listed_names.csv, one row per name (main name and
each alias), and summary.json with the counts.

Run it:  uv run python -m intel.sanctions
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from intel.download import DATA_DIR, Fetch, SourceRecord, download, https_chunks
from scamsim.schedule_guard import run_heavy_job

OFAC_LICENCE = "US government work (US Treasury, OFAC): public domain in the US."
OPENSANCTIONS_LICENCE = (
    "CC BY-NC 4.0 (OpenSanctions, opensanctions.org): non-commercial use only; credit the source."
)
OFAC_BASE = "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/"
OFAC_SDN_FILE = "SDN.CSV"
OFAC_ALT_FILE = "ALT.CSV"
OPENSANCTIONS_URL = "https://data.opensanctions.org/datasets/latest/sanctions/targets.simple.csv"
OPENSANCTIONS_FILE = "opensanctions-sanctions-targets.simple.csv"
CLEAN_DIR = Path("clean") / "sanctions"
NAMES_FILE = "listed_names.csv"

PERSON, ORGANISATION = "person", "organisation"
# OFAC's SDN_Type column: "individual", "vessel", "aircraft", or "-0-" (an organisation)
OFAC_KINDS = {"individual": PERSON, "-0-": ORGANISATION}
# OpenSanctions' schema names (FollowTheMoney): ships, aircraft and the like are left out
OPENSANCTIONS_KINDS = {
    "Person": PERSON,
    "Organization": ORGANISATION,
    "Company": ORGANISATION,
    "LegalEntity": ORGANISATION,
    "PublicBody": ORGANISATION,
}
EMPTY = "-0-"  # OFAC's "no value"

csv.field_size_limit(10_000_000)  # some OpenSanctions rows carry very long sanction texts


class SourceFormatError(ValueError):
    """A source file doesn't have the layout this loader expects."""


@dataclass(frozen=True)
class ListedName:
    """One name of one listed entry. An entry with three aliases gives four rows."""

    entry_id: str  # "ofac:306", "os:NK-223BS..."
    source: str  # "ofac" or "opensanctions"
    kind: str  # "person" or "organisation"
    name: str
    name_type: str  # "primary" or "alias"
    countries: str  # ";"-separated, may be empty
    birth_date: str  # may be empty
    programs: str  # sanctions programmes, ";"-separated


def _clean(value: str) -> str:
    value = " ".join(value.split())
    return "" if value == EMPTY else value


def ofac_names(sdn: Path, alt: Path) -> Iterator[ListedName]:
    """OFAC: SDN.CSV has no header (ent_num, name, type, programme, ... remarks); ALT.CSV adds
    other names (ent_num, alt_num, alt_type, alt_name, remarks)."""
    entries: dict[str, tuple[str, str]] = {}
    with sdn.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.reader(handle):
            if not row or not row[0].strip().isdigit():
                continue  # OFAC ends the file with an end-of-file marker line
            if len(row) < 4:
                raise SourceFormatError(f"{sdn.name}: expected 12 columns, got {row!r}")
            kind = OFAC_KINDS.get(_clean(row[2]) or EMPTY)
            if kind is None:
                continue
            ent, name, programme = row[0].strip(), _clean(row[1]), _clean(row[3])
            entries[ent] = (kind, programme)
            yield ListedName(f"ofac:{ent}", "ofac", kind, name, "primary", "", "", programme)
    with alt.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.reader(handle):
            if not row or not row[0].strip().isdigit():
                continue
            if len(row) < 4:
                raise SourceFormatError(f"{alt.name}: expected 5 columns, got {row!r}")
            ent, name = row[0].strip(), _clean(row[3])
            if ent in entries and name:
                kind, programme = entries[ent]
                yield ListedName(f"ofac:{ent}", "ofac", kind, name, "alias", "", "", programme)


OPENSANCTIONS_COLUMNS = ("id", "schema", "name", "aliases", "birth_date", "countries")


def opensanctions_names(path: Path) -> Iterator[ListedName]:
    """OpenSanctions targets.simple.csv: one row per entry, aliases ";"-separated."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = set(OPENSANCTIONS_COLUMNS) - set(reader.fieldnames or ())
        if missing:
            raise SourceFormatError(f"{path.name}: missing columns {sorted(missing)}")
        for row in reader:
            kind = OPENSANCTIONS_KINDS.get(row["schema"])
            if kind is None:
                continue
            entry = f"os:{row['id']}"
            extra = (row["countries"], row["birth_date"], row.get("program_ids", ""))
            seen: set[str] = set()
            names = [(row["name"], "primary")] + [(a, "alias") for a in row["aliases"].split(";")]
            for raw, name_type in names:
                name = _clean(raw)
                if name and name.casefold() not in seen:
                    seen.add(name.casefold())
                    yield ListedName(entry, "opensanctions", kind, name, name_type, *extra)


def _write(names: Sequence[ListedName], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(ListedName.__dataclass_fields__))
        writer.writeheader()
        writer.writerows(asdict(n) for n in names)


def read_names(data_dir: Path = DATA_DIR) -> list[ListedName]:
    """The cleaned names, for the matcher and the tests (step 2 on)."""
    with (data_dir / CLEAN_DIR / NAMES_FILE).open(encoding="utf-8", newline="") as handle:
        return [ListedName(**row) for row in csv.DictReader(handle)]


def _not_latin(name: str) -> bool:
    return any(ord(c) > 0x24F and c.isalpha() for c in name)  # beyond Latin Extended-B


def summarise(names: Sequence[ListedName], records: Sequence[SourceRecord]) -> dict[str, object]:
    entries = {(n.source, n.kind, n.entry_id) for n in names}
    return {
        "note": "Real public sanctions lists; matched only against simulated (Faker) names.",
        "sources": [
            {"file": r.file, "sha256": r.sha256, "url": r.url, "retrieved_at": r.retrieved_at}
            for r in records
        ],
        "entries": dict(sorted(Counter(f"{s}/{k}" for s, k, _ in entries).items())),
        "names": dict(sorted(Counter(f"{n.source}/{n.name_type}" for n in names).items())),
        "names_not_in_latin_letters": sum(_not_latin(n.name) for n in names),
    }


def load(
    data_dir: Path = DATA_DIR,
    *,
    refresh: bool = False,
    now: datetime | None = None,
    fetch: Fetch = https_chunks,
) -> dict[str, object]:
    when = now or datetime.now(UTC)

    def get(source: str, url: str, filename: str, licence: str) -> SourceRecord:
        return download(
            source,
            url,
            filename,
            licence,
            data_dir=data_dir,
            refresh=refresh,
            now=when,
            fetch=fetch,
        )

    sdn = get("ofac", OFAC_BASE + OFAC_SDN_FILE, OFAC_SDN_FILE, OFAC_LICENCE)
    alt = get("ofac", OFAC_BASE + OFAC_ALT_FILE, OFAC_ALT_FILE, OFAC_LICENCE)
    os_ = get("opensanctions", OPENSANCTIONS_URL, OPENSANCTIONS_FILE, OPENSANCTIONS_LICENCE)
    names = [*ofac_names(data_dir / sdn.file, data_dir / alt.file)]
    names += opensanctions_names(data_dir / os_.file)
    out = data_dir / CLEAN_DIR
    _write(names, out / NAMES_FILE)
    summary = summarise(names, (sdn, alt, os_))
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main(
    argv: Sequence[str] | None = None, now: datetime | None = None, fetch: Fetch = https_chunks
) -> int:
    parser = argparse.ArgumentParser(description="Sanctions lists: OFAC SDN and OpenSanctions.")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)

    def work() -> None:
        s = load(args.data_dir, refresh=args.refresh, now=now, fetch=fetch)
        print(f"Sanctions lists: {s['entries']} entries; {s['names']} names.")

    return run_heavy_job("Sanctions list loader", work, now)


if __name__ == "__main__":  # pragma: no cover - thin command-line wrapper
    sys.exit(main())
