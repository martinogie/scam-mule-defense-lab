"""The engine: runs the simulated bank one day at a time and hands each day's events to a sink.

Before day 0, every plug-in gets its own account prefix, then runs `setup` (its own agents and
accounts), then `link` (looking at everyone's accounts).

Each day:
1. **Bulk pass.** Every plug-in's `step` produces its whole day at once (ordinary customers).
2. **Intra-day steps** (hourly by default). At each step every plug-in's `step_at` is shown the
   same `new_events`: all plug-ins' events from the previous step (bulk events included, by their
   times; step 0 sees the last step of the day before). What it does now, others see at the next
   step. So money landing in a mule's account at 10:15 can be forwarded at 13:00 the same day.
3. Every batch is checked (times inside its day or step, amounts, accounts) and the engine stops
   with the plug-in's name if anything is wrong.
4. The day's events are merged and sorted by time, given ids that keep counting up across the
   run, and sent to the sink.

The engine always works through plug-ins in alphabetical order of name, whatever order the config
lists them in, and breaks ties between events at the same second the same way. Because every
plug-in sees the same `new_events` at a step, and account numbers and random streams are per
plug-in, the config's order is irrelevant: the same seed and the same set of plug-ins always give
exactly the same output (ADR 0007).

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

from scamsim.bank import Bank
from scamsim.config import SimConfig
from scamsim.events import SECONDS_PER_DAY, EventBatch, EventType
from scamsim.plugins import DayContext, Plugin, PluginError, SetupContext, StepContext, create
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


class TeeSink:
    """Hands every day to several sinks, e.g. monthly totals and calibration measures at once."""

    def __init__(self, *sinks: Sink) -> None:
        self.sinks = sinks

    def write_day(self, result: DayResult) -> None:
        for s in self.sinks:
            s.write_day(result)

    def end_month(self, month: int) -> None:
        for s in self.sinks:
            s.end_month(month)

    def close(self) -> None:
        for s in self.sinks:
            s.close()


class Simulation:
    def __init__(
        self, config: SimConfig, plugins: Sequence[Plugin] | None = None, bank: bool = True
    ) -> None:
        self.config = config
        self.with_bank = bank  # False: no bank decisions at all (some engine tests)
        self.bank: Bank | None = None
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
        self.world = world  # for sinks that need to look things up while the run goes on
        for p in self.plugins:
            world.accounts.add_owner(p.name, p.prefix)
        for p in self.plugins:
            p.setup(SetupContext(world, stream(cfg.seed, "setup", p.name)))
        world.phase = "link"
        for p in self.plugins:
            p.link(SetupContext(world, stream(cfg.seed, "link", p.name)))
        world.phase = "run"
        self.bank = Bank(world, cfg.seed) if self.with_bank else None
        next_id = 0
        carry = EventBatch.empty()  # the previous day's last step, shown at step 0
        for day in range(cfg.days if days is None else min(days, cfg.days)):
            result = self._one_day(world, day, next_id, carry)
            next_id += len(result.events)
            last_step = day * SECONDS_PER_DAY + SECONDS_PER_DAY - cfg.step_seconds
            carry = result.events.take(np.flatnonzero(result.events.ts >= last_step))
            sink.write_day(result)
            if cfg.is_last_day_of_month(day):
                sink.end_month(result.month)
        sink.close()
        return world

    def _check(
        self, world: World, name: str, batch: EventBatch, day: int, window: tuple[int, int] | None
    ) -> None:
        if len(batch) == 0:  # most plug-ins do nothing in most hours: nothing to check
            return
        problems = batch.problems(day)
        if window is not None and np.any((batch.ts < window[0]) | (batch.ts >= window[1])):
            problems.append(f"times outside step {self._step_label(window[0])}")
        pay_or_payee = np.isin(
            batch.event_type,
            [int(EventType.PAYMENT), int(EventType.NEW_PAYEE), int(EventType.REPORT)],
        )
        accounts = world.accounts
        if (
            not accounts.exists(batch.account_id).all()
            or not accounts.exists(batch.counterparty_id[pay_or_payee]).all()
        ):
            problems.append("an account that was never opened")
        else:
            # Money moves (and new payees) need both accounts open that day. A report may name an
            # account that has closed since: victims often report after the mule account is gone.
            moving = np.isin(batch.event_type, [int(EventType.PAYMENT), int(EventType.NEW_PAYEE)])
            others = batch.counterparty_id[moving]
            if (
                not accounts.is_open(batch.account_id, day).all()
                or not accounts.is_open(others, day).all()
            ):
                problems.append("an account that isn't open that day (not yet opened, or closed)")
        if problems:
            raise SimulationError(f"plug-in {name!r} on day {day}: {'; '.join(problems)}")

    def _decide(self, p: Plugin, ctx: DayContext | StepContext, batch: EventBatch) -> EventBatch:
        """The bank looks at the plug-in's payments; the plug-in's agents react to its decisions;
        payments that don't go ahead are taken out. The bank also reads any reports."""
        if self.bank is None or len(batch) == 0:
            return batch
        action, arm, group = self.bank.decide(batch)
        rows = np.flatnonzero(action != 0)
        if len(rows):
            go = np.asarray(p.react(ctx, rows, action[rows], arm[rows], group[rows]), dtype=bool)
            self.bank.record(batch, rows, action, arm, go, group)
            keep = np.ones(len(batch), dtype=bool)
            keep[rows[~go]] = False
            batch = batch.take(np.flatnonzero(keep))
        self.bank.learn(batch)
        return batch

    def _step_label(self, start: int) -> str:
        def clock(seconds: int) -> str:
            return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}"

        seconds = start % SECONDS_PER_DAY
        return f"{clock(seconds)}-{clock(seconds + self.config.step_seconds)}"

    def _one_day(self, world: World, day: int, first_id: int, carry: EventBatch) -> DayResult:
        cfg = self.config
        date_, month = cfg.date_of(day), cfg.month_of(day)
        # parts: (events, plug-in index), listed plug-in by plug-in in alphabetical order with each
        # plug-in's bulk events first, then its steps in order. Sorting by (time, plug-in, position)
        # then gives one fixed order whatever the config said.
        parts: list[tuple[EventBatch, int]] = []
        for i, p in enumerate(self.plugins):
            rng = stream(cfg.seed, "day", p.name, day)
            day_ctx = DayContext(day, date_, month, world, rng)
            batch = p.step(day_ctx)
            self._check(world, p.name, batch, day, None)
            parts.append((self._decide(p, day_ctx, batch), i))
        if self.bank is not None:
            self.bank.commit(day * SECONDS_PER_DAY)
        bulk, _ = _merge(parts)  # sorted by time, so each step's slice is a quick lookup
        seen = carry
        for step in range(cfg.steps_per_day):
            start = day * SECONDS_PER_DAY + step * cfg.step_seconds
            made: list[tuple[EventBatch, int]] = []
            for i, p in enumerate(self.plugins):
                rng = stream(cfg.seed, "step", p.name, day, step)
                ctx = StepContext(day, date_, month, step, cfg.step_seconds, world, rng, seen)
                batch = p.step_at(ctx)
                self._check(world, p.name, batch, day, (start, start + cfg.step_seconds))
                made.append((self._decide(p, ctx, batch), i))
            if self.bank is not None:
                self.bank.commit(start + cfg.step_seconds)
            parts.extend(made)
            # What everyone sees next step: this step's bulk events plus what plug-ins just did.
            lo, hi = np.searchsorted(bulk.ts, [start, start + cfg.step_seconds])
            seen, _ = _merge([(bulk.take(np.arange(lo, hi)), -1), *made])
        parts.sort(key=lambda part: part[1])  # stable: keeps bulk-then-steps within a plug-in
        merged, source = _merge(parts)
        return DayResult(
            day=day,
            date=date_,
            month=month,
            event_id=np.arange(first_id, first_id + len(merged), dtype=np.int64),
            source=source,
            events=merged,
            plugins=self.plugin_names,
        )


def _merge(parts: Sequence[tuple[EventBatch, int]]) -> tuple[EventBatch, npt.NDArray[np.int16]]:
    """Join batches and sort by (time, plug-in, position in `parts`): always the same order."""
    events = EventBatch.concat([b for b, _ in parts])
    source = np.repeat(np.array([i for _, i in parts], dtype=np.int16), [len(b) for b, _ in parts])
    order = np.lexsort((np.arange(len(events)), source, events.ts))
    return events.take(order), source[order]
