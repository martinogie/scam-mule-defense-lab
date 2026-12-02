"""Step 8: the 100-journey review file and its verdict sheet (never overwritten)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from scamsim.journeys import main
from scamsim.schedule_guard import CHICAGO

TUESDAY_MORNING = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)


def test_journeys_are_written_and_verdicts_are_never_overwritten(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out, review = tmp_path / "j.md", tmp_path / "review.csv"
    args = ["--size", "dev", "--months", "3", "--out", str(out), "--review", str(review)]
    assert main(args, now=TUESDAY_MORNING) == 0
    text = out.read_text("utf-8")
    assert "### N01: ordinary customer" in text
    assert "### S01: scam victim" in text
    assert "**(scam)**" in text
    assert "Realistic? yes / no" in text
    assert "calibrated simulation" in text
    rows = review.read_text("utf-8").splitlines()
    assert rows[0] == "journey,kind,realistic,notes"
    assert rows[1].startswith("N01,ordinary")
    review.write_text("journey,kind,realistic,notes\nN01,ordinary,yes,looks right\n", "utf-8")
    assert main(args, now=TUESDAY_MORNING) == 0
    assert "looks right" in review.read_text("utf-8")  # his verdicts survive a rerun
    assert "Wrote" in capsys.readouterr().out
