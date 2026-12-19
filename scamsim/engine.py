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

**The live bank (Phase 4 step 2).** The stand-in bank decides each plug-in's batch as it comes,
including the bulk pass's whole day at once. The live bank scores payments with the scam model,
whose features must use only what happened earlier. So with a live bank (`bank.live`), each bulk
batch is decided step by step instead: at every step, that step's slice of every plug-in's bulk
events and every plug-in's `step_at` events are put together in time order, scored and decided at
once, and only then does each plug-in react. Runs with the stand-in bank are unchanged.

**Checkpoints (Phase 4 step 2).** `run(..., checkpoint=path)` saves the whole simulation (world,
agents, bank, sink) at the end of every month, over the previous save. `resume(path)` carries on
from the last finished month, so a long run that stops loses at most one simulated month. A
resumed run gives exactly the same output as one that never stopped.
"""

from __future__ import annotations

import pickle
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Protocol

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
        self,
        config: SimConfig,
        plugins: Sequence[Plugin] | None = None,
        bank: bool = True,
        bank_factory: Callable[[World, int], Bank] | None = None,
    ) -> None:
        self.config = config
        self.with_bank = bank  # False: no bank decisions at all (some engine tests)
        self.bank_factory = bank_factory  # None: the stand-in rules (scamsim/bank.py)
        self.bank: Bank | None = None
        # Truth side, never shown to the bank: which plug-in made each payment the bank decided
        # on (index into `plugins`), in the same order as the bank's decisions.
        self.decision_source: list[int] = []
        chosen = list(plugins) if plugins is not None else create(config.plugins)
        names = [p.name for p in chosen]
        prefixes = [p.prefix for p in chosen]
        if len(set(names)) != len(names) or len(set(prefixes)) != len(prefixes):
            raise PluginError(f"a plug-in name or account prefix is used twice: {names} {prefixes}")
        self.plugins = sorted(chosen, key=lambda p: p.name)  # alphabetical: config order is moot
        self.plugin_names = tuple(p.name for p in self.plugins)

    def run(self, sink: Sink, days: int | None = None, checkpoint: Path | None = None) -> World:
        """Run the whole config (or only its first `days` days) and return the final world.
        With `checkpoint`, the run is saved there at the end of every month (see `resume`)."""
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
        if not self.with_bank:
            self.bank = None
        elif self.bank_factory is not None:
            self.bank = self.bank_factory(world, cfg.seed)
        else:
            self.bank = Bank(world, cfg.seed)
        state = _State(0, 0, EventBatch.empty(), days)
        return self._days(world, sink, state, checkpoint)

    def _days(self, world: World, sink: Sink, state: _State, checkpoint: Path | None) -> World:
        cfg = self.config
        last = cfg.days if state.days is None else min(state.days, cfg.days)
        for day in range(state.next_day, last):
            result = self._one_day(world, day, state.next_id, state.carry)
            state.next_id += len(result.events)
            last_step = day * SECONDS_PER_DAY + SECONDS_PER_DAY - cfg.step_seconds
            # the previous day's last step, shown at step 0
            state.carry = result.events.take(np.flatnonzero(result.events.ts >= last_step))
            state.next_day = day + 1
            sink.write_day(result)
            if cfg.is_last_day_of_month(day):
                sink.end_month(result.month)
                if checkpoint is not None and state.next_day < last:
                    _save(checkpoint, (self, world, sink, state, result.month))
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
            self.decision_source.extend([self.plugins.index(p)] * len(rows))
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
        if self.bank is not None and self.bank.live:
            return self._one_day_live(world, day, first_id, carry)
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

    def _one_day_live(self, world: World, day: int, first_id: int, carry: EventBatch) -> DayResult:
        """One day with the live bank: every step's events are decided together, in time order."""
        cfg = self.config
        date_, month = cfg.date_of(day), cfg.month_of(day)
        bulk: list[tuple[EventBatch, DayContext]] = []
        for p in self.plugins:
            ctx = DayContext(day, date_, month, world, stream(cfg.seed, "day", p.name, day))
            batch = p.step(ctx)
            self._check(world, p.name, batch, day, None)
            # sorted by time (stable, so events at the same second keep their order)
            bulk.append((batch.take(np.argsort(batch.ts, kind="stable")), ctx))
        parts: list[tuple[EventBatch, int]] = []
        seen = carry
        for step in range(cfg.steps_per_day):
            start = day * SECONDS_PER_DAY + step * cfg.step_seconds
            end = start + cfg.step_seconds
            todo: list[tuple[EventBatch, DayContext | StepContext, int]] = []
            for i, (batch, day_ctx) in enumerate(bulk):
                lo, hi = np.searchsorted(batch.ts, [start, end])
                todo.append((batch.take(np.arange(lo, hi)), day_ctx, i))
            for i, p in enumerate(self.plugins):
                rng = stream(cfg.seed, "step", p.name, day, step)
                step_ctx = StepContext(day, date_, month, step, cfg.step_seconds, world, rng, seen)
                batch = p.step_at(step_ctx)
                self._check(world, p.name, batch, day, (start, end))
                todo.append((batch, step_ctx, i))
            # Plug-in by plug-in, bulk slice before step events: the order the day's merge uses.
            todo.sort(key=lambda t: t[2])
            made = self._decide_live(todo)
            assert self.bank is not None  # noqa: S101 - only called with a live bank
            self.bank.commit(end)
            parts.extend(made)
            seen, _ = _merge(made)
        parts.sort(key=lambda part: part[1])  # stable: keeps each plug-in's parts in time order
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

    def _decide_live(
        self, todo: list[tuple[EventBatch, DayContext | StepContext, int]]
    ) -> list[tuple[EventBatch, int]]:
        """Score and decide all of a step's events at once (in time order), then let each
        plug-in react to its own; payments that don't go ahead are taken out."""
        bank: Any = self.bank
        batches = [b for b, _, _ in todo]
        sizes = np.array([len(b) for b in batches], dtype=np.int64)
        if not sizes.sum():
            return [(b, i) for b, _, i in todo]
        events = EventBatch.concat(batches)
        part = np.repeat(np.arange(len(todo)), sizes)
        order = np.lexsort((np.arange(len(events)), part, events.ts))
        d = bank.decide_events(events.take(order))
        # Back to each part's own positions.
        action, arm, group = np.empty_like(d.action), np.empty_like(d.arm), np.empty_like(d.group)
        band, score = np.empty_like(d.band), np.empty_like(d.score)
        features = np.empty_like(d.features)
        action[order], arm[order], group[order] = d.action, d.arm, d.group
        band[order], score[order], features[order] = d.band, d.score, d.features
        out: list[tuple[EventBatch, int]] = []
        start = 0
        for k, (batch, ctx, i) in enumerate(todo):
            stop = start + int(sizes[k])
            a, m, g = action[start:stop], arm[start:stop], group[start:stop]
            rows = np.flatnonzero(a != 0)
            if len(rows):
                p = self.plugins[i]
                go = np.asarray(p.react(ctx, rows, a[rows], m[rows], g[rows]), dtype=bool)
                bank.record(batch, rows, a, m, go, g, band[start:stop], score[start:stop])
                bank.record_features(rows, features[start:stop])
                self.decision_source.extend([i] * len(rows))
                keep = np.ones(len(batch), dtype=bool)
                keep[rows[~go]] = False
                batch = batch.take(np.flatnonzero(keep))
            if len(batch):
                bank.learn(batch)
            out.append((batch, i))
            start = stop
        return out


