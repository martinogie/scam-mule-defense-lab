"""Planning a run's scam cases: victims, contact days, grooming, and every payment (step 4).

`plan()` turns the settings in scamsim.scams into concrete cases for one run:

1. how many victims of each type the run has (Poisson around the yearly numbers, so 1.5% of
   retail customers a year lose money);
2. when each scammer makes contact (any day of the run) and whom they reach: a customer open at
   the time, picked by the type's age preference (small businesses for invoice redirection);
3. how much the victim will lose in all (scamsim.scams.draw_losses);
4. the payment schedule: grooming time from contact to the first payment, then (for some types) a
   small test payment and payments that grow on the whole (with repeats, drops and pauses) spaced
   out over days or weeks, each first payment to a payee preceded by "new payee", on the type's
   rails, chosen by size (wires rarely under $1,000). ACH, wires and checks wait for a business
   day. Job scams start with a fake check paid in, which the victim then sends on.

Each victim is scammed once in a run. Payments after the run ends are dropped (the case is cut
off, as a real bank's data would be). Cases go to scammer gangs that specialise by type and share
a few receiving accounts at other banks, so the same payee shows up across victims (a signal mule
and payee analysis can use later).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Protocol

import numpy as np
import numpy.typing as npt

from scamsim.behaviour import draw_gaps
from scamsim.events import EventType, Rail
from scamsim.mules import Roster
from scamsim.population import Businesses, Customers, age_band_of
from scamsim.rails import RULES, is_business_day, next_business_day
from scamsim.scams import (
    TYPES,
    Cases,
    draw_brands,
    draw_losses,
    victims_per_year,
)

Int64Array = npt.NDArray[np.int64]
FloatArray = npt.NDArray[np.float64]
HOUR, DAY = 3600, 86_400
ACCOUNTS_PER_GANG = 4
CASES_PER_GANG = 25
CONTACT_HOURS = (9.0, 21.0)  # scammers call and message in waking hours
NEVER = 1 << 62
INSTANT = (Rail.P2P, Rail.RTP, Rail.FEDNOW)
# How long before the first payment the scammer has the victim add the payee (share, shortest,
# longest seconds). Overlaps with genuine customers (scamsim.behaviour.GENUINE_PAYEE_GAPS).
SCAM_PAYEE_GAPS = (
    (0.62, 60, 20 * 60),
    (0.13, 20 * 60, HOUR),
    (0.15, HOUR, 6 * HOUR),
    (0.10, 24 * HOUR, 3 * 24 * HOUR),
)
# Timing fix (approved 11 Dec 2026): in long scams (grooming of a month or more: investment,
# romance, invoice redirection) the victim sometimes sets up the "platform" or "partner" payee
# during the grooming, a week or more before the first payment.
LONG_SETUP_SHARE = 0.06
LONG_SETUP_DAYS = (7, 30)


# Escalation is not neat (Phase 2 correction, 7 Dec 2026): within a case, payments grow on the
# whole, but some repeat the last amount, some drop, and long scams pause for a week or more.
AMOUNT_JITTER = 0.35  # spread around the growth trend (log scale)
REPEAT_SHARE = 0.20  # of later payments, the same amount as the one before
DROP_SHARE = 0.15  # of later payments, smaller than the one before (30-80% of it)
PAUSE_SHARE = 0.15  # of gaps in long scams (gaps of 3+ days), an extra pause
PAUSE_DAYS = (7.0, 30.0)


def uneven_amounts(
    total: int, n: int, growth: float, test_payment: bool, rng: np.random.Generator
) -> list[int]:
    """`n` payment amounts in cents adding up to `total`: a rising trend with jitter, repeats and
    drops, rounded the way people type sums ($10s, $50s above $1,000). With `test_payment`, a
    small first payment "to see it works" (at most $500 and 5% of the total)."""
    if n <= 1:
        return [total]
    test = 0
    m = n
    if test_payment:
        w0 = growth ** np.arange(n - 1)
        test = int(min(total * 0.05, 50_000, 0.5 * total * w0[0] / w0.sum()))
        m = n - 1
    shape = growth ** np.arange(m) * rng.lognormal(0, AMOUNT_JITTER, m)
    for j in range(1, m):
        u = rng.random()
        if u < REPEAT_SHARE:
            shape[j] = shape[j - 1]
        elif u < REPEAT_SHARE + DROP_SHARE:
            shape[j] = shape[j - 1] * rng.uniform(0.3, 0.8)
    rest = total - test
    raw = rest * shape / shape.sum()
    step = np.where(raw > 100_000, 5_000, 1_000)
    cents = np.maximum(100, np.round(raw / step) * step).astype(np.int64)
    if test_payment and test >= cents.min():  # the test payment stays the smallest
        test = min(test, int(cents.min()) // 2)
        rest = total - test
    cents[int(np.argmax(cents))] += rest - int(cents.sum())  # the total stays exact
    if cents.min() < 100:  # tiny totals: fall back to an even split
        cents = np.full(m, rest // m, dtype=np.int64)
        cents[-1] += rest - int(cents.sum())
    if test_payment and test <= 0:
        # Long, steep cases leave the test payment under a cent: make it $1 (or half the smallest
        # payment) taken from the largest. No random draws, so other cases stay exactly the same.
        test = min(100, int(cents.min()) // 2)
        cents[int(np.argmax(cents))] -= test
    out: list[int] = ([test] if test_payment else []) + [int(c) for c in cents]
    return out


def size_fit(rail: Rail, cents: int) -> float:
    """How likely a scam payment of this size goes by this rail, relative to the type's mix: wires
    are for larger sums (rarely under $1,000), P2P apps for smaller ones."""
    if rail == Rail.WIRE:
        return 0.05 if cents < 100_000 else 0.5 if cents < 300_000 else 1.0
    if rail == Rail.P2P:
        return 0.3 if cents > 500_000 else 0.6 if cents > 200_000 else 1.0
    if rail == Rail.ACH:
        return 0.5 if cents < 20_000 else 1.0
    return 1.0


class OpenAccounts(Protocol):
    def __call__(self, count: int) -> Int64Array: ...


@dataclass(eq=False)
class Schedule:
    """Every planned scam event in time order. `case` links each event to its row in Cases."""

    ts: Int64Array
    kind: Int64Array  # EventType
    payer: Int64Array
    payee: Int64Array
    cents: Int64Array
    rail: Int64Array
    case: Int64Array

    def __len__(self) -> int:
        return len(self.ts)

    def take(self, rows: npt.NDArray[np.intp]) -> Schedule:
        return Schedule(*(getattr(self, f)[rows] for f in _FIELDS))


_FIELDS = ("ts", "kind", "payer", "payee", "cents", "rail", "case")


@dataclass(frozen=True)
class Plan:
    cases: Cases
    schedule: Schedule
    approaches: Int64Array  # contacts per type, including those that never paid
    gang_accounts: Int64Array  # gang g owns rows [g * ACCOUNTS_PER_GANG, (g + 1) * ...)


def _pick_victims(
    weights: FloatArray,
    opened: Int64Array,
    closed: Int64Array,
    days: Int64Array,
    rng: np.random.Generator,
) -> Int64Array:
    """For each contact day, a row open from that day for at least 60 more days, by weight."""
    p = weights / weights.sum()
    rows = rng.choice(len(weights), size=len(days), p=p)
    for _ in range(8):  # redraw anyone not open at the time; a few rounds settle nearly all
        bad = (opened[rows] > days) | (closed[rows] <= days + 60)
        if not bad.any():
            break
        rows[bad] = rng.choice(len(weights), size=int(bad.sum()), p=p)
    bad = (opened[rows] > days) | (closed[rows] <= days + 60)
    return np.where(bad, -1, rows)


class _Calendar:
    def __init__(self, start: date) -> None:
        self.start = start

    def business_time(self, ts: int) -> int:
        """`ts` if it falls in business hours (8:00-18:00) on a business day, else 10:00 on the
        next business day (wires, ACH and checks move only then)."""
        d = self.start + timedelta(days=ts // DAY)
        hour = ts % DAY // HOUR
        if is_business_day(d) and 8 <= hour < 18:
            return ts
        if hour >= 18 or not is_business_day(d):
            d = next_business_day(d + timedelta(days=1) if is_business_day(d) else d)
        return (d - self.start).days * DAY + 10 * HOUR


WAKING = (7, 23)  # victims make payments while awake


def _waking(ts: int, rng: np.random.Generator) -> int:
    """`ts` if it falls in waking hours, else between 8 and 10 the next morning."""
    hour = ts % DAY // HOUR
    if WAKING[0] <= hour < WAKING[1]:
        return ts
    day = ts // DAY + (1 if hour >= WAKING[1] else 0)
    return day * DAY + int(rng.uniform(8, 10) * HOUR)


def plan(
    customers: Customers,
    businesses: Businesses | None,
    days: int,
    start: date,
    rate: float,
    rng: np.random.Generator,
    open_accounts: OpenAccounts,
    mules: Roster | None = None,
    mule_share: float = 0.0,
) -> Plan:
    """All scam cases of a `days`-long run starting on `start`, with every event scheduled.

    With `mules` (this bank's mule accounts opened for the purpose, from the mules plug-in), a share
    `mule_share` of cases that pay by an instant rail send those payments to a mule here instead.
    """
    c = customers
    per_year = victims_per_year(int(c.open_on(0).sum()), rate)
    counts = rng.poisson(per_year * days / 365.25)
    type_idx = np.repeat(np.arange(len(TYPES)), counts)
    contact = rng.integers(0, max(days, 1), size=len(type_idx))
    victim = np.full(len(type_idx), -1, dtype=np.int64)
    band = np.full(len(type_idx), -1, dtype=np.int64)
    ages0 = c.age_on(0)
    for i, t in enumerate(TYPES):
        pick = np.flatnonzero(type_idx == i)
        if not len(pick):
            continue
        if t.business_victims:
            if businesses is not None and len(businesses):
                b = businesses
                rows = _pick_victims(
                    np.ones(len(b)), b.opened_day, np.full(len(b), NEVER), contact[pick], rng
                )
                victim[pick] = np.where(rows >= 0, b.account[np.maximum(rows, 0)], -1)
            continue
        weights = np.array(t.age_weights)[age_band_of(ages0)]
        rows = _pick_victims(weights, c.opened_day, c.closed_day, contact[pick], rng)
        ok = rows >= 0
        safe = np.maximum(rows, 0)
        victim[pick] = np.where(ok, c.account[safe], -1)
        band[pick] = np.where(ok, age_band_of(ages0[safe] + contact[pick] // 365), -1)
    # Each victim is scammed once in a run: drop repeat picks (rare) and unfilled ones.
    order = np.lexsort((contact, victim))
    first = np.ones(len(order), dtype=bool)
    first[1:] = victim[order][1:] != victim[order][:-1]
    keep = np.sort(order[first & (victim[order] >= 0)])
    type_idx, contact, victim, band = type_idx[keep], contact[keep], victim[keep], band[keep]
    cases = Cases(type_idx, band, draw_losses(type_idx, band, rng), victim, contact)
    cases.brand = draw_brands(type_idx, rng)

    # Gangs specialise by type and share a few receiving accounts across their cases.
    gang = np.zeros(len(cases), dtype=np.int64)
    n_gangs = 0
    for i in range(len(TYPES)):
        rows = np.flatnonzero(type_idx == i)
        if len(rows):
            g = -(-len(rows) // CASES_PER_GANG)
            gang[rows] = n_gangs + rng.integers(0, g, size=len(rows))
            n_gangs += g
    cases.gang = gang
    gang_accounts = np.asarray(open_accounts(n_gangs * ACCOUNTS_PER_GANG), dtype=np.int64)

    cal = _Calendar(start)
    out: dict[str, list[int]] = {f: [] for f in _FIELDS}

    def add(
        ts: int, kind: EventType, payer: int, payee: int, cents: int, rail: int, case: int
    ) -> None:
        for f, v in zip(_FIELDS, (ts, int(kind), payer, payee, cents, rail, case), strict=True):
            out[f].append(int(v))

    for k in range(len(cases)):
        t = TYPES[int(type_idx[k])]
        total = int(cases.loss_cents[k])
        n = int(rng.integers(t.payments[0], t.payments[1] + 1))
        amounts = uneven_amounts(total, n, t.growth, t.test_payment, rng)
        contact_ts = int(contact[k]) * DAY + int(rng.uniform(*CONTACT_HOURS) * HOUR)
        when = _waking(contact_ts + int(rng.uniform(*t.grooming_days) * DAY), rng)
        g = int(cases.gang[k])
        pool = gang_accounts[g * ACCOUNTS_PER_GANG : (g + 1) * ACCOUNTS_PER_GANG]
        payees = rng.choice(pool, size=2 if n > 3 else 1, replace=False)
        rails = list(t.rails)
        p = np.array(list(t.rails.values()))
        seen: set[int] = set()
        mule_payee: int | None = None  # a mule at this bank receiving this case's instant payments
        mule_decided = False
        if t.id == "job":  # a fake check arrives first; the victim sends money on before it bounces
            check_ts = cal.business_time(max(0, when - int(rng.uniform(1, 2) * DAY)))
            add(
                check_ts,
                EventType.PAYMENT,
                int(payees[0]),
                int(victim[k]),
                int(total * 1.1),
                Rail.CHECK,
                k,
            )
            when = max(when, check_ts + HOUR)
        for j, amount in enumerate(amounts):
            fit = p * np.array([size_fit(r, amount) for r in rails])
            rail = rails[int(rng.choice(len(rails), p=fit / fit.sum()))]
            if j == 0:
                first_rail = rail
            elif first_rail in (Rail.CARD, Rail.CREDIT_CARD):
                rail = first_rail  # a scam paid by card stays on the card (no new payee needed)
            ts = cal.business_time(when) if RULES[rail].business_days_only else when
            payee = int(payees[min(j * len(payees) // n, len(payees) - 1)])
            if rail in INSTANT and mules is not None and len(mules):
                if mule_payee is None and not mule_decided:
                    mule_decided = True
                    live = mules.active_at(int(ts // DAY))
                    if len(live) and rng.random() < mule_share:
                        mule_payee = int(rng.choice(live))
                if mule_payee is not None:
                    payee = mule_payee
            if rail not in (Rail.CARD, Rail.CREDIT_CARD) and payee not in seen:
                # Usually added minutes before (the victim is coached on the phone), sometimes
                # hours or days before, during grooming; never before the first contact.
                gap = int(draw_gaps(rng, 1, SCAM_PAYEE_GAPS)[0])
                if t.grooming_days[1] >= 30 and rng.random() < LONG_SETUP_SHARE:
                    gap = int(rng.uniform(*LONG_SETUP_DAYS) * DAY)
                new_ts = max(ts - gap, contact_ts)
                add(new_ts, EventType.NEW_PAYEE, int(victim[k]), payee, 0, -1, k)
                seen.add(payee)
            add(ts, EventType.PAYMENT, int(victim[k]), payee, amount, int(rail), k)
            wait = rng.uniform(*t.gap_hours) * HOUR
            if t.gap_hours[1] >= 72 and rng.random() < PAUSE_SHARE:
                wait += rng.uniform(*PAUSE_DAYS) * DAY  # long scams stall now and then
            when = _waking(ts + int(wait), rng)
    schedule = Schedule(*(np.array(out[f], dtype=np.int64) for f in _FIELDS))
    # Cut off at the end of the run, and drop anything after a victim leaves the bank (a long
    # romance or investment scam can outlast a customer's account).
    inside = schedule.ts < days * DAY
    rows = schedule.case
    closed = np.full(len(cases), NEVER, dtype=np.int64)
    is_customer = np.isin(cases.victim, c.account)
    closed[is_customer] = c.closed_day[np.searchsorted(c.account, cases.victim[is_customer])]
    inside &= schedule.ts // DAY < closed[rows]
    kept = np.flatnonzero(inside)
    schedule = schedule.take(kept[np.argsort(schedule.ts[kept], kind="stable")])
    p_pay = np.array([t.p_pay for t in TYPES])
    approaches = np.round(np.bincount(type_idx, minlength=len(TYPES)) / p_pay).astype(np.int64)
    return Plan(cases, schedule, approaches, gang_accounts)


def paid_cents(p: Plan) -> Int64Array:
    """What each case actually paid inside the run (victim payments only, not fake checks in)."""
    s = p.schedule
    victim_pays = (s.kind == EventType.PAYMENT) & (s.payer == p.cases.victim[s.case])
    return np.bincount(
        s.case[victim_pays], weights=s.cents[victim_pays], minlength=len(p.cases)
    ).astype(np.int64)
