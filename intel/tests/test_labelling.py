"""The labelling file: right sizes, right split, no rules' guess, never overwrites labels."""

from __future__ import annotations

import csv
import gzip
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook

from intel import cfpb, labelling
from intel.rules import UNKNOWN
from intel.taxonomy import load_taxonomy
from scamsim.schedule_guard import CHICAGO

TAX = load_taxonomy()
CATEGORIES = (*TAX.ids, UNKNOWN)
TUESDAY = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
MONDAY_MORNING = datetime(2026, 11, 30, 9, 0, tzinfo=CHICAGO)

# One made-up story per category, so the rules guess every category at least 30 times.
STORIES = {
    "investment": "I invested in a crypto trading platform and could not withdraw my profits.",
    "romance": "I met him on a dating app and sent money for his hospital bill.",
    "impersonation_government": "A caller claiming to be from the IRS said I owed taxes so I paid.",
    "impersonation_bank": "A man posing as my bank told me to use a safe account, I sent $500.",
    "impersonation_business": "Someone claiming to be from Amazon said my order was hacked.",
    "purchase_non_delivery": "I bought a couch on Facebook Marketplace and never received it.",
    "job": "A recruiter offered a work from home job and I paid for equipment.",
    "tech_support": "A pop-up said my computer was infected, tech support asked for access.",
    "invoice_redirection_bec": "The invoice from our vendor had new bank details and we paid.",
    "other_scam": "They said I won the lottery and I paid the fees.",
    "unauthorised_fraud": "My card was stolen and there were charges I did not make.",
    "not_a_scam": "I was charged overdraft fees and customer service will not help.",
    UNKNOWN: "The app was slow on Tuesday.",
}


def fake_rows(per_category: int = 30, templates: int = 25) -> list[dict[str, str]]:
    rows, cid = [], 1000
    for story in STORIES.values():
        for i in range(per_category):
            cid += 1
            rows.append(_row(cid, f"{story} Case {i}.", "no", ""))
    for _ in range(templates):  # one campaign letter, many copies: must count once
        cid += 1
        rows.append(_row(cid, "I am filing a complaint against Example Pay.", "yes", "tabc"))
    return rows


def _row(cid: int, story: str, template: str, group: str) -> dict[str, str]:
    return {
        "complaint_id": str(cid), "date_received": "2025-03-01",
        "product": "Money transfer, virtual currency, or money service", "sub_product": "",
        "issue": "Fraud or scam", "sub_issue": "", "narrative": story, "company": "Example",
        "state": "TX", "submitted_via": "Web", "tags": "", "company_response": "Closed",
        "source_export": "CCDB_Export_5.zip", "template": template, "template_group": group,
    }  # fmt: skip


def write_clean(data_dir: Path, rows: list[dict[str, str]]) -> Path:
    path = data_dir / cfpb.CLEAN_DIR / cfpb.CLEAN_FILE
    cfpb.write_clean(rows, path)
    return path


def test_distinct_stories_count_each_template_once() -> None:
    rows = fake_rows(per_category=2, templates=25)
    pool = labelling.distinct_stories(rows)
    assert len(pool) == 2 * len(STORIES) + 1
    assert sum(r["template"] == "yes" for r in pool) == 1
    template_ids = [int(r["complaint_id"]) for r in rows if r["template"] == "yes"]
    assert int(next(r for r in pool if r["template"] == "yes")["complaint_id"]) == min(template_ids)


def test_sample_sizes_split_and_balance() -> None:
    rows = fake_rows()
    from intel.rules import classify

    guesses = {r["complaint_id"]: classify(r["narrative"]).scam_type for r in rows}
    picked = labelling.pick_sample(labelling.distinct_stories(rows), guesses, CATEGORIES)
    groups = Counter((p.group, p.split) for p in picked)
    assert groups == {
        ("random", "tuning"): 12, ("random", "test"): 38,
        ("balanced", "tuning"): 38, ("balanced", "test"): 112,
    }  # fmt: skip
    assert len({p.row["complaint_id"] for p in picked}) == 200  # no story twice
    balanced = Counter(guesses[p.row["complaint_id"]] for p in picked if p.group == "balanced")
    assert set(balanced) == set(CATEGORIES)  # every type is represented
    assert max(balanced.values()) - min(balanced.values()) <= 1  # as even as possible


def test_same_seed_same_sample_whatever_the_input_order() -> None:
    rows = fake_rows()
    guesses = {r["complaint_id"]: UNKNOWN for r in rows}
    a = labelling.pick_sample(labelling.distinct_stories(rows), guesses, CATEGORIES)
    b = labelling.pick_sample(labelling.distinct_stories(rows[::-1]), guesses, CATEGORIES)
    assert [p.row["complaint_id"] for p in a] == [p.row["complaint_id"] for p in b]
    c = labelling.pick_sample(labelling.distinct_stories(rows), guesses, CATEGORIES, seed=7)
    assert [p.row["complaint_id"] for p in a] != [p.row["complaint_id"] for p in c]


def test_balancing_fills_from_other_types_when_one_runs_short() -> None:
    rows = fake_rows(per_category=30)
    guesses = {r["complaint_id"]: ("romance" if i < 3 else UNKNOWN) for i, r in enumerate(rows)}
    picked = labelling.pick_sample(labelling.distinct_stories(rows), guesses, CATEGORIES)
    assert sum(p.group == "balanced" for p in picked) == 150


