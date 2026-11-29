"""Build Martins' labelling file: 200 CFPB stories to label by hand, and its secret key.

The sample (approved 27 Nov 2026):

- 50 stories picked purely at random from DISTINCT stories (each campaign template counts once).
  Only these measure true overall accuracy, because they look like the data as a whole.
- 150 stories balanced across the rules' guesses (the 12 scam types plus "unknown"), so every type
  gets enough examples for a per-type score. The rules' guess is used only to pick them.
- A split recorded in a separate key file: 50 for tuning (12 random + 38 balanced) and 150 for the
  final test (38 random + 112 balanced), so the final score uses stories nobody tuned on.

The spreadsheet never shows the rules' guess, and rows are shuffled so their position gives
nothing away. Both files live in data/labelling/ (git-ignored): story text is never committed.

Run it:  uv run python -m intel.labelling          (refuses to overwrite a labelling file)
         uv run python -m intel.labelling --guide  (rewrite docs/labelling_guide.md only)
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import random
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from intel import cfpb
from intel.download import DATA_DIR
from intel.rules import UNKNOWN, classify
from intel.taxonomy import Taxonomy, load_taxonomy
from scamsim.schedule_guard import run_heavy_job

BATCH = "cfpb_batch_01"
LABEL_DIR = Path("labelling")
GUESS_FILE = "rule_guesses.csv.gz"
GUIDE_FILE = Path(__file__).resolve().parents[1] / "docs" / "labelling_guide.md"
SEED = 20261128  # fixed, so the same clean data always gives the same 200 stories

RANDOM_SIZE = 50
BALANCED_SIZE = 150
TUNING_FROM_RANDOM = 12
TUNING_FROM_BALANCED = 38

LABEL_COLUMNS = (
    "complaint_id", "date_received", "product", "issue", "story",
    "scam_type", "mule_recruitment", "confidence", "note", "sample_group",
)  # fmt: skip
CONFIDENCE = ("sure", "unsure")
EXCEL_MAX_CELL = 32_767


@dataclass(frozen=True)
class Picked:
    row: dict[str, str]
    group: str  # "random" or "balanced"
    split: str  # "tuning" or "test"


def distinct_stories(rows: Iterable[dict[str, str]]) -> list[dict[str, str]]:
    """Every non-template story, plus one story per campaign template (the lowest complaint id)."""
    plain: list[dict[str, str]] = []
    first_of_group: dict[str, dict[str, str]] = {}
    for r in rows:
        if r["template"] != "yes":
            plain.append(r)
        else:
            group, current = r["template_group"], first_of_group.get(r["template_group"])
            if current is None or int(r["complaint_id"]) < int(current["complaint_id"]):
                first_of_group[group] = r
    return plain + sorted(first_of_group.values(), key=lambda r: int(r["complaint_id"]))


def pick_sample(
    pool: Sequence[dict[str, str]],
    guesses: dict[str, str],
    categories: Sequence[str],
    seed: int = SEED,
) -> list[Picked]:
    """50 random + 150 balanced, split 50 tuning / 150 test, returned in shuffled order."""
    if len(pool) < RANDOM_SIZE + BALANCED_SIZE:
        raise ValueError(f"need at least {RANDOM_SIZE + BALANCED_SIZE} distinct stories")
    rng = random.Random(seed)  # noqa: S311 - choosing a sample, not security
    ordered = sorted(
        pool, key=lambda r: int(r["complaint_id"])
    )  # input order can't change the draw
    random_part = rng.sample(ordered, RANDOM_SIZE)

    taken = {r["complaint_id"] for r in random_part}
    by_guess: dict[str, list[dict[str, str]]] = {c: [] for c in categories}
    for r in ordered:
        if r["complaint_id"] not in taken:
            by_guess.setdefault(guesses.get(r["complaint_id"], UNKNOWN), []).append(r)
    for bucket in by_guess.values():
        rng.shuffle(bucket)
    # Round-robin over the categories (in a shuffled order), one story at a time, so every type
    # gets an equal share; a category that runs out is skipped and the others fill the gap.
    turn = list(by_guess)
    rng.shuffle(turn)
    balanced: list[dict[str, str]] = []
    while len(balanced) < BALANCED_SIZE:
        progress = False
        for category in turn:
            if by_guess[category] and len(balanced) < BALANCED_SIZE:
                balanced.append(by_guess[category].pop())
                progress = True
        if not progress:  # pragma: no cover - impossible: the pool-size check above guarantees it
            raise ValueError("not enough distinct stories left to balance the sample")

    tuning = set(r["complaint_id"] for r in rng.sample(random_part, TUNING_FROM_RANDOM))
    tuning |= {r["complaint_id"] for r in rng.sample(balanced, TUNING_FROM_BALANCED)}
    picked = [
        Picked(r, group, "tuning" if r["complaint_id"] in tuning else "test")
        for group, part in (("random", random_part), ("balanced", balanced))
        for r in part
    ]
    rng.shuffle(picked)
    return picked


def _cell_text(text: str) -> str:
    """Excel refuses some control characters and cells longer than 32,767 characters."""
    clean = ILLEGAL_CHARACTERS_RE.sub(" ", text)
    return clean if len(clean) <= EXCEL_MAX_CELL else clean[: EXCEL_MAX_CELL - 20] + " [...cut]"


def write_workbook(picked: Sequence[Picked], path: Path, taxonomy: Taxonomy) -> None:
    """The labelling spreadsheet: one row per story, dropdowns, no rules' guess anywhere."""
    wb = Workbook()
    sheet = wb.worksheets[0]
    sheet.title = "label"
    sheet.append(list(LABEL_COLUMNS))
    for p in picked:
        r = p.row
        sheet.append(
            [r["complaint_id"], r["date_received"], r["product"], r["issue"],
             _cell_text(r["narrative"]), "", "", "", "", p.group]
        )  # fmt: skip

    header_fill = PatternFill("solid", fgColor="DDE6F0")
    for cell in sheet[1]:
        cell.font, cell.fill = Font(bold=True), header_fill
    widths = {"A": 12, "B": 12, "C": 24, "D": 26, "E": 100, "F": 26, "G": 16, "H": 12, "I": 30}
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width
    sheet.column_dimensions["J"].hidden = True  # sample_group: hidden, as agreed
    sheet.freeze_panes = "F2"  # ids and story stay visible while choosing labels
    for index, row in enumerate(sheet.iter_rows(min_row=2), start=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        story_length = len(str(row[4].value or ""))
        # Excel doesn't resize wrapped rows itself; about 110 characters per line, 409 points max.
        sheet.row_dimensions[index].height = min(409, 15 * (story_length // 110 + 2))

    # Dropdown choices live on a hidden sheet, so the lists can be longer than Excel's inline limit.
    choices = wb.create_sheet("choices")
    for i, type_id in enumerate(taxonomy.ids, start=1):
        choices.cell(row=i, column=1, value=type_id)
    for i, value in enumerate(taxonomy.flag("mule_recruitment").values, start=1):
        choices.cell(row=i, column=2, value=value)
    for i, value in enumerate(CONFIDENCE, start=1):
        choices.cell(row=i, column=3, value=value)
    choices.sheet_state = "hidden"
    last = len(picked) + 1
    for column, source, name in (
        ("F", f"choices!$A$1:$A${len(taxonomy.ids)}", "scam type"),
        ("G", "choices!$B$1:$B$2", "mule_recruitment"),
        ("H", "choices!$C$1:$C$2", "confidence"),
    ):
        rule = DataValidation(type="list", formula1=f"={source}", allow_blank=True)
        rule.error, rule.errorTitle = f"Pick a {name} from the list.", "Not on the list"
        sheet.add_data_validation(rule)
        rule.add(f"{column}2:{column}{last}")

    help_sheet = wb.create_sheet("how to label")
    help_sheet.append(["How to label (full guide: docs/labelling_guide.md)"])
    help_sheet.append(["For each row: pick scam_type, mule_recruitment (yes/no) and confidence."])
    help_sheet.append(["Use 'unsure' freely; add a note if a story was hard to call."])
    help_sheet.append([])
    help_sheet.append(["scam_type", "name", "definition"])
    for t in taxonomy.types:
        help_sheet.append([t.id, t.name, t.definition])
    help_sheet["A1"].font = Font(bold=True)
    help_sheet.column_dimensions["A"].width = 26
    help_sheet.column_dimensions["B"].width = 40
    help_sheet.column_dimensions["C"].width = 110
    wb.active = 0

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    wb.save(tmp)
    tmp.replace(path)


def write_key(picked: Sequence[Picked], path: Path) -> None:
    """The secret key: which group and split each story belongs to (never in the spreadsheet)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["complaint_id", "sample_group", "split"])
        for p in sorted(picked, key=lambda p: int(p.row["complaint_id"])):
            writer.writerow([p.row["complaint_id"], p.group, p.split])


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def rule_guesses(clean_file: Path, rows: Sequence[dict[str, str]]) -> dict[str, str]:
    """The rules' guess for every story, cached next to the clean file (it takes minutes)."""
    cache = clean_file.with_name(GUESS_FILE)
    stamp = cache.with_name(GUESS_FILE + ".source.json")
    source_hash = _sha256(clean_file)
    stamp_matches = (
        stamp.exists()
        and json.loads(stamp.read_text(encoding="utf-8")).get("clean_sha256") == source_hash
    )
    if cache.exists() and stamp_matches:
        with gzip.open(cache, "rt", encoding="utf-8", newline="") as handle:
            return {r["complaint_id"]: r["rule_guess"] for r in csv.DictReader(handle)}
    guesses = {r["complaint_id"]: classify(r["narrative"]).scam_type for r in rows}
    with gzip.open(cache, "wt", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["complaint_id", "rule_guess"])
        ordered: list[tuple[str, str]] = sorted(guesses.items(), key=_by_complaint_id)
        writer.writerows(ordered)
    stamp.write_text(json.dumps({"clean_sha256": source_hash}) + "\n", encoding="utf-8")
    return guesses


def _by_complaint_id(item: tuple[str, str]) -> int:
    return int(item[0])


def read_clean(clean_file: Path) -> list[dict[str, str]]:
    with gzip.open(clean_file, "rt", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def build(data_dir: Path = DATA_DIR, *, force: bool = False, seed: int = SEED) -> dict[str, object]:
    """Make the labelling spreadsheet and key file. Refuses to overwrite labelling work."""
    out_dir = data_dir / LABEL_DIR
    workbook, key = out_dir / f"{BATCH}.xlsx", out_dir / f"{BATCH}_key.csv"
    if workbook.exists() and not force:
        raise FileExistsError(
            f"{workbook} already exists and may hold labels; not overwriting it. "
            "Move it away first, or pass --force if you really mean to start again."
        )
    taxonomy = load_taxonomy()
    clean_file = data_dir / cfpb.CLEAN_DIR / cfpb.CLEAN_FILE
    rows = read_clean(clean_file)
    guesses = rule_guesses(clean_file, rows)
    pool = distinct_stories(rows)
    picked = pick_sample(pool, guesses, (*taxonomy.ids, UNKNOWN), seed)
    write_workbook(picked, workbook, taxonomy)
    write_key(picked, key)
    meta: dict[str, object] = {
        "batch": BATCH,
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "seed": seed,
        "clean_file_sha256": _sha256(clean_file),
        "distinct_pool": len(pool),
        "groups": {"random": RANDOM_SIZE, "balanced": BALANCED_SIZE},
        "split": {
            "tuning": {"random": TUNING_FROM_RANDOM, "balanced": TUNING_FROM_BALANCED},
            "test": {
                "random": RANDOM_SIZE - TUNING_FROM_RANDOM,
                "balanced": BALANCED_SIZE - TUNING_FROM_BALANCED,
            },
        },
        "balanced_by_rule_guess": _count(
            guesses[p.row["complaint_id"]] for p in picked if p.group == "balanced"
        ),
    }
    (out_dir / f"{BATCH}_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def _count(values: Iterable[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for v in values:
        counts[v] = counts.get(v, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def render_guide(taxonomy: Taxonomy) -> str:
    """docs/labelling_guide.md, generated from intel/taxonomy.yaml so the two never disagree."""
    lines = [
        "# Labelling guide: CFPB complaint stories",
        "",
        "<!-- Generated from intel/taxonomy.yaml by `uv run python -m intel.labelling --guide`."
        " Edit the taxonomy, then regenerate; don't edit this file by hand. -->",
        "",
        "For each story in `data/labelling/cfpb_batch_01.xlsx`, fill in three columns:",
        "",
        "1. **scam_type**: the one type below that fits best (dropdown).",
        "2. **mule_recruitment**: yes or no (dropdown), explained at the end.",
        "3. **confidence**: `sure` or `unsure`. Use `unsure` freely; it's useful information.",
        "",
        "Add a **note** when a story was hard to call. Judge only what the story says; don't guess"
        " beyond it. Personal details appear as XXXX (removed by the CFPB).",
        "",
        "## Scam types",
        "",
        "| scam_type | Name | Definition |",
        "|---|---|---|",
    ]
    lines += [f"| `{t.id}` | {t.name} | {t.definition} |" for t in taxonomy.types]
    lines += ["", "## When a story fits more than one type", "",
              "Apply these rules in order; the first one that applies wins.", ""]  # fmt: skip
    for i, tb in enumerate(taxonomy.tie_breaks, start=1):
        lines.append(f"{i}. {tb.rule}")
        for ex in tb.examples:
            lines.append(f"   - *Example:* {ex.story} → **`{ex.label}`**. {ex.why}")
    flag = taxonomy.flag("mule_recruitment")
    lines += [
        "",
        "## mule_recruitment (yes / no)",
        "",
        f"**{flag.question}** {flag.definition}",
        "",
        "Answer `no` when the story doesn't say so. This is separate from the scam type: a fake job"
        " that turns the victim into a mule is `job` with mule_recruitment `yes`.",
        "",
    ]
    return "\n".join(lines)


def write_guide(path: Path = GUIDE_FILE) -> None:
    path.write_text(render_guide(load_taxonomy()), encoding="utf-8", newline="\n")


def main(argv: Sequence[str] | None = None, now: datetime | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the CFPB labelling file.")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--force", action="store_true", help="overwrite an existing labelling file")
    parser.add_argument("--guide", action="store_true", help="only rewrite docs/labelling_guide.md")
    args = parser.parse_args(argv)
    if args.guide:
        write_guide()
        print(f"Wrote {GUIDE_FILE}")
        return 0

    def work() -> None:
        meta = build(args.data_dir, force=args.force)
        print(
            f"Wrote {args.data_dir / LABEL_DIR / (BATCH + '.xlsx')} (200 stories) and its key file."
        )
        print(f"Balanced part by rules' guess: {meta['balanced_by_rule_guess']}")

    try:
        return run_heavy_job("Labelling file build", work, now)
    except FileExistsError as stop:
        print(stop)
        return 1


if __name__ == "__main__":  # pragma: no cover - thin command-line wrapper
    sys.exit(main())
