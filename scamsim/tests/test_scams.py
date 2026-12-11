"""Scams: settings meet the FBI IC3 and FTC targets; every planned case follows the rules."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timedelta
from typing import Any

import numpy as np
import pytest

from scamsim.agents.population import BusinessesPlugin, CustomersPlugin, OutsidePlugin
from scamsim.agents.scammers import ScammersPlugin
from scamsim.calibration import load_targets
from scamsim.config import load_config
from scamsim.engine import MemorySink, Simulation
from scamsim.events import EventType, Rail
from scamsim.plugins import PluginError
from scamsim.population import PopulationTargets
from scamsim.rails import RULES, is_business_day
from scamsim.randomness import stream
from scamsim.scam_plan import paid_cents
from scamsim.scam_report import OverlapSink, journey, main, run_cases
from scamsim.scams import IC3_TYPES, TYPE_IDS, TYPES, figures, sample_cases
from scamsim.schedule_guard import CHICAGO

TARGETS = load_targets()
BANDS = np.array(PopulationTargets.from_targets().age_shares)
# Big enough to see every scam type many times over a year, small enough to stay quick.
YEAR = replace(load_config("dev"), customers=40_000, businesses=2_000, months=12)


@pytest.fixture(scope="module")
def settings() -> dict[str, float]:
    return figures(sample_cases(300_000, BANDS, stream(5, "scam-test")))


@pytest.fixture(scope="module")
def year() -> dict[str, Any]:
    people, firms, scammers = CustomersPlugin(), BusinessesPlugin(), ScammersPlugin()
    world = Simulation(YEAR, [people, firms, OutsidePlugin(), scammers]).run(MemorySink(), days=0)
    return {"world": world, "people": people.table, "firms": firms.table, "plan": scammers.plan}


# --- The settings against the targets ------------------------------------------------------------


def test_the_settings_meet_every_scam_target(settings: dict[str, float]) -> None:
    targeted = {k: v for k, v in settings.items() if k.startswith(("ic3_", "ftc_"))}
    assert len(targeted) == 28  # plus the bank ranking, checked below
    out = {k: round(v, 4) for k, v in targeted.items() if not TARGETS.get(k).tolerance.contains(v)}  # type: ignore[union-attr]
    assert not out


def test_banks_are_the_largest_slice_of_business_impersonation(settings: dict[str, float]) -> None:
    assert settings["bank_share_of_business_impersonation"] > settings["largest_other_brand_share"]
    assert settings["bank_share_of_business_impersonation"] > 0.5


def test_scams_are_rare_by_count_but_huge_by_dollars(settings: dict[str, float]) -> None:
    # The stylised fact: the long tail. Averages sit far above medians.
    assert settings["ic3_average_loss_investment"] > 5 * settings["ftc_median_loss_investment"]
    assert settings["ic3_count_share_investment"] < settings["ic3_loss_share_investment"]
    assert set(IC3_TYPES) <= set(TYPE_IDS)


# --- The planned cases ---------------------------------------------------------------------------


def test_about_one_and_a_half_percent_of_customers_a_year(year: dict[str, Any]) -> None:
    people, plan = year["people"], year["plan"]
    retail = plan.cases.band >= 0
    rate = retail.sum() / people.open_on(0).sum() / (YEAR.days / 365.25)
    assert rate == pytest.approx(0.015, abs=0.002)
    assert len(np.unique(plan.cases.victim)) == len(plan.cases)  # nobody is scammed twice
    assert set(np.unique(plan.cases.type)) == set(range(len(TYPES)))


def test_victims_are_open_customers_and_businesses_are_bec_victims(year: dict[str, Any]) -> None:
    world, plan = year["world"], year["plan"]
    s = plan.schedule
    by_victim = (s.kind == EventType.PAYMENT) & (s.payer == plan.cases.victim[s.case])
    for day in np.unique(s.ts[by_victim] // 86_400)[:200]:
        rows = by_victim & (s.ts // 86_400 == day)
        assert world.accounts.is_open(s.payer[rows], int(day)).all()
    bec = plan.cases.type == TYPE_IDS.index("invoice_redirection_bec")
    from scamsim.world import AccountKind

    assert set(world.accounts.kind(plan.cases.victim[bec]).tolist()) == {AccountKind.BUSINESS}
    assert set(world.accounts.kind(plan.cases.victim[~bec]).tolist()) == {AccountKind.CUSTOMER}


def test_every_case_follows_the_rules(year: dict[str, Any]) -> None:
    plan = year["plan"]
    s, c = plan.schedule, plan.cases
    assert np.all(np.diff(s.ts) >= 0)
    for k in range(len(c)):
        rows = np.flatnonzero(s.case == k)
        if not len(rows):
            continue
        t = TYPES[int(c.type[k])]
        new_payees: set[int] = set()
        amounts: list[int] = []
        for r in rows:
            if s.kind[r] == EventType.NEW_PAYEE:
                new_payees.add(int(s.payee[r]))
                continue
            if s.payer[r] != c.victim[k]:  # the job scam's fake check, paid in first
                assert t.id == "job"
                assert s.rail[r] == Rail.CHECK
                assert not amounts
                continue
            amounts.append(int(s.cents[r]))
            if s.rail[r] not in (Rail.CARD, Rail.CREDIT_CARD):
                assert int(s.payee[r]) in new_payees, "a first payment needs a new payee first"
        if t.test_payment and len(amounts) > 2:
            assert amounts[0] <= 50_000
            assert amounts[0] < min(amounts[1:])
        assert sum(amounts) <= c.loss_cents[k] + 100 * len(amounts)


def test_wires_ach_and_checks_move_in_business_hours(year: dict[str, Any]) -> None:
    s = year["plan"].schedule
    slow = np.isin(s.rail, [r for r in Rail if RULES[r].business_days_only]) & (
        s.kind == EventType.PAYMENT
    )
    for ts in s.ts[slow][:2_000]:
        when = datetime.combine(YEAR.start_date, datetime.min.time()) + timedelta(seconds=int(ts))
        assert is_business_day(when.date())
        assert 8 <= when.hour < 18


def test_victims_pay_while_awake(year: dict[str, Any]) -> None:
    s = year["plan"].schedule
    pay = s.kind == EventType.PAYMENT
    hours = s.ts[pay] % 86_400 // 3600
    assert np.mean((hours >= 7) & (hours < 23)) > 0.97


def test_grooming_takes_months_for_romance_and_minutes_for_bank_impersonation(
    year: dict[str, Any],
) -> None:
    plan = year["plan"]
    s, c = plan.schedule, plan.cases
    pay = (s.kind == EventType.PAYMENT) & (s.payer == c.victim[s.case])

    def median_wait(type_id: str) -> float:
        waits = []
        for k in np.flatnonzero(c.type == TYPE_IDS.index(type_id)):
            ts = s.ts[pay & (s.case == k)]
            if len(ts):
                waits.append((ts[0] - int(c.contact_day[k]) * 86_400) / 86_400)
        return float(np.median(waits))

    assert median_wait("romance") > 30
    assert median_wait("impersonation_bank") < 1.5
    assert median_wait("investment") > median_wait("impersonation_government")


def test_gangs_share_receiving_accounts_across_victims(year: dict[str, Any]) -> None:
    plan = year["plan"]
    s = plan.schedule
    pay = (s.kind == EventType.PAYMENT) & (s.payer == plan.cases.victim[s.case])
    victims_per_payee: dict[int, set[int]] = {}
    for payee, case in zip(s.payee[pay].tolist(), s.case[pay].tolist(), strict=True):
        victims_per_payee.setdefault(payee, set()).add(case)
    assert max(len(v) for v in victims_per_payee.values()) > 3
    assert np.isin(s.payee[pay], plan.gang_accounts).all()


# --- Running the scams ---------------------------------------------------------------------------


def test_the_scammers_run_and_order_doesnt_matter() -> None:
    small = replace(load_config("dev"), customers=3_000, businesses=150, months=1)
    a = [CustomersPlugin(), BusinessesPlugin(), OutsidePlugin(), ScammersPlugin()]
    b = [ScammersPlugin(), OutsidePlugin(), BusinessesPlugin(), CustomersPlugin()]
    sinks = (MemorySink(), MemorySink())
    for plugins, sink in zip((a, b), sinks, strict=True):
        Simulation(small, plugins).run(sink)
    for x, y in zip(sinks[0].days, sinks[1].days, strict=True):
        assert x.events.same_as(y.events)
    scammers = a[3]
    assert isinstance(scammers, ScammersPlugin)
    plan = scammers.plan
    # Every planned event is carried out (victims' reports come on top of the plan).
    emitted = sum(
        int(
            (
                (d.source == d.plugins.index("scammers"))
                & (d.events.event_type != EventType.REPORT)
            ).sum()
        )
        for d in sinks[0].days
    )
    assert emitted == len(plan.schedule)
    assert paid_cents(plan).sum() > 0


def test_scammers_need_customers() -> None:
    with pytest.raises(PluginError, match="needs the customers plug-in"):
        Simulation(replace(load_config("dev"), months=1), [ScammersPlugin()]).run(
            MemorySink(), days=0
        )


# --- The review report ---------------------------------------------------------------------------


def test_journeys_read_as_plain_words(year: dict[str, Any]) -> None:
    plan = year["plan"]
    for type_id in ("job", "investment", "invoice_redirection_bec"):
        k = int(
            np.flatnonzero((plan.cases.type == TYPE_IDS.index(type_id)) & (paid_cents(plan) > 0))[0]
        )
        text = journey(plan, k, year["people"], year["firms"], YEAR.start_date)
        assert "Lost $" in text
        assert "contacted" in text
    job = int(
        np.flatnonzero((plan.cases.type == TYPE_IDS.index("job")) & (paid_cents(plan) > 0))[0]
    )
    assert "check (fake)" in journey(plan, job, year["people"], year["firms"], YEAR.start_date)
    assert len(run_cases(plan)) <= len(plan.cases)


def test_overlap_counts_look_alikes() -> None:
    sink = OverlapSink()
    sink.new_payee = {(1, 2): 1_000, (3, 4): 1_000}
    sink.large = [
        (1_500, 1, 2, 500_000, True),  # scam, first-time, large: looks like a scam
        (90_000, 1, 2, 500_000, True),  # scam, same payee two days later: looks ordinary
        (2_000, 3, 4, 300_000, False),  # genuine first-time large: looks like a scam
        (5_000, 5, 6, 300_000, False),  # genuine large to a known payee
    ]
    o = sink.summary()
    assert (o["scam_payments"], o["scam_look_alike"], o["scam_look_ordinary"]) == (2, 1, 1)
    assert (o["genuine_large_final"], o["genuine_look_alike"]) == (2, 1)


def test_the_review_command(capsys: pytest.CaptureFixture[str]) -> None:
    tuesday = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
    assert main(["--size", "dev", "--months", "1"], now=tuesday) == 0
    out = capsys.readouterr().out
    for heading in (
        "1. Who gets scammed",
        "2. Loss per victim",
        "3. Scam mix",
        "4. Bank impersonation",
        "5. How each scam unfolds",
        "6. Overlap",
    ):
        assert heading in out
    assert main(["--size", "full"], now=datetime(2026, 12, 5, 2, 0, tzinfo=CHICAGO)) == 0
    assert "not started" in capsys.readouterr().out
    assert date(2025, 1, 1) == load_config("dev").start_date


def test_scam_new_payee_gaps_overlap_genuine_ones(year: dict[str, Any]) -> None:
    plan = year["plan"]
    s, c = plan.schedule, plan.cases
    gaps = []
    for k in range(len(c)):
        rows = np.flatnonzero(s.case == k)
        added = {int(s.payee[r]): int(s.ts[r]) for r in rows if s.kind[r] == EventType.NEW_PAYEE}
        for r in rows:
            if (
                s.kind[r] == EventType.PAYMENT
                and int(s.payee[r]) in added
                and s.payer[r] == c.victim[k]
            ):
                gaps.append(int(s.ts[r]) - added.pop(int(s.payee[r])))
    g = np.array(gaps)
    assert g.min() >= 0
    assert 0.55 < np.mean(g < 30 * 60) < 0.85  # usually coached to pay at once...
    assert np.mean(g >= 2 * 3600) > 0.08  # ...but not always, so the gap is no giveaway
