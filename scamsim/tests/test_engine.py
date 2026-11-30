"""The engine: same seed gives the same bank, plug-ins don't disturb each other, bad events stop."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from scamsim.config import load_config
from scamsim.engine import MemorySink, Simulation, SimulationError, SummarySink
from scamsim.events import EventBatch, EventType
from scamsim.plugins import DayContext, Plugin, PluginError
from scamsim.tests.toy_plugins import ToyLaundering, ToyMules, ToyShoppers
from scamsim.world import account_id, account_label

# A tiny bank: 300 customers for the dev size's 2 months (January and February 2025, 59 days).
CONFIG = replace(load_config("dev"), customers=300)


def run(*plugins: Plugin, seed: int | None = None, days: int | None = None) -> MemorySink:
    config = CONFIG if seed is None else replace(CONFIG, seed=seed)
    sink = MemorySink()
    Simulation(config, list(plugins)).run(sink, days=days)
    return sink


def events_of(sink: MemorySink, plugin: str) -> EventBatch:
    picked = []
    for d in sink.days:
        index = d.plugins.index(plugin)
        picked.append(d.events.take(np.flatnonzero(d.source == index)))
    return EventBatch.concat(picked)


def test_the_same_seed_gives_exactly_the_same_run() -> None:
    a = run(ToyShoppers(), ToyMules())
    b = run(ToyShoppers(), ToyMules())
    assert len(a.days) == 59
    assert all(x.events.same_as(y.events) for x, y in zip(a.days, b.days, strict=True))
    assert all(np.array_equal(x.source, y.source) for x, y in zip(a.days, b.days, strict=True))


def test_a_different_seed_gives_a_different_run() -> None:
    a = run(ToyShoppers(), days=1)
    b = run(ToyShoppers(), seed=CONFIG.seed + 1, days=1)
    assert not a.days[0].events.same_as(b.days[0].events)


def test_a_new_agent_type_plugs_in_without_changing_the_others() -> None:
    # The AML Lab's laundering agents (ADR 0006) must be addable without changing the bank's
    # existing customers and mules. Here a stand-in is added, and the original plug-ins' events
    # stay identical, number for number.
    before = run(ToyShoppers(), ToyMules())
    after = run(ToyShoppers(), ToyMules(), ToyLaundering())
    for name in ("toy_shoppers", "toy_mules"):
        assert events_of(before, name).same_as(events_of(after, name))
    assert len(events_of(after, "toy_laundering")) > 0


def test_reordering_the_plug_in_list_changes_nothing() -> None:
    # Account numbers come from each plug-in's own counter, setup has a separate "link" phase,
    # and the engine works in alphabetical order, so the config's order is irrelevant (ADR 0007).
    a = run(ToyShoppers(), ToyMules(), ToyLaundering())
    b = run(ToyLaundering(), ToyMules(), ToyShoppers())
    for x, y in zip(a.days, b.days, strict=True):
        assert x.events.same_as(y.events)
        assert np.array_equal(x.event_id, y.event_id)
        assert np.array_equal(x.source, y.source)
        assert x.plugins == y.plugins == ("toy_laundering", "toy_mules", "toy_shoppers")


def test_each_plug_in_numbers_its_own_accounts() -> None:
    sink = run(ToyShoppers(), ToyMules(), days=1)
    events = sink.days[0].events
    mule_logins = events.account_id[events.event_type == EventType.LOGIN]
    assert sorted({account_label(int(a)) for a in mule_logins}) == [
        f"M-{n:06d}" for n in range(1, 6)
    ]
    shoppers = events_of(sink, "toy_shoppers").account_id
    assert all(account_label(int(a)).startswith("C-") for a in shoppers)


def test_each_day_is_in_time_order_with_ids_counting_up_across_the_run() -> None:
    sink = run(ToyShoppers(), ToyMules())
    ids = np.concatenate([d.event_id for d in sink.days])
    assert np.array_equal(ids, np.arange(len(ids)))
    for d in sink.days:
        assert np.all(np.diff(d.events.ts) >= 0)
        assert np.all(d.events.ts // 86_400 == d.day)


def test_months_end_on_the_calendar_and_the_sink_is_closed() -> None:
    sink = run(ToyShoppers())
    assert sink.months_ended == [0, 1]  # end of January, end of February
    assert sink.days[30].date.isoformat() == "2025-01-31"
    assert sink.days[31].month == 1
    assert sink.closed


def test_rare_agents_keep_their_own_memory() -> None:
    mules = ToyMules()
    sink = run(mules)
    payments = events_of(sink, "toy_mules")
    paid = payments.amount_cents[payments.event_type == EventType.PAYMENT]
    assert sum(m.forwarded for m in mules.agents) == paid.sum()  # type: ignore[attr-defined]


def test_the_final_world_holds_every_account() -> None:
    world = Simulation(CONFIG, [ToyShoppers(), ToyMules()]).run(MemorySink(), days=1)
    assert len(world.accounts) == 300 + 20 + 5 + 1
    assert world.accounts.owner(np.array([account_id("M-000006")])) == ["toy_mules"]


class Broken(Plugin):
    name = "broken"
    prefix = "X"

    def __init__(self, batch: EventBatch) -> None:
        self.batch = batch

    def step(self, ctx: DayContext) -> EventBatch:
        return self.batch


def one_event(**changes: object) -> EventBatch:
    base: dict[str, object] = {
        "ts": [10],
        "event_type": [EventType.LOGIN],
        "account_id": [0],
        "counterparty_id": [-1],
        "amount_cents": [0],
        "rail": [-1],
    }
    return EventBatch.of(**{**base, **{k: [v] for k, v in changes.items()}})


def test_a_plug_in_breaking_the_rules_is_named() -> None:
    with pytest.raises(SimulationError, match=r"plug-in 'broken' on day 0: times outside day 0"):
        run(ToyShoppers(), Broken(one_event(ts=86_400)))


def test_a_plug_in_using_an_unknown_account_is_stopped() -> None:
    with pytest.raises(SimulationError, match="never opened"):
        run(Broken(one_event(account_id=5)))  # no accounts exist at all


def test_a_plug_in_listed_twice_is_refused() -> None:
    with pytest.raises(PluginError, match="used twice"):
        Simulation(CONFIG, [ToyShoppers(), ToyShoppers()])

    class SamePrefix(ToyMules):
        name = "other_mules"
        prefix = "C"  # already the shoppers' prefix

    with pytest.raises(PluginError, match="used twice"):
        Simulation(CONFIG, [ToyShoppers(), SamePrefix()])


def test_with_no_plug_ins_the_run_is_empty_but_complete() -> None:
    sink = SummarySink()
    Simulation(CONFIG).run(sink)  # the dev config lists no plug-ins yet
    assert sorted(sink.months) == [0, 1]
    assert all(t.events == 0 for t in sink.months.values())


def test_the_summary_sink_adds_up_the_payments() -> None:
    memory, summary = MemorySink(), SummarySink()
    Simulation(CONFIG, [ToyShoppers()]).run(memory)
    Simulation(CONFIG, [ToyShoppers()]).run(summary)
    january = EventBatch.concat([d.events for d in memory.days if d.month == 0])
    assert summary.months[0].payments == len(january)
    assert summary.months[0].payment_cents == int(january.amount_cents.sum())
