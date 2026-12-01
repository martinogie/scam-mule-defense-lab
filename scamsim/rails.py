"""Payment rails: how fast each moves money, when it runs, and whether a payment can be pulled back.

These rules matter for scams. A scammer wants money that arrives at once and can't be recalled
(instant payments, P2P, wires); a card payment can be disputed for weeks, so it is a poor tool for
them. The mule simulation (step 5) uses `funds_available_after` to know when money can be moved on,
and the refund-rules simulator (Phase 4) uses `recall`.

Summarised at the level of public guidance, as of November 2026; not legal advice. Sources:
Regulation E (debit cards and electronic transfers), Regulation Z (credit cards), Nacha operating
rules (ACH), the Federal Reserve's FedNow and The Clearing House's RTP (instant, final payments),
and the Federal Reserve holiday schedule.

ACH, wires and checks only move on **business days**: not weekends, not Federal Reserve holidays.
Cards, P2P apps and instant payments run every day, at any hour.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache

from scamsim.events import Rail

HOUR = 3600


@dataclass(frozen=True)
class RailRules:
    rail: Rail
    business_days_only: bool
    funds_available_after: int  # seconds until the receiver can use the money (typical)
    irrevocable: bool  # once sent, the sender's bank can't pull it back on its own
    recall: str  # plain-language summary of how a payment can be disputed or returned


RULES: dict[Rail, RailRules] = {
    Rail.CARD: RailRules(
        Rail.CARD,
        False,
        24 * HOUR,
        False,
        "Debit card: an unauthorised payment can be disputed (Regulation E); the merchant is paid "
        "after settlement, usually the next day.",
    ),
    Rail.CREDIT_CARD: RailRules(
        Rail.CREDIT_CARD,
        False,
        24 * HOUR,
        False,
        "Credit card: billing errors and unauthorised charges can be disputed within 60 days of "
        "the statement (Regulation Z); chargebacks reverse the payment.",
    ),
    Rail.ACH: RailRules(
        Rail.ACH,
        True,
        24 * HOUR,
        False,
        "ACH: a consumer can have an unauthorised debit returned within 60 days of the statement "
        "(Nacha); a credit the customer sent can only come back if the receiving bank agrees.",
    ),
    Rail.WIRE: RailRules(
        Rail.WIRE,
        True,
        1 * HOUR,
        True,
        "Wire: final once sent; the sender's bank can only ask the receiving bank to return it.",
    ),
    Rail.P2P: RailRules(
        Rail.P2P,
        False,
        5 * 60,
        True,
        "P2P app (e.g. Zelle): money arrives in minutes and can't be cancelled once the receiver "
        "is enrolled; refunds for scams are voluntary.",
    ),
    Rail.RTP: RailRules(
        Rail.RTP,
        False,
        10,
        True,
        "RTP (The Clearing House): instant and final, 24/7; the sender can only send a request "
        "for return.",
    ),
    Rail.FEDNOW: RailRules(
        Rail.FEDNOW,
        False,
        10,
        True,
        "FedNow: instant and final, 24/7; the sender can only send a request for return.",
    ),
    Rail.CHECK: RailRules(
        Rail.CHECK,
        True,
        2 * 24 * HOUR,
        False,
        "Check: the payer can stop payment before it clears, usually within two business days; "
        "it can also bounce.",
    ),
}


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """The n-th `weekday` (Monday = 0) of a month; n = -1 for the last one."""
    if n > 0:
        first = date(year, month, 1)
        return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    last = date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


@cache
def fed_holidays(year: int) -> frozenset[date]:
    """Federal Reserve holidays. A holiday on Sunday moves to Monday; the Fed doesn't move a
    Saturday holiday, it simply stays open on the Friday before."""
    fixed = [
        date(year, 1, 1),
        date(year, 6, 19),
        date(year, 7, 4),
        date(year, 11, 11),
        date(year, 12, 25),
    ]
    moved = [d + timedelta(days=1) if d.weekday() == 6 else d for d in fixed]
    moved = [d for d in moved if d.weekday() != 5]
    floating = [
        _nth_weekday(year, 1, 0, 3),  # Martin Luther King Jr. Day
        _nth_weekday(year, 2, 0, 3),  # Washington's Birthday
        _nth_weekday(year, 5, 0, -1),  # Memorial Day
        _nth_weekday(year, 9, 0, 1),  # Labor Day
        _nth_weekday(year, 10, 0, 2),  # Columbus Day
        _nth_weekday(year, 11, 3, 4),  # Thanksgiving
    ]
    return frozenset(moved + floating)


def is_business_day(d: date) -> bool:
    return d.weekday() < 5 and d not in fed_holidays(d.year)


def next_business_day(d: date) -> date:
    """`d` itself if it's a business day, otherwise the next one."""
    while not is_business_day(d):
        d += timedelta(days=1)
    return d


def runs_on(rail: Rail, d: date) -> bool:
    return not RULES[rail].business_days_only or is_business_day(d)
