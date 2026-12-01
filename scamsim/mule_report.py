"""The step 5 review: this bank's money mules against the three mule targets.

    uv run python -m scamsim.mule_report --size full --months 2

Runs the chosen size day by day and prints who the mules are (by kind), how young their accounts
are, how long they hold money, how money flows (in from victims, on to cash-out accounts, along
chains of mules), and the targets: `mule_account_share`, `mule_median_forwarding_hours` and
`mule_young_account_share`. All figures come from the calibrated simulation.
"""

from __future__ import annotations

import argparse
from dataclasses import replace
from datetime import datetime

import numpy as np

from scamsim.engine import DayResult, Sink
from scamsim.events import EventType
from scamsim.mules import KIND_NAMES, YOUNG_DAYS, checks


class MoneySink:
    """Adds up the money flowing into and out of mule accounts."""

    def __init__(self) -> None:
        self.inbound_cents = 0
        self.inbound_payments = 0
        self.own_victim_payments = 0
        self.forward_cents = 0
        self.forward_payments = 0
        self.mule_accounts: set[int] = set()

    def write_day(self, r: DayResult) -> None:
        if "mules" not in r.plugins:
            return
        e = r.events
        pay = e.event_type == EventType.PAYMENT
        mules = r.source == r.plugins.index("mules")
        scams = (
            r.source == r.plugins.index("scammers")
            if "scammers" in r.plugins
            else np.zeros(len(e), bool)
        )
        out_of_mule = (
            pay & mules & np.isin(e.account_id, list(self.mule_accounts))
            if self.mule_accounts
            else np.zeros(len(e), bool)
        )
        into = pay & mules & ~out_of_mule
        self.inbound_cents += int(e.amount_cents[into].sum())
        self.inbound_payments += int(into.sum())
        self.forward_cents += int(e.amount_cents[out_of_mule].sum())
        self.forward_payments += int(out_of_mule.sum())
        self.own_victim_payments += (
            int((pay & scams & np.isin(e.counterparty_id, list(self.mule_accounts))).sum())
            if self.mule_accounts
            else 0
        )

    def end_month(self, month: int) -> None:
        pass

    def close(self) -> None:
        pass


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    """Print the step 5 mule review."""
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from scamsim.agents.mules import MulesPlugin
    from scamsim.config import load_config
    from scamsim.engine import Simulation
    from scamsim.schedule_guard import run_heavy_job

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--size", default="dev")
    parser.add_argument("--months", type=int, default=None)
    args = parser.parse_args(argv)
    config = load_config(args.size)
    if args.months:
        config = replace(config, months=args.months)

    def work() -> None:
        sim = Simulation(config)
        mules = next(p for p in sim.plugins if isinstance(p, MulesPlugin))
        money = MoneySink()

        class Watch:
            def write_day(self, r: DayResult) -> None:
                money.mule_accounts = set(mules.roster.account.tolist())
                money.write_day(r)

            def end_month(self, month: int) -> None:
                pass

            def close(self) -> None:
                pass

        watch: Sink = Watch()
        sim.run(watch)
        people_open = config.customers + config.businesses + len(mules.new_accounts)
        years = config.days / 365.25
        f = mules.figures(people_open * years)
        r = mules.roster
        used = np.array(sorted(mules.first_in), dtype=np.int64)
        print(f"Money mules in '{config.name}' (seed {config.seed}, {config.months} months)")
        print("\n1. Who the mules are")
        for k, name in enumerate(KIND_NAMES):
            rows = r.kind == k
            used_k = np.isin(r.account[rows], used)
            young = (r.active_from[rows] - r.opened_day[rows]) < YOUNG_DAYS
            print(
                f"  {name:<26} {int(rows.sum()):5,} mules, {int(used_k.sum()):5,} received scam money; {np.mean(young) if rows.any() else 0:.0%} young accounts"
            )
        print("\n2. Against the targets")
        for c in checks(f):
            mark = "OK " if c.ok else "OUT"
            print(
                f"  {mark} {c.name[:70]:<70} {c.observed:8.4g}  target {c.target:g} [{c.low:g}, {c.high:g}]"
            )
        h = np.array(mules.holds) / 3600
        if len(h):
            q = np.quantile(h, [0.1, 0.25, 0.5, 0.75, 0.9])
            print("\n3. How long mules hold scam money (hours)")
            print(
                "  10th / 25th / 50th / 75th / 90th percentile: "
                + " / ".join(f"{x:.1f}" for x in q)
            )
        print("\n4. Money flow")
        print(
            f"  In from victims at other banks: {money.inbound_payments:,} payments, ${money.inbound_cents / 100:,.0f}"
        )
        print(f"  In from this bank's own scam victims: {money.own_victim_payments:,} payments")
        print(
            f"  Forwarded by mules: {money.forward_payments:,} payments, ${money.forward_cents / 100:,.0f}"
            f" ({mules.chained:,} of them to another mule here, a chain)"
        )

    return run_heavy_job(f"mule review ({config.name})", work, now)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
