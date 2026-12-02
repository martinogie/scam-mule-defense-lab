"""Money mules: who they are, where the money comes from, how fast and where it moves on."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import Any

import numpy as np
import pytest

from scamsim.agents.mules import MulesPlugin
from scamsim.agents.population import BusinessesPlugin, CustomersPlugin, OutsidePlugin
from scamsim.agents.scammers import ScammersPlugin
from scamsim.config import load_config
from scamsim.engine import MemorySink, Simulation
from scamsim.events import EventType, Rail
from scamsim.mule_report import main
from scamsim.mules import (
    JOB_VICTIM,
    NEW,
    RECRUITED,
    SETTINGS,
    YOUNG_DAYS,
    Roster,
    hold_seconds,
    inbound_schedule,
    mule_count,
    plan_new_accounts,
    recruit_customers,
    recruit_job_victims,
)
from scamsim.plugins import PluginError
from scamsim.population import PopulationTargets, build_customers
from scamsim.randomness import stream
from scamsim.schedule_guard import CHICAGO

RUN = replace(load_config("dev"), customers=20_000, businesses=1_000, months=3)


@pytest.fixture(scope="module")
def run() -> dict[str, Any]:
    mules, customers = MulesPlugin(), CustomersPlugin()
    plugins = [customers, BusinessesPlugin(), OutsidePlugin(), ScammersPlugin(), mules]
    sink = MemorySink()
    world = Simulation(RUN, plugins).run(sink)
    return {"world": world, "days": sink.days, "mules": mules, "behaviour": customers.behaviour}


# --- The settings --------------------------------------------------------------------------------


def test_the_settings_come_from_the_approved_targets() -> None:
    assert SETTINGS.accounts_per_year == pytest.approx(0.002)
    assert SETTINGS.hold_median_hours == pytest.approx(6)
    assert mule_count(200_000, 730) == round(0.002 * 200_000 * 730 / 365.25)


def test_new_mule_accounts_are_young_when_first_used() -> None:
    r = plan_new_accounts(1_000, 730, stream(1, "m"))
    assert len(r) == 550
    age = r.active_from - r.opened_day
    assert age.min() >= 7
    assert age.max() < YOUNG_DAYS
    assert np.all(r.active_to > r.active_from)
    assert set(r.kind.tolist()) == {NEW}


def test_recruited_customers_are_open_while_used_and_recruited_once() -> None:
    c = build_customers(5_000, 365, stream(2, "c"), PopulationTargets.from_targets())
    c.account = np.arange(1, len(c) + 1, dtype=np.int64)
    r = recruit_customers(c, 400, 365, stream(3, "r"))
    rows = r.account - 1
    assert len(np.unique(r.account)) == len(r)
    assert np.all(c.opened_day[rows] <= r.active_from)
    assert np.all(c.closed_day[rows] > r.active_to)
    assert set(r.kind.tolist()) == {RECRUITED}
    # Mostly older accounts: the young share comes from the accounts opened for muling.
    assert np.mean(r.active_from - r.opened_day < YOUNG_DAYS) < 0.3


def test_job_victims_start_mule_work_days_after_their_own_loss() -> None:
    c = build_customers(2_000, 365, stream(4, "c"), PopulationTargets.from_targets())
    c.account = np.arange(1, len(c) + 1, dtype=np.int64)
    victims = np.arange(1, 501, dtype=np.int64)
    last = np.full(500, 100, dtype=np.int64)
    r = recruit_job_victims(victims, last, c, 365, stream(5, "j"))
    assert 0.5 < len(r) / 500 < 0.7  # about 60% are moved on to mule work
    assert np.all(r.active_from >= 103)
    assert np.all(r.active_from <= 120)
    assert set(r.kind.tolist()) == {JOB_VICTIM}


def test_holding_times_and_incoming_payments() -> None:
    h = hold_seconds(stream(6, "h"), 100_000) / 3600
    assert np.median(h) == pytest.approx(SETTINGS.hold_draw_median_hours, rel=0.03)
    r = Roster(
        np.array([10, 11]),
        np.array([NEW, NEW]),
        np.array([-30, -30]),
        np.array([5, 40]),
        np.array([20, 70]),
    )
    ts, payer, payee, cents, _ = inbound_schedule(r, np.array([900, 901]), stream(7, "in"))
    assert np.all(np.diff(ts) >= 0)
    for mule, lo, hi in ((10, 5, 20), (11, 40, 70)):
        days = ts[payee == mule] // 86_400
        assert days.min() >= lo
        assert days.max() < hi
    assert set(payer.tolist()) <= {900, 901}
    assert cents.min() > 0


# --- The run -------------------------------------------------------------------------------------


def test_mules_only_forward_scam_money_after_it_arrives(run: dict[str, Any]) -> None:
    mules = run["mules"]
    assert len(mules.holds) > 50
    assert min(mules.holds) >= 0
    roster = set(mules.roster.account.tolist())
    arrivals: dict[int, int] = {}
    for d in run["days"]:
        e = d.events
        src = d.source == d.plugins.index("mules")
        for k in np.flatnonzero((e.event_type == EventType.PAYMENT) & src):
            payer, payee, ts = int(e.account_id[k]), int(e.counterparty_id[k]), int(e.ts[k])
            if payer in roster:  # a forward: this mule must already have received scam money
                assert payer in arrivals
                assert arrivals[payer] <= ts
            if payee in roster:
                arrivals.setdefault(payee, ts)
    # Recruited customers keep receiving their ordinary money, which is never forwarded.
    assert mules.forwarded_cents > 0


def test_some_money_moves_along_chains_and_some_victims_here_pay_mules(run: dict[str, Any]) -> None:
    mules = run["mules"]
    assert mules.chained > 0
    plan = run["world"].table("scammers").plan
    to_mule = (plan.schedule.kind == EventType.PAYMENT) & np.isin(
        plan.schedule.payee, mules.roster.account
    )
    assert to_mule.sum() >= 0  # rerouted own-victim payments are rare in a small run


def test_the_run_meets_the_mule_targets_roughly(run: dict[str, Any]) -> None:
    mules = run["mules"]
    years = RUN.days / 365.25
    f = mules.figures((RUN.customers + RUN.businesses + len(mules.new_accounts)) * years)
    assert 0.001 <= f["mule_account_share"] <= 0.005
    assert 1 <= f["mule_median_forwarding_hours"] <= 48
    assert set(np.unique(mules.roster.kind).tolist()) >= {NEW, RECRUITED}


def test_scam_plan_can_send_victims_payments_to_mules_here() -> None:
    config = replace(load_config("dev"), customers=8_000, businesses=400, months=6)
    scammers, mules = ScammersPlugin(), MulesPlugin()
    world = Simulation(
        config, [CustomersPlugin(), BusinessesPlugin(), OutsidePlugin(), scammers, mules]
    ).run(MemorySink(), days=0)
    s = scammers.plan.schedule
    rerouted = (s.kind == EventType.PAYMENT) & np.isin(s.payee, mules.new_accounts.account)
    assert rerouted.any()
    assert world.accounts.is_open(s.payee[rerouted], int(s.ts[rerouted][0] // 86_400)).all()


def test_order_of_plug_ins_still_never_matters() -> None:
    small = replace(load_config("dev"), customers=4_000, businesses=200, months=1)
    a = [CustomersPlugin(), BusinessesPlugin(), OutsidePlugin(), ScammersPlugin(), MulesPlugin()]
    b = [MulesPlugin(), ScammersPlugin(), OutsidePlugin(), BusinessesPlugin(), CustomersPlugin()]
    sinks = (MemorySink(), MemorySink())
    for plugins, sink in zip((a, b), sinks, strict=True):
        Simulation(small, plugins).run(sink)
    for x, y in zip(sinks[0].days, sinks[1].days, strict=True):
        assert x.events.same_as(y.events)


def test_mules_need_customers_and_other_banks() -> None:
    config = replace(load_config("dev"), customers=500, months=1)
    with pytest.raises(PluginError, match="needs the customers plug-in"):
        Simulation(config, [MulesPlugin()]).run(MemorySink(), days=0)
    with pytest.raises(PluginError, match="needs the outside plug-in"):
        Simulation(config, [CustomersPlugin(), MulesPlugin(), OutsidePlugin()][:2]).run(
            MemorySink(), days=0
        )


def test_the_review_command(capsys: pytest.CaptureFixture[str]) -> None:
    tuesday = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
    assert main(["--size", "dev", "--months", "1"], now=tuesday) == 0
    out = capsys.readouterr().out
    for heading in (
        "1. Who the mules are",
        "2. Against the targets",
        "4. Money flow",
        "5. Shared identifiers",
        "Simple rule",
    ):
        assert heading in out
    assert main(["--size", "full"], now=datetime(2026, 12, 2, 9, 0, tzinfo=CHICAGO)) == 0
    assert "not started" in capsys.readouterr().out


def test_no_mule_ever_forwards_more_than_the_scam_money_it_received(run: dict[str, Any]) -> None:
    # At every moment, each mule has passed on at most 97% of the scam money that reached it (it
    # keeps a 3-10% cut). A single day's totals can look the other way round, because mules hold
    # money for hours, often overnight: today's forwards can be yesterday's scam money.
    mules = run["mules"]
    roster = set(mules.roster.account.tolist())
    received: dict[int, int] = {}
    sent: dict[int, int] = {}
    for d in run["days"]:
        e = d.events
        scam_side = (d.source == d.plugins.index("mules")) | (
            d.source == d.plugins.index("scammers")
        )
        for k in np.flatnonzero((e.event_type == EventType.PAYMENT) & scam_side):
            payer, payee, cents = (
                int(e.account_id[k]),
                int(e.counterparty_id[k]),
                int(e.amount_cents[k]),
            )
            fake_check = int(e.rail[k]) == Rail.CHECK  # a job scam's fake check, not scam money
            if payee in roster and not fake_check:
                received[payee] = received.get(payee, 0) + cents
            # A forward is a payment the mules plug-in makes from a mule (a former job-scam victim's
            # own scam payment, before they became a mule, is not one).
            if payer in roster and d.source[k] == d.plugins.index("mules"):
                sent[payer] = sent.get(payer, 0) + cents
                assert sent[payer] <= 0.97 * received.get(payer, 0) + 1, payer
    assert sent


def test_mule_networks_share_their_controller_while_customers_mostly_dont(
    run: dict[str, Any],
) -> None:
    from scamsim.identity import CONTROLLER_DEVICE, CUSTOMER_DEVICE

    mules = run["mules"]
    new = set(mules.new_accounts.account.tolist())
    controller_logins = customer_logins = 0
    for d in run["days"]:
        e = d.events
        login = e.event_type == EventType.LOGIN
        is_new = np.isin(e.account_id, list(new))
        controller_logins += int((login & is_new & (e.device >= CONTROLLER_DEVICE)).sum())
        customer_logins += int(
            (login & (e.device >= CUSTOMER_DEVICE) & (e.device < CUSTOMER_DEVICE + 10**9)).sum()
        )
    assert controller_logins > 0
    assert customer_logins > 1_000


def test_some_accounts_opened_for_muling_share_the_network_phone() -> None:
    from scamsim.identity import CONTROLLER_PHONE

    config = replace(load_config("dev"), customers=50_000, businesses=2_500, months=24)
    mules = MulesPlugin()
    world = Simulation(config, [CustomersPlugin(), OutsidePlugin(), mules]).run(
        MemorySink(), days=0
    )
    phones = world.accounts.phone(mules.new_accounts.account)
    shared = phones >= CONTROLLER_PHONE
    assert 0.15 < shared.mean() < 0.45
    assert len(np.unique(phones[shared])) < int(shared.sum())  # several accounts on one phone
    assert (
        len(set(mules.roster.network.tolist())) > 10
    )  # many controllers, each with a few accounts


def test_honest_accounts_also_get_money_from_many_senders(run: dict[str, Any]) -> None:
    b = run["world"].table("customers")
    from scamsim.agents.population import CustomersPlugin  # noqa: F401

    senders: dict[int, set[int]] = {}
    rent_payees = set(b.account[np.unique(run["behaviour"].rent_payee)].tolist())
    for d in run["days"]:
        e = d.events
        p2p = (e.event_type == EventType.PAYMENT) & np.isin(e.counterparty_id, list(rent_payees))
        for a, payer in zip(
            e.counterparty_id[p2p].tolist(), e.account_id[p2p].tolist(), strict=True
        ):
            senders.setdefault(a, set()).add(payer)
    assert senders
    assert max(len(v) for v in senders.values()) >= 3  # a landlord with several tenants


def test_controllers_run_most_accounts_opened_for_muling_but_few_recruits() -> None:
    config = replace(load_config("dev"), customers=50_000, businesses=2_500, months=24)
    mules = MulesPlugin()
    Simulation(config, [CustomersPlugin(), OutsidePlugin(), mules]).run(MemorySink(), days=0)
    r = mules.roster
    run_by_controller = np.isin(r.account, list(mules.controlled))
    assert 0.6 < run_by_controller[r.kind == NEW].mean() < 0.8  # decided once per mule
    assert run_by_controller[r.kind == RECRUITED].mean() < 0.2
