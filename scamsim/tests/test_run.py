"""The command line: runs at a chosen size, prints totals, and respects the quiet windows."""

from __future__ import annotations

from datetime import datetime

import pytest

from scamsim.run import main
from scamsim.schedule_guard import CHICAGO

TUESDAY_MORNING = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
SATURDAY_2AM = datetime(2026, 12, 5, 2, 0, tzinfo=CHICAGO)


def test_runs_the_dev_size(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--size", "dev", "--months", "1", "--seed", "3"], now=TUESDAY_MORNING) == 0
    out = capsys.readouterr().out
    assert (
        "seed 3, plug-ins ['customers', 'businesses', 'outside', 'scammers', 'mules', 'fraudsters']"
        in out
    )
    assert "payments, $" in out  # the population makes payments from step 3
    assert "Payment rails against the Federal Reserve targets" in out
    assert "OUT " not in out
    assert "s per month" in out


def test_skips_politely_in_a_quiet_window(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--size", "full"], now=SATURDAY_2AM) == 0
    out = capsys.readouterr().out
    assert "scamsim run (full) not started" in out
    assert "month 0" not in out
