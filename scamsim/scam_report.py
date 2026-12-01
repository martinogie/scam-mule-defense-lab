"""The step 4 review: how the simulated scams compare with the FBI IC3 and FTC targets.

    uv run python -m scamsim.scam_report --size full --months 3

It prints, in order: victims and losses by age; the loss-per-victim distribution and its long
tail; the scam mix by count and by dollars; bank impersonation against the FTC ranking; how each
scam type unfolds (grooming, test payment, escalation, duration) with one example journey per
type; and how much scam and genuine payments overlap.

Figures come from two places:
- **settings check**: a calibration sample of 400,000 simulated victims (no accounts or dates), so
  the settings themselves are measured without sampling noise;
- **this run**: the cases planned for the chosen size and length (all 24 months for "full" unless
  `--months` is given). Overlap needs payments, so it runs the first `--months` months day by day.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta

import numpy as np

from scamsim.calibration import Targets, load_targets
from scamsim.engine import DayResult
from scamsim.events import EventType, Rail
from scamsim.population import (
    AGE_BANDS,
    Businesses,
    Customers,
    PopulationTargets,
    age_band_of,
    load_metros,
)
from scamsim.randomness import stream
from scamsim.scam_plan import Plan, paid_cents
from scamsim.scams import BRANDS, TYPES, Cases, figures, sample_cases

IRREVOCABLE = (Rail.WIRE, Rail.P2P, Rail.RTP, Rail.FEDNOW)
LARGE_CENTS = 100_000  # $1,000
NAMES = {
    "investment": "Investment",
    "romance": "Romance",
    "impersonation_government": "Government impersonation",
    "impersonation_bank": "Bank impersonation",
    "impersonation_business": "Business impersonation",
    "tech_support": "Tech support",
    "job": "Job",
    "purchase_non_delivery": "Purchase (never delivered)",
    "invoice_redirection_bec": "Invoice redirection (BEC)",
}


def money(cents: float) -> str:
    d = cents / 100
    return f"${d:,.0f}"


def _fmt(unit: str | None, v: float) -> str:
    if unit == "share":
        return f"{v:.1%}"
    if unit == "ratio":
        return f"{v:,.3g}"
    return f"${v:,.0f}"


def target_lines(f: dict[str, float], targets: Targets, ids: list[str]) -> list[str]:
    out = []
    for i in ids:
        t = targets.get(i)
        assert t.value is not None  # noqa: S101
        assert t.tolerance is not None  # noqa: S101
        ok = "OK " if t.tolerance.contains(f[i]) else "OUT"
        out.append(
            f"  {ok} {t.description[:62]:<62} {_fmt(t.unit, f[i]):>10}  target {_fmt(t.unit, t.value)}"
        )
    return out


def run_cases(p: Plan) -> Cases:
    """The run's cases with their losses as actually paid inside the run (cut-off cases shrink)."""
    paid = paid_cents(p)
    keep = paid > 0
    c = p.cases
    out = Cases(
        c.type[keep], c.band[keep], paid[keep], c.victim[keep], c.contact_day[keep], c.gang[keep]
    )
    out.brand = c.brand[keep]
    return out


def age_table(c: Cases, customers: Customers) -> list[str]:
    pop = np.bincount(age_band_of(customers.age_on(0))[customers.open_on(0)], minlength=7)
    retail = c.band >= 0
    v = np.bincount(c.band[retail], minlength=7)
    loss = np.bincount(c.band[retail], weights=c.loss_cents[retail], minlength=7)
    lines = ["  Age     customers  victims  losses   average loss"]
    for b, name in enumerate(AGE_BANDS):
        avg = loss[b] / v[b] if v[b] else 0
        lines.append(
            f"  {name:<7} {pop[b] / pop.sum():8.1%} {v[b] / v.sum():8.1%} {loss[b] / loss.sum():7.1%}   {money(avg):>12}"
        )
    return lines


def loss_distribution(c: Cases) -> list[str]:
    d = np.sort(c.loss_cents / 100)
    q = np.quantile(d, [0.1, 0.25, 0.5, 0.75, 0.9, 0.99])
    top1 = d[int(len(d) * 0.99) :].sum() / d.sum()
    top10 = d[int(len(d) * 0.9) :].sum() / d.sum()
    lines = [
        f"  {len(d):,} victims; total {money(d.sum() * 100)}; average {money(d.mean() * 100)}; median {money(q[2] * 100)}",
        "  10th / 25th / 50th / 75th / 90th / 99th percentile: "
        + " / ".join(f"${x:,.0f}" for x in q)
        + f"; largest ${d.max():,.0f}",
        f"  {np.mean(d > 10_000):.1%} lost over $10,000 and {np.mean(d > 100_000):.1%} over $100,000;"
        f" the top 1% of victims carry {top1:.0%} of all dollars, the top 10% {top10:.0%}",
    ]
    return lines


