"""Phase 4 step 3: the warning experiment's power calculation."""

from __future__ import annotations

import math

import pytest

from models.policy.power import (
    main,
    months_needed,
    n_per_arm,
    power_at,
    smallest_detectable,
    table,
)


def test_the_blueprint_figure_of_about_275_per_arm_is_reproduced() -> None:
    assert n_per_arm(0.18, 0.28, alpha=0.05, power=0.80) == 277


def test_two_comparisons_need_more_cases() -> None:
    assert n_per_arm(0.18, 0.28, alpha=0.025, power=0.80) == 336
    assert n_per_arm(0.18, 0.28, alpha=0.025, power=0.90) > 336


def test_power_at_the_planned_size_is_about_80_percent() -> None:
    n = n_per_arm(0.18, 0.28, 0.025, 0.80)
    assert 0.80 <= power_at(n, 0.18, 0.28, 0.025) < 0.81
    assert power_at(n - 40, 0.18, 0.28, 0.025) < 0.80


def test_smallest_detectable_effect_shrinks_with_more_cases() -> None:
    assert smallest_detectable(336, 0.18, 0.025) == pytest.approx(0.28, abs=0.002)
    assert smallest_detectable(1_000, 0.18, 0.025) < 0.25
    assert math.isnan(smallest_detectable(2, 0.18, 0.025))


def test_months_include_a_safety_margin() -> None:
    assert months_needed(336, 17) == 23  # 336 x 1.15 / 17 = 22.7
    assert months_needed(336, 17, margin=0) == 20
    with pytest.raises(ValueError, match="positive"):
        months_needed(336, 0)


def test_bad_proportions_are_refused() -> None:
    with pytest.raises(ValueError, match="different"):
        n_per_arm(0.2, 0.2)
    with pytest.raises(ValueError, match="between"):
        n_per_arm(0.0, 0.3)


def test_the_table_and_command_line(capsys: pytest.CaptureFixture[str]) -> None:
    rows = table(17)
    assert len(rows) == 6
    assert "| 336 | 23 |" in rows[2]
    assert main(["--cases-per-arm-per-month", "17"]) == 0
    assert "336 cases per arm" in capsys.readouterr().out
