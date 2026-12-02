"""The scammers plug-in (prefix S): scammer gangs and their victims' payments (Phase 2 step 4).

In `link` (when every customer and business exists) it plans all of the run's scam cases
(scamsim.scam_plan): victims, contact days, grooming, payments. It also opens the gangs'
receiving accounts at other banks. Then, at every intra-day step, it sends the events due in
that hour: new payees, payments, and job scams' fake checks.

Rare agents with memory (ADR 0007): each case is one victim and one gang, and the plan is its
memory. The events are sent in bulk from the time-ordered schedule, instead of asking every case
every hour, which keeps the 24 steps a day cheap. Step 6 adds reactions: a warned or blocked victim
may stop, and its remaining payments are cancelled.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from scamsim.calibration import load_targets
from scamsim.events import EventBatch
from scamsim.mules import SETTINGS as MULE_SETTINGS
from scamsim.mules import Roster
from scamsim.plugins import Plugin, PluginError, SetupContext, StepContext, register
from scamsim.population import Businesses, Customers
from scamsim.scam_plan import Plan, plan
from scamsim.world import AccountKind


@dataclass
class ScamBook:
    """The scam plan, published for other plug-ins to read during the run."""

    plan: Plan | None = None


def victim_rate() -> float:
    value = load_targets().get("annual_scam_victim_rate").value
    assert value is not None  # noqa: S101 - an approved numeric assumption
    return value


@register
class ScammersPlugin(Plugin):
    name = "scammers"
    prefix = "S"

    def setup(self, ctx: SetupContext) -> None:
        # Published now, filled in `link`; the mules plug-in reads it from the run phase on (to find
        # job-scam victims to recruit), when every plug-in's link is finished.
        self.book = ScamBook()
        ctx.world.publish(self.name, self.book)

    def link(self, ctx: SetupContext) -> None:
        people = ctx.world.table("customers")
        firms = ctx.world.table("businesses")
        if not isinstance(people, Customers):
            raise PluginError("the scammers plug-in needs the customers plug-in (its victims)")
        cfg = ctx.world.config

        def open_accounts(count: int) -> np.ndarray:
            # Receiving accounts at other banks, many of them opened recently (young accounts).
            opened = -ctx.rng.integers(5, 900, size=count)
            return ctx.world.accounts.open(count, AccountKind.EXTERNAL, opened, self.name)

        self.plan: Plan = plan(
            people,
            firms if isinstance(firms, Businesses) else None,
            cfg.days,
            cfg.start_date,
            victim_rate(),
            ctx.rng,
            open_accounts,
            roster if isinstance(roster := ctx.world.table("mules"), Roster) else None,
            MULE_SETTINGS.own_victim_share,
        )
        self.book.plan = self.plan

    def step_at(self, ctx: StepContext) -> EventBatch:
        s = self.plan.schedule
        lo, hi = np.searchsorted(s.ts, [ctx.start, ctx.end])
        if lo == hi:
            return EventBatch.empty()
        return EventBatch.of(
            ts=s.ts[lo:hi],
            event_type=s.kind[lo:hi],
            account_id=s.payer[lo:hi],
            counterparty_id=s.payee[lo:hi],
            amount_cents=s.cents[lo:hi],
            rail=s.rail[lo:hi],
        )
