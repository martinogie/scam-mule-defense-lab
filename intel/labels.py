"""Read Martins' hand labels back, check them, and write the committed labels file.

The labelling spreadsheet (data/labelling/cfpb_batch_01.xlsx, git-ignored) holds story text and
notes, so it never goes into git. This module reads it, checks every cell against the taxonomy, and
writes intel/labels/cfpb_batch_01_labels.csv with ONLY complaint_id, scam_type, mule_recruitment
and confidence (Martins, 28 Nov 2026): no story text, no notes.

A bad cell is never fixed silently: every problem is listed by complaint_id and nothing is written.

Run it:  uv run python -m intel.labels
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from openpyxl import load_workbook

from intel import labelling
from intel.download import DATA_DIR
from intel.taxonomy import Taxonomy, load_taxonomy

COMMITTED_FILE = Path(__file__).with_name("labels") / f"{labelling.BATCH}_labels.csv"
COMMITTED_COLUMNS = ("complaint_id", "scam_type", "mule_recruitment", "confidence")


class LabelError(ValueError):
    """The labelling file has missing or invalid cells (listed by complaint_id)."""


@dataclass(frozen=True)
class Label:
    complaint_id: str
    scam_type: str
    mule_recruitment: str  # "yes" / "no"
    confidence: str  # "sure" / "unsure"
    group: str  # "random" / "balanced" (from the key file)
    split: str  # "tuning" / "test" (from the key file)


def _cell(value: object) -> str:
    return "" if value is None else str(value).strip()


def read_labels(data_dir: Path = DATA_DIR, taxonomy: Taxonomy | None = None) -> list[Label]:
    """Read and check every label; raise LabelError listing all problems at once."""
    taxonomy = taxonomy or load_taxonomy()
    folder = data_dir / labelling.LABEL_DIR
    sheet = load_workbook(folder / f"{labelling.BATCH}.xlsx", read_only=True)["label"]
    rows = list(sheet.iter_rows(values_only=True))
    header = [_cell(v) for v in rows[0]]
    missing = [
        c
        for c in ("complaint_id", "scam_type", "mule_recruitment", "confidence")
        if c not in header
    ]
    if missing:
        raise LabelError(f"label sheet is missing columns: {missing}")
    col = {name: header.index(name) for name in header if name}

    with (folder / f"{labelling.BATCH}_key.csv").open(encoding="utf-8", newline="") as handle:
        key = {r["complaint_id"]: r for r in csv.DictReader(handle)}

    flag_values = set(taxonomy.flag("mule_recruitment").values)
    problems: list[str] = []
    labels: list[Label] = []
    seen: set[str] = set()
    for row in rows[1:]:
        cid = _cell(row[col["complaint_id"]])
        if not cid:
            continue  # blank trailing rows
        scam_type = _cell(row[col["scam_type"]])
        mule = _cell(row[col["mule_recruitment"]]).lower()
        confidence = _cell(row[col["confidence"]]).lower()
        if cid in seen:
            problems.append(f"{cid}: appears twice")
        seen.add(cid)
        if scam_type not in taxonomy.ids:
            problems.append(f"{cid}: scam_type {scam_type!r} is not a taxonomy id")
        if mule not in flag_values:
            problems.append(f"{cid}: mule_recruitment {mule!r} must be yes or no")
        if confidence not in labelling.CONFIDENCE:
            problems.append(f"{cid}: confidence {confidence!r} must be sure or unsure")
        if cid not in key:
            problems.append(f"{cid}: not in the key file")
            continue
        labels.append(
            Label(cid, scam_type, mule, confidence, key[cid]["sample_group"], key[cid]["split"])
        )
    for cid in sorted(set(key) - seen, key=int):
        problems.append(f"{cid}: in the key file but missing from the spreadsheet")
    if problems:
        raise LabelError(
            f"{len(problems)} problem(s) in the labelling file:\n  " + "\n  ".join(problems)
        )
    return labels


def write_committed(labels: Sequence[Label], path: Path = COMMITTED_FILE) -> None:
    """The committed labels: four columns, sorted by complaint_id; no story text or notes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(COMMITTED_COLUMNS)
        for label in sorted(labels, key=lambda lab: int(lab.complaint_id)):
            writer.writerow(
                [label.complaint_id, label.scam_type, label.mule_recruitment, label.confidence]
            )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check the hand labels and write the committed file."
    )
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)
    try:
        labels = read_labels(args.data_dir)
    except LabelError as problem:
        print(problem)
        return 1
    write_committed(labels, COMMITTED_FILE)  # looked up now, so tests can point it elsewhere
    sure = sum(lab.confidence == "sure" for lab in labels)
    print(f"{len(labels)} labels OK ({sure} sure, {len(labels) - sure} unsure) -> {COMMITTED_FILE}")
    return 0


if __name__ == "__main__":  # pragma: no cover - thin command-line wrapper
    sys.exit(main())
