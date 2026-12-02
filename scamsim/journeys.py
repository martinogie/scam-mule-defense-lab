"""The 100-journey review file (Phase 2 step 8): 50 ordinary customers and 50 scam victims, told
day by day in plain words, for Martins to judge whether they look like real banking.

    uv run python -m scamsim.journeys --size dev --months 9

Writes docs/reviews/phase2_journeys.md (the journeys) and, only if it doesn't exist yet,
data/reviews/phase2_journeys_review.csv (one row per journey for his verdicts; never overwritten).

What a journey shows: one customer's own events (payments out and in, logins, new payees,
reports) over a window, the bank's decisions on them, and, for scam journeys, the truth: which
payments were the scam, its type, and how the victim reacted. Card spending is folded into one line
per day so the unusual things stand out. All of it comes from the calibrated simulation; the
people are synthetic.
"""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from scamsim.bank import Action
from scamsim.engine import DayResult, Simulation
from scamsim.events import Claim, EventType, Rail
from scamsim.population import AGE_BANDS, Channel, age_band_of, load_metros
from scamsim.randomness import stream
from scamsim.scams import TYPES
from scamsim.world import AccountKind

DAY = 86_400
NORMAL_WINDOW_DAYS = 14
PER_KIND = 50
OUT_FILE = Path("docs/reviews/phase2_journeys.md")
REVIEW_FILE = Path("data/reviews/phase2_journeys_review.csv")
PAYEE_WORDS = {
    AccountKind.CUSTOMER: "another customer here",
    AccountKind.BUSINESS: "a small business here",
    AccountKind.EXTERNAL: "an account at another bank",
    AccountKind.PERSON_ELSEWHERE: "a person at another bank",
    AccountKind.BILLER: "a biller",
    AccountKind.MERCHANT: "a shop",
    AccountKind.EMPLOYER: "an employer",
    AccountKind.SUPPLIER: "a business at another bank",
    AccountKind.GOVERNMENT: "a government payer",
}
CARD_RAILS = (int(Rail.CARD), int(Rail.CREDIT_CARD))


class JourneySink:
    """Keeps only the events that touch the chosen accounts (chosen when the run starts)."""

    def __init__(self, sim: Simulation, seed: int) -> None:
        self.sim, self.seed = sim, seed
        self.chosen: set[int] = set()
        self.events: dict[int, list[tuple[int, ...]]] = defaultdict(list)
        self.scam_ids: set[int] = set()  # event ids made by the scammers (truth)

    def _choose(self) -> None:
        world = self.sim.world
        rng = stream(self.seed, "journeys")
        by_name = {p.name: p for p in self.sim.plugins}
        victims = set(by_name["scammers"].plan.cases.victim.tolist())  # type: ignore[attr-defined]
        mules = set(by_name["mules"].roster.account.tolist())  # type: ignore[attr-defined]
        fraud = set(by_name["fraudsters"].victim.tolist())  # type: ignore[attr-defined]
        people = world.accounts.ids(kind=AccountKind.CUSTOMER)
        ordinary = np.array(
            [a for a in people.tolist() if a not in victims | mules | fraud], dtype=np.int64
        )
        self.normal = rng.choice(ordinary, size=min(3 * PER_KIND, len(ordinary)), replace=False)
        self.chosen = set(self.normal.tolist()) | victims

    def write_day(self, r: DayResult) -> None:
        if not self.chosen:
            self._choose()
        e = r.events
        mine = np.isin(e.account_id, list(self.chosen)) | np.isin(
            e.counterparty_id, list(self.chosen)
        )
        scam = np.array([r.plugins[s] == "scammers" for s in r.source], dtype=bool)
        for k in np.flatnonzero(mine).tolist():
            row = (
                int(r.event_id[k]),
                int(e.ts[k]),
                int(e.event_type[k]),
                int(e.account_id[k]),
                int(e.counterparty_id[k]),
                int(e.amount_cents[k]),
                int(e.rail[k]),
                int(e.claim[k]),
            )
            for who in {row[3], row[4]} & self.chosen:
                self.events[who].append(row)
            if scam[k]:
                self.scam_ids.add(row[0])

    def end_month(self, month: int) -> None:
        pass

    def close(self) -> None:
        pass


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


