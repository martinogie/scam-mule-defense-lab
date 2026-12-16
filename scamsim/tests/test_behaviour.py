"""Everyday behaviour: paydays, business days, the Federal Reserve rail mix, house deposits."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import Any

import numpy as np
import pytest

from scamsim.agents.population import BusinessesPlugin, CustomersPlugin, OutsidePlugin
from scamsim.behaviour import (
    due_days_covered,
    is_biweekly_payday,
    is_monthly_payday,
    is_semimonthly_payday,
    social_security_day,
)
from scamsim.config import load_config
from scamsim.engine import MemorySink, Simulation, TeeSink
from scamsim.events import EventBatch, EventType, Rail
from scamsim.metrics import RailSink, rail_checks, rail_figures
from scamsim.plugins import PluginError
from scamsim.rails import is_business_day
from scamsim.world import AccountKind

DEV_MONTH = replace(load_config("dev"), months=1)


@pytest.fixture(scope="module")
def month() -> dict[str, Any]:
    """The dev size (10,000 customers) for January 2025, kept in memory."""
    plugins = {p.name: p for p in (CustomersPlugin(), BusinessesPlugin(), OutsidePlugin())}
    memory, rails = MemorySink(), RailSink()
    world = Simulation(DEV_MONTH, list(plugins.values())).run(TeeSink(memory, rails))
    return {"world": world, "days": memory.days, "rails": rails, "plugins": plugins}


# --- Calendar helpers ----------------------------------------------------------------------------


def test_paydays() -> None:
    fridays = [date(2025, 1, 3), date(2025, 1, 10), date(2025, 1, 17), date(2025, 1, 24)]
    assert [is_biweekly_payday(f, 0) for f in fridays] == [True, False, True, False]
    assert [is_biweekly_payday(f, 1) for f in fridays] == [False, True, False, True]
    # Christmas 2026 is a Friday holiday: that cycle is paid on Thursday the 24th.
    on_cycle = 0 if is_biweekly_payday(date(2026, 12, 11), 0) else 1
    assert is_biweekly_payday(date(2026, 12, 24), on_cycle)
    assert not is_biweekly_payday(date(2026, 12, 25), on_cycle)
    assert is_semimonthly_payday(date(2025, 3, 14))  # 15 March 2025 is a Saturday
    assert is_semimonthly_payday(date(2025, 3, 31))
    assert is_monthly_payday(date(2025, 5, 30))  # 31 May 2025 is a Saturday
    assert not is_monthly_payday(date(2025, 5, 29))


def test_social_security_wednesdays() -> None:
    assert social_security_day(date(2025, 1, 8), 2)
    assert social_security_day(date(2025, 1, 15), 3)
    assert social_security_day(date(2025, 1, 22), 4)
    assert not social_security_day(date(2025, 1, 22), 2)


def test_payments_due_at_the_weekend_land_on_monday() -> None:
    assert sorted(due_days_covered(date(2025, 1, 6))) == [4, 5, 6]  # Monday covers Sat and Sun
    assert due_days_covered(date(2025, 1, 4)) == []  # nothing posts on a Saturday
    assert sorted(due_days_covered(date(2025, 1, 21))) == [18, 19, 20, 21]  # after MLK Day
    assert due_days_covered(date(2025, 1, 31)) == []  # days 29-31 are never due days


# --- The simulated month -------------------------------------------------------------------------


def test_the_dev_month_matches_every_federal_reserve_rail_target(month: dict[str, Any]) -> None:
    checks = rail_checks(month["rails"])
    assert len(checks) == 11
    assert all(c.ok for c in checks), [(c.name, round(c.observed, 3)) for c in checks if not c.ok]


def test_ach_wires_and_checks_only_move_on_business_days(month: dict[str, Any]) -> None:
    for d in month["days"]:
        if not is_business_day(d.date):
            e = d.events
            paid = e.event_type == EventType.PAYMENT
            assert not np.isin(e.rail[paid], [Rail.ACH, Rail.WIRE, Rail.CHECK]).any(), d.date


def test_card_spending_is_mostly_local_and_peaks_in_the_daytime(month: dict[str, Any]) -> None:
    outside = month["plugins"]["outside"].table
    people = month["plugins"]["customers"].table
    merchant_metro = dict(
        zip(
            outside.ids[AccountKind.MERCHANT].tolist(),
            outside.metro[AccountKind.MERCHANT].tolist(),
            strict=True,
        )
    )
    e = EventBatch.concat([d.events for d in month["days"][:7]])
    card = (e.event_type == EventType.PAYMENT) & np.isin(e.rail, [Rail.CARD, Rail.CREDIT_CARD])
    to_shop = card & np.isin(e.counterparty_id, outside.ids[AccountKind.MERCHANT])
    home = month["plugins"]["customers"].behaviour.shop_metro[
        e.account_id[to_shop] - people.account[0]
    ]
    shop = np.array([merchant_metro[int(a)] for a in e.counterparty_id[to_shop]])
    assert np.mean(home == shop) > 0.7
    hours = (e.ts[card] % 86_400) // 3600
    assert np.mean((hours >= 9) & (hours < 21)) > 0.75


def test_salaries_pensions_and_payroll_arrive(month: dict[str, Any]) -> None:
    e = EventBatch.concat([d.events for d in month["days"]])
    world = month["world"]
    pay = e.event_type == EventType.PAYMENT
    payer_kind = world.accounts.kind(e.account_id[pay])
    payee_kind = world.accounts.kind(e.counterparty_id[pay])
    salaries = (payer_kind == AccountKind.EMPLOYER) & (payee_kind == AccountKind.CUSTOMER)
    pensions = payer_kind == AccountKind.GOVERNMENT
    payroll = (payer_kind == AccountKind.BUSINESS) & (e.rail[pay] == Rail.ACH)
    assert salaries.sum() > 5_000
    assert pensions.sum() > 1_500
    assert payroll.sum() > 1_000
    # Customers on a local business's payroll get no outside salary as well.
    staff_here = set(month["plugins"]["businesses"].table.staff_id.tolist())
    paid_by_employer = set(e.counterparty_id[pay][salaries].tolist())
    assert not staff_here & paid_by_employer


def test_house_deposits_are_large_first_time_wires(month: dict[str, Any]) -> None:
    e = EventBatch.concat([d.events for d in month["days"]])
    wires = np.flatnonzero((e.event_type == EventType.PAYMENT) & (e.rail == Rail.WIRE))
    house = [
        k
        for k in wires
        if month["world"].accounts.kind(e.account_id[k : k + 1])[0] == AccountKind.CUSTOMER
    ]
    assert house, "a dev month should see a few house deposits"
    new_payee = {
        (int(a), int(b))
        for a, b, t in zip(e.account_id, e.counterparty_id, e.event_type, strict=True)
        if t == EventType.NEW_PAYEE
    }
    # Customers wire only to someone they added as a new payee (house deposits, and since the
    # Phase 2 correction some large first payments to trades, sellers and firms), never small sums.
    for k in house:
        assert (int(e.account_id[k]), int(e.counterparty_id[k])) in new_payee
        assert e.amount_cents[k] >= 50_000  # $500 or more
    assert max(int(e.amount_cents[k]) for k in house) > 500_000  # some over $5,000


def test_figures_are_nan_with_no_payments() -> None:
    figures = rail_figures(RailSink())
    assert all(np.isnan(v) for v in figures.values())


def test_the_customers_plug_in_needs_the_outside_plug_in() -> None:
    with pytest.raises(PluginError, match="needs the outside plug-in"):
        Simulation(replace(DEV_MONTH, customers=200), [CustomersPlugin()]).run(MemorySink(), days=1)


def test_businesses_without_customers_still_run() -> None:
    sink = MemorySink()
    config = replace(DEV_MONTH, businesses=20)
    Simulation(config, [BusinessesPlugin(), OutsidePlugin()]).run(sink, days=3)
    assert sum(len(d.events) for d in sink.days) > 0


# --- New-payee timing: no shortcut between scams and genuine first payments ----------------------


def test_genuine_first_payments_follow_new_payees_over_minutes_hours_and_days(
    month: dict[str, Any],
) -> None:
    added: dict[tuple[int, int], int] = {}
    gaps = []
    for d in month["days"]:
        e = d.events
        for k in np.flatnonzero(e.event_type == EventType.NEW_PAYEE):
            added[(int(e.account_id[k]), int(e.counterparty_id[k]))] = int(e.ts[k])
        payers = {a for a, _ in added}
        # Instant rails only: ACH, wires and checks wait for business hours (Phase 2 correction).
        instant = np.isin(e.rail, [Rail.P2P, Rail.RTP, Rail.FEDNOW])
        for k in np.flatnonzero(
            (e.event_type == EventType.PAYMENT) & instant & np.isin(e.account_id, list(payers))
        ):
            t0 = added.pop((int(e.account_id[k]), int(e.counterparty_id[k])), None)
            if t0 is not None:
                gaps.append(int(e.ts[k]) - t0)
    g = np.array(gaps)
    assert len(g) > 2_000
    # Most pay straight away: new payees (55% within 30 min) plus payees set up on the spot at
    # first use (timing fix, 11 Dec 2026: always minutes before).
    assert 0.55 < np.mean(g < 30 * 60) < 0.85
    assert np.mean(g >= 2 * 3600) > 0.2  # but many pay hours or days later
    assert np.mean(g >= 86_400) > 0.08
    assert g.min() >= 0


def test_gap_bands_are_drawn_as_set() -> None:
    from scamsim.behaviour import GENUINE_PAYEE_GAPS, draw_gaps
    from scamsim.randomness import stream

    g = draw_gaps(stream(1, "gaps"), 100_000, GENUINE_PAYEE_GAPS)
    assert np.mean(g < 15 * 60) == pytest.approx(0.45, abs=0.01)
    assert np.mean(g >= 7 * 86_400) == pytest.approx(0.11, abs=0.01)  # a week or more ahead
    assert g.min() >= 60
    assert g.max() <= 30 * 86_400


def test_payments_still_owed_skip_customers_who_have_left() -> None:
    # An organiser may close their account while friends are still paying in (found in step 6).
    from types import SimpleNamespace

    from scamsim.behaviour import CustomerBehaviour

    fake = SimpleNamespace(base=100, c=[0, 0, 0])
    accounts = np.array([50, 100, 101, 102, 900], dtype=np.int64)
    open_now = np.array([True, False, True])
    ok = CustomerBehaviour._still_here(fake, accounts, open_now)  # type: ignore[arg-type]
    assert ok.tolist() == [True, True, False, True, True]