def grooming_table(p: Plan) -> list[str]:
    s, c = p.schedule, p.cases
    pay = (s.kind == EventType.PAYMENT) & (s.payer == c.victim[s.case])
    lines = [
        "  Type                         contact to   payments  first to    test     main rails",
        "                               1st payment  (median)  last (days) payment",
    ]
    for i, t in enumerate(TYPES):
        rows = np.flatnonzero(c.type == i)
        if not len(rows):
            continue
        first, last, n, test = [], [], [], 0
        for k in rows:
            ts = s.ts[pay & (s.case == k)]
            if not len(ts):
                continue
            first.append((ts[0] - int(c.contact_day[k]) * 86_400) / 86_400)
            last.append((ts[-1] - ts[0]) / 86_400)
            n.append(len(ts))
            amounts = s.cents[pay & (s.case == k)]
            test += int(
                len(amounts) > 1 and amounts[0] <= 50_000 and amounts[0] < amounts[1:].min()
            )
        if not first:
            continue
        rails = ", ".join(
            f"{Rail(r).name.lower()} {w:.0%}"
            for r, w in sorted(t.rails.items(), key=lambda x: -x[1])[:3]
        )
        lines.append(
            f"  {NAMES[t.id]:<28} {np.median(first):7.1f} d   {np.median(n):6.0f}   {np.median(last):8.1f}   {test / len(first):6.0%}   {rails}"
        )
    return lines


def journey(
    p: Plan, k: int, customers: Customers, businesses: Businesses | None, start: date
) -> str:
    """One case in plain words."""
    s, c = p.schedule, p.cases
    t = TYPES[int(c.type[k])]
    who = _who(int(c.victim[k]), customers, businesses)
    contact = start + timedelta(days=int(c.contact_day[k]))
    rows = np.flatnonzero(s.case == k)
    parts = []
    for r in rows:
        when = datetime.combine(start, datetime.min.time()) + timedelta(seconds=int(s.ts[r]))
        stamp = f"{when:%d %b} {when:%H:%M}"
        if s.kind[r] == EventType.NEW_PAYEE:
            parts.append(f"{stamp} adds a new payee")
        elif s.payer[r] != c.victim[k]:
            parts.append(f"{stamp} receives a {money(s.cents[r])} check (fake)")
        else:
            parts.append(f"{stamp} pays {money(s.cents[r])} by {Rail(int(s.rail[r])).name.lower()}")
    paid = paid_cents(p)[k]
    brand = f" posing as a {BRANDS[int(c.brand[k])]}" if c.brand[k] >= 0 else ""
    return (
        f"{NAMES[t.id]}: {who}, contacted {contact:%d %b %Y}{brand}. "
        + "; ".join(parts)
        + f". Lost {money(paid)} in all."
    )


def _who(account: int, customers: Customers, businesses: Businesses | None) -> str:
    metros = load_metros()
    rows = np.flatnonzero(customers.account == account)
    if len(rows):
        i = int(rows[0])
        city = metros.name[int(customers.metro[i])].split(",")[0].split("-")[0]
        return f"{customers.names.full(i)}, {int(customers.age_on(0)[i])}, {city}"
    if businesses is not None:
        rows = np.flatnonzero(businesses.account == account)
        if len(rows):
            i = int(rows[0])
            return f"{businesses.names.full(i)} ({int(businesses.staff_count[i])} staff)"
    return "a customer"


@dataclass
class OverlapSink:
    """Keeps only what the overlap measure needs: new-payee pairs and large final payments."""

    scam_source: str = "scammers"
    new_payee: dict[tuple[int, int], int] = field(default_factory=dict)
    large: list[tuple[int, int, int, int, bool]] = field(
        default_factory=list
    )  # ts, payer, payee, cents, scam
    scam_payments: int = 0
    scam_cents: int = 0

    def write_day(self, r: DayResult) -> None:
        e = r.events
        scam = r.source == (
            r.plugins.index(self.scam_source) if self.scam_source in r.plugins else -1
        )
        for k in np.flatnonzero(e.event_type == EventType.NEW_PAYEE):
            self.new_payee[(int(e.account_id[k]), int(e.counterparty_id[k]))] = int(e.ts[k])
        pay = e.event_type == EventType.PAYMENT
        victim_scam = pay & scam & np.isin(e.rail, [int(x) for x in Rail if x != Rail.CHECK])
        self.scam_payments += int(victim_scam.sum())
        self.scam_cents += int(e.amount_cents[victim_scam].sum())
        big = pay & (e.amount_cents >= LARGE_CENTS) & np.isin(e.rail, [int(x) for x in IRREVOCABLE])
        for k in np.flatnonzero(big | victim_scam):
            self.large.append(
                (
                    int(e.ts[k]),
                    int(e.account_id[k]),
                    int(e.counterparty_id[k]),
                    int(e.amount_cents[k]),
                    bool(scam[k]),
                )
            )

    def end_month(self, month: int) -> None:
        pass

    def close(self) -> None:
        pass

    def summary(self) -> dict[str, float]:
        """'Looks like a scam' = $1,000+ on a fast, final rail to a payee added in the last 24 hours."""
        genuine_alike = scam_alike = scam_total = genuine_large = 0
        for ts, payer, payee, cents, scam in self.large:
            added = self.new_payee.get((payer, payee))
            first_time = added is not None and 0 <= ts - added <= 86_400
            alike = first_time and cents >= LARGE_CENTS and True
            if scam:
                scam_total += 1
                scam_alike += int(alike)
            else:
                genuine_large += 1
                genuine_alike += int(alike)
        return {
            "scam_payments": scam_total,
            "scam_look_alike": scam_alike,
            "scam_look_ordinary": scam_total - scam_alike,
            "genuine_large_final": genuine_large,
            "genuine_look_alike": genuine_alike,
        }


