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
from scamsim.world import AccountKind, Accounts

# --- Config: the two sizes -------------------------------------------------------------------


def test_the_two_sizes() -> None:
    dev, full = load_config("dev"), load_config("full")
    assert (dev.customers, dev.businesses, dev.months, dev.days) == (10_000, 500, 2, 59)
    assert (full.customers + full.businesses, full.months, full.days) == (210_000, 24, 730)
    assert dev.seed == full.seed
    assert full.end_date == date(2027, 1, 1)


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
    ],
)
def test_bad_settings_are_refused(change: dict[str, object], message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        replace(load_config("dev"), **change)  # type: ignore[arg-type]


def test_a_config_file_of_your_own(tmp_path: Path) -> None:
    path = tmp_path / "tiny.yaml"
    path.write_text(
        "name: tiny\nseed: 1\nstart_date: '2026-03-01'\nmonths: 1\ncustomers: 5\n"
        "businesses: 1\nplugins: [a, b]\n",
        encoding="utf-8",
    )
    cfg = load_config(path)
    assert cfg == SimConfig("tiny", 1, date(2026, 3, 1), 1, 5, 1, ("a", "b"))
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


def test_accounts_get_ids_in_order_and_remember_their_details() -> None:
    accounts = Accounts(capacity=2)  # small, so opening more forces the arrays to grow
    a = accounts.open(3, AccountKind.CUSTOMER, np.array([-400, -10, 0]), "people")
    b = accounts.open(2, AccountKind.EXTERNAL, -50, "shops")
    assert list(a) == [0, 1, 2]
    assert list(b) == [3, 4]
    assert len(accounts) == 5
    assert list(accounts.kind(np.array([0, 4]))) == [AccountKind.CUSTOMER, AccountKind.EXTERNAL]
    assert list(accounts.age_days(a, day=30)) == [430, 40, 30]
    assert accounts.owner(np.array([2, 3])) == ["people", "shops"]
    assert list(accounts.exists(np.array([-1, 0, 4, 5]))) == [False, True, True, False]
    assert len(accounts.open(0, AccountKind.BUSINESS, 0, "people")) == 0
    with pytest.raises(ValueError, match="negative number"):
        accounts.open(-1, AccountKind.BUSINESS, 0, "people")


# --- Plug-in registry ------------------------------------------------------------------------


class Quiet(Plugin):
    name = "quiet"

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