@dataclass
class _State:
    """Where a run has got to (saved in checkpoints)."""

    next_day: int
    next_id: int
    carry: EventBatch
    days: int | None


def _save(path: Path, saved: tuple[Any, ...]) -> None:
    """Write the checkpoint next to the old one, then swap it in (never a half-written file)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("wb") as f:
        pickle.dump(saved, f, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(path)


def resume(checkpoint: Path) -> tuple[Simulation, Sink, World]:
    """Carry on a run from its last checkpoint (the end of its last finished month).

    Anything the sink wrote after that month is removed first (`forget_after`), so the files end
    up exactly as if the run had never stopped. Only open checkpoints this project wrote: loading
    a pickle runs code."""
    with checkpoint.open("rb") as f:
        sim, world, sink, state, month = pickle.load(f)  # noqa: S301 - our own file
    forget = getattr(sink, "forget_after", None)
    if forget is not None:
        forget(month)
    sim._days(world, sink, state, checkpoint)
    return sim, sink, world


def _merge(parts: Sequence[tuple[EventBatch, int]]) -> tuple[EventBatch, npt.NDArray[np.int16]]:
    """Join batches and sort by (time, plug-in, position in `parts`): always the same order."""
    events = EventBatch.concat([b for b, _ in parts])
    source = np.repeat(np.array([i for _, i in parts], dtype=np.int16), [len(b) for b, _ in parts])
    order = np.lexsort((np.arange(len(events)), source, events.ts))
    return events.take(order), source[order]
