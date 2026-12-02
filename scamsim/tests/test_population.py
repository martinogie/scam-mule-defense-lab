"""The population: Census ages, young accounts, habits, businesses, fake names, both run sizes."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import Any

import numpy as np
import pytest

from scamsim import names
from scamsim.agents.population import BusinessesPlugin, CustomersPlugin, OutsidePlugin
from scamsim.config import SimConfig, load_config
from scamsim.engine import MemorySink, Simulation
from scamsim.plugins import Plugin
from scamsim.population import (
    AGE_BANDS,
    YOUNG_DAYS,
    BusinessSize,
    Channel,
    Customers,
    Employment,
    PopulationTargets,
    age_band_of,
    build_customers,
    build_links,
    checks,
    describe,
    main,
    young_share_on,
)
from scamsim.randomness import stream
from scamsim.schedule_guard import CHICAGO
from scamsim.world import NEVER, AccountKind, World, account_label

DEV = load_config("dev")
TARGETS = PopulationTargets.from_targets()


def build(
    config: SimConfig = DEV,
    order: tuple[type[Plugin], ...] = (CustomersPlugin, BusinessesPlugin, OutsidePlugin),
) -> tuple[World, dict[str, Any]]:
    """Set up a bank (no days simulated); return the world and the plug-ins by name."""
    plugins = [cls() for cls in order]
    world = Simulation(config, plugins).run(MemorySink(), days=0)
    return world, {p.name: p for p in plugins}


@pytest.fixture(scope="module")
def dev() -> tuple[World, Customers, Any]:
    world, plugins = build()
    return world, plugins["customers"].table, plugins["businesses"].table


# --- Targets and checks --------------------------------------------------------------------------


def test_every_dev_figure_is_within_its_target(dev: tuple[World, Customers, Any]) -> None:
    _, customers, businesses = dev
    results = checks(customers, businesses, DEV.days)
    assert len(results) == len(AGE_BANDS) + 5
    assert all(c.ok for c in results), [c for c in results if not c.ok]


def test_the_age_profile_comes_from_the_census_targets() -> None:
    assert len(TARGETS.age_shares) == len(AGE_BANDS)
    assert sum(TARGETS.age_shares) == pytest.approx(1)
    assert TARGETS.age_shares[0] == pytest.approx(0.205, abs=0.001)  # 18-29 per Census 2025
    assert list(age_band_of(np.array([18, 29, 30, 59, 60, 79, 80, 99]))) == [0, 0, 1, 3, 4, 5, 6, 6]


# --- Customers -----------------------------------------------------------------------------------


def test_nobody_opened_an_account_before_turning_18(dev: tuple[World, Customers, Any]) -> None:
    _, c, _ = dev
    age_at_opening = (c.opened_day - c.birth_day) / 365.25
    assert age_at_opening.min() >= 18 - 1e-6
    assert c.age_on(0)[c.opened_day <= 0].min() >= 18


def test_young_accounts_stay_steady_because_joiners_match_leavers() -> None:
    year = replace(DEV, months=24, customers=5_000)
    c = build_customers(year.customers, year.days, stream(1, "t"), TARGETS)
    joiners = int((c.opened_day > 0).sum())
    leavers = int((c.closed_day != NEVER).sum())
    assert joiners == leavers == round(5_000 * 0.10 * year.days / 365.25)
    for day in (0, 200, 400, 729):
        assert young_share_on(c, day) == pytest.approx(0.10, abs=0.02)
    assert int(c.open_on(729).sum()) == pytest.approx(5_000, abs=5)


def test_older_customers_bank_less_digitally(dev: tuple[World, Customers, Any]) -> None:
    _, c, _ = dev
    band = age_band_of(c.age_on(0))
    young_digital = np.mean(c.channel[band == 0] == Channel.DIGITAL)
    old_digital = np.mean(c.channel[band == 6] == Channel.DIGITAL)
    assert young_digital > 0.75 > 0.5 > old_digital
    assert np.all(c.devices[c.channel == Channel.DIGITAL] >= 1)


def test_employment_follows_age(dev: tuple[World, Customers, Any]) -> None:
    _, c, _ = dev
    band = age_band_of(c.age_on(0))
    assert np.mean(c.employment[band == 1] == Employment.EMPLOYED) > 0.7
    assert np.mean(c.employment[band == 6] == Employment.RETIRED) > 0.8
    assert not np.any((c.employment == Employment.RETIRED) & (band < 3))


def test_baseline_habits_give_each_customer_a_normal(dev: tuple[World, Customers, Any]) -> None:
    _, c, _ = dev
    assert c.typical_payment_cents.min() >= 100
    assert 1_500 < np.median(c.typical_payment_cents) < 4_000  # tuned in step 3 (Fed averages)
    # A long tail: the biggest spenders' usual payment is several times the middle one.
    assert np.quantile(c.typical_payment_cents, 0.99) > 2.5 * np.median(c.typical_payment_cents)
    assert np.all((c.amount_spread >= 0.5) & (c.amount_spread <= 1.0))
    branch = c.channel == Channel.BRANCH
    assert np.median(c.logins_per_week[branch]) < np.median(c.logins_per_week[~branch])


def test_usual_payees_are_real_accounts_never_yourself_never_twice(
    dev: tuple[World, Customers, Any],
) -> None:
    world, c, _ = dev
    assert len(c.payee_start) == len(c) + 1
    assert world.accounts.exists(c.payee_id).all()
    owner = np.repeat(c.account, np.diff(c.payee_start))
    assert not np.any(owner == c.payee_id)
    pairs = np.stack([owner, c.payee_id], axis=1)
    assert len(np.unique(pairs, axis=0)) == len(pairs)
    kinds = set(c.payee_kind.tolist())
    assert kinds == {
        AccountKind.BILLER,
        AccountKind.CUSTOMER,
        AccountKind.PERSON_ELSEWHERE,
        AccountKind.BUSINESS,
    }
    assert np.mean(c.payee_kind == AccountKind.BILLER) == pytest.approx(0.40, abs=0.03)
    assert np.diff(c.payee_start).min() >= 1
    # Friends here are customers already at the bank on day 0.
    friends = c.payee_id[c.payee_kind == AccountKind.CUSTOMER]
    assert np.all(world.accounts.opened_day(friends) <= 0)
    assert len(c.payees_of(0)) == c.payee_start[1]


def test_build_links_skips_empty_pools() -> None:
    owners = np.array([10, 11], dtype=np.int64)
    pools = {AccountKind.BILLER: np.array([1, 2, 3], dtype=np.int64)}
    start, ids, kinds = build_links(
        np.array([2, 2]),
        owners,
        pools,
        {AccountKind.BILLER: 0.5, AccountKind.BUSINESS: 0.5},
        stream(3),
    )
    assert set(kinds.tolist()) == {AccountKind.BILLER}
    assert start[-1] == len(ids) <= 4
    start, ids, kinds = build_links(
        np.array([2]), owners[:1], {}, {AccountKind.BILLER: 1.0}, stream(3)
    )
    assert list(start) == [0, 0]
    assert len(ids) == len(kinds) == 0


# --- Businesses ----------------------------------------------------------------------------------


def test_businesses_have_size_suppliers_and_staff(dev: tuple[World, Customers, Any]) -> None:
    world, c, b = dev
    sizes = b.size
    staff = b.staff_count
    assert np.all(staff[sizes == BusinessSize.MICRO] <= 4)
    assert np.all(staff[sizes == BusinessSize.LARGER] >= 20)
    assert np.array_equal(np.diff(b.staff_start), staff)
    staff_ids = b.staff_id
    here = np.isin(staff_ids, c.account)
    assert here.mean() == pytest.approx(0.25, abs=0.03)
    # Staff who bank here are employed customers, each working for at most one business here.
    rows = np.searchsorted(c.account, staff_ids[here])
    assert np.all(c.employment[rows] == Employment.EMPLOYED)
    assert len(np.unique(staff_ids[here])) == int(here.sum())
    assert set(world.accounts.kind(staff_ids[~here]).tolist()) == {AccountKind.PERSON_ELSEWHERE}
    suppliers = b.supplier_id
    assert set(world.accounts.kind(suppliers).tolist()) == {
        AccountKind.SUPPLIER,
        AccountKind.BUSINESS,
    }
    assert np.all(b.typical_invoice_cents > 0)


def test_businesses_without_the_customers_plug_in_still_get_staff() -> None:
    _, plugins = build(order=(BusinessesPlugin, OutsidePlugin))
    staff = plugins["businesses"].table.staff_id
    assert len(staff) > 0


# --- Names, sizes, determinism -------------------------------------------------------------------


def test_names_are_fake_combinations_from_faker_lists(dev: tuple[World, Customers, Any]) -> None:
    _, c, b = dev
    first, last = c.names.full(0).split(" ", 1)
    assert first in names.FIRST_NAMES
    assert last in names.LAST_NAMES
    business = b.names.full(0)
    assert any(business.endswith(s) for s in names.SUFFIXES) or " & " in business
    assert "PLC" not in names.SUFFIXES
    partners = b.names.second >= 0
    assert 0.15 < partners.mean() < 0.35


def test_the_same_seed_builds_the_same_bank_in_any_plug_in_order() -> None:
    small = replace(DEV, customers=2_000, businesses=100)
    world_a, a = build(small)
    world_b, b = build(small, order=(OutsidePlugin, BusinessesPlugin, CustomersPlugin))
    ca, cb = a["customers"].table, b["customers"].table
    for column in ("account", "birth_day", "opened_day", "typical_payment_cents", "payee_id"):
        assert np.array_equal(getattr(ca, column), getattr(cb, column))
    ba, bb = a["businesses"].table, b["businesses"].table
    assert np.array_equal(ba.staff_id, bb.staff_id)
    assert np.array_equal(world_a.accounts.ids(), world_b.accounts.ids())
    assert ca.names.full(5) == cb.names.full(5)
    assert account_label(int(ca.account[0])) == "C-000001"


def test_a_different_seed_builds_a_different_bank() -> None:
    small = replace(DEV, customers=2_000, businesses=100)
    _, a = build(small)
    _, b = build(replace(small, seed=small.seed + 1))
    assert not np.array_equal(a["customers"].table.birth_day, b["customers"].table.birth_day)


def test_the_full_size_bank_meets_every_target_too() -> None:
    # About 10 seconds: 200,000 customers, 10,000 businesses, 24 months of joiners and leavers.
    full = load_config("full")
    _, plugins = build(full)
    customers, businesses = plugins["customers"].table, plugins["businesses"].table
    assert int(customers.open_on(0).sum()) == 200_000
    assert len(businesses) == 10_000
    results = checks(customers, businesses, full.days)
    assert all(c.ok for c in results), [c for c in results if not c.ok]


def test_both_run_sizes_share_the_seed_and_the_plug_ins() -> None:
    full = load_config("full")
    assert (full.seed, full.plugins) == (DEV.seed, DEV.plugins)
    assert set(DEV.plugins) == {
        "customers",
        "businesses",
        "outside",
        "scammers",
        "mules",
        "fraudsters",
    }


def test_outside_accounts_are_long_established(dev: tuple[World, Customers, Any]) -> None:
    world, _, _ = dev
    for kind in (
        AccountKind.BILLER,
        AccountKind.MERCHANT,
        AccountKind.EMPLOYER,
        AccountKind.SUPPLIER,
    ):
        ids = world.accounts.ids(kind=kind)
        assert len(ids) > 0
        assert np.all(world.accounts.age_days(ids, 0) >= 3 * 365)
        assert not kind.at_this_bank


def test_customer_accounts_open_and_close_on_their_days(
    dev: tuple[World, Customers, Any],
) -> None:
    world, c, _ = dev
    joiner = int(np.flatnonzero(c.opened_day > 0)[0])
    leaver = int(np.flatnonzero(c.closed_day != NEVER)[0])
    ids = c.account[[joiner, leaver]]
    assert list(world.accounts.is_open(ids, 0)) == [False, True]
    assert world.accounts.is_open(ids[:1], int(c.opened_day[joiner]))[0]
    assert not world.accounts.is_open(ids[1:], int(c.closed_day[leaver]))[0]
    assert np.array_equal(world.accounts.closed_day(c.account), c.closed_day)
    assert YOUNG_DAYS == 365


# --- Plain-language summary and command line -----------------------------------------------------


def test_describe_explains_the_population(dev: tuple[World, Customers, Any]) -> None:
    world, c, b = dev
    text = "\n".join(describe(c, b, world.accounts))
    assert "10,000 customers on day 0" in text
    assert "small businesses" in text
    assert "example customers:" in text


def test_command_line_reports_and_respects_quiet_windows(
    capsys: pytest.CaptureFixture[str],
) -> None:
    tuesday = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
    assert main(["--size", "dev", "--seed", "7"], now=tuesday) == 0
    out = capsys.readouterr().out
    assert "Population for 'dev' (seed 7" in out
    assert "OUT " not in out
    assert main(["--size", "full"], now=datetime(2026, 12, 2, 9, 0, tzinfo=CHICAGO)) == 0
    assert "not started" in capsys.readouterr().out


def test_an_empty_bank_still_builds() -> None:
    world, plugins = build(replace(DEV, customers=0))
    assert len(plugins["customers"].table) == 0
    assert len(world.accounts) > 0  # businesses and outside accounts


def test_everyone_has_a_home_metro_weighted_by_population(
    dev: tuple[World, Customers, Any],
) -> None:
    from scamsim.population import load_metros

    _, c, b = dev
    metros = load_metros()
    assert len(metros) == 925
    assert metros.weights.sum() == pytest.approx(1)
    new_york = int(np.argmax(metros.population))
    assert np.mean(c.metro == new_york) == pytest.approx(metros.weights[new_york], abs=0.01)
    assert c.metro.max() < len(metros)
    assert b.metro.max() < len(metros)