class Writer:
    def __init__(self, sim: Simulation, sink: JourneySink) -> None:
        self.sim, self.sink = sim, sink
        self.world = sim.world
        self.start = datetime.combine(sim.config.start_date, datetime.min.time())
        people = self.world.table("customers")
        self.people: Any = people
        self.metros = load_metros()
        bank = sim.bank
        assert bank is not None  # noqa: S101
        d = bank.decisions
        self.decision = {
            (ts, a, c, cents): (act, went)
            for ts, a, c, cents, act, went in zip(
                d.ts, d.account, d.counterparty, d.cents, d.action, d.went_ahead, strict=True
            )
        }
        by_name = {p.name: p for p in sim.plugins}
        self.scammers: Any = by_name["scammers"]
        self.scam_payees = set(self.world.accounts.ids(owner="scammers").tolist())
        self.scam_payees |= set(by_name["mules"].roster.account.tolist())  # type: ignore[attr-defined]
        # Payments the bank stopped never reach the event stream: keep them to show as attempts.
        self.stopped: dict[int, list[tuple[int, ...]]] = defaultdict(list)
        for ts, a, c, cents, rail, act, went in zip(
            d.ts, d.account, d.counterparty, d.cents, d.rail, d.action, d.went_ahead, strict=True
        ):
            if not went and a in sink.chosen:
                self.stopped[a].append((-act, ts, int(EventType.PAYMENT), a, c, cents, rail, -1))

    def who(self, account: int) -> str:
        p = self.people
        row = int(account - p.account[0])
        if not 0 <= row < len(p.account):
            return "a small business customer"
        age = int(p.age_on(0)[row])
        band = AGE_BANDS[int(age_band_of(np.array([age]))[0])]
        metro = self.metros.name[int(p.metro[row])]
        channel = "app or online" if p.channel[row] == Channel.DIGITAL else "branch and phone"
        since = (
            "since before the run"
            if p.opened_day[row] <= 0
            else f"joined on day {int(p.opened_day[row])}"
        )
        return f"age band {band}, {metro}, banks mainly by {channel}, customer {since}"

    def payee(self, account: int) -> str:
        if account < 0:
            return ""
        kind = AccountKind(int(self.world.accounts.kind(np.array([account]))[0]))
        return PAYEE_WORDS.get(kind, "an account")

    def lines(self, account: int, lo: int, hi: int) -> list[str]:
        rows = [r for r in self.sink.events[account] if lo <= r[1] < hi]
        rows += [r for r in self.stopped.get(account, []) if lo <= r[1] < hi]
        rows.sort(key=lambda r: (r[1], r[0]))
        out: list[str] = []
        card: dict[str, list[int]] = defaultdict(list)
        new_payees: dict[int, int] = {}  # payee -> when added

        def flush_card(day: str) -> None:
            if card.get(day):
                c = card.pop(day)
                n = f"{len(c)} payment" + ("s" if len(c) > 1 else "")
                out.append(f"| {day} | | card spending: {n} at shops | {money(sum(c))} | |")

        for eid, ts, kind, payer, payee, cents, rail, claim in rows:
            when = self.start + timedelta(seconds=ts)
            day = f"{when:%a %d %b}"
            for d in [k for k in card if k != day]:
                flush_card(d)
            mark = " **(scam)**" if eid in self.sink.scam_ids else ""
            if kind == EventType.PAYMENT and payer == account and rail in CARD_RAILS and not mark:
                card[day].append(cents)
                continue
            if eid < 0:  # the bank stopped it, so it never happened: shown as an attempt
                tag = " **(scam)**" if payee in self.scam_payees else ""
                what = f"tries to send {Rail(rail).name} to {self.payee(payee)}{tag}"
                stop = f"{Action(-eid).name.lower()}, did not go ahead"
                out.append(f"| {day} | {when:%H:%M} | {what} | {money(cents)} | {stop} |")
                continue
            act = self.decision.get((ts, payer, payee, cents))
            bank = ""
            if act is not None:
                bank = f"{Action(act[0]).name.lower()}" + ("" if act[1] else ", did not go ahead")
            if kind == EventType.PAYMENT:
                if payer == account:
                    added = new_payees.get(payee, -2 * DAY)
                    first = " (new payee)" if 0 <= ts - added <= DAY else ""
                    what = f"sends {Rail(rail).name} to {self.payee(payee)}{first}{mark}"
                else:
                    what = f"receives {Rail(rail).name} from {self.payee(payer)}{mark}"
                out.append(f"| {day} | {when:%H:%M} | {what} | {money(cents)} | {bank} |")
            elif kind == EventType.LOGIN:
                out.append(f"| {day} | {when:%H:%M} | logs in{mark} | | |")
            elif kind == EventType.NEW_PAYEE:
                new_payees[payee] = ts
                out.append(
                    f"| {day} | {when:%H:%M} | adds a new payee: {self.payee(payee)}{mark} | | |"
                )
            elif kind == EventType.REPORT:
                how = Claim(claim).name.lower().replace("_", " ")
                out.append(
                    f"| {day} | {when:%H:%M} | reports a payment to the bank as {how}{mark} | {money(cents)} | |"
                )
        for d in list(card):
            flush_card(d)
        return out

    def normal(self, n: int, account: int) -> list[str]:
        rng = stream(self.sim.config.seed + account, "window")
        last = max(1, self.sim.config.days - NORMAL_WINDOW_DAYS)
        body: list[str] = []
        for _ in range(5):  # find a fortnight with something in it
            lo = int(rng.integers(0, last)) * DAY
            body = self.lines(account, lo, lo + NORMAL_WINDOW_DAYS * DAY)
            if len(body) >= 5:
                break
        return [
            f"### N{n:02d}: ordinary customer",
            "",
            f"{self.who(account)}. Two weeks, no scam.",
            "",
            *table(body),
        ]

    def scam(self, n: int, case: int) -> list[str]:
        s, c = self.scammers, self.scammers.plan.cases
        victim = int(c.victim[case])
        sch = s.plan.schedule
        times = sch.ts[sch.case == case]
        lo = max(0, int(times.min()) - 3 * DAY) if len(times) else int(c.contact_day[case]) * DAY
        hi = (
            min(self.sim.config.days * DAY, int(times.max()) + 14 * DAY)
            if len(times)
            else lo + 14 * DAY
        )
        ty = TYPES[int(c.type[case])].id.replace("_", " ")
        outcomes = [o for k, _, _, o in s.outcomes if k == case]
        reacts = "; ".join(outcomes) if outcomes else "the bank did not step in"
        reported = (
            f"reports after {s.report_delay[case] / DAY:.0f} days"
            if s.will_report[case]
            else "never reports it"
        )
        coached = ", coached on the phone by the scammer" if s.coached[case] else ""
        head = f"{ty} scam{coached}. Bank: {reacts}. Victim {reported} (claim: {Claim(int(s.claim[case])).name.lower()})."
        return [
            f"### S{n:02d}: scam victim",
            "",
            f"{self.who(victim)}.",
            "",
            head,
            "",
            *table(self.lines(victim, lo, hi)),
        ]


