"""By-hand intake: registers files that are present, lists what is missing, never crashes."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from intel import by_hand
from intel.download import HAND_DIR
from scamsim.schedule_guard import CHICAGO

TUESDAY = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
REQUIRED = [f for f in by_hand.HAND_FILES if f.required]


def test_every_expected_file_has_a_safe_name_and_a_page_to_get_it_from() -> None:
    names = [f.name for f in by_hand.HAND_FILES]
    assert len(names) == len(set(names))
    for f in by_hand.HAND_FILES:
        assert " " not in f.name
        assert f.url.startswith("https://")
        assert f.source in {"ftc", "fincen"}


def test_nothing_saved_yet_lists_every_required_file(tmp_path: Path) -> None:
    s = by_hand.status(tmp_path, TUESDAY)
    assert s.registered == []
    assert len(s.missing) == len(REQUIRED)
    saved = json.loads((tmp_path / "clean" / "by_hand_status.json").read_text(encoding="utf-8"))
    assert saved["missing"][0]["from"].startswith("https://")


def test_saved_files_are_registered_with_by_hand_receipts(tmp_path: Path) -> None:
    release = REQUIRED[1]
    folder = tmp_path / HAND_DIR / release.source
    folder.mkdir(parents=True)
    (folder / release.name).write_bytes(b"%PDF-1.4 press release")
    optional = next(f for f in by_hand.HAND_FILES if not f.required)
    (tmp_path / HAND_DIR / optional.source / optional.name).write_bytes(b"%PDF-1.4 old data book")
    s = by_hand.status(tmp_path, TUESDAY)
    registered = {r["file"].rsplit("/", 1)[-1] for r in s.registered}
    assert registered == {release.name, optional.name}
    assert release.name not in {Path(m["save_as"]).name for m in s.missing}
    receipt = next((tmp_path / "raw" / "ftc").glob(f"*/{release.name}.source.json"))
    assert json.loads(receipt.read_text(encoding="utf-8"))["method"] == "by hand"


def test_command_line_reports_and_exits_cleanly(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert by_hand.main(["--data-dir", str(tmp_path)], now=TUESDAY) == 0
    out = capsys.readouterr().out
    assert "Still missing" in out
    for f in REQUIRED:
        folder = tmp_path / HAND_DIR / f.source
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f.name).write_bytes(f.name.encode())
    assert by_hand.main(["--data-dir", str(tmp_path)], now=TUESDAY) == 0
    out = capsys.readouterr().out
    assert "All by-hand files are in." in out
    assert out.count("Registered") == len(REQUIRED)


def test_the_2024_data_book_stands_in_for_a_missing_2025_one(tmp_path: Path) -> None:
    folder = tmp_path / HAND_DIR / "ftc"
    folder.mkdir(parents=True)
    (folder / "ftc_csn_data_book_2024.pdf").write_bytes(b"%PDF-1.4 2024 data book")
    s = by_hand.status(tmp_path, TUESDAY)
    assert "ftc_csn_data_book_2025.pdf" not in {Path(m["save_as"]).name for m in s.missing}
