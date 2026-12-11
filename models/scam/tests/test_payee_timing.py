"""The new-payee timing check (8 Dec 2026): gap bins and the report's layout."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from models.scam.payee_timing import GAPS, Counts, gap_bin, report

MIN, HOUR, DAY = 60, 3_600, 86_400


def test_gap_bins() -> None:
    secs = np.array([-1, 0, 14 * MIN, 15 * MIN, 2 * HOUR, 2 * DAY, 30 * DAY], dtype=np.float64)
    assert gap_bin(secs).tolist() == [0, 1, 1, 2, 3, 4, 5]
    assert len(GAPS) == 6


def test_report_has_every_section() -> None:
    every, first = Counts(), Counts()
    t = {
        "payee_new_24h": np.array([1.0, 0.0, 1.0]),
        "secs_since_payee_added": np.array([60.0, 3 * DAY, -1.0]),
    }
    rows = np.array([True, True, False])
    for c in (every, first):
        c.add("genuine (personal customers)", rows, t)
        c.add("scam victims", np.array([False, False, True]), t)
    first.add("genuine: biller", rows, t)
    first.add("scam: investment", np.array([True, False, False]), t)
    first.add("scam: romance", np.zeros(3, dtype=bool), t)  # empty groups are skipped
    text = report(every, first, Path("data/features/x"))
    assert "| genuine (personal customers) | 2 | 50% |" in text
    assert "| genuine: biller | 2 | 0% | 50% | 0% | 0% | 50% | 0% | 50% |" in text
    assert "scam: romance" not in text
    for heading in ("## 1.", "## 2.", "by payee", "by scam type"):
        assert heading in text