def table(body: list[str]) -> list[str]:
    if not body:
        return ["(no events in this window)", "", REVIEW_LINE, ""]
    return [
        "| day | time | what happened | amount | bank |",
        "|---|---|---|---|---|",
        *body,
        "",
        REVIEW_LINE,
        "",
    ]


REVIEW_LINE = "Realistic? yes / no. Notes:"


def pick_scams(sim: Simulation, sink: JourneySink, seed: int) -> list[int]:
    """Up to 50 cases where money moved, spread across scam types (round-robin)."""
    s: Any = next(p for p in sim.plugins if p.name == "scammers")
    paid = sorted(s.paid)
    rng = stream(seed, "journey-scams")
    by_type: dict[int, list[int]] = defaultdict(list)
    for case in rng.permutation(paid).tolist():
        by_type[int(s.plan.cases.type[case])].append(int(case))
    out: list[int] = []
    while len(out) < PER_KIND and any(by_type.values()):
        for t in sorted(by_type):
            if by_type[t] and len(out) < PER_KIND:
                out.append(by_type[t].pop())
    return out


def write(sim: Simulation, sink: JourneySink, out_file: Path, review_file: Path) -> tuple[int, int]:
    w = Writer(sim, sink)
    normal = [a for a in sink.normal.tolist() if sink.events[a]][:PER_KIND]
    scams = pick_scams(sim, sink, sim.config.seed)
    cfg = sim.config
    lines = [
        "# Phase 2: 100 journeys to review",
        "",
        f"From `uv run python -m scamsim.journeys --size {cfg.name} --months {cfg.months}` (seed {cfg.seed}).",
        "All of it comes from the **calibrated simulation**; the people are synthetic.",
        "",
        f"{len(normal)} ordinary customers (N01-N{len(normal):02d}, two weeks each) and {len(scams)} scam victims",
        f"(S01-S{len(scams):02d}, from 3 days before the first scam event to 2 weeks after the last). Scam journeys",
        "are spread across the scam types. **(scam)** marks the scammers' events (truth the bank never sees).",
        "The bank column shows the stand-in rules' decision (warn / hold / block). Card spending is one line a day.",
        "",
        "Record verdicts in `data/reviews/phase2_journeys_review.csv` (one row per journey).",
        "",
        "## Ordinary customers",
        "",
    ]
    for i, a in enumerate(normal, 1):
        lines += w.normal(i, a)
    lines += ["## Scam victims", ""]
    for i, case in enumerate(scams, 1):
        lines += w.scam(i, case)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if not review_file.exists():  # his verdicts: never overwritten
        review_file.parent.mkdir(parents=True, exist_ok=True)
        with review_file.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["journey", "kind", "realistic", "notes"])
            writer.writerows([[f"N{i:02d}", "ordinary", "", ""] for i in range(1, len(normal) + 1)])
            writer.writerows([[f"S{i:02d}", "scam", "", ""] for i in range(1, len(scams) + 1)])
    return len(normal), len(scams)


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    """Write the 100-journey review file."""
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from scamsim.config import load_config
    from scamsim.schedule_guard import run_heavy_job

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--size", default="dev")
    parser.add_argument("--months", type=int, default=9)
    parser.add_argument("--out", type=Path, default=OUT_FILE)
    parser.add_argument("--review", type=Path, default=REVIEW_FILE)
    args = parser.parse_args(argv)
    config = replace(load_config(args.size), months=args.months)

    def work() -> None:
        sim = Simulation(config)
        sink = JourneySink(sim, config.seed)
        sim.run(sink)
        n, s = write(sim, sink, args.out, args.review)
        print(f"Wrote {n} ordinary and {s} scam journeys to {args.out.as_posix()}")

    return run_heavy_job(f"journeys ({config.name})", work, now)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
