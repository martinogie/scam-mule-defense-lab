"""Files for the "day in the bank" animation: the population map and one day of payments.

Two files, written by `export()`:

- `nodes.json`: every account the animation draws, one record per line: customers (with their
  fake name, age band, account age, app or branch, usual payment size), small businesses, and
  other banks' accounts by role. Built from the REAL simulated population (scamsim.population).
- `events.json`: one day of payments, one record per line: [second of the day, payer node, payee
  node, cents, rail, flag], flag 0 = ordinary, 1 = scam payment, 2 = mule forwarding it on.
- `meta.json`: what the files are, including `"events_source"`: `"demo"` or `"simulated"`.

**Today the events are DEMO payments** (`demo_day`): made up from each customer's habits so the
animation has something to show before the simulator makes payments (Phase 2 step 3) and scams
(steps 4-5). They mean nothing. Later, `day_events()` turns a real simulated day into the same
format, the page reads `events_source` and drops its "demo" label, and nothing else changes.

Run it:  uv run python -m scamsim.viz --size dev --out <folder>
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
from scamsim.population import Businesses, Channel, Customers, age_band_of
from scamsim.world import AccountKind, World, account_label

HOUR = 3600
# Node groups, in the order the page lays them out.
GROUPS = ("customer", "business", "biller", "merchant", "employer", "supplier", "person_elsewhere")
_KIND_GROUP = {
    AccountKind.CUSTOMER: "customer",
    AccountKind.BUSINESS: "business",
    AccountKind.BILLER: "biller",
    AccountKind.MERCHANT: "merchant",
    AccountKind.EMPLOYER: "employer",
    AccountKind.SUPPLIER: "supplier",
    AccountKind.PERSON_ELSEWHERE: "person_elsewhere",
}
ORDINARY, SCAM, MULE_FORWARD = 0, 1, 2


@dataclass(frozen=True)
class Nodes:
    records: list[dict[str, Any]]
    index: dict[int, int]  # account number -> position in `records`


def build_nodes(world: World, customers: Customers, businesses: Businesses | None) -> Nodes:
    """One record per drawn account. Customers open on day 0 only (joiners come later)."""
    records: list[dict[str, Any]] = []
    index: dict[int, int] = {}
    open0 = np.flatnonzero(customers.open_on(0))
    ages = customers.age_on(0)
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
                "acct_days": int(-customers.opened_day[i]),
                "digital": bool(customers.channel[i] == Channel.DIGITAL),
                "usual": int(customers.typical_payment_cents[i]),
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
                    "acct_days": int(-businesses.opened_day[b]),
                }
            )
    for kind in (
        AccountKind.BILLER,
        AccountKind.MERCHANT,
        AccountKind.EMPLOYER,
        AccountKind.SUPPLIER,
        AccountKind.PERSON_ELSEWHERE,
    ):
        for a in world.accounts.ids(kind=kind):
            index[int(a)] = len(records)
            records.append({"g": _KIND_GROUP[kind], "id": account_label(int(a))})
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
    flags = np.zeros(len(e), dtype=np.int64) if scam_flags is None else scam_flags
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
) -> dict[str, Any]:
    if source not in ("demo", "simulated"):
        raise ValueError("events_source must be 'demo' or 'simulated'")
    out.mkdir(parents=True, exist_ok=True)
    (out / "nodes.json").write_text(_lines(nodes.records), encoding="utf-8")
    (out / "events.json").write_text(_lines(events), encoding="utf-8")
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
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    """Build the population and write the animation files with a DEMO day of payments."""
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from scamsim.agents.population import BusinessesPlugin, CustomersPlugin
    from scamsim.config import load_config
    from scamsim.engine import MemorySink, Simulation
    from scamsim.randomness import stream
    from scamsim.schedule_guard import run_heavy_job

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--size", default="dev")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    config = load_config(args.size)

    def work() -> None:
        sim = Simulation(config)
        world = sim.run(MemorySink(), days=0)
        people = next(p for p in sim.plugins if isinstance(p, CustomersPlugin)).table
        firms = next((p.table for p in sim.plugins if isinstance(p, BusinessesPlugin)), None)
        nodes = build_nodes(world, people, firms)
        events = demo_day(nodes, people, firms, world, stream(config.seed, "viz-demo"))
        meta = export(
            args.out, nodes, events, source="demo", config_name=config.name, seed=config.seed
        )
        print(
            f"Wrote {meta['nodes']:,} accounts and {meta['events']:,} DEMO payments to {args.out}"
        )

    return run_heavy_job(f"animation export ({config.name})", work, now)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
