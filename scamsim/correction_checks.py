"""Phase 2 correction checks (7 Dec 2026): victims' everyday activity, escalation, scam rails.

    uv run python -m scamsim.correction_checks --size full --months 12 --on-pc

Martins' checks before the Phase 3 test:
1. **Victims vs non-victims.** Before the scam starts, do victims make as many payments, of the same
   size, to as many payees, as customers of the same age band and channel (digital or branch)? Each
   victim's 30-day block before the contact is compared with the average of never-victimised
   customers of the same cell in the same block. A ratio near 1 means picking victims creates no
   shortcut.
2. **Escalation.** Within cases of 3 or more payments: how often a later payment is bigger, the
   same, or smaller than the one before, and how often long scams pause for a week or more.
3. **Scam rails by size.** The rail mix of scam payments by size; wires under $500 should be rare.

Writes docs/reviews/phase2_correction_checks.md. All figures come from the calibrated simulation.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from scamsim.engine import Simulation
from scamsim.events import EventType, Rail
from scamsim.population import AGE_BANDS, Channel, age_band_of
from scamsim.scams import TYPES

BLOCK = 30  # days
OUT = Path("docs/reviews/phase2_correction_checks.md")
METRICS = ("payments (all)", "payments (not card)", "dollars sent", "distinct payees (not card)")
SIZE_BANDS = ((0, 50_000, "under $500"), (50_000, 200_000, "$500-2,000"),
              (200_000, 1_000_000, "$2,000-10,000"), (1_000_000, 1 << 62, "$10,000+"))  # fmt: skip


class ActivitySink:
    """Each customer's genuine outgoing payments per 30-day block (counts, dollars, payees)."""

    def __init__(self, sim: Simulation) -> None:
        self.sim = sim
        self.blocks = sim.config.days // BLOCK + 1
        empty = np.zeros((self.blocks, 0))
        self.count, self.noncard, self.dollars, self.payees = empty, empty, empty, empty
        self._pairs: list[npt.NDArray[np.int64]] = []
        self._block = 0
        self._ids = np.empty(0, dtype=np.int64)

    def _start(self) -> None:
        n = len(self._people().account)
        self.count = np.zeros((self.blocks, n))
        self.noncard = np.zeros((self.blocks, n))
        self.dollars = np.zeros((self.blocks, n))
        self.payees = np.zeros((self.blocks, n))

    def _people(self) -> Any:
        return self.sim.world.table("customers")

    def _close_block(self) -> None:
        if self._pairs:
            keys = np.unique(np.concatenate(self._pairs))
            rows = (keys >> 32).astype(np.int64)
            self.payees[self._block] += np.bincount(rows, minlength=self.payees.shape[1])
        self._pairs = []

    def write_day(self, r: Any) -> None:
        if self.count.shape[1] == 0:
            self._start()
        b = r.day // BLOCK
        if b != self._block:
            self._close_block()
            self._block = b
        if "customers" not in r.plugins:
            return
        e, people = r.events, self._people()
        mine = (r.source == r.plugins.index("customers")) & (e.event_type == EventType.PAYMENT)
        row = e.account_id - people.account[0]
        mine &= (row >= 0) & (row < len(people.account))  # paid by a customer (not salaries in)
        rows, cents = row[mine], e.amount_cents[mine].astype(np.float64)
        noncard = ~np.isin(e.rail[mine], [Rail.CARD, Rail.CREDIT_CARD])
        n = self.count.shape[1]
        self.count[b] += np.bincount(rows, minlength=n)
        self.noncard[b] += np.bincount(rows[noncard], minlength=n)
        self.dollars[b] += np.bincount(rows, weights=cents / 100, minlength=n)
        payee = e.counterparty_id[mine][noncard]
        if len(self._ids) != len(self.sim.world.accounts):  # dense numbers for the payees
            self._ids = self.sim.world.accounts.ids()
        dense = np.searchsorted(self._ids, payee).astype(np.int64)
        self._pairs.append(np.unique((rows[noncard] << 32) + dense))

    def end_month(self, month: int) -> None:
        pass

    def close(self) -> None:
        self._close_block()


