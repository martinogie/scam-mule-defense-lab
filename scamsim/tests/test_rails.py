"""Rails: running days, Federal Reserve holidays, speeds and recall rules."""

from __future__ import annotations

from datetime import date

import pytest

from scamsim.events import Rail
from scamsim.rails import RULES, fed_holidays, is_business_day, next_business_day, runs_on


def test_every_rail_has_rules() -> None:
    assert set(RULES) == set(Rail)
    for rail, rules in RULES.items():
        assert rules.rail == rail
        assert rules.recall


def test_instant_rails_are_fast_and_final_cards_are_not() -> None:
    for rail in (Rail.RTP, Rail.FEDNOW, Rail.P2P, Rail.WIRE):
        assert RULES[rail].irrevocable
    for rail in (Rail.CARD, Rail.CREDIT_CARD, Rail.ACH, Rail.CHECK):
        assert not RULES[rail].irrevocable
    assert RULES[Rail.RTP].funds_available_after < RULES[Rail.P2P].funds_available_after
    assert RULES[Rail.P2P].funds_available_after < RULES[Rail.ACH].funds_available_after


@pytest.mark.parametrize(
    ("day", "holiday"),
    [
        (date(2025, 1, 1), True),  # New Year's Day
        (date(2025, 1, 20), True),  # MLK Day, 3rd Monday
        (date(2025, 5, 26), True),  # Memorial Day, last Monday
        (date(2025, 6, 19), True),  # Juneteenth
        (date(2025, 11, 27), True),  # Thanksgiving, 4th Thursday
        (date(2026, 7, 3), False),  # 4 July 2026 is a Saturday: the Fed doesn't move it
        (date(2027, 7, 5), True),  # 4 July 2027 is a Sunday: observed Monday
        (date(2026, 10, 12), True),  # Columbus Day
        (date(2025, 12, 24), False),
    ],
)
def test_fed_holidays(day: date, holiday: bool) -> None:
    assert (day in fed_holidays(day.year)) is holiday


def test_business_days_and_rails_that_wait_for_them() -> None:
    saturday, holiday, tuesday = date(2025, 1, 4), date(2025, 1, 20), date(2025, 1, 21)
    assert not is_business_day(saturday)
    assert not is_business_day(holiday)
    assert is_business_day(tuesday)
    assert next_business_day(date(2025, 1, 18)) == tuesday  # Sat -> past Sun and MLK Day
    assert not runs_on(Rail.ACH, saturday)
    assert not runs_on(Rail.WIRE, holiday)
    assert runs_on(Rail.RTP, saturday)
    assert runs_on(Rail.CARD, holiday)
