"""Run sizes, random streams, the account register and the plug-in registry."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from scamsim import plugins
from scamsim.config import ConfigError, SimConfig, add_months, load_config
from scamsim.events import EventBatch
from scamsim.plugins import DayContext, Plugin, PluginError, create, register
from scamsim.randomness import stream
from scamsim.world import (
    NAMESPACE_SIZE,
    NEVER,
    AccountKind,
    Accounts,
    World,
    account_id,
    account_label,
    prefix_code,
)

# --- Config: the two sizes -------------------------------------------------------------------


def test_the_two_sizes() -> None:
    dev, full = load_config("dev"), load_config("full")
    assert (dev.customers, dev.businesses, dev.months, dev.days) == (10_000, 500, 2, 59)
    assert (full.customers + full.businesses, full.months, full.days) == (210_000, 24, 730)
    assert dev.seed == full.seed
    assert full.end_date == date(2027, 1, 1)
    assert (dev.steps_per_day, full.step_seconds) == (24, 3600)  # hourly by default


def test_calendar_helpers() -> None:
    cfg = load_config("full")
    assert add_months(date(2025, 11, 1), 3) == date(2026, 2, 1)
    assert cfg.date_of(59) == date(2025, 3, 1)
    assert cfg.month_of(58) == 1
    assert cfg.month_of(59) == 2
    assert cfg.month_of(729) == 23
    assert cfg.is_last_day_of_month(58)
    assert not cfg.is_last_day_of_month(57)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"start_date": date(2025, 1, 2)}, "1st of a month"),
        ({"months": 0}, "between 1 and 120"),
        ({"customers": -1}, "can't be negative"),
        ({"seed": -5}, "seed must be"),
        ({"plugins": ("a", "a")}, "listed twice"),
        ({"steps_per_day": 7}, "steps_per_day"),  # 86,400 seconds don't split into 7 whole steps
        ({"steps_per_day": 0}, "steps_per_day"),
    ],
)
def test_bad_settings_are_refused(change: dict[str, object], message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        replace(load_config("dev"), **change)  # type: ignore[arg-type]


def test_a_config_file_of_your_own(tmp_path: Path) -> None:
    path = tmp_path / "tiny.yaml"
    path.write_text(
        "name: tiny\nseed: 1\nstart_date: '2026-03-01'\nmonths: 1\ncustomers: 5\n"
        "businesses: 1\nplugins: [a, b]\nsteps_per_day: 96\n",
        encoding="utf-8",
    )
    cfg = load_config(path)
    assert cfg == SimConfig("tiny", 1, date(2026, 3, 1), 1, 5, 1, ("a", "b"), 96)
    assert cfg.step_seconds == 900  # 15-minute steps
    assert cfg.days == 31


def test_an_incomplete_or_odd_config_file_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text("name: x\nseed: 1\nextra: 2\n", encoding="utf-8")
    with pytest.raises(ConfigError, match=r"missing \['start_date'.*unknown \['extra'\]"):
        load_config(path)
    path.write_text("- a list\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="YAML mapping"):
        load_config(path)


# --- Random streams --------------------------------------------------------------------------


def test_streams_repeat_and_differ_by_key() -> None:
    first = stream(7, "day", "mules", 3).random(5)
    assert np.array_equal(first, stream(7, "day", "mules", 3).random(5))
    assert not np.array_equal(first, stream(7, "day", "mules", 4).random(5))
    assert not np.array_equal(first, stream(7, "day", "scammers", 3).random(5))
    assert not np.array_equal(first, stream(8, "day", "mules", 3).random(5))


def test_streams_are_pinned_across_machines_and_versions() -> None:
    # If this number ever changes, every run changes: a NumPy or code change has broken
    # repeatability, and the calibration evidence would need re-running.
    assert stream(20261129, "day", "toy", 0).integers(0, 1_000_000) == 528_643


def test_stream_keys_must_not_be_negative() -> None:
    with pytest.raises(ValueError, match="0 or more"):
        stream(1, -1)


# --- Accounts --------------------------------------------------------------------------------


def test_account_numbers_and_labels() -> None:
    assert prefix_code("A") == 1
    assert prefix_code("C") == 3
    assert prefix_code("AA") == 28
    assert account_label(3 * NAMESPACE_SIZE + 1) == "C-000001"
    assert account_id("C-000001") == 3_000_000_000_001
    for label in ("B-000042", "M-123456", "LA-1234567", "ZZZ-000001"):
        assert account_label(account_id(label)) == label
    for bad in ("", "c", "ABCD", "C1"):
        with pytest.raises(ValueError, match="1-3 capital letters"):
            prefix_code(bad)


def test_each_owner_counts_its_own_accounts() -> None:
    accounts = Accounts(capacity=2)  # small, so opening more forces the arrays to grow
    accounts.add_owner("people", "C")
    accounts.add_owner("shops", "B")
    shops = accounts.open(2, AccountKind.EXTERNAL, -50, "shops")
    people = accounts.open(3, AccountKind.CUSTOMER, np.array([-400, -10, 0]), "people")
    more = accounts.open(1, AccountKind.CUSTOMER, 5, "people")
    assert [account_label(int(a)) for a in shops] == ["B-000001", "B-000002"]
    assert [account_label(int(a)) for a in people] == ["C-000001", "C-000002", "C-000003"]
    assert account_label(int(more[0])) == "C-000004"
    assert len(accounts) == 6
    assert list(accounts.kind(np.array([people[0], shops[1]]))) == [
        AccountKind.CUSTOMER,
        AccountKind.EXTERNAL,
    ]
    assert list(accounts.age_days(people, day=30)) == [430, 40, 30]
    assert accounts.owner(np.array([people[2], shops[0]])) == ["people", "shops"]
    # Listing is by number (B before C), never by the order the accounts were opened.
    assert list(accounts.ids()) == [*shops, *people, *more]
    assert list(accounts.ids(kind=AccountKind.CUSTOMER)) == [*people, *more]
    assert list(accounts.ids(owner="shops")) == list(shops)
    assert len(accounts.open(0, AccountKind.BUSINESS, 0, "people")) == 0


def test_unknown_accounts_owners_and_clashes_are_refused() -> None:
    accounts = Accounts()
    assert not accounts.exists(np.array([1])).any()  # nothing opened yet
    accounts.add_owner("people", "C")
    ids = accounts.open(2, AccountKind.CUSTOMER, 0, "people")
    assert list(accounts.exists(np.array([-1, ids[0], ids[1] + 1, 10**15]))) == [
        False,
        True,
        False,
        False,
    ]
    with pytest.raises(KeyError, match="never opened"):
        accounts.kind(np.array([ids[1] + 1]))
    with pytest.raises(KeyError, match="no account prefix"):
        accounts.open(1, AccountKind.CUSTOMER, 0, "strangers")
    with pytest.raises(ValueError, match="already taken"):
        accounts.add_owner("others", "C")
    with pytest.raises(ValueError, match="already taken"):
        accounts.add_owner("people", "D")
    with pytest.raises(ValueError, match="negative number"):
        accounts.open(-1, AccountKind.CUSTOMER, 0, "people")


# --- Plug-in registry ------------------------------------------------------------------------


class Quiet(Plugin):
    name = "quiet"
    prefix = "Q"

    def step(self, ctx: DayContext) -> EventBatch:
        return EventBatch.empty()


def test_register_and_create_by_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(plugins, "REGISTRY", {})
    assert register(Quiet) is Quiet
    assert register(Quiet) is Quiet  # registering the same class again is harmless
    made = create(["quiet"])
    assert isinstance(made[0], Quiet)
    with pytest.raises(PluginError, match=r"unknown plug-in\(s\) \['nope'\]; known: \['quiet'\]"):
        create(["nope"])


def test_name_clashes_and_missing_names_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(plugins, "REGISTRY", {})
    register(Quiet)

    class Impostor(Quiet):
        pass

    with pytest.raises(PluginError, match="two different plug-ins"):
        register(Impostor)

    class Nameless(Quiet):
        name = ""

    with pytest.raises(PluginError, match="non-empty"):
        register(Nameless)

    class NoPrefix(Quiet):
        name = "no_prefix"
        prefix = "q1"

    with pytest.raises(PluginError, match="1-3 capital letters"):
        register(NoPrefix)


def test_closing_days_and_is_open() -> None:
    accounts = Accounts()
    accounts.add_owner("people", "C")
    ids = accounts.open(
        3, AccountKind.CUSTOMER, np.array([-10, 5, -10]), "people", np.array([NEVER, NEVER, 20])
    )
    assert list(accounts.is_open(ids, 0)) == [True, False, True]
    assert list(accounts.is_open(ids, 5)) == [True, True, True]
    assert list(accounts.is_open(ids, 20)) == [True, True, False]
    assert accounts.closed_day(ids)[2] == 20
    assert AccountKind.CUSTOMER.at_this_bank
    assert not AccountKind.BILLER.at_this_bank


def test_tables_are_published_in_setup_and_read_from_link_on() -> None:
    world = World(load_config("dev"))
    world.publish("people", [1, 2])
    with pytest.raises(RuntimeError, match="from the link phase on"):
        world.table("people")
    with pytest.raises(RuntimeError, match="already published"):
        world.publish("people", [3])
    world.phase = "link"
    assert world.table("people") == [1, 2]
    assert world.table("nobody") is None
    with pytest.raises(RuntimeError, match="only be published during setup"):
        world.publish("late", [4])