def victims_vs_others(sim: Simulation, a: ActivitySink) -> list[str]:
    people: Any = sim.world.table("customers")
    sc: Any = next(p for p in sim.plugins if p.name == "scammers")
    cases = sc.plan.cases
    retail = np.flatnonzero(np.array([not TYPES[t].business_victims for t in cases.type]))
    rows_all = cases.victim[retail] - people.account[0]
    ok = (rows_all >= 0) & (rows_all < len(people.account))
    retail, rows_all = retail[ok], rows_all[ok]
    block = cases.contact_day[retail] // BLOCK - 1  # the full block before the contact's block
    keep = block >= 0
    retail, vrows, vblock = retail[keep], rows_all[keep], block[keep]
    victim = np.zeros(len(people.account), dtype=bool)
    victim[rows_all] = True
    band = age_band_of(people.age_on(0))
    cell = band * 2 + people.channel  # age band x channel
    tables = (a.count, a.noncard, a.dollars, a.payees)
    ratios: dict[str, list[float]] = defaultdict(list)
    by_type: dict[tuple[str, int], list[float]] = defaultdict(list)
    by_cell: dict[tuple[str, int], list[float]] = defaultdict(list)
    cache: dict[tuple[int, int, int], float] = {}
    for v, row, blk in zip(retail.tolist(), vrows.tolist(), vblock.tolist(), strict=True):
        start, end = blk * BLOCK, (blk + 1) * BLOCK
        if not (people.opened_day[row] <= start and people.closed_day[row] > end):
            continue
        for m, (name, table) in enumerate(zip(METRICS, tables, strict=True)):
            key = (m, blk, int(cell[row]))
            if key not in cache:
                peers = (
                    (cell == cell[row])
                    & ~victim
                    & (people.opened_day <= start)
                    & (people.closed_day > end)
                )
                cache[key] = float(table[blk][peers].mean()) if peers.any() else float("nan")
            base = cache[key]
            if base > 0:
                ratio = float(table[blk][row]) / base
                ratios[name].append(ratio)
                by_type[(name, int(cases.type[v]))].append(ratio)
                by_cell[(name, int(people.channel[row]))].append(ratio)
    lines = [
        "Each victim's 30 days before the scam block vs never-victimised customers of the same age band and "
        "channel in the same 30 days (ratio of the victim's value to the peers' average; 1.00 = the same).",
        "",
        "| measure | victims | average ratio | 95% interval | digital | branch |",
        "|---|---|---|---|---|---|",
    ]
    for name in METRICS:
        r = np.array(ratios[name])
        if not len(r):
            continue
        se = r.std(ddof=1) / np.sqrt(len(r)) if len(r) > 1 else float("nan")
        d = np.mean(by_cell[(name, int(Channel.DIGITAL))] or [np.nan])
        br = np.mean(by_cell[(name, int(Channel.BRANCH))] or [np.nan])
        lines.append(
            f"| {name} | {len(r):,} | {r.mean():.2f} | {r.mean() - 1.96 * se:.2f} - {r.mean() + 1.96 * se:.2f} | "
            f"{d:.2f} | {br:.2f} |"
        )
    lines += ["", "By scam type (average ratio):", "", "| scam type | victims | " + " | ".join(METRICS) + " |",
              "|---|---|" + "---|" * len(METRICS)]  # fmt: skip
    for i, t in enumerate(TYPES):
        n = len(by_type[(METRICS[0], i)])
        if n:
            vals = [np.mean(by_type[(m, i)]) if by_type[(m, i)] else float("nan") for m in METRICS]
            lines.append(f"| {t.id} | {n:,} | " + " | ".join(f"{v:.2f}" for v in vals) + " |")
    lines += [
        "",
        f"Age bands: {', '.join(AGE_BANDS)}; channel = digital or branch (scamsim.population).",
    ]
    return lines


