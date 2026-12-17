"""The plug-in interface: every kind of agent joins the simulated bank the same way.

See ADR 0006 (why plug-ins) and ADR 0007 (the design).

A plug-in is one kind of agent: ordinary customers, small businesses, scammers, mules, and later
the AML Lab's laundering agents. The engine knows nothing about any of them. Each day it asks each
plug-in for that day's events. So a new kind of agent is a new plug-in class plus one line in the
config; the engine and the other plug-ins don't change.

**The order of the config's list never matters** (ADR 0007). Three rules make that true:

1. Each plug-in numbers its own accounts with its own prefix and counter (C-000001, M-000001, ...).
2. Setup has two phases. In `setup` a plug-in creates its agents and opens its OWN accounts; in
   `link` (after every plug-in's setup) it may look at everyone's accounts, e.g. scammers choosing
   victims among the customers. Each sees the same world whatever the order.
3. Plug-ins affect each other only through events, and only at the next intra-day step. A day is
   split into steps (hourly by default, `steps_per_day` in the config). At every step, every
   plug-in is shown the same thing: all events from the previous step, from all plug-ins. So a
   payment landing in a mule's account at 10:15 is seen at the 11:00 step, and the mule can
   forward it that afternoon, the same day, whatever the plug-in order.

Two ways to write a plug-in, because the agents are very different in number (ADR 0007):

- **In bulk, once a day** (subclass `Plugin`, fill in `step`): ordinary customers number about
  200,000. Their plug-in works on all of them at once with NumPy arrays: "draw today's card
  payments for everyone" is one calculation, not 200,000 small ones. Its events are spread through
  the day by their times, and others see them step by step like any other event.
- **One by one, at every intra-day step** (subclass `IndividualAgents`): scammers and mules are
  rare (hundreds, not hundreds of thousands) but have rich, changing behaviour: grooming a victim
  for weeks, forwarding money within hours, switching tactics after a block. Each is a small Python
  object with its own memory, asked at each step (`step_at`), which is easier to write and explain,
  and still fast because there are few of them.

Plug-ins register themselves by name with `@register`, and the config's `plugins:` list picks
which ones run. Another project can register its own plug-in from its own code.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import ClassVar, Protocol

import numpy as np
import numpy.typing as npt

from scamsim.events import SECONDS_PER_DAY, Event, EventBatch, EventType
from scamsim.world import PREFIX, World


class PluginError(ValueError):
    """A plug-in is unknown, named twice, or broke the rules."""


@dataclass(frozen=True)
class SetupContext:
    """What a plug-in gets in `setup` and in `link`, before day 0."""

    world: World
    rng: np.random.Generator  # this plug-in's own stream for this phase


@dataclass(frozen=True)
class DayContext:
    """What a plug-in gets each day."""

    day: int  # 0 = the first day of the run
    date: date
    month: int  # 0 = the first month of the run
    world: World
    rng: np.random.Generator  # this plug-in's own stream for this day

    @property
    def day_start(self) -> int:
        """The first second of today, in the run's clock (seconds since day 0, 00:00)."""
        return self.day * SECONDS_PER_DAY


@dataclass(frozen=True)
class StepContext:
    """What a plug-in gets at each intra-day step."""

    day: int
    date: date
    month: int
    step: int  # 0 = the step starting at midnight; with 24 steps, step 10 starts at 10:00
    step_seconds: int
    world: World
    rng: np.random.Generator  # this plug-in's own stream for this day and step
    new_events: EventBatch  # every plug-in's events from the previous step, in time order

    @property
    def start(self) -> int:
        """The first second of this step; events made now must be in [start, end)."""
        return self.day * SECONDS_PER_DAY + self.step * self.step_seconds

    @property
    def end(self) -> int:
        return self.start + self.step_seconds

    def payments_into(self, accounts: Iterable[int]) -> EventBatch:
        """The new payments that landed in any of `accounts` (e.g. a mule's)."""
        e = self.new_events
        keep = (e.event_type == EventType.PAYMENT) & np.isin(e.counterparty_id, list(accounts))
        return e.take(np.flatnonzero(keep))


class Plugin:
    """One kind of agent. Give it a `name` and a `prefix`; fill in `step` and/or `step_at`."""

    name: ClassVar[str]
    prefix: ClassVar[str]  # 1-3 capital letters for its account numbers, e.g. "C" -> C-000001

    def setup(self, ctx: SetupContext) -> None:
        """Create this plug-in's agents and open their own accounts. Optional."""

    def link(self, ctx: SetupContext) -> None:
        """After everyone's setup: look at other plug-ins' accounts (e.g. pick victims)."""

    def step(self, ctx: DayContext) -> EventBatch:
        """Bulk mode: everything this plug-in's agents do today, decided at the start of the day."""
        return EventBatch.empty()

    def step_at(self, ctx: StepContext) -> EventBatch:
        """Intra-day mode: what the agents do during this step, after seeing `ctx.new_events`."""
        return EventBatch.empty()

    def react(
        self,
        ctx: DayContext | StepContext,
        rows: npt.NDArray[np.int64],
        action: npt.NDArray[np.int8],
        arm: npt.NDArray[np.int8],
        group: npt.NDArray[np.int8] | None = None,
    ) -> npt.NDArray[np.bool_]:
        """The bank warned, held or blocked some of the payments this plug-in just made.

        `rows` index the batch this plug-in returned; `action` is the bank's decision for each
        (scamsim.bank.Action: 1 warn, 2 hold and call, 3 block), `arm` the warning arm and
        `group` the bank's guess of the scam group (scamsim.scam_groups), which picks the message
        of a scam-specific warning. Return
        which payments still go ahead. By default warned and held payments go ahead, blocked ones
        don't; plug-ins override this to make their agents react (Phase 2 step 6).
        """
        return np.asarray(action != 3)


class IndividualAgent(Protocol):
    """A rare agent with its own memory, e.g. one scammer."""

    def act(self, ctx: StepContext) -> Iterable[Event]: ...


class IndividualAgents(Plugin):
    """A plug-in whose agents are individual objects, asked one by one at every step."""

    def __init__(self) -> None:
        self.agents: list[IndividualAgent] = []

    def step_at(self, ctx: StepContext) -> EventBatch:
        return EventBatch.from_events([e for agent in self.agents for e in agent.act(ctx)])


REGISTRY: dict[str, type[Plugin]] = {}


def register[P: type[Plugin]](cls: P) -> P:
    """Class decorator: make a plug-in available to configs under its `name`."""
    name = getattr(cls, "name", "")
    if not name:
        raise PluginError(f"{cls.__name__} needs a non-empty `name`")
    if not PREFIX.fullmatch(getattr(cls, "prefix", "")):
        raise PluginError(f"{cls.__name__} needs a `prefix` of 1-3 capital letters")
    if REGISTRY.get(name, cls) is not cls:
        raise PluginError(f"two different plug-ins are called {name!r}")
    REGISTRY[name] = cls
    return cls


def create(names: Sequence[str]) -> list[Plugin]:
    """New instances of the named plug-ins, in the given order."""
    unknown = [n for n in names if n not in REGISTRY]
    if unknown:
        raise PluginError(f"unknown plug-in(s) {unknown}; known: {sorted(REGISTRY)}")
    return [REGISTRY[n]() for n in names]
