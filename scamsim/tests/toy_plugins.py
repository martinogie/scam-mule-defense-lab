"""Toy plug-ins for the engine tests: one bulk, one one-by-one, and a "laundering" newcomer.

They are deliberately simple and are not the real agents (those start in Phase 2 step 2).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np

from scamsim.events import SECONDS_PER_DAY, Event, EventBatch, EventType, Rail
from scamsim.plugins import DayContext, IndividualAgents, Plugin, SetupContext
from scamsim.world import AccountKind


class ToyShoppers(Plugin):
    """Bulk: every customer has a 30% chance of one card payment a day, drawn all at once."""

    name = "toy_shoppers"
    prefix = "C"

    def setup(self, ctx: SetupContext) -> None:
        n = ctx.world.config.customers
        opened = -ctx.rng.integers(0, 3650, size=n)  # opened up to 10 years before day 0
        self.customers = ctx.world.accounts.open(n, AccountKind.CUSTOMER, opened, self.name)
        self.shops = ctx.world.accounts.open(20, AccountKind.EXTERNAL, -5000, self.name)

    def step(self, ctx: DayContext) -> EventBatch:
        rng = ctx.rng
        buyers = self.customers[rng.random(len(self.customers)) < 0.3]
        n = len(buyers)
        return EventBatch.of(
            ts=ctx.day_start + rng.integers(0, SECONDS_PER_DAY, size=n),
            event_type=np.full(n, EventType.PAYMENT),
            account_id=buyers,
            counterparty_id=rng.choice(self.shops, size=n),
            amount_cents=rng.integers(100, 20_000, size=n),
            rail=np.full(n, Rail.CARD),
        )


@dataclass
class ToyMule:
    """One by one: logs in daily and forwards money every third day."""

    account: int
    out: int
    forwarded: int = 0

    def act(self, ctx: DayContext) -> Iterable[Event]:
        yield Event(ctx.day_start + 3600, EventType.LOGIN, self.account)
        if ctx.day % 3 == 0:
            amount = int(ctx.rng.integers(50_000, 300_000))
            self.forwarded += amount
            yield Event(
                ctx.day_start + 3700, EventType.PAYMENT, self.account, self.out, amount, Rail.P2P
            )


class ToyMules(IndividualAgents):
    name = "toy_mules"
    prefix = "M"

    def setup(self, ctx: SetupContext) -> None:
        accounts = ctx.world.accounts.open(5, AccountKind.CUSTOMER, -100, self.name)
        out = ctx.world.accounts.open(1, AccountKind.EXTERNAL, -1000, self.name)
        self.agents = [ToyMule(int(a), int(out[0])) for a in accounts]


@dataclass
class ToyLaunderer:
    account: int
    out: int

    def act(self, ctx: DayContext) -> Iterable[Event]:
        if ctx.rng.random() < 0.5:
            yield Event(ctx.day_start + 7200, EventType.NEW_PAYEE, self.account, self.out)


class ToyLaundering(IndividualAgents):
    """Stands in for the AML Lab's laundering agents: added without touching the engine.

    In `link` each launderer picks a customer account (from another plug-in) to send money to,
    which only works the same in every order because `link` runs after everyone's `setup`.
    """

    name = "toy_laundering"
    prefix = "L"

    def setup(self, ctx: SetupContext) -> None:
        self.accounts = ctx.world.accounts.open(3, AccountKind.BUSINESS, -400, self.name)

    def link(self, ctx: SetupContext) -> None:
        customers = ctx.world.accounts.ids(kind=AccountKind.CUSTOMER)
        picked = ctx.rng.choice(customers, size=len(self.accounts), replace=False)
        self.agents = [
            ToyLaunderer(int(a), int(c)) for a, c in zip(self.accounts, picked, strict=True)
        ]
