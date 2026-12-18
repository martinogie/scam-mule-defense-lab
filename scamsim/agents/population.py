"""The bank's ordinary population as plug-ins: customers, small businesses, other banks' accounts.

All three are bulk plug-ins (ADR 0007). Step 2 built the population; from step 3 customers and
businesses make their everyday payments each day (scamsim.behaviour). Outside accounts don't act
on their own: their salaries, refunds and sales show up as the other side of those payments.

- `customers` (C-): retail customers and their accounts, built by scamsim.population. Publishes
  its table in setup; in `link` each customer gets usual payees among billers, other customers,
  people at other banks and local businesses.
- `businesses` (B-): small businesses with a size, suppliers and staff. In `link` it reads the
  customers' table to hire staff among employed customers (a quarter of staff bank here).
- `outside` (E-): accounts at other banks with a role (billers, merchants, employers, suppliers,
  private people), so payees, salaries and suppliers have somewhere real-looking to point.

Who reads what is order-safe: tables are published in setup and read in link (scamsim.world).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

from scamsim.behaviour import BusinessBehaviour, CustomerBehaviour
from scamsim.events import SECONDS_PER_DAY, EventBatch
from scamsim.identity import BUSINESS_PHONE
from scamsim.identity import assign as assign_identities
from scamsim.payees import PayeeBook
from scamsim.plugins import DayContext, Plugin, PluginError, SetupContext, StepContext, register
from scamsim.population import (
    PAYEE_MIX,
    SUPPLIER_HERE_SHARE,
    Businesses,
    Customers,
    Employment,
    PopulationTargets,
    assign_staff,
    build_businesses,
    build_customers,
    build_links,
    draw_metros,
    load_metros,
    outside_counts,
)
from scamsim.session import SETTINGS as SESSION
from scamsim.session import session_rng, with_sessions
from scamsim.truth import ARMS, load_effects
from scamsim.world import AccountKind


@register
class CustomersPlugin(Plugin):
    name = "customers"
    prefix = "C"

    def setup(self, ctx: SetupContext) -> None:
        cfg = ctx.world.config
        self.table: Customers = build_customers(
            cfg.customers, cfg.days, ctx.rng, PopulationTargets.from_targets()
        )
        t = self.table
        t.account = ctx.world.accounts.open(
            len(t), AccountKind.CUSTOMER, t.opened_day, self.name, t.closed_day
        )
        t.identity = assign_identities(t.metro, t.devices, ctx.rng)
        ctx.world.accounts.set_phone(t.account, t.identity.phone)
        ctx.world.publish(self.name, t)

    def link(self, ctx: SetupContext) -> None:
        t, accounts = self.table, ctx.world.accounts
        pools = {
            AccountKind.BILLER: accounts.ids(kind=AccountKind.BILLER),
            # Friends and family here: customers already at the bank on day 0.
            AccountKind.CUSTOMER: t.account[t.opened_day <= 0],
            AccountKind.PERSON_ELSEWHERE: accounts.ids(kind=AccountKind.PERSON_ELSEWHERE),
            AccountKind.BUSINESS: accounts.ids(kind=AccountKind.BUSINESS),
        }
        t.payee_start, t.payee_id, t.payee_kind = build_links(
            t.usual_payee_count, t.account, pools, PAYEE_MIX, ctx.rng
        )
        outside = ctx.world.table("outside")
        if not isinstance(outside, Outside):
            raise PluginError(
                "the customers plug-in needs the outside plug-in (shops, billers, employers)"
            )
        firms = ctx.world.table("businesses")
        business_metro = firms.metro if isinstance(firms, Businesses) else np.empty(0, np.int16)
        behaviour_pools = {kind: ids for kind, ids in outside.ids.items()}
        behaviour_pools[AccountKind.BUSINESS] = accounts.ids(kind=AccountKind.BUSINESS)
        self.behaviour = CustomerBehaviour(
            t,
            behaviour_pools,
            outside.metro[AccountKind.MERCHANT],
            business_metro,
            len(load_metros()),
            ctx.rng,
        )
        t.preset_payer, t.preset_payee = self.behaviour.preset_payees()
        self.book = PayeeBook(accounts, t.preset_payer, t.preset_payee)
        self._staff_checked = False

    def react(
        self,
        ctx: DayContext | StepContext,
        rows: npt.NDArray[np.int64],
        action: npt.NDArray[np.int8],
        arm: npt.NDArray[np.int8],
        group: npt.NDArray[np.int8] | None = None,
    ) -> npt.NDArray[np.bool_]:
        """Genuine customers warned about a genuine payment: most go ahead, a few give up (the
        friction cost of warnings); held payments are usually released after the call."""
        truth = load_effects()
        give_up = np.array([truth.genuine_gives_up[ARMS[max(int(a), 0)]] for a in arm])
        u = ctx.rng.random(len(rows))
        go = np.where(
            action == 1,
            u >= give_up,
            np.where(action == 2, u < truth.genuine_released_after_call, False),
        )
        return np.asarray(go, dtype=bool)

    def step(self, ctx: DayContext) -> EventBatch:
        if not self._staff_checked:
            # Customers on a local business's payroll are paid by it, not by an outside employer.
            # The businesses' staff lists are complete by now (filled in during link).
            firms = ctx.world.table("businesses")
            if isinstance(firms, Businesses):
                self.behaviour.exclude_from_salary(firms.staff_id)
            self._staff_checked = True
        batch = self.behaviour.day(ctx.day, ctx.date, ctx.rng)
        batch = self.book.ensure(batch, ctx.day * SECONDS_PER_DAY, ctx.rng)
        return with_sessions(batch, ctx.world, session_rng(ctx, self.name), SESSION.genuine())


@register
class BusinessesPlugin(Plugin):
    name = "businesses"
    prefix = "B"

    def setup(self, ctx: SetupContext) -> None:
        self.table: Businesses = build_businesses(
            ctx.world.config.businesses, ctx.rng, PopulationTargets.from_targets()
        )
        t = self.table
        t.account = ctx.world.accounts.open(len(t), AccountKind.BUSINESS, t.opened_day, self.name)
        ctx.world.accounts.set_phone(t.account, BUSINESS_PHONE + np.arange(len(t), dtype=np.int64))
        ctx.world.publish(self.name, t)

    def link(self, ctx: SetupContext) -> None:
        t, accounts = self.table, ctx.world.accounts
        suppliers = {
            AccountKind.SUPPLIER: accounts.ids(kind=AccountKind.SUPPLIER),
            AccountKind.BUSINESS: t.account,
        }
        mix = {
            AccountKind.SUPPLIER: 1 - SUPPLIER_HERE_SHARE,
            AccountKind.BUSINESS: SUPPLIER_HERE_SHARE,
        }
        t.supplier_start, t.supplier_id, _ = build_links(
            t.supplier_count, t.account, suppliers, mix, ctx.rng
        )
        people = ctx.world.table("customers")
        employed_here = (
            people.account[(people.employment == Employment.EMPLOYED) & people.open_on(0)]
            if isinstance(people, Customers)
            else np.empty(0, dtype=np.int64)
        )
        elsewhere = accounts.ids(kind=AccountKind.PERSON_ELSEWHERE)
        if len(elsewhere) == 0:  # without the outside plug-in, staff can only be customers
            elsewhere = employed_here
        t.staff_start, t.staff_id = assign_staff(t, employed_here, elsewhere, ctx.rng)
        pools = {
            AccountKind.SUPPLIER: accounts.ids(kind=AccountKind.SUPPLIER),
            AccountKind.GOVERNMENT: accounts.ids(kind=AccountKind.GOVERNMENT),
        }
        if len(pools[AccountKind.SUPPLIER]) == 0:  # without the outside plug-in
            pools[AccountKind.SUPPLIER] = t.account
        self.behaviour = BusinessBehaviour(t, pools, ctx.rng)
        t.preset_payer, t.preset_payee = self.behaviour.preset_payees()
        self.book = PayeeBook(accounts, t.preset_payer, t.preset_payee)

    def step(self, ctx: DayContext) -> EventBatch:
        staff_open = ctx.world.accounts.is_open(self.table.staff_id, ctx.day)
        batch = self.behaviour.day(ctx.day, ctx.date, ctx.rng, staff_open)
        batch = self.book.ensure(batch, ctx.day * SECONDS_PER_DAY, ctx.rng)
        return with_sessions(batch, ctx.world, session_rng(ctx, self.name), SESSION.genuine())


@dataclass(eq=False)
class Outside:
    """Accounts at other banks by role, each with a home metro area (published as "outside")."""

    ids: dict[AccountKind, np.ndarray] = field(default_factory=dict)
    metro: dict[AccountKind, np.ndarray] = field(default_factory=dict)


@register
class OutsidePlugin(Plugin):
    name = "outside"
    prefix = "E"

    def setup(self, ctx: SetupContext) -> None:
        cfg = ctx.world.config
        self.table = Outside()
        washington = load_metros().name.index("Washington-Arlington-Alexandria, DC-VA-MD-WV")
        for kind, count in outside_counts(cfg.customers, cfg.businesses).items():
            # Long-established accounts: their age never makes them look like mules.
            opened = -ctx.rng.integers(3 * 365, 30 * 365, size=count)
            self.table.ids[kind] = ctx.world.accounts.open(count, kind, opened, self.name)
            self.table.metro[kind] = (
                np.full(count, washington, dtype=np.int16)  # public payers: drawn at the capital
                if kind == AccountKind.GOVERNMENT
                else draw_metros(count, ctx.rng)
            )
        ctx.world.publish(self.name, self.table)

    @property
    def ids(self) -> dict[AccountKind, np.ndarray]:
        return self.table.ids
