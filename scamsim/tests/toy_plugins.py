"""Toy plug-ins for the engine tests: one bulk, one one-by-one, and a "laundering" newcomer.

They are deliberately simple and are not the real agents (those start in Phase 2 step 2).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np

from scamsim.events import SECONDS_PER_DAY, Event, EventBatch, EventType, Rail
from scamsim.plugins import DayContext, IndividualAgents, Plugin, SetupContext, StepContext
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
    """One by one: logs in daily at 01:00 and sends money out every third day."""

    account: int
    out: int
    forwarded: int = 0

    def act(self, ctx: StepContext) -> Iterable[Event]:
        if ctx.step != 1:  # acts in the 01:00-02:00 step only
            return
        yield Event(ctx.start, EventType.LOGIN, self.account)
        if ctx.day % 3 == 0:
            amount = int(ctx.rng.integers(50_000, 300_000))
            self.forwarded += amount
            yield Event(
                ctx.start + 100, EventType.PAYMENT, self.account, self.out, amount, Rail.P2P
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

    def act(self, ctx: StepContext) -> Iterable[Event]:
        if ctx.step == 2 and ctx.rng.random() < 0.5:
            yield Event(ctx.start, EventType.NEW_PAYEE, self.account, self.out)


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


# --- Same-day reactions: a scammer's victim pays a mule, the mule forwards it hours later --------

HOUR = 3600


class ToyScammer(IndividualAgents):
    """Makes its "victim" pay the mule's account once, at `hour`:`minute` on day 0."""

    name = "toy_scammer"
    prefix = "S"

    def __init__(self, hour: int = 10, minute: int = 15) -> None:
        super().__init__()
        self.hour, self.minute = hour, minute

    def setup(self, ctx: SetupContext) -> None:
        self.victim = int(ctx.world.accounts.open(1, AccountKind.CUSTOMER, -2000, self.name)[0])

    def link(self, ctx: SetupContext) -> None:
        self.mule_account = int(ctx.world.accounts.ids(owner="toy_forwarding_mule")[0])

    def step_at(self, ctx: StepContext) -> EventBatch:
        if (ctx.day, ctx.step) != (0, self.hour):
            return EventBatch.empty()
        payment = Event(
            ctx.start + self.minute * 60,
            EventType.PAYMENT,
            self.victim,
            self.mule_account,
            250_000,
            Rail.P2P,
        )
        return EventBatch.from_events([payment])


class ToyForwardingMule(IndividualAgents):
    """Forwards each payment it receives `delay_hours` after it landed (never before it sees it)."""

    name = "toy_forwarding_mule"
    prefix = "M"

    def __init__(self, delay_hours: float = 3) -> None:
        super().__init__()
        self.delay = int(delay_hours * HOUR)
        self.pending: list[tuple[int, int]] = []  # (when to forward, amount)

    def setup(self, ctx: SetupContext) -> None:
        self.account = int(ctx.world.accounts.open(1, AccountKind.CUSTOMER, -30, self.name)[0])
        self.out = int(ctx.world.accounts.open(1, AccountKind.EXTERNAL, -30, self.name)[0])

    def step_at(self, ctx: StepContext) -> EventBatch:
        received = ctx.payments_into([self.account])
        self.pending += [
            (int(t) + self.delay, int(a))
            for t, a in zip(received.ts, received.amount_cents, strict=True)
        ]
        due = [(when, amount) for when, amount in self.pending if when < ctx.end]
        self.pending = [p for p in self.pending if p[0] >= ctx.end]
        return EventBatch.from_events(
            [
                Event(
                    max(when, ctx.start),
                    EventType.PAYMENT,
                    self.account,
                    self.out,
                    amount,
                    Rail.P2P,
                )
                for when, amount in due
            ]
        )