GAP_BUCKETS = (
    ("under 5 minutes", 0, 5 * 60),
    ("5-30 minutes", 5 * 60, 30 * 60),
    ("30 minutes-2 hours", 30 * 60, 2 * 3600),
    ("2-24 hours", 2 * 3600, 86_400),
    ("1-7 days", 86_400, 7 * 86_400),
    ("over 7 days", 7 * 86_400, 1 << 62),
)


@dataclass
class GapSink:
    """For every new payee: how long until the first payment to it, and whether it was a scam.

    The gap between adding a payee and paying it must not be a shortcut: genuine customers often
    pay straight away too, and scammers sometimes have the payee added well before the money moves.
    """

    scam_source: str = "scammers"
    pending: dict[tuple[int, int], int] = field(default_factory=dict)
    gaps: list[tuple[int, bool, str]] = field(default_factory=list)  # seconds, scam, payee kind

    def write_day(self, r: DayResult) -> None:
        e = r.events
        scam_idx = r.plugins.index(self.scam_source) if self.scam_source in r.plugins else -1
        for k in np.flatnonzero(e.event_type == EventType.NEW_PAYEE):
            self.pending[(int(e.account_id[k]), int(e.counterparty_id[k]))] = int(e.ts[k])
        if not self.pending:
            return
        payers = np.fromiter({a for a, _ in self.pending}, dtype=np.int64)
        pay = (e.event_type == EventType.PAYMENT) & np.isin(e.account_id, payers)
        for k in np.flatnonzero(pay):
            key = (int(e.account_id[k]), int(e.counterparty_id[k]))
            added = self.pending.pop(key, None)
            if added is not None:
                self.gaps.append((int(e.ts[k]) - added, bool(r.source[k] == scam_idx), ""))

    def end_month(self, month: int) -> None:
        pass

    def close(self) -> None:
        pass

    def table(self) -> list[str]:
        g = np.array([x[0] for x in self.gaps], dtype=np.int64)
        scam = np.array([x[1] for x in self.gaps], dtype=bool)
        lines = [f"  {'gap from new payee to first payment':<36} {'scam':>8} {'genuine':>9}"]
        for name, lo, hi in GAP_BUCKETS:
            inside = (g >= lo) & (g < hi)
            lines.append(
                f"  {name:<36} {np.mean(inside[scam]) if scam.any() else 0:8.1%} {np.mean(inside[~scam]) if (~scam).any() else 0:9.1%}"
            )
        lines.append(
            f"  {'median':<36} {_duration(np.median(g[scam])) if scam.any() else '-':>8} {_duration(np.median(g[~scam])) if (~scam).any() else '-':>9}"
        )
        lines.append(
            f"  {'first payments measured':<36} {int(scam.sum()):>8,} {int((~scam).sum()):>9,}"
        )
        return lines


