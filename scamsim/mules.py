"""Money mules (Phase 2 step 5): who they are, where their money comes from, how fast it moves on.

A mule is a bank account that receives scam money and passes it on, so the money is hard to trace
and recover. This bank's mules come in three kinds:

- **New accounts**, opened for the purpose a few weeks to months before their first use (so they are
  "young": opened within 12 months, scamsim.calibration.YOUNG_ACCOUNT_MONTHS);
- **Recruited customers**: existing customers talked into "receiving payments for a friend" or a
  "money transfer job" (mostly older accounts);
- **Former job-scam victims**: after a fake job (step 4), some are moved on to a "payment
  processing" role and start receiving and forwarding money, as happens in real life.

Most money reaching this bank's mules comes from **victims at other banks**: that is what the
receiving bank sees. Some of this bank's own scam victims pay this bank's mules too (step 4's scam
payments, rerouted). Each mule sees the money arrive (at the next intra-day step, ADR 0007),
holds it for a few hours (median 6, `mule_median_forwarding_hours`), keeps a small cut, and
forwards the rest, usually to cash-out accounts elsewhere, sometimes to another mule here (a chain).

Targets: `mule_account_share` (0.2% of the bank's accounts a year), `mule_median_forwarding_hours`
(6) and `mule_young_account_share` (60%). The rest are model settings below.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

from scamsim.calibration import YOUNG_ACCOUNT_MONTHS, Targets, load_targets
from scamsim.events import Rail
from scamsim.population import Check, Customers

Int64Array = npt.NDArray[np.int64]
FloatArray = npt.NDArray[np.float64]
HOUR, DAY = 3600, 86_400
YOUNG_DAYS = round(YOUNG_ACCOUNT_MONTHS * 365.25 / 12)
NEW, RECRUITED, JOB_VICTIM = 0, 1, 2
KIND_NAMES = ("new account", "recruited customer", "former job-scam victim")


def _target(target_id: str) -> float:
    value = load_targets().get(target_id).value
    assert value is not None  # noqa: S101 - approved numeric assumptions
    return value


@dataclass(frozen=True)
class MuleSettings:
    accounts_per_year: float = field(default_factory=lambda: _target("mule_account_share"))
    hold_median_hours: float = field(
        default_factory=lambda: _target("mule_median_forwarding_hours")
    )
    new_account_share: float = 0.55  # of mules, accounts opened for the purpose (all young)
    recruited_share: float = 0.32  # of mules, existing customers talked into it
    job_victim_recruit_rate: float = 0.6  # of job-scam victims, moved on to mule work later
    new_account_age_days: tuple[int, int] = (7, 300)  # opened this long before first use
    active_days: tuple[int, int] = (7, 60)  # how long a mule is used before being dropped
    inbound_payments: tuple[int, int] = (3, 12)  # scam payments in from victims at other banks
    inbound_median_cents: int = 120_000
    inbound_sigma: float = 1.0
    inbound_rails: tuple[tuple[Rail, float], ...] = (
        (Rail.P2P, 0.45),
        (Rail.RTP, 0.25),
        (Rail.ACH, 0.15),
        (Rail.WIRE, 0.10),
        (Rail.FEDNOW, 0.05),
    )
    hold_sigma: float = 1.0  # spread of holding times (log scale): most 1-30 hours
    # The mule decides to wait about this long; seeing the money only at the next hourly step, and
    # wires waiting for business hours, add the rest, so the time actually held has a median near
    # the target (`hold_median_hours`, measured by `figures`).
    hold_draw_median_hours: float = 5.0
    cut: tuple[float, float] = (0.03, 0.10)  # the mule's share, kept
    forward_splits: tuple[int, int] = (1, 3)  # one arrival forwarded in this many payments
    chain_share: float = 0.2  # forwards that go to another mule here (layering)
    forward_rails: tuple[tuple[Rail, float], ...] = (
        (Rail.P2P, 0.35),
        (Rail.RTP, 0.30),
        (Rail.WIRE, 0.20),
        (Rail.FEDNOW, 0.15),
    )
    own_victim_share: float = (
        0.15  # of this bank's victims' instant/P2P scam payments, to a mule here
    )
    cashout_accounts: int = 40  # crypto exchanges, overseas accounts and the like (other banks)
    # How this bank hears about its mules from outside (step 6): a victim at another bank reports
    # the payment to their bank, which sends this bank a notice some days later.
    other_bank_victim_reports: float = 0.5  # same as scam_reporting_rate_to_bank
    other_bank_victim_delay_days: float = 5.0  # median days before that victim reports
    notice_lag_days: tuple[int, int] = (2, 20)  # their bank's investigation, then the notice
    # Networks: a controller runs several mule accounts (shared identifiers, scamsim.identity).
    accounts_per_network: int = 5
    network_phone_share: float = (
        0.3  # accounts opened for muling, registered with the network's phone
    )
    # Whether the controller runs an account is decided once per mule (not per payment):
    controlled_new: float = 0.70  # accounts opened for muling, run from the controller's device
    controlled_recruited: float = 0.08  # recruits and former job-scam victims: mostly their own
    controller_login_rate: float = 0.9  # of a controlled account's logins, from the controller


SETTINGS = MuleSettings()


@dataclass(eq=False)
class Roster:
    """Every mule account of a run: who, what kind, and when it is in use."""

    account: Int64Array = field(default_factory=lambda: np.empty(0, np.int64))
    kind: Int64Array = field(default_factory=lambda: np.empty(0, np.int64))
    opened_day: Int64Array = field(default_factory=lambda: np.empty(0, np.int64))
    active_from: Int64Array = field(default_factory=lambda: np.empty(0, np.int64))  # day
    active_to: Int64Array = field(default_factory=lambda: np.empty(0, np.int64))  # day (excluded)
    network: Int64Array = field(default_factory=lambda: np.empty(0, np.int64))  # controller

    def __len__(self) -> int:
        return len(self.account)

    def add(self, other: Roster) -> None:
        for name in ("account", "kind", "opened_day", "active_from", "active_to", "network"):
            setattr(self, name, np.concatenate([getattr(self, name), getattr(other, name)]))

    def active_at(self, day: int, kinds: tuple[int, ...] | None = None) -> Int64Array:
        live = (self.active_from <= day) & (day < self.active_to)
        if kinds is not None:
            live &= np.isin(self.kind, kinds)
        return self.account[live]


def mule_count(bank_accounts: int, days: int, s: MuleSettings = SETTINGS) -> int:
    """Expected mule accounts over a run (new + recruited + former job-scam victims)."""
    return round(s.accounts_per_year * bank_accounts * days / 365.25)


def plan_new_accounts(
    total: int, days: int, rng: np.random.Generator, s: MuleSettings = SETTINGS
) -> Roster:
    """Accounts opened for muling: first used on a day of the run, opened weeks to months before."""
    n = round(total * s.new_account_share)
    start = rng.integers(0, max(days, 1), size=n)
    opened = start - rng.integers(*s.new_account_age_days, size=n)
    end = start + rng.integers(*s.active_days, size=n)
    return Roster(np.empty(n, np.int64), np.full(n, NEW), opened, start, end)


def recruit_customers(
    c: Customers, total: int, days: int, rng: np.random.Generator, s: MuleSettings = SETTINGS
) -> Roster:
    """Existing customers talked into mule work, open for their whole time in use."""
    n = round(total * s.recruited_share)
    start = rng.integers(0, max(days, 1), size=n)
    end = start + rng.integers(*s.active_days, size=n)
    rows = rng.integers(0, len(c), size=n) if len(c) else np.empty(0, np.int64)
    for _ in range(8):
        bad = (c.opened_day[rows] > start) | (c.closed_day[rows] <= end)
        if not bad.any():
            break
        rows[bad] = rng.integers(0, len(c), size=int(bad.sum()))
    ok = ~((c.opened_day[rows] > start) | (c.closed_day[rows] <= end))
    rows, start, end = rows[ok], start[ok], end[ok]
    rows, first = np.unique(rows, return_index=True)  # each customer recruited at most once
    return Roster(
        c.account[rows], np.full(len(rows), RECRUITED), c.opened_day[rows], start[first], end[first]
    )


def recruit_job_victims(
    victims: Int64Array,
    last_payment_day: Int64Array,
    c: Customers,
    days: int,
    rng: np.random.Generator,
    s: MuleSettings = SETTINGS,
) -> Roster:
    """Some job-scam victims, moved on to "payment processing" days or weeks after their loss."""
    pick = rng.random(len(victims)) < s.job_victim_recruit_rate
    victims, last = victims[pick], last_payment_day[pick]
    start = last + rng.integers(3, 21, size=len(victims))
    end = start + rng.integers(*s.active_days, size=len(victims))
    rows = np.searchsorted(c.account, victims)
    ok = (start < days) & (c.closed_day[rows] > end)
    return Roster(
        victims[ok], np.full(int(ok.sum()), JOB_VICTIM), c.opened_day[rows[ok]], start[ok], end[ok]
    )


def hold_seconds(rng: np.random.Generator, n: int, s: MuleSettings = SETTINGS) -> Int64Array:
    """How long a mule holds money before passing it on (log-normal around the target median)."""
    hours = s.hold_draw_median_hours * np.exp(s.hold_sigma * rng.standard_normal(n))
    out: Int64Array = np.round(np.clip(hours, 0.25, 96) * HOUR).astype(np.int64)
    return out


def inbound_schedule(
    roster: Roster,
    victims_elsewhere: Int64Array,
    rng: np.random.Generator,
    s: MuleSettings = SETTINGS,
) -> tuple[Int64Array, Int64Array, Int64Array, Int64Array, Int64Array]:
    """Scam payments from victims at other banks into this bank's mules.

    Returns (ts, payer, payee, cents, rail) in time order.

    Times are spread over each mule's time in use, in waking hours; wires and ACH are given a
    business-hours time of day (the exact business-day check happens when they are sent).
    """
    counts = rng.integers(s.inbound_payments[0], s.inbound_payments[1] + 1, size=len(roster))
    mule = np.repeat(np.arange(len(roster)), counts)
    span = (roster.active_to - roster.active_from)[mule]
    day = roster.active_from[mule] + (rng.random(len(mule)) * span).astype(np.int64)
    rails = np.array([int(r) for r, _ in s.inbound_rails])
    p = np.array([w for _, w in s.inbound_rails])
    rail = rails[rng.choice(len(rails), size=len(mule), p=p / p.sum())]
    slow = np.isin(rail, [int(Rail.ACH), int(Rail.WIRE)])
    hour = np.where(slow, rng.uniform(9, 16, len(mule)), rng.uniform(8, 22, len(mule)))
    ts = day * DAY + (hour * HOUR).astype(np.int64)
    payer = (
        rng.choice(victims_elsewhere, size=len(mule))
        if len(victims_elsewhere)
        else np.empty(0, np.int64)
    )
    cents = np.round(
        s.inbound_median_cents * np.exp(s.inbound_sigma * rng.standard_normal(len(mule)))
    ).astype(np.int64)
    order = np.argsort(ts, kind="stable")
    return ts[order], payer[order], roster.account[mule][order], cents[order], rail[order]


# --- Figures for the mule targets ----------------------------------------------------------------


def figures(
    used: Int64Array,
    first_in_day: Int64Array,
    opened_day: Int64Array,
    holds: Int64Array,
    bank_account_years: float,
) -> dict[str, float]:
    """`used`: mule accounts that received scam money; `first_in_day`, `opened_day`: per used
    account; `holds`: seconds from arrival to forwarding, per forwarded arrival."""
    return {
        "mule_account_share": len(used) / bank_account_years
        if bank_account_years
        else float("nan"),
        "mule_median_forwarding_hours": float(np.median(holds) / HOUR)
        if len(holds)
        else float("nan"),
        "mule_young_account_share": float(np.mean(first_in_day - opened_day < YOUNG_DAYS))
        if len(used)
        else float("nan"),
    }


def checks(f: dict[str, float], targets: Targets | None = None) -> list[Check]:
    t = targets or load_targets()
    out = []
    for target_id, value in f.items():
        tgt = t.get(target_id)
        assert tgt.value is not None  # noqa: S101
        assert tgt.tolerance is not None  # noqa: S101
        out.append(Check(tgt.description, value, tgt.value, tgt.tolerance.low, tgt.tolerance.high))
    return out
