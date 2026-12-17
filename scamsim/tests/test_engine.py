"""The engine: same seed gives the same bank, plug-ins don't disturb each other, bad events stop."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from scamsim.config import load_config
from scamsim.engine import MemorySink, Simulation, SimulationError, SummarySink
from scamsim.events import Claim, Event, EventBatch, EventType, Rail
from scamsim.plugins import DayContext, Plugin, PluginError, SetupContext, StepContext
from scamsim.tests.toy_plugins import (
    HOUR,
    ToyForwardingMule,
    ToyLaundering,
    ToyMules,
    ToyScammer,
    ToyShoppers,
)
from scamsim.world import AccountKind, account_id, account_label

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
    Simulation(replace(CONFIG, plugins=())).run(sink)
    assert sorted(sink.months) == [0, 1]
    assert all(t.events == 0 for t in sink.months.values())


def test_the_summary_sink_adds_up_the_payments() -> None:
    memory, summary = MemorySink(), SummarySink()
    Simulation(CONFIG, [ToyShoppers()]).run(memory)
    Simulation(CONFIG, [ToyShoppers()]).run(summary)
    january = EventBatch.concat([d.events for d in memory.days if d.month == 0])
    assert summary.months[0].payments == len(january)
    assert summary.months[0].payment_cents == int(january.amount_cents.sum())


# --- Same-day reactions through intra-day steps (ADR 0007) -------------------------------------


def mule_payments(sink: MemorySink) -> list[tuple[int, str, int]]:
    """(time, who paid, amount) for every payment, in output order."""
    out = []
    for d in sink.days:
        e = d.events
        for k in np.flatnonzero(e.event_type == EventType.PAYMENT):
            out.append((int(e.ts[k]), account_label(int(e.account_id[k])), int(e.amount_cents[k])))
    return out


def test_a_mule_forwards_money_hours_after_it_lands_on_the_same_day() -> None:
    # The victim pays the mule at 10:15; the mule (a different plug-in) sees it at the 11:00 step
    # and forwards it 3 hours after it landed, at 13:15 on the same day.
    sink = run(ToyScammer(hour=10, minute=15), ToyForwardingMule(delay_hours=3), days=1)
    assert mule_payments(sink) == [
        (10 * HOUR + 15 * 60, "S-000001", 250_000),
        (13 * HOUR + 15 * 60, "M-000001", 250_000),
    ]


def test_same_day_reactions_are_identical_in_both_plug_in_orders() -> None:
    a = run(ToyScammer(), ToyForwardingMule(), ToyShoppers(), days=2)
    b = run(ToyShoppers(), ToyForwardingMule(), ToyScammer(), days=2)
    for x, y in zip(a.days, b.days, strict=True):
        assert x.events.same_as(y.events)
        assert np.array_equal(x.event_id, y.event_id)
        assert np.array_equal(x.source, y.source)
    assert (13 * HOUR + 15 * 60, "M-000001", 250_000) in mule_payments(a)


def test_nothing_is_seen_before_the_next_step() -> None:
    # Even a mule that wants to forward instantly can only act once it has seen the payment:
    # at the start of the next step (11:00), never inside the step the money arrived in.
    sink = run(ToyScammer(hour=10, minute=15), ToyForwardingMule(delay_hours=0), days=1)
    assert [t for t, who, _ in mule_payments(sink) if who.startswith("M-")] == [11 * HOUR]


def test_the_last_step_of_a_day_is_seen_at_midnight() -> None:
    sink = run(ToyScammer(hour=23, minute=30), ToyForwardingMule(delay_hours=0), days=2)
    assert [t for t, who, _ in mule_payments(sink) if who.startswith("M-")] == [86_400]


def test_a_finer_step_shortens_the_wait() -> None:
    config = replace(CONFIG, steps_per_day=96)  # 15-minute steps
    sink = MemorySink()
    Simulation(config, [ToyScammer(hour=10 * 4, minute=5), ToyForwardingMule(0)]).run(sink, days=1)
    # Paid at 10:05 (step 40 of 96 starts at 10:00), seen and forwarded at 10:15.
    assert [t for t, who, _ in mule_payments(sink) if who.startswith("M-")] == [10 * HOUR + 15 * 60]


class Watcher(Plugin):
    """Records how many shoppers' payments it is shown at each step."""

    name = "watcher"
    prefix = "W"

    def __init__(self) -> None:
        self.seen: list[int] = []

    def step_at(self, ctx: StepContext) -> EventBatch:
        self.seen.append(int((ctx.new_events.event_type == EventType.PAYMENT).sum()))
        return EventBatch.empty()