def test_too_small_a_pool_is_refused() -> None:
    rows = fake_rows(per_category=10)
    with pytest.raises(ValueError, match="at least 200"):
        labelling.pick_sample(labelling.distinct_stories(rows), {}, CATEGORIES)


def test_build_writes_spreadsheet_key_and_meta(tmp_path: Path) -> None:
    write_clean(tmp_path, fake_rows())
    meta = labelling.build(tmp_path)
    out = tmp_path / labelling.LABEL_DIR
    wb = load_workbook(out / "cfpb_batch_01.xlsx")
    sheet = wb["label"]
    header = [c.value for c in sheet[1]]
    assert header == list(labelling.LABEL_COLUMNS)
    assert "rule_guess" not in header  # nothing that gives away answers
    assert "split" not in header
    assert sheet.max_row == 201
    assert sheet.column_dimensions["J"].hidden is True  # sample_group hidden
    assert wb["choices"].sheet_state == "hidden"
    validations = {str(dv.sqref): dv.formula1 for dv in sheet.data_validations.dataValidation}
    assert validations["F2:F201"].startswith("=choices!$A$1")
    assert validations["G2:G201"] == "=choices!$B$1:$B$2"
    assert [wb["choices"].cell(row=i, column=1).value for i in range(1, 13)] == list(TAX.ids)
    assert {sheet.cell(row=r, column=10).value for r in range(2, 202)} == {"random", "balanced"}
    # Labels start empty.
    assert all(sheet.cell(row=r, column=6).value in (None, "") for r in range(2, 202))

    with (out / "cfpb_batch_01_key.csv").open(encoding="utf-8") as f:
        key = list(csv.DictReader(f))
    assert Counter(k["split"] for k in key) == {"tuning": 50, "test": 150}
    assert {k["complaint_id"] for k in key} == {
        str(sheet.cell(row=r, column=1).value) for r in range(2, 202)
    }
    saved = json.loads((out / "cfpb_batch_01_meta.json").read_text(encoding="utf-8"))
    assert saved["seed"] == labelling.SEED == meta["seed"]
    assert sum(saved["balanced_by_rule_guess"].values()) == 150


def test_rule_guesses_are_cached_until_the_clean_file_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clean = write_clean(tmp_path, fake_rows(per_category=2))
    rows = labelling.read_clean(clean)
    first = labelling.rule_guesses(clean, rows)
    calls: list[str] = []

    def counting_classify(story: str) -> None:
        calls.append(story)

    monkeypatch.setattr(labelling, "classify", counting_classify)
    assert labelling.rule_guesses(clean, rows) == first  # from the cache
    assert calls == []
    with gzip.open(clean.with_name(labelling.GUESS_FILE), "rt", encoding="utf-8") as f:
        assert next(csv.reader(f)) == ["complaint_id", "rule_guess"]


def test_build_never_overwrites_a_labelling_file(tmp_path: Path) -> None:
    write_clean(tmp_path, fake_rows())
    labelling.build(tmp_path)
    workbook = tmp_path / labelling.LABEL_DIR / "cfpb_batch_01.xlsx"
    before = workbook.read_bytes()
    with pytest.raises(FileExistsError, match="not overwriting"):
        labelling.build(tmp_path)
    assert workbook.read_bytes() == before
    labelling.build(tmp_path, force=True)  # only on purpose


def test_long_or_odd_stories_still_fit_in_excel() -> None:
    assert labelling._cell_text("ok\x01text") == "ok text"
    long = "x" * 40_000
    assert len(labelling._cell_text(long)) <= labelling.EXCEL_MAX_CELL


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert labelling.main(["--data-dir", str(tmp_path)], now=MONDAY_MORNING) == 0
    assert "Labelling file build not started" in capsys.readouterr().out
    write_clean(tmp_path, fake_rows())
    assert labelling.main(["--data-dir", str(tmp_path)], now=TUESDAY) == 0
    assert "200 stories" in capsys.readouterr().out
    assert labelling.main(["--data-dir", str(tmp_path)], now=TUESDAY) == 1  # refuses to overwrite
    assert "not overwriting" in capsys.readouterr().out


def test_guide_command(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "guide.md"
    monkeypatch.setattr(labelling, "GUIDE_FILE", target)
    monkeypatch.setattr(labelling, "write_guide", lambda: target.write_text("x", encoding="utf-8"))
    assert labelling.main(["--guide"]) == 0
    assert target.read_text(encoding="utf-8") == "x"


def test_committed_guide_matches_the_taxonomy() -> None:
    """docs/labelling_guide.md is generated; if the taxonomy changes, regenerate it."""
    committed = labelling.GUIDE_FILE.read_text(encoding="utf-8")
    assert committed == labelling.render_guide(TAX), (
        "docs/labelling_guide.md is out of date: run `uv run python -m intel.labelling --guide`"
    )


def test_guide_covers_every_type_tie_break_example_and_the_mule_flag() -> None:
    guide = labelling.render_guide(TAX)
    for t in TAX.types:
        assert f"`{t.id}`" in guide
    for tb in TAX.tie_breaks:
        for ex in tb.examples:
            assert f"**`{ex.label}`**" in guide
    assert "mule_recruitment (yes / no)" in guide
    assert "Regulation E" in guide
    assert "Pig butchering" in guide


def test_write_guide_writes_the_rendered_guide(tmp_path: Path) -> None:
    target = tmp_path / "guide.md"
    labelling.write_guide(target)
    assert target.read_text(encoding="utf-8") == labelling.render_guide(TAX)
