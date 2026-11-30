"""The engine: runs the simulated bank one day at a time and hands each day's events to a sink.

Before day 0, every plug-in gets its own account prefix, then runs `setup` (its own agents and
accounts), then `link` (looking at everyone's accounts).

Each day:
1. every plug-in produces its events using its own random stream for that day;
2. the engine checks each plug-in's events (times, amounts, accounts) and stops with the plug-in's
   name if anything is wrong;
3. the day's events are merged and sorted by time, given ids that keep counting up across the
   run, and sent to the sink.

The engine always works through plug-ins in alphabetical order of name, whatever order the config
lists them in, and breaks ties between events at the same second the same way. Together with
per-plug-in account numbers and random streams, that makes the config's order irrelevant: the
same seed and the same set of plug-ins always give exactly the same output (ADR 0007).

The engine keeps only one day of events in memory. The sink decides what to do with them: keep
them (tests), count them (the command line), or write them to Parquet day by day into monthly
folders (Phase 2 step 7), so even the full 24-month run never has to fit in memory.

Bank decisions feeding back to the agents (warnings, blocks) are added in Phase 2 step 6.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

import numpy as np
import numpy.typing as npt

from scamsim.config import SimConfig
from scamsim.events import EventBatch, EventType
from scamsim.plugins import DayContext, Plugin, PluginError, SetupContext, create
from scamsim.randomness import stream
from scamsim.world import World


class SimulationError(RuntimeError):
    """A plug-in produced events that break the rules."""


@dataclass(frozen=True, eq=False)
class DayResult:
    """One simulated day's events, ready to store."""

    day: int
    date: date
    month: int
    event_id: npt.NDArray[np.int64]  # unique across the whole run, in time order
    source: npt.NDArray[np.int16]  # which plug-in made each event: index into `plugins`
    #   (`plugins` is in alphabetical order, so the index never depends on the config order)
    events: EventBatch
    plugins: tuple[str, ...]


class Sink(Protocol):
    """Where each day's events go."""

    def write_day(self, result: DayResult) -> None: ...

    def end_month(self, month: int) -> None: ...

    def close(self) -> None: ...


@dataclass
class MemorySink:
    """Keeps every day in memory. For tests and small runs only."""

    days: list[DayResult] = field(default_factory=list)
    months_ended: list[int] = field(default_factory=list)
    closed: bool = False

    def write_day(self, result: DayResult) -> None:
        self.days.append(result)

    def end_month(self, month: int) -> None:
        self.months_ended.append(month)

    def close(self) -> None:
        self.closed = True


@dataclass
class MonthTotals:
    events: int = 0
    payments: int = 0
    payment_cents: int = 0


@dataclass
class SummarySink:
    """Keeps only monthly totals, so it can watch a full-size run without using memory."""

    months: dict[int, MonthTotals] = field(default_factory=dict)

    def write_day(self, result: DayResult) -> None:
        totals = self.months.setdefault(result.month, MonthTotals())
        payments = result.events.event_type == EventType.PAYMENT
        totals.events += len(result.events)
        totals.payments += int(payments.sum())
        totals.payment_cents += int(result.events.amount_cents[payments].sum())

    def end_month(self, month: int) -> None:
        self.months.setdefault(month, MonthTotals())

    def close(self) -> None:
        pass


class Simulation:
    def __init__(self, config: SimConfig, plugins: Sequence[Plugin] | None = None) -> None:
        self.config = config
        chosen = list(plugins) if plugins is not None else create(config.plugins)
        names = [p.name for p in chosen]
        prefixes = [p.prefix for p in chosen]
        if len(set(names)) != len(names) or len(set(prefixes)) != len(prefixes):
            raise PluginError(f"a plug-in name or account prefix is used twice: {names} {prefixes}")
        self.plugins = sorted(chosen, key=lambda p: p.name)  # alphabetical: config order is moot
        self.plugin_names = tuple(p.name for p in self.plugins)

    def run(self, sink: Sink, days: int | None = None) -> World:
        """Run the whole config (or only its first `days` days) and return the final world."""
        cfg = self.config
        world = World(cfg)
        for p in self.plugins:
            world.accounts.add_owner(p.name, p.prefix)
        for p in self.plugins:
            p.setup(SetupContext(world, stream(cfg.seed, "setup", p.name)))
        for p in self.plugins:
            p.link(SetupContext(world, stream(cfg.seed, "link", p.name)))
        next_id = 0
        for day in range(cfg.days if days is None else min(days, cfg.days)):
            result = self._one_day(world, day, next_id)
            next_id += len(result.events)
            sink.write_day(result)
            if cfg.is_last_day_of_month(day):
                sink.end_month(result.month)
        sink.close()
        return world

    def _one_day(self, world: World, day: int, first_id: int) -> DayResult:
        cfg = self.config
        batches = []
        for p in self.plugins:
            rng = stream(cfg.seed, "day", p.name, day)
            ctx = DayContext(day, cfg.date_of(day), cfg.month_of(day), world, rng)
            batch = p.step(ctx)
            problems = batch.problems(day)
            pay_or_payee = batch.event_type != EventType.LOGIN
            accounts = world.accounts
            if (
                not accounts.exists(batch.account_id).all()
                or not accounts.exists(batch.counterparty_id[pay_or_payee]).all()
            ):
                problems.append("an account that was never opened")
            if problems:
                raise SimulationError(f"plug-in {p.name!r} on day {day}: {'; '.join(problems)}")
            batches.append(batch)
        merged = EventBatch.concat(batches)
        source = np.repeat(np.arange(len(batches), dtype=np.int16), [len(b) for b in batches])
        # A stable sort keeps alphabetical plug-in order (and each plug-in's own order) for events
        # at the same second, so the same seed always gives exactly the same output.
        order = np.argsort(merged.ts, kind="stable")
        return DayResult(
            day=day,
            date=cfg.date_of(day),
            month=cfg.month_of(day),
            event_id=np.arange(first_id, first_id + len(merged), dtype=np.int64),
            source=source[order],
            events=merged.take(order),
            plugins=self.plugin_names,
        )
