"""The bank's ordinary population as plug-ins: customers, small businesses, other banks' accounts.

All three are bulk plug-ins (ADR 0007). In Phase 2 step 2 they only build the population; their
day-to-day payments arrive in step 3, so for now `step` returns nothing.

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

import numpy as np

from scamsim.plugins import Plugin, SetupContext, register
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
    outside_counts,
)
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


@register
class OutsidePlugin(Plugin):
    name = "outside"
    prefix = "E"

    def setup(self, ctx: SetupContext) -> None:
        cfg = ctx.world.config
        self.ids: dict[AccountKind, np.ndarray] = {}
        for kind, count in outside_counts(cfg.customers, cfg.businesses).items():
            # Long-established accounts: their age never makes them look like mules.
            opened = -ctx.rng.integers(3 * 365, 30 * 365, size=count)
            self.ids[kind] = ctx.world.accounts.open(count, kind, opened, self.name)