def _duration(seconds: float) -> str:
    if seconds < 3600:
        return f"{seconds / 60:.0f} min"
    if seconds < 86_400:
        return f"{seconds / 3600:.1f} h"
    return f"{seconds / 86_400:.1f} d"


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    """Print the step 4 review figures."""
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from scamsim.agents.population import BusinessesPlugin, CustomersPlugin
    from scamsim.agents.scammers import ScammersPlugin
    from scamsim.config import load_config
    from scamsim.engine import MemorySink, Simulation, TeeSink
    from scamsim.schedule_guard import run_heavy_job

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--size", default="dev")
    parser.add_argument(
        "--months", type=int, default=None, help="months run day by day for overlap"
    )
    args = parser.parse_args(argv)
    config = load_config(args.size)

    def work() -> None:
        targets = load_targets()
        bands = np.array(PopulationTargets.from_targets().age_shares)
        sample = figures(sample_cases(400_000, bands, stream(config.seed, "scam-calibration")))
        sim = Simulation(config)
        world = sim.run(MemorySink(), days=0)  # plans every case of the whole run
        del world
        people = next(p for p in sim.plugins if isinstance(p, CustomersPlugin)).table
        firms = next((p.table for p in sim.plugins if isinstance(p, BusinessesPlugin)), None)
        p = next(x for x in sim.plugins if isinstance(x, ScammersPlugin)).plan
        cases = run_cases(p)
        years = config.days / 365.25
        f = figures(cases, retail_customer_years=float(people.open_on(0).sum()) * years)
        print(
            f"Scams in '{config.name}' (seed {config.seed}, {config.months} months): {len(cases):,} victims who paid"
        )
        print("\n1. Who gets scammed: victims and losses by age (this run)")
        print("\n".join(age_table(cases, people)))
        ids = [
            "ic3_60plus_share_of_complaints",
            "ic3_60plus_share_of_losses",
            "ic3_60plus_share_lost_over_100k",
        ]
        print("  Settings check:")
        print("\n".join(target_lines(sample, targets, ids)))
        print("  This run:")
        print("\n".join(target_lines(f, targets, ids)))
        print(
            f"  Victims a year: {f['annual_scam_victim_rate']:.2%} of retail customers (assumption 1.50%)"
        )
        print("\n2. Loss per victim (this run)")
        print("\n".join(loss_distribution(cases)))
        ids = [k for k in sample if k.startswith(("ftc_median", "ic3_average"))]
        print("  Settings check:")
        print("\n".join(target_lines(sample, targets, ids)))
        print("  This run:")
        print("\n".join(target_lines(f, targets, ids)))
        print("\n3. Scam mix (within the six IC3 types)")
        ids = [k for k in sample if k.startswith(("ic3_count_share", "ic3_loss_share"))]
        print("  Settings check:")
        print("\n".join(target_lines(sample, targets, ids)))
        print("  This run:")
        print("\n".join(target_lines(f, targets, ids)))
        ids = ["ftc_share_reporting_loss_imposter", "ftc_share_reporting_loss_investment"]
        print("  Approaches that end in a loss (settings):")
        print("\n".join(target_lines(sample, targets, ids)))
        print(
            "\n4. Bank impersonation (FTC: banks are the largest slice of business impersonation)"
        )
        for name, fig in (("settings check", sample), ("this run", f)):
            ok = (
                "OK "
                if fig["bank_share_of_business_impersonation"] > fig["largest_other_brand_share"]
                else "OUT"
            )
            print(
                f"  {ok} {name}: banks {fig['bank_share_of_business_impersonation']:.0%} of business-impersonation losses; "
                f"next largest brand {fig['largest_other_brand_share']:.0%}"
            )
        print(
            "\n".join(
                target_lines(sample, targets, ["ftc_business_to_government_impersonation_ratio"])
            )
        )
        print("\n5. How each scam unfolds (this run)")
        print("\n".join(grooming_table(p)))
        print("\n   One example per type:")
        for i in range(len(TYPES)):
            rows = np.flatnonzero((p.cases.type == i) & (paid_cents(p) > 0))
            if len(rows):
                mid = rows[
                    np.argsort(paid_cents(p)[rows])[len(rows) // 2]
                ]  # a typical case, not an extreme
                print("   - " + journey(p, int(mid), people, firms, config.start_date))
        months = args.months or min(config.months, 3)
        overlap, gaps = OverlapSink(), GapSink()
        Simulation(replace(config, months=months)).run(TeeSink(overlap, gaps))
        o = overlap.summary()
        print(f"\n6. Overlap: scam and genuine payments ({months} month(s) run day by day)")
        print(
            "   'Looks like a scam' = $1,000 or more, on a fast and final rail (wire, P2P, RTP, FedNow),"
        )
        print("   to a payee added in the 24 hours before.")
        print(
            f"  Scam payments: {o['scam_payments']:,}; {o['scam_look_alike']:,} look like scams, "
            f"{o['scam_look_ordinary']:,} ({o['scam_look_ordinary'] / max(1, o['scam_payments']):.0%}) look ordinary"
            " (small, repeat payments to a payee already added, or card and ACH)"
        )
        print(
            f"  Genuine payments of $1,000+ on final rails: {o['genuine_large_final']:,}; "
            f"{o['genuine_look_alike']:,} look like scams (house deposits, first payments to new people)"
        )
        alike = o["scam_look_alike"] + o["genuine_look_alike"]
        print(
            f"  Of all payments that look like scams, {o['genuine_look_alike'] / max(1, alike):.0%} are genuine"
        )

        print("\n7. Timing: from 'new payee added' to the first payment (same run)")
        print("\n".join(gaps.table()))

    return run_heavy_job(f"scam review ({config.name})", work, now)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