def test_rare_agents_see_the_bulk_customers_events_step_by_step() -> None:
    watcher = Watcher()
    sink = run(ToyShoppers(), watcher, days=2)
    day0 = sink.days[0].events.ts
    per_hour = np.bincount(day0 // HOUR, minlength=24)
    # Step h shows hour h-1; step 0 of day 1 shows the last hour of day 0.
    assert watcher.seen[1:25] == list(per_hour)
    assert watcher.seen[0] == 0  # nothing happened before day 0


class LateStep(Plugin):
    name = "late"
    prefix = "Z"

    def setup(self, ctx: SetupContext) -> None:
        self.account = int(ctx.world.accounts.open(1, AccountKind.CUSTOMER, 0, self.name)[0])

    def step_at(self, ctx: StepContext) -> EventBatch:
        if ctx.step != 3:
            return EventBatch.empty()
        return EventBatch.from_events([Event(ctx.end, EventType.LOGIN, self.account)])


def test_an_event_outside_its_step_is_named() -> None:
    with pytest.raises(
        SimulationError, match=r"plug-in 'late' on day 0: times outside step 03:00-04:00"
    ):
        run(LateStep(), days=1)


class PaysAClosedAccount(Plugin):
    name = "closed"
    prefix = "K"

    def setup(self, ctx: SetupContext) -> None:
        self.a = int(ctx.world.accounts.open(1, AccountKind.CUSTOMER, 0, self.name)[0])
        self.b = int(
            ctx.world.accounts.open(1, AccountKind.CUSTOMER, 5, self.name)[0]
        )  # opens day 5

    def step(self, ctx: DayContext) -> EventBatch:
        pay = Event(ctx.day_start + 10, EventType.PAYMENT, self.a, self.b, 100, Rail.ACH)
        return EventBatch.from_events([pay])


def test_paying_an_account_that_isnt_open_yet_is_stopped() -> None:
    with pytest.raises(SimulationError, match="isn't open that day"):
        run(PaysAClosedAccount(), days=1)


class ReportsAClosedAccount(Plugin):
    """A victim reports a payment to an account that has since closed (common for mule accounts)."""

    name = "reporter"
    prefix = "K"

    def setup(self, ctx: SetupContext) -> None:
        accounts = ctx.world.accounts
        self.a = int(accounts.open(1, AccountKind.CUSTOMER, 0, self.name)[0])
        self.gone = int(accounts.open(1, AccountKind.CUSTOMER, -30, self.name, closed_day=0)[0])

    def step(self, ctx: DayContext) -> EventBatch:
        report = Event(
            ctx.day_start + 10,
            EventType.REPORT,
            self.a,
            self.gone,
            500,
            Rail.P2P,
            claim=Claim.SCAM,
            reported_type=0,
        )
        return EventBatch.from_events([report])


def test_a_report_may_name_an_account_that_has_closed() -> None:
    sink = run(ReportsAClosedAccount(), days=1)
    assert len(sink.days[0].events) == 1


class PaysAnAccountThatClosed(ReportsAClosedAccount):
    def step(self, ctx: DayContext) -> EventBatch:
        pay = Event(ctx.day_start + 10, EventType.PAYMENT, self.a, self.gone, 500, Rail.P2P)
        return EventBatch.from_events([pay])


def test_paying_an_account_that_has_closed_is_stopped() -> None:
    with pytest.raises(SimulationError, match="isn't open that day"):
        run(PaysAnAccountThatClosed(), days=1)
