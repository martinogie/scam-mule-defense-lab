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
from scamsim.events import EventType, Rail
from scamsim.identity import MOBILE_IP
from scamsim.mules import KIND_NAMES, YOUNG_DAYS, checks
from scamsim.world import AccountKind, World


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


MANY_SENDERS = 5  # the simple rule: money in from this many different senders in a month


class SignalSink:
    """Collects logins (device, address) and incoming non-card payments, for two network signals."""

    def __init__(self) -> None:
        self.logins: list[np.ndarray] = []  # rows of (account, device, ip)
        self.incoming: list[np.ndarray] = []  # rows of (payee, payer)

    def write_day(self, r: DayResult) -> None:
        e = r.events
        login = (e.event_type == EventType.LOGIN) & (e.device >= 0)
        self.logins.append(np.stack([e.account_id[login], e.device[login], e.ip[login]], axis=1))
        pay = (e.event_type == EventType.PAYMENT) & ~np.isin(
            e.rail, [int(Rail.CARD), int(Rail.CREDIT_CARD)]
        )
        self.incoming.append(np.stack([e.counterparty_id[pay], e.account_id[pay]], axis=1))

    def end_month(self, month: int) -> None:
        pass

    def close(self) -> None:
        pass


def _shares_with_others(owner: np.ndarray, key: np.ndarray) -> set[int]:
    """Accounts that use a key (device, address, phone) also used by another account."""
    if not len(owner):
        return set()
    pairs = np.unique(np.stack([key, owner], axis=1), axis=0)
    keys, counts = np.unique(pairs[:, 0], return_counts=True)
    shared_keys = keys[counts > 1]
    return set(pairs[np.isin(pairs[:, 0], shared_keys), 1].tolist())


def signal_lines(
    sink: SignalSink,
    world: World,
    genuine: np.ndarray,
    mules: np.ndarray,
    roles: dict[str, set[int]] | None = None,
    mule_kinds: np.ndarray | None = None,
) -> list[str]:
    """Shared identifiers and the many-senders rule, genuine customers next to mules."""
    logins = np.concatenate(sink.logins) if sink.logins else np.empty((0, 3), np.int64)
    accounts = world.accounts
    everyone = accounts.ids()
    phones = accounts.phone(everyone)
    has_phone = phones >= 0
    by_phone = _shares_with_others(everyone[has_phone], phones[has_phone])
    by_device = _shares_with_others(logins[:, 0], logins[:, 1])
    # Phone-carrier addresses are shared by strangers, so they are left out here.
    home = (logins[:, 2] < MOBILE_IP) | (logins[:, 2] >= MOBILE_IP + 10**9)
    by_ip = _shares_with_others(logins[home, 0], logins[home, 2])
    lines = ["  Share of accounts that share ... with another account   genuine customers   mules"]
    for name, group in (
        ("a phone number", by_phone),
        ("a login device", by_device),
        ("a home internet address", by_ip),
    ):
        g = np.isin(genuine, list(group)).mean() if len(genuine) else 0
        m = np.isin(mules, list(group)).mean() if len(mules) else 0
        lines.append(f"  {name:<55} {g:15.1%} {m:9.1%}")
    any_g = np.isin(genuine, list(by_phone | by_device | by_ip)).mean() if len(genuine) else 0
    any_m = np.isin(mules, list(by_phone | by_device | by_ip)).mean() if len(mules) else 0
    lines.append(f"  {'any of these':<55} {any_g:15.1%} {any_m:9.1%}")
    if mule_kinds is not None and len(mules):
        lines += [
            "",
            f"  {'Mules by type':<28} {'share of mules':>14} {'phone':>7} {'device':>7} {'home IP':>8} {'any':>6}",
        ]
        groups = [(name, mules[mule_kinds == k]) for k, name in enumerate(KIND_NAMES)] + [
            ("all mules", mules)
        ]
        for name, g in groups:

            def rate(found: set[int], g: np.ndarray = g) -> float:
                return float(np.isin(g, list(found)).mean()) if len(g) else 0.0

            share = len(g) / len(mules)
            lines.append(
                f"  {name:<28} {share:14.0%} {rate(by_phone):7.0%} {rate(by_device):7.0%} "
                f"{rate(by_ip):8.0%} {rate(by_phone | by_device | by_ip):6.0%}   ({len(g)} mules)"
            )
    # The many-senders rule.
    inc = np.concatenate(sink.incoming) if sink.incoming else np.empty((0, 2), np.int64)
    at_bank = np.isin(
        accounts.kind(inc[:, 0]), [int(AccountKind.CUSTOMER), int(AccountKind.BUSINESS)]
    )
    payer_kind = accounts.kind(inc[:, 1])
    not_pay = ~np.isin(
        payer_kind, [int(AccountKind.EMPLOYER), int(AccountKind.GOVERNMENT)]
    )  # salaries, pensions
    inc = np.unique(inc[at_bank & not_pay], axis=0)
    payees, senders = np.unique(inc[:, 0], return_counts=True)
    flagged = set(payees[senders >= MANY_SENDERS].tolist())
    mule_set = set(mules.tolist())
    genuine_flagged = len(flagged - mule_set)
    mule_flagged = len(flagged & mule_set)
    lines += [
        "",
        f"  Simple rule: money in (not by card, not salary or pension) from {MANY_SENDERS}+ different senders:",
        f"    genuine accounts flagged: {genuine_flagged:,}   real mules flagged: {mule_flagged:,} of {len(mules):,}",
        f"    so {genuine_flagged / max(1, genuine_flagged + mule_flagged):.1%} of the accounts the rule flags are honest",
    ]
    honest = flagged - mule_set
    business = {a for a in honest if accounts.kind(np.array([a]))[0] == AccountKind.BUSINESS}
    left = honest - business
    lines.append(f"    honest ones flagged: small businesses {len(business):,}")
    for name, members in (roles or {}).items():
        lines.append(f"                         {name} {len(left & members):,}")
        left -= members
    lines.append(
        f"                         other customers (many friends paying them) {len(left):,}"
    )
    n_g = int(np.isin(genuine, list(by_phone | by_device | by_ip)).sum())
    n_m = int(np.isin(mules, list(by_phone | by_device | by_ip)).sum())
    lines.insert(5, f"  {'(in accounts)':<55} {n_g:15,} {n_m:9,}")
    return lines


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    """Print the step 5 mule review."""
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from scamsim.agents.mules import MulesPlugin
    from scamsim.agents.population import CustomersPlugin
    from scamsim.config import load_config
    from scamsim.engine import Simulation, TeeSink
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
        signals = SignalSink()
        world = sim.run(TeeSink(watch, signals))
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

        people = next(p for p in sim.plugins if isinstance(p, CustomersPlugin)).table
        genuine = np.setdiff1d(people.account[people.open_on(0)], r.account)
        print("\n5. Shared identifiers (from logins and registered phones)")
        b = next(p for p in sim.plugins if isinstance(p, CustomersPlugin)).behaviour
        roles = {
            "landlords": set(people.account[np.unique(b.rent_payee)].tolist()),
            "online sellers": set(people.account[b.seller].tolist()),
            "event organisers": set(b.organisers),
        }
        kind_of = dict(zip(r.account.tolist(), r.kind.tolist(), strict=True))
        kinds = np.array([kind_of[int(a)] for a in used.tolist()], dtype=np.int64)
        print("\n".join(signal_lines(signals, world, genuine, used, roles, kinds)))

    return run_heavy_job(f"mule review ({config.name})", work, now)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
