"""Reading the hand labels back: every bad cell listed, and only four columns committed."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest
from openpyxl import load_workbook

from intel import labelling, labels
from intel.tests.test_labelling import fake_rows, write_clean


def make_labelled(data_dir: Path, fill: dict[str, tuple[str, str, str]] | None = None) -> Path:
    """Build the real labelling file from fake stories, then fill it in like Martins did."""
    write_clean(data_dir, fake_rows())
    labelling.build(data_dir)
    path = data_dir / labelling.LABEL_DIR / f"{labelling.BATCH}.xlsx"
    wb = load_workbook(path)
    sheet = wb["label"]
    for row in range(2, sheet.max_row + 1):
        cid = str(sheet.cell(row=row, column=1).value)
        scam_type, mule, confidence = (fill or {}).get(
            cid, ("investment", "no", "sure" if row % 4 else "unsure")
        )
        sheet.cell(row=row, column=6, value=scam_type)
        sheet.cell(row=row, column=7, value=mule)
        sheet.cell(row=row, column=8, value=confidence)
        sheet.cell(row=row, column=9, value="a private note that must never be committed")
    wb.save(path)
    return path


def test_clean_labels_are_read_with_their_group_and_split(tmp_path: Path) -> None:
    make_labelled(tmp_path)
    read = labels.read_labels(tmp_path)
    assert len(read) == 200
    assert {lab.split for lab in read} == {"tuning", "test"}
    assert {lab.group for lab in read} == {"random", "balanced"}
    assert sum(lab.split == "tuning" for lab in read) == 50


def test_every_bad_cell_is_listed_by_complaint_id(tmp_path: Path) -> None:
    path = make_labelled(tmp_path)
    wb = load_workbook(path)
    sheet = wb["label"]
    ids = [str(sheet.cell(row=r, column=1).value) for r in (2, 3, 4)]
    sheet.cell(row=2, column=6, value="crypto")  # not a taxonomy id
    sheet.cell(row=3, column=7, value="maybe")  # not yes/no
    sheet.cell(row=4, column=8).value = None  # confidence left empty
    sheet.cell(row=5, column=1, value=ids[0])  # the same story twice
    wb.save(path)
    with pytest.raises(labels.LabelError) as caught:
        labels.read_labels(tmp_path)
    message = str(caught.value)
    assert f"{ids[0]}: scam_type 'crypto' is not a taxonomy id" in message
    assert f"{ids[1]}: mule_recruitment 'maybe' must be yes or no" in message
    assert f"{ids[2]}: confidence '' must be sure or unsure" in message
    assert f"{ids[0]}: appears twice" in message
    assert "missing from the spreadsheet" in message  # the story that row 5 replaced


def test_a_story_not_in_the_key_file_is_reported(tmp_path: Path) -> None:
    path = make_labelled(tmp_path)
    wb = load_workbook(path)
    wb["label"].cell(row=2, column=1, value="999999")
    wb.save(path)
    with pytest.raises(labels.LabelError, match="999999: not in the key file"):
        labels.read_labels(tmp_path)


def test_missing_columns_are_reported(tmp_path: Path) -> None:
    path = make_labelled(tmp_path)
    wb = load_workbook(path)
    wb["label"].cell(row=1, column=8, value="certainty")
    wb.save(path)
    with pytest.raises(labels.LabelError, match="missing columns"):
        labels.read_labels(tmp_path)


def test_committed_file_has_four_columns_and_no_story_text_or_notes(tmp_path: Path) -> None:
    make_labelled(tmp_path)
    out = tmp_path / "labels.csv"
    labels.write_committed(labels.read_labels(tmp_path), out)
    text = out.read_text(encoding="utf-8")
    rows = list(csv.DictReader(text.splitlines()))
    assert tuple(rows[0]) == labels.COMMITTED_COLUMNS
    assert len(rows) == 200
    assert [int(r["complaint_id"]) for r in rows] == sorted(int(r["complaint_id"]) for r in rows)
    assert "private note" not in text
    assert "Case" not in text  # no story text (the fake stories all contain "Case")


def test_command_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = make_labelled(tmp_path)
    out = tmp_path / "committed.csv"
    monkeypatch.setattr(labels, "COMMITTED_FILE", out)
    assert labels.main(["--data-dir", str(tmp_path)]) == 0
    assert "200 labels OK" in capsys.readouterr().out
    assert out.exists()  # written where the test pointed, not to the real file
    wb = load_workbook(path)
    wb["label"].cell(row=2, column=6, value="crypto")
    wb.save(path)
    assert labels.main(["--data-dir", str(tmp_path)]) == 1
    assert "is not a taxonomy id" in capsys.readouterr().out


def test_blank_rows_at_the_end_of_the_sheet_are_ignored(tmp_path: Path) -> None:
    """Excel often keeps empty rows below the data; they are not labels."""
    path = make_labelled(tmp_path)
    wb = load_workbook(path)
    wb["label"].append([None] * 10)
    wb.save(path)
    assert len(labels.read_labels(tmp_path)) == 200