def escalation(sim: Simulation) -> list[str]:
    sc: Any = next(p for p in sim.plugins if p.name == "scammers")
    s, cases = sc.plan.schedule, sc.plan.cases
    pay = (s.kind == EventType.PAYMENT) & (s.payer == cases.victim[s.case])
    case, ts, cents = s.case[pay], s.ts[pay], s.cents[pay]
    order = np.lexsort((ts, case))
    case, ts, cents = case[order], ts[order], cents[order]
    lines = [
        "Victims' planned payments, cases with 3 or more (after any test payment):",
        "",
        "| scam type | cases | later payment bigger | the same | smaller | gaps of 7+ days |",
        "|---|---|---|---|---|---|",
    ]
    for i, t in enumerate(TYPES):
        up = same = down = long_gaps = gaps = n_cases = 0
        for k in np.unique(case[cases.type[case] == i]).tolist():
            m = case == k
            c, w = cents[m], ts[m]
            if t.test_payment and len(c) > 1:
                c, w = c[1:], w[1:]
            if len(c) < 3:
                continue
            n_cases += 1
            d = np.diff(c)
            up, same, down = (
                up + int((d > 0).sum()),
                same + int((d == 0).sum()),
                down + int((d < 0).sum()),
            )
            g = np.diff(w)
            gaps += len(g)
            long_gaps += int((g >= 7 * 86_400).sum())
        total = up + same + down
        if n_cases:
            lines.append(
                f"| {t.id} | {n_cases:,} | {up / total:.0%} | {same / total:.0%} | {down / total:.0%} | "
                f"{long_gaps / max(1, gaps):.0%} |"
            )
    return lines


def scam_rails(sim: Simulation) -> list[str]:
    sc: Any = next(p for p in sim.plugins if p.name == "scammers")
    s, cases = sc.plan.schedule, sc.plan.cases
    pay = (s.kind == EventType.PAYMENT) & (s.payer == cases.victim[s.case])
    pay &= ~np.isin(s.rail, [Rail.CARD, Rail.CREDIT_CARD])
    rails = (Rail.ACH, Rail.WIRE, Rail.P2P, Rail.RTP, Rail.FEDNOW)
    lines = [
        "Victims' planned non-card payments, rail mix by size:",
        "",
        "| size | payments | " + " | ".join(r.name for r in rails) + " |",
        "|---|---|" + "---|" * len(rails),
    ]
    for lo, hi, name in SIZE_BANDS:
        k = pay & (s.cents >= lo) & (s.cents < hi)
        if k.any():
            lines.append(
                f"| {name} | {int(k.sum()):,} | "
                + " | ".join(f"{np.mean(s.rail[k] == r):.0%}" for r in rails)
                + " |"
            )
    return lines


def main(argv: list[str] | None = None) -> int:
    """Run the Phase 2 correction checks and write the review file."""
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from scamsim.config import load_config
    from scamsim.schedule_guard import run_heavy_job

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--size", default="dev")
    parser.add_argument("--months", type=int)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument(
        "--on-pc", action="store_true", help="on Martins' PC: quiet windows don't apply"
    )
    args = parser.parse_args(argv)
    config = load_config(args.size)
    if args.months:
        config = replace(config, months=args.months)

    def work() -> None:
        sim = Simulation(config)
        sink = ActivitySink(sim)
        sim.run(sink)
        lines = [
            "# Phase 2 correction checks",
            "",
            f"`uv run python -m scamsim.correction_checks --size {config.name} --months {config.months}`: "
            f"{config.customers:,} customers, seed {config.seed}. All figures come from the **calibrated simulation**.",
            "",
            "## 1. Victims vs non-victims before the scam",
            "",
            *victims_vs_others(sim, sink),
            "",
            "## 2. Escalation within a case",
            "",
            *escalation(sim),
            "",
            "## 3. Scam rails by size",
            "",
            *scam_rails(sim),
        ]
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\n".join(lines))

    if args.on_pc:
        work()
        return 0
    return run_heavy_job(f"correction checks ({config.name})", work)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
