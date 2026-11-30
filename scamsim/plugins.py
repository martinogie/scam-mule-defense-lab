"""The plug-in interface: every kind of agent joins the simulated bank the same way.

See ADR 0006 (why plug-ins) and ADR 0007 (the design).

A plug-in is one kind of agent: ordinary customers, small businesses, scammers, mules, and later
the AML Lab's laundering agents. The engine knows nothing about any of them. Each day it asks each
plug-in, in the order the config lists them, for that day's events. So a new kind of agent is a new
plug-in class plus one line in the config; the engine and the other plug-ins don't change.

Two ways to write a plug-in, because the agents are very different in number (ADR 0007):

- **In bulk** (subclass `Plugin`): ordinary customers number about 200,000. Their plug-in works on
  all of them at once with NumPy arrays: "draw today's card payments for everyone" is one
  calculation, not 200,000 small ones.
- **One by one** (subclass `IndividualAgents`): scammers and mules are rare (hundreds, not
  hundreds of thousands) but have rich, changing behaviour: grooming a victim for weeks, switching
  tactics after a block. Each is a small Python object with its own memory, which is easier to
  write and to explain, and still fast because there are few of them.

Plug-ins register themselves by name with `@register`, and the config's `plugins:` list picks
which ones run. Another project can register its own plug-in from its own code.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import ClassVar, Protocol

import numpy as np

from scamsim.events import SECONDS_PER_DAY, Event, EventBatch
from scamsim.world import World


class PluginError(ValueError):
    """A plug-in is unknown, named twice, or broke the rules."""


@dataclass(frozen=True)
class SetupContext:
    """What a plug-in gets once, before day 0."""

    world: World
    rng: np.random.Generator  # this plug-in's own setup stream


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


class Plugin(ABC):
    """One kind of agent. Subclass it, give it a `name`, and fill in `step`."""

    name: ClassVar[str]

    def setup(self, ctx: SetupContext) -> None:  # noqa: B027 - optional hook, empty on purpose
        """Create this plug-in's agents and open their accounts. Optional."""

    @abstractmethod
    def step(self, ctx: DayContext) -> EventBatch:
        """Everything this plug-in's agents do today."""


class IndividualAgent(Protocol):
    """A rare agent with its own memory, e.g. one scammer."""

    def act(self, ctx: DayContext) -> Iterable[Event]: ...


class IndividualAgents(Plugin):
    """A plug-in whose agents are individual objects, asked one by one, in a fixed order."""

    def __init__(self) -> None:
        self.agents: list[IndividualAgent] = []

    def step(self, ctx: DayContext) -> EventBatch:
        return EventBatch.from_events([e for agent in self.agents for e in agent.act(ctx)])


REGISTRY: dict[str, type[Plugin]] = {}


def register[P: type[Plugin]](cls: P) -> P:
    """Class decorator: make a plug-in available to configs under its `name`."""
    name = getattr(cls, "name", "")
    if not name:
        raise PluginError(f"{cls.__name__} needs a non-empty `name`")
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
