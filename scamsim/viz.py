"""Files for the "day in the bank" animation: the population on a US map and one day of payments.

Files written by `export()`:

- `nodes.json`: every account the animation draws, one record per line: customers (with their
  fake name, age band, account age, app or branch, usual payment size), small businesses, and
  other banks' accounts by role. Built from the REAL simulated population (scamsim.population).
- `events.json`: one day of payments, one record per line: [second of the day, payer node, payee
  node, cents, rail, flag], flag 0 = ordinary, 1 = scam payment, 2 = mule forwarding it on.
- `metros.json`: the 925 metro and micro areas (name, latitude, longitude, population), so the
  page can put every account in its home city on a map of the USA. Each node has `m`, its area.
- `meta.json`: what the files are, including `"events_source"`: `"demo"` or `"simulated"`.

Since Phase 2 step 3 the default is a **simulated** day (`day_events`): the simulator's own
payments for one day. Scams and mules join in steps 4-5. `demo_day` (made-up payments, `--demo`)
remains for showing the look of things the simulator doesn't make yet.

Run it:  uv run python -m scamsim.viz --size dev --day 9 --out <folder>
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from scamsim.engine import DayResult
from scamsim.events import SECONDS_PER_DAY, EventType, Rail
from scamsim.population import Businesses, Channel, Customers, age_band_of, load_metros
from scamsim.world import AccountKind, World, account_label

HOUR = 3600
# Node groups, in the order the page lays them out.
GROUPS = (
    "customer",
    "business",
    "biller",
    "merchant",
    "employer",
    "supplier",
    "person_elsewhere",
    "government",
    "scam_account",
    "mule",
)
_KIND_GROUP = {
    AccountKind.CUSTOMER: "customer",
    AccountKind.BUSINESS: "business",
    AccountKind.BILLER: "biller",
    AccountKind.MERCHANT: "merchant",
    AccountKind.EMPLOYER: "employer",
    AccountKind.SUPPLIER: "supplier",
    AccountKind.PERSON_ELSEWHERE: "person_elsewhere",
    AccountKind.GOVERNMENT: "government",
}
ORDINARY, SCAM, MULE_FORWARD = 0, 1, 2


@dataclass(frozen=True)
class Nodes:
    records: list[dict[str, Any]]
    index: dict[int, int]  # account number -> position in `records`


def build_nodes(
    world: World,
    customers: Customers,
    businesses: Businesses | None,
    outside_metro: dict[AccountKind, np.ndarray] | None = None,
    day: int = 0,
    everyone: bool = False,
) -> Nodes:
    """One record per drawn account: customers open on `day` (all customers, also those who join
    or leave later, with `everyone`: the live map runs for months), businesses, other banks'
    accounts. Account ages are as of `day` (negative = joins later)."""
    records: list[dict[str, Any]] = []
    index: dict[int, int] = {}
    open0 = (
        np.arange(len(customers.account)) if everyone else np.flatnonzero(customers.open_on(day))
    )
    ages = customers.age_on(day)
    bands = age_band_of(ages)
    for i in open0:
        index[int(customers.account[i])] = len(records)
        records.append(
            {
                "g": "customer",
                "id": account_label(int(customers.account[i])),
                "name": customers.names.full(int(i)),
                "age": int(ages[i]),
                "band": int(bands[i]),
                "acct_days": int(day - customers.opened_day[i]),
                "digital": bool(customers.channel[i] == Channel.DIGITAL),
                "usual": int(customers.typical_payment_cents[i]),
                "m": int(customers.metro[i]),
            }
        )
    if businesses is not None:
        for b in range(len(businesses)):
            index[int(businesses.account[b])] = len(records)
            records.append(
                {
                    "g": "business",
                    "id": account_label(int(businesses.account[b])),
                    "name": businesses.names.full(b),
                    "staff": int(businesses.staff_count[b]),
                    "acct_days": int(day - businesses.opened_day[b]),
                    "m": int(businesses.metro[b]),
                }
            )
    for kind in (
        AccountKind.BILLER,
        AccountKind.MERCHANT,
        AccountKind.EMPLOYER,
        AccountKind.SUPPLIER,
        AccountKind.PERSON_ELSEWHERE,
        AccountKind.GOVERNMENT,
    ):
        ids = world.accounts.ids(kind=kind)
        metro = (outside_metro or {}).get(kind)
        for j, a in enumerate(ids):
            index[int(a)] = len(records)
            rec: dict[str, Any] = {"g": _KIND_GROUP[kind], "id": account_label(int(a))}
            if metro is not None:
                rec["m"] = int(metro[j])
            records.append(rec)
    # Accounts opened for muling (this bank), placed by population like everyone else.
    try:
        mule_ids = world.accounts.ids(kind=AccountKind.CUSTOMER, owner="mules")
    except ValueError:  # no mules plug-in in this run
        mule_ids = np.empty(0, dtype=np.int64)
    if len(mule_ids):
        metros = load_metros()
        rng_m = np.random.default_rng(len(mule_ids) + 1)  # placement only
        homes = rng_m.choice(len(metros), size=len(mule_ids), p=metros.weights)
        for a, m in zip(mule_ids, homes, strict=True):
            index[int(a)] = len(records)
            records.append({"g": "mule", "id": account_label(int(a)), "m": int(m)})
    # Scammers' receiving accounts (at other banks), placed in cities in proportion to population.
    scam_ids = world.accounts.ids(kind=AccountKind.EXTERNAL)
    if len(scam_ids):
        metros = load_metros()
        rng = np.random.default_rng(len(scam_ids))  # placement only; doesn't affect the simulation
        homes = rng.choice(len(metros), size=len(scam_ids), p=metros.weights)
        for a, m in zip(scam_ids, homes, strict=True):
            index[int(a)] = len(records)
            records.append({"g": "scam_account", "id": account_label(int(a)), "m": int(m)})
    return Nodes(records, index)


def demo_day(
    nodes: Nodes,
    customers: Customers,
    businesses: Businesses | None,
    world: World,
    rng: np.random.Generator,
    scams: int = 12,
) -> list[list[int]]:
    """MADE-UP payments for one weekday, shaped by each customer's habits. Not a simulation."""
    events: list[list[int]] = []
    idx = nodes.index
    open0 = np.flatnonzero(customers.open_on(0))

    def pick(kind: AccountKind) -> np.ndarray:
        return world.accounts.ids(kind=kind)

    merchants = pick(AccountKind.MERCHANT)
    employers, elsewhere = pick(AccountKind.EMPLOYER), pick(AccountKind.PERSON_ELSEWHERE)

    def add(
        t: float, payer: int, payee: int, cents: float, rail: Rail, flag: int = ORDINARY
    ) -> None:
        if payer in idx and payee in idx and payer != payee:
            events.append([int(t), idx[payer], idx[payee], max(100, int(cents)), int(rail), flag])

    def daytime(n: int, peak: float, spread: float) -> np.ndarray:
        return np.clip(rng.normal(peak, spread, size=n), 0.2 * HOUR, SECONDS_PER_DAY - 60)

    # Card spending: about a sixth of a customer's weekly payments happen today, mostly afternoons.
    for i in open0:
        n = rng.poisson(customers.payments_per_week[i] / 7)
        for t in daytime(n, 14.5 * HOUR, 3.5 * HOUR):
            size = customers.typical_payment_cents[i] * rng.lognormal(0, customers.amount_spread[i])
            add(t, int(customers.account[i]), int(rng.choice(merchants)), size, Rail.CARD)
    # Salaries for a twentieth of employed customers (pay day for some), early morning by ACH.
    employed = open0[customers.employment[open0] == 0]
    for i in rng.choice(employed, size=len(employed) // 20, replace=False):
        add(
            rng.uniform(6, 8) * HOUR,
            int(rng.choice(employers)),
            int(customers.account[i]),
            rng.lognormal(np.log(180_000), 0.4),
            Rail.ACH,
        )
    # Bills and transfers to usual payees.
    for i in rng.choice(open0, size=len(open0) // 8, replace=False):
        payees = customers.payees_of(int(i))
        if len(payees) == 0:
            continue
        payee = int(rng.choice(payees))
        bill = world.accounts.kind(np.array([payee]))[0] == AccountKind.BILLER
        rail = Rail.ACH if bill else Rail.P2P
        add(
            daytime(1, 12 * HOUR, 4 * HOUR)[0],
            int(customers.account[i]),
            payee,
            rng.lognormal(np.log(12_000 if bill else 6_000), 0.6),
            rail,
        )
    # Businesses: suppliers by ACH or wire, a few payroll runs.
    if businesses is not None:
        for b in range(len(businesses)):
            sup = businesses.supplier_id[
                businesses.supplier_start[b] : businesses.supplier_start[b + 1]
            ]
            if len(sup) and rng.random() < 0.3:
                big = rng.random() < 0.15
                add(
                    daytime(1, 11 * HOUR, 2.5 * HOUR)[0],
                    int(businesses.account[b]),
                    int(rng.choice(sup)),
                    businesses.typical_invoice_cents[b] * (4 if big else 1),
                    Rail.WIRE if big else Rail.ACH,
                )
            staff = businesses.staff_id[businesses.staff_start[b] : businesses.staff_start[b + 1]]
            if len(staff) and rng.random() < 0.1:
                for s in staff:
                    add(
                        rng.uniform(7, 9) * HOUR,
                        int(businesses.account[b]),
                        int(s),
                        rng.lognormal(np.log(150_000), 0.3),
                        Rail.ACH,
                    )
    # A few demo scams: a victim pays a stand-in "mule" (a young customer account) by instant
    # payment; the mule forwards most of it to another bank 1-6 hours later.
    young = open0[customers.opened_day[open0] > -365]
    victims = rng.choice(open0, size=scams, replace=False)
    mules = rng.choice(young, size=max(1, scams // 3), replace=False)
    for v in victims:
        mule = int(customers.account[rng.choice(mules)])
        t = rng.uniform(9, 19) * HOUR
        amount = rng.lognormal(np.log(250_000), 0.8)
        add(t, int(customers.account[v]), mule, amount, Rail.RTP, SCAM)
        add(
            min(t + rng.uniform(1, 6) * HOUR, SECONDS_PER_DAY - 1),
            mule,
            int(rng.choice(elsewhere)),
            amount * 0.95,
            Rail.RTP,
            MULE_FORWARD,
        )
    events.sort(key=lambda e: (e[0], e[1], e[2]))
    return events


def day_events(
    result: DayResult, nodes: Nodes, scam_flags: np.ndarray | None = None
) -> list[list[int]]:
    """A real simulated day in the animation's format (used once the simulator makes payments)."""
    e = result.events
    pay = np.flatnonzero(e.event_type == EventType.PAYMENT)
    if scam_flags is not None:
        flags = scam_flags
    else:
        flags = np.zeros(len(e), dtype=np.int64)
        if "scammers" in result.plugins:  # every payment the scammers plug-in makes is a scam
            flags[result.source == result.plugins.index("scammers")] = SCAM
        if "mules" in result.plugins:
            # Money from victims at other banks into a mule is a scam payment; the rest is the
            # mules passing it on.
            from_mules = np.flatnonzero(result.source == result.plugins.index("mules"))
            for k in from_mules:
                payer = nodes.index.get(int(e.account_id[k]))
                elsewhere = payer is not None and nodes.records[payer]["g"] == "person_elsewhere"
                flags[k] = SCAM if elsewhere else MULE_FORWARD
    out = []
    for k in pay:
        payer, payee = int(e.account_id[k]), int(e.counterparty_id[k])
        if payer in nodes.index and payee in nodes.index:
            out.append(
                [
                    int(e.ts[k] % SECONDS_PER_DAY),
                    nodes.index[payer],
                    nodes.index[payee],
                    int(e.amount_cents[k]),
                    int(e.rail[k]),
                    int(flags[k]),
                ]
            )
    return out


def _lines(records: list[Any]) -> str:
    """A JSON array with one record per line (easy to read and diff)."""
    return "[\n" + ",\n".join(json.dumps(r, separators=(",", ":")) for r in records) + "\n]\n"


def export(
    out: Path,
    nodes: Nodes,
    events: list[list[int]],
    *,
    source: str,
    config_name: str,
    seed: int,
    day_label: str = "one weekday",
    note: str = "",
) -> dict[str, Any]:
    if source not in ("demo", "simulated"):
        raise ValueError("events_source must be 'demo' or 'simulated'")
    out.mkdir(parents=True, exist_ok=True)
    (out / "nodes.json").write_text(_lines(nodes.records), encoding="utf-8")
    (out / "events.json").write_text(_lines(events), encoding="utf-8")
    metros = load_metros()
    rows = [
        [metros.name[i], float(metros.lat[i]), float(metros.lon[i]), int(metros.population[i])]
        for i in range(len(metros))
    ]
    (out / "metros.json").write_text(_lines(rows), encoding="utf-8")
    meta = {
        "events_source": source,
        "population": "simulated (scamsim, Phase 2 step 2)",
        "config": config_name,
        "seed": seed,
        "groups": list(GROUPS),
        "rails": [r.name for r in Rail],
        "age_bands": ["18-29", "30-39", "40-49", "50-59", "60-69", "70-79", "80+"],
        "nodes": len(nodes.records),
        "events": len(events),
        "event_fields": ["second_of_day", "payer", "payee", "cents", "rail", "flag"],
        "flags": {"0": "ordinary", "1": "scam payment", "2": "mule forwards it"},
        "day": day_label,
        "note": note,
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    """Write the animation files for one day: simulated by default, or made up with --demo."""
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from scamsim.agents.population import (
        BusinessesPlugin,
        CustomersPlugin,
        OutsidePlugin,
    )
    from scamsim.config import load_config
    from scamsim.engine import Simulation
    from scamsim.randomness import stream
    from scamsim.schedule_guard import run_heavy_job

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--size", default="dev")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--day", type=int, default=9, help="which day of the run to show")
    parser.add_argument("--demo", action="store_true", help="made-up payments instead")
    args = parser.parse_args(argv)
    config = load_config(args.size)

    def work() -> None:
        sim = Simulation(config)
        sink = LastDay()
        world = sim.run(sink, days=0 if args.demo else args.day + 1)
        people = next(p for p in sim.plugins if isinstance(p, CustomersPlugin)).table
        firms = next((p.table for p in sim.plugins if isinstance(p, BusinessesPlugin)), None)
        outside = next((p.table for p in sim.plugins if isinstance(p, OutsidePlugin)), None)
        day = 0 if args.demo else args.day
        nodes = build_nodes(world, people, firms, outside.metro if outside else None, day)
        if args.demo or sink.last is None:
            events = demo_day(nodes, people, firms, world, stream(config.seed, "viz-demo"))
            source, label, note = "demo", "one weekday", "made-up payments"
        else:
            events = day_events(sink.last, nodes)
            source, label = (
                "simulated",
                f"{sink.last.date:%A} {sink.last.date.day} {sink.last.date:%B %Y}",
            )
            note = (
                "everyday payments, scams and money mules (steps 3-5)"
                if "mules" in sink.last.plugins
                else "everyday payments and scams (step 4); mules join in step 5"
                if "scammers" in sink.last.plugins
                else "ordinary payments only: scams and mules join in Phase 2 steps 4-5"
            )
        meta = export(
            args.out,
            nodes,
            events,
            source=source,
            config_name=config.name,
            seed=config.seed,
            day_label=label,
            note=note,
        )
        print(
            f"Wrote {meta['nodes']:,} accounts and {meta['events']:,} {source} payments ({label})"
        )

    return run_heavy_job(f"animation export ({config.name})", work, now)


class LastDay:
    """A sink that keeps only the most recent day."""

    def __init__(self) -> None:
        self.last: DayResult | None = None

    def write_day(self, result: DayResult) -> None:
        self.last = result

    def end_month(self, month: int) -> None:
        pass

    def close(self) -> None:
        pass


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
