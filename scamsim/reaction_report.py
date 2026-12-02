"""The step 6 review: reactions to the bank, and what the bank learns (labels), against targets.

    uv run python -m scamsim.reaction_report --size full --months 4

Sections: (1) the hidden true warning effects and where they are kept; (2) how warned scam victims
react, by scam type and age, with and without a coaching scammer; (3) how scammers adapt after a
block, with an example; (4) true versus bank-visible scam labels against the approved targets;
(5) when the bank learns an account is a mule; (6) unauthorised fraud, the contrast case; (7) a
leakage check of the bank-visible tables. All figures come from the calibrated simulation.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import replace
from datetime import datetime, timedelta

import numpy as np

from scamsim.bank import Action
from scamsim.calibration import load_targets
from scamsim.engine import DayResult
from scamsim.events import Claim, EventType, Rail
from scamsim.labels import (
    BANK_DECISION_COLUMNS,
    BANK_EVENT_COLUMNS,
    KNOWN_MULE_COLUMNS,
    TRACE_DAYS,
    KnownMules,
    Pseudonyms,
    bank_decisions,
    bank_events,
)
from scamsim.population import AGE_BANDS
from scamsim.scams import TYPES
from scamsim.world import AccountKind, World

DAY = 86_400
TRUTH_WORDS = ("source", "case", "scam", "mule", "truth", "effect", "coached", "plugin")


class Collector:
    """Gathers, day by day, what the review needs (bank-visible tables and a few truth counts)."""

    def __init__(self, sim: object, ids: Pseudonyms) -> None:
        self.sim, self.ids = sim, ids
        self.known = KnownMules()
        self.reports: Counter[tuple[str, int]] = Counter()  # (who made it, claim)
        self.leaks: list[str] = []
        self.event_tables = 0

    def write_day(self, r: DayResult) -> None:
        world: World = self.sim.world  # type: ignore[attr-defined]
        self.known.write_day(r, world)
        e = r.events
        rep = np.flatnonzero(e.event_type == EventType.REPORT)
        for k in rep.tolist():
            self.reports[(r.plugins[r.source[k]], int(e.claim[k]))] += 1
        if r.day % 7 == 0:  # spot-check the bank-visible tables for leaks every week
            self.leaks += leak_problems(bank_events(r, self.ids), world, BANK_EVENT_COLUMNS)
            self.event_tables += 1

    def end_month(self, month: int) -> None:
        pass

    def close(self) -> None:
        pass


def leak_problems(
    table: dict[str, np.ndarray], world: World, columns: tuple[str, ...]
) -> list[str]:
    """Does a bank-visible table show anything only the simulator should know?"""
    out = []
    if tuple(table) != columns:
        out.append(f"unexpected columns {sorted(set(table) ^ set(columns))}")
    for name in table:
        if any(word in name for word in TRUTH_WORDS):
            out.append(f"column '{name}' names a truth field")
    raw = world.accounts.ids()
    for name in ("account", "counterparty"):
        if name in table and np.isin(table[name], raw).any():
            out.append(f"raw account numbers (which reveal who owns them) in '{name}'")
    for name in ("device", "ip"):
        if name in table:
            v = table[name][table[name] >= 0]
            if (
                len(v) and (v < 10**11).any()
            ):  # raw identifiers are below 10^11; scrambled ones aren't
                out.append(f"raw identifiers (which reveal who uses them) in '{name}'")
    return out


def effects_lines() -> list[str]:
    from scamsim.truth import ARMS, EFFECTS_FILE, load_effects

    t = load_effects()
    lines = [
        f"  Kept in {EFFECTS_FILE.as_posix().split('scam-mule-defense-lab/')[-1]} (package scamsim.truth)."
    ]
    lines.append(
        "  Read only by the simulator's agents and the final check; analysis code may not import it"
    )
    lines.append("  (scamsim/tests/test_truth.py). Chance a warned scam victim stops the payment:")
    lines.append(
        f"  {'scam type':<28} {'A generic':>10} {'B specific':>11} {'C + 30-min delay':>17}"
    )
    for ty in TYPES:
        row = [t.stop_when_warned[a][ty.id] for a in ARMS]
        lines.append(f"  {ty.id:<28} {row[0]:10.0%} {row[1]:11.0%} {row[2]:17.0%}")
    lines.append(
        f"  Coached victims (scammer on the phone, {t.share_of_cases_coached:.0%} of impersonation and tech-support cases):"
        f" x{t.coaching_multiplier:g}. Age 60-69/70-79/80+: x{t.age_multiplier[4]:g}/x{t.age_multiplier[5]:g}/x{t.age_multiplier[6]:g}."
    )
    lines.append(
        "  Genuine customers giving up when warned: A {:.0%}, B {:.0%}, C {:.0%}; released after a call {:.0%}.".format(
            *(t.genuine_gives_up[a] for a in ARMS), t.genuine_released_after_call
        )
    )
    return lines


def stop(outcome: str) -> bool:
    return outcome.startswith("stopped")


def reaction_lines(scammers: object) -> list[str]:
    c = scammers.plan.cases  # type: ignore[attr-defined]
    coached = scammers.coached  # type: ignore[attr-defined]
    warned = [(k, out) for k, act, _, out in scammers.outcomes if act == Action.WARN]  # type: ignore[attr-defined]
    lines = [
        f"  Warned scam payments: {len(warned):,}; stopped {sum(stop(o) for _, o in warned):,}, went ahead {sum(not stop(o) for _, o in warned):,}"
    ]
    lines.append(f"  {'by scam type':<28} {'warned':>7} {'stopped':>8} {'went ahead':>11}")
    for i, ty in enumerate(TYPES):
        rows = [o for k, o in warned if c.type[k] == i]
        if rows:
            s = sum(stop(o) for o in rows)
            lines.append(
                f"  {ty.id:<28} {len(rows):7,} {s / len(rows):8.0%} {1 - s / len(rows):11.0%}"
            )
    lines.append(f"  {'by age band':<28} {'warned':>7} {'stopped':>8}")
    for b, name in enumerate(AGE_BANDS):
        rows = [o for k, o in warned if c.band[k] == b]
        if rows:
            lines.append(
                f"  {name:<28} {len(rows):7,} {sum(stop(o) for o in rows) / len(rows):8.0%}"
            )
    for flag, name in ((True, "coached by the scammer"), (False, "not coached")):
        rows = [o for k, o in warned if bool(coached[k]) == flag]
        if rows:
            lines.append(
                f"  {name:<28} {len(rows):7,} {sum(stop(o) for o in rows) / len(rows):8.0%}"
            )
    counts = Counter(out for _, _, _, out in scammers.outcomes)  # type: ignore[attr-defined]
    lines.append("  All outcomes: " + "; ".join(f"{k} {v:,}" for k, v in counts.most_common()))
    return lines


def adaptation_lines(scammers: object, start: datetime) -> list[str]:
    a = scammers.adaptations  # type: ignore[attr-defined]
    if not a:
        return ["  No blocks in this run."]
    c = scammers.plan.cases  # type: ignore[attr-defined]
    sch = scammers.plan.schedule  # type: ignore[attr-defined]
    rail_changed = 0
    for k, _ts, _old, _new, _parts, new_rail in a:
        before = sch.rail[(sch.case == k) & (sch.kind == EventType.PAYMENT)]
        rail_changed += int(len(before) == 0 or new_rail not in before.tolist())
    lines = [
        f"  Blocks the scammer adapted to: {len(a):,}. Every one moved to a new payee (a fresh account), split the",
        f"  rest into 2-3 smaller payments, and {rail_changed / len(a):.0%} also switched rail. The gang stops using the blocked",
        "  account for its other victims too. After a second block in the same case, the scammer gives up.",
    ]
    k, ts, _old, _new, parts, new_rail = a[0]
    when = start + timedelta(seconds=int(ts))
    lines.append(
        f"  Example: a {TYPES[int(c.type[k])].id.replace('_', ' ')} scam. On {when:%d %b} at {when:%H:%M} the bank blocked the victim's payment"
        f" to an account it had on its blocklist (reported by another victim). Within hours the scammer gave a new account,"
        f" and the victim sent the money in {parts} smaller payments by {Rail(new_rail).name.lower()}."
    )
    return lines


def label_lines(scammers: object, collector: Collector) -> list[str]:
    t = load_targets()
    c = scammers.plan.cases  # type: ignore[attr-defined]
    paid = set(scammers.paid)  # type: ignore[attr-defined]
    rows = np.array(sorted(paid), dtype=np.int64)
    lines = []
    if len(rows):
        rate = float(np.mean(scammers.will_report[rows]))  # type: ignore[attr-defined]
        tr = t.get("scam_reporting_rate_to_bank")
        assert tr.value is not None  # noqa: S101
        assert tr.tolerance is not None  # noqa: S101
        lines.append(
            f"  Victims who ever tell the bank: {rate:.0%} (target {tr.value:.0%}, range {tr.tolerance.low:.0%}-{tr.tolerance.high:.0%})"
        )
        lines.append(
            f"  {'reporting delay by scam type':<28} {'median days':>12} {'target':>7} {'after 60 days':>14}"
        )
        delay = scammers.report_delay / DAY  # type: ignore[attr-defined]
        for i, ty in enumerate(TYPES):
            k = rows[c.type[rows] == i]
            if len(k):
                tg = t.get(f"median_reporting_delay_days_{ty.id}").value
                lines.append(
                    f"  {ty.id:<28} {np.median(delay[k]):12.1f} {tg:7g} {np.mean(delay[k] > 60):14.1%}"
                )
        mis = float(np.mean(scammers.claim[rows] == Claim.UNAUTHORISED))  # type: ignore[attr-defined]
        lines.append(
            f"  Scam reports recorded as unauthorised: {mis:.1%} (target 10%, range 5%-20%)"
        )
    r = collector.reports
    scam_reports = r[("scammers", Claim.SCAM)] + r[("scammers", Claim.UNAUTHORISED)]
    wrong = r[("customers", Claim.SCAM)] + r[("customers", Claim.UNAUTHORISED)]
    fraud = r[("fraudsters", Claim.UNAUTHORISED)]
    total = scam_reports + wrong + fraud
    lines.append(f"  Reports the bank received in the run (one per reported payment): {total:,}")
    lines.append(
        f"    from scam victims {scam_reports:,}; from unauthorised-fraud victims {fraud:,}; wrong disputes {wrong:,} ({wrong / max(1, total):.0%})"
    )
    lines.append(
        "    Wrong disputes: genuine payments reported as fraud (approved assumption wrong_disputes_per_year, 0.4% of customers a year)."
    )
    lines.append(
        "  Many reports arrive after the run ends (long delays): the bank never sees them in this window."
    )
    return lines


def pending_learning(mules: object, scammers: object, world: World) -> dict[int, int]:
    """Mule -> earliest time the bank WILL learn of it from events already set in motion by the
    end of the run: another bank's notice still on its way (if the account will still be open), or
    a victim's report still to come that the bank can trace to one of its own accounts."""
    out: dict[int, int] = {}

    def soon(account: int, when: int) -> None:
        if account not in out or when < out[account]:
            out[account] = when

    for when, mule, _ in mules.notices:  # type: ignore[attr-defined]
        if world.accounts.is_open(np.array([mule]), when // DAY)[0]:
            soon(int(mule), int(when))
    roster = set(mules.roster.account.tolist())  # type: ignore[attr-defined]
    ours = (int(AccountKind.CUSTOMER), int(AccountKind.BUSINESS))
    for case, when in scammers.report_due.items():  # type: ignore[attr-defined]
        for payee, _, _ in scammers.paid.get(case, []):  # type: ignore[attr-defined]
            if payee in roster and int(world.accounts.kind(np.array([payee]))[0]) in ours:
                soon(int(payee), int(when) + TRACE_DAYS * DAY)
    return out


def learning_split(
    used: list[int], known: dict[int, tuple[int, int]], pending: dict[int, int], run_end: int
) -> tuple[list[int], list[int], list[int]]:
    """Mules that took scam money: (learned within the run, learned only after it, never learned).

    "Never" means nothing already in motion will tell the bank: no notice on its way and no victim
    report still to come about the money they received in the run.
    """
    within = [a for a in used if a in known and known[a][0] < run_end]
    later = [a for a in used if a not in within and (a in known or a in pending)]
    never = [a for a in used if a not in within and a not in later]
    return within, later, never


def mule_lines(
    mules: object, scammers: object, known: KnownMules, world: World, run_end: int
) -> list[str]:
    first_in = mules.first_in  # type: ignore[attr-defined]
    used = sorted(first_in)
    pending = pending_learning(mules, scammers, world)
    within, later, never = learning_split(used, known.first, pending, run_end)
    n = max(1, len(used))
    lines = [f"  Mules that received scam money: {len(used):,}"]
    lines.append(
        f"    learned within the run window:            {len(within):5,} ({len(within) / n:.0%})"
    )
    lines.append(
        f"    not learned within the window, but later: {len(later):5,} ({len(later) / n:.0%})  (a notice or report is already on its way)"
    )
    lines.append(
        f"    would never be learned:                   {len(never):5,} ({len(never) / n:.0%})  (no notice or report will ever come)"
    )
    lines.append(
        "  Why never: their victims at other banks did not report (half don't), a notice arrived after the account"
    )
    lines.append(
        "  closed, or this bank's own victims never reported. More scam money later could still give them away."
    )
    how = Counter(known.first[a][1] for a in within)
    for code, name in ((1, "a customer's report, traced"), (2, "another bank's notice")):
        lines.append(f"    learned within the window from {name}: {how[code]:,}")
    if within:
        delays = np.array([(known.first[a][0] - first_in[a]) / DAY for a in within])
        q = np.quantile(delays, [0.1, 0.25, 0.5, 0.75, 0.9])
        lines.append(
            "  Days from the mule's first scam money to the bank knowing (10th/25th/50th/75th/90th): "
            + " / ".join(f"{x:.0f}" for x in q)
        )
    if within or later:
        far = 1 << 62
        every = [
            (min(known.first.get(a, (far, 0))[0], pending.get(a, far)) - first_in[a]) / DAY
            for a in within + later
        ]
        q = np.quantile(every, [0.5, 0.9])
        lines.append(
            f"  Including those learned after the window: median {q[0]:.0f} days, 90th percentile {q[1]:.0f} days"
        )
    return lines


def fraud_lines(fraudsters: object) -> list[str]:
    from scamsim.agents.fraudsters import KIND_NAMES

    f = fraudsters
    s = f.schedule  # type: ignore[attr-defined]
    pay = s[:, 1] == EventType.PAYMENT
    lines = []
    for k, name in enumerate(KIND_NAMES):
        cases = np.flatnonzero(f.kind == k)  # type: ignore[attr-defined]
        rows = pay & np.isin(s[:, 8], cases)
        rep = [c for c in cases.tolist() if c in f.reported]  # type: ignore[attr-defined]
        lines.append(
            f"  {name:<18} {len(cases):6,} cases, {int(rows.sum()):6,} payments, ${s[rows, 4].sum() / 100:12,.0f}; reported so far {len(rep):,}"
        )
    will = f.will_report  # type: ignore[attr-defined]
    planned = f.report_delay[will] / DAY  # type: ignore[attr-defined]
    lines.append(
        f"  Reported: {np.mean(will):.0%} of cases (refund right); median delay {np.median(planned):.1f} days (target 3); always labelled 'unauthorised'"
    )
    lines.append(
        "  How it differs from scams: the criminal sends the money, not the customer; stolen cards are bursts of card"
    )
    lines.append(
        "  payments at unfamiliar shops; takeovers start with a login from a new device and address; reports come fast."
    )
    return lines


def decision_lines(d: object, scammers: object, mules: object, fraudsters: object) -> list[str]:
    """Warn / hold / block counts by who was paying (genuine customer, scam victim, ...)."""
    groups = {
        "scam victim": set(scammers.plan.cases.victim.tolist()),  # type: ignore[attr-defined]
        "mule": set(mules.roster.account.tolist()),  # type: ignore[attr-defined]
        "unauthorised-fraud victim": set(fraudsters.victim.tolist()),  # type: ignore[attr-defined]
    }

    def who(account: int) -> str:
        return next((g for g, members in groups.items() if account in members), "genuine customer")

    names = ["genuine customer", *groups]
    lines = [f"  {'who was paying':<28} {'warned':>7} {'held':>6} {'blocked':>8}"]
    acts = np.array(d.action)  # type: ignore[attr-defined]
    payers = [who(a) for a in d.account]  # type: ignore[attr-defined]
    for name in names:
        mine = np.array([p == name for p in payers], dtype=bool)
        counts = [int((mine & (acts == a)).sum()) for a in (Action.WARN, Action.HOLD, Action.BLOCK)]
        lines.append(f"  {name:<28} {counts[0]:7,} {counts[1]:6,} {counts[2]:8,}")
    lines.append(
        "  (A scam victim's or fraud victim's genuine payments count under their group. Mules here are"
    )
    lines.append(
        "  this bank's own customers who forward money; blocks hit their forwards to reported accounts.)"
    )
    return lines


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    """Print the step 6 review."""
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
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
        ids = Pseudonyms(config.seed)
        collector = Collector(sim, ids)
        world = sim.run(collector)
        by_name = {p.name: p for p in sim.plugins}
        scammers, mules, fraudsters = by_name["scammers"], by_name["mules"], by_name["fraudsters"]
        start = datetime.combine(config.start_date, datetime.min.time())
        print(
            f"Reactions and labels in '{config.name}' (seed {config.seed}, {config.months} months)"
        )
        print("\n1. The hidden true effect of each warning arm")
        print("\n".join(effects_lines()))
        print("\n2. How warned scam victims react (this run)")
        print("\n".join(reaction_lines(scammers)))
        print("\n3. Scammer adaptation after a block")
        print("\n".join(adaptation_lines(scammers, start)))
        print("\n4. True vs bank-visible scam labels")
        print("\n".join(label_lines(scammers, collector)))
        print("\n5. When the bank learns an account is a mule")
        print("\n".join(mule_lines(mules, scammers, collector.known, world, config.days * DAY)))
        print("\n6. Unauthorised fraud (the contrast case)")
        print("\n".join(fraud_lines(fraudsters)))
        print("\n7. Leakage check of the bank-visible tables")
        assert sim.bank is not None  # noqa: S101
        decisions = bank_decisions(sim.bank.decisions, ids)
        problems = collector.leaks + leak_problems(decisions, world, BANK_DECISION_COLUMNS)
        problems += leak_problems(collector.known.table(ids), world, KNOWN_MULE_COLUMNS)
        print(
            f"  Checked {collector.event_tables} weekly event tables, the decisions table ({len(sim.bank.decisions):,} rows) and the known-mule table."
        )
        print(
            "  "
            + (
                "No truth found in any bank-visible table."
                if not problems
                else "PROBLEMS: " + "; ".join(sorted(set(problems)))
            )
        )
        print("\n8. Whose payments the bank's stand-in rules stopped (truth side, for the review)")
        print("\n".join(decision_lines(sim.bank.decisions, scammers, mules, fraudsters)))

    return run_heavy_job(f"reaction review ({config.name})", work, now)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
