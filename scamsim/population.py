"""Who banks at the simulated bank: retail customers and small businesses, built in bulk.

Each customer is one row in a set of NumPy arrays (ADR 0007): when they were born, when they opened
(and maybe close) their account, how they bank (app or branch), whether they work, and their
**baseline habits**: how big their payments usually are and how much they vary, how often they
pay and log in, and who they usually pay. Later features such as "first payment to this payee" or
"unusually large amount" compare each payment with this normal.

Where the numbers come from:

- **Age:** the US adult age profile (US Census Bureau, 1 July 2025), via the `census_adult_share_*`
  calibration targets. Bands 18-29 ... 80+ line up with IC3 (60+) and the FTC Data Book (60-69,
  70-79, 80+), so Phase 4 can check friction by age.
- **Young accounts:** `customer_young_account_share` (10% opened within the last 12
  months). As many customers join during the run as leave, so the share stays steady for all 24
  months; mule accounts (60% young, step 5) then stand out without being obvious.
- **App vs branch:** `digital_primary_share` (70%), lower for older customers.
- **Business size:** `business_share_under_5_staff` (60% have 1-4 staff).
- **Where they live:** a home metro or micro area for every customer, business and outside account,
  in proportion to the Census 2025 population of the 925 areas (scamsim/reference/metro_areas.csv).
  The bank is national, like the national figures it is calibrated to.
- **Everything else** (spending sizes, payment and login frequency, payee counts, employment by
  age) is a model setting written below with its reason. These are not calibration targets: step 3
  tunes spending until payments match the Federal Reserve figures, and step 8 checks the result.

Ages and dates are stored as days on the run's clock (day 0 = the first day), so "age on the day of
a payment" and "account age at a payment" are simple subtraction, and negative days are before the
run started.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import IntEnum
from functools import cache
from pathlib import Path

import numpy as np
import numpy.typing as npt

from scamsim.calibration import YOUNG_ACCOUNT_MONTHS, Targets, load_targets
from scamsim.identity import Identities
from scamsim.names import BusinessNames, PersonNames, draw_businesses, draw_people
from scamsim.world import NEVER, AccountKind, Accounts

Int64Array = npt.NDArray[np.int64]
Int8Array = npt.NDArray[np.int8]
FloatArray = npt.NDArray[np.float64]

DAYS_PER_YEAR = 365.25
YOUNG_DAYS = round(YOUNG_ACCOUNT_MONTHS * DAYS_PER_YEAR / 12)  # 365 days

AGE_BANDS = ("18-29", "30-39", "40-49", "50-59", "60-69", "70-79", "80+")
_BAND_AGES = ((18, 29), (30, 39), (40, 49), (50, 59), (60, 69), (70, 79), (80, 99))
_BAND_EDGES = np.array([18, 30, 40, 50, 60, 70, 80])


class Channel(IntEnum):
    DIGITAL = 0  # mainly mobile app or online banking
    BRANCH = 1  # mainly branch or phone


class Employment(IntEnum):
    EMPLOYED = 0
    RETIRED = 1
    OTHER = 2  # student, looking for work, caring, ...


class BusinessSize(IntEnum):
    MICRO = 0  # 1-4 staff
    SMALL = 1  # 5-9
    MEDIUM = 2  # 10-19
    LARGER = 3  # 20-99


_SIZE_STAFF = ((1, 4), (5, 9), (10, 19), (20, 99))

# --- Model settings (not calibration targets; see the module docstring) ---------------------------
# Relative chance of banking mainly by app or online, by age band (scaled to the overall target).
DIGITAL_RELATIVE = (1.2, 1.2, 1.15, 1.0, 0.85, 0.65, 0.45)
# Rough share employed and retired by age band, so salaries and pensions (step 3) go to the right
# people. Everyone else is "other".
EMPLOYED_BY_BAND = (0.72, 0.82, 0.82, 0.77, 0.50, 0.15, 0.04)
RETIRED_BY_BAND = (0.0, 0.0, 0.0, 0.03, 0.35, 0.80, 0.92)
# A customer's usual payment size is a base amount x an age factor x a personal factor. Step 3
# tunes the base against the Federal Reserve's average payment sizes.
BASE_PAYMENT_CENTS = 2_500
SPEND_BY_BAND = (0.80, 1.05, 1.15, 1.10, 1.00, 0.85, 0.70)
SPEND_SPREAD = 0.5  # how much customers differ (log scale): a few spend far more than most
# How many usual payees, on average, beyond a minimum of two, by age band.
EXTRA_PAYEES_BY_BAND = (6.0, 8.0, 9.0, 9.0, 8.0, 6.0, 4.0)
# Who a customer's usual payees are: billers, friends and family here or at other banks, local
# businesses that bank here.
PAYEE_MIX = {
    AccountKind.BILLER: 0.40,
    AccountKind.CUSTOMER: 0.20,
    AccountKind.PERSON_ELSEWHERE: 0.25,
    AccountKind.BUSINESS: 0.15,
}
# Of a business's staff, the share who also bank here (the rest bank elsewhere).
STAFF_HERE_SHARE = 0.25
# Within the 5-99 staff businesses, how they split across the larger bands.
LARGER_SIZE_SPLIT = (0.50, 0.28, 0.22)
# Typical invoice from a business with one member of staff; grows with size.
BASE_INVOICE_CENTS = 60_000
SUPPLIER_HERE_SHARE = 0.15  # suppliers that are other businesses banking here


# --- Where people live ---------------------------------------------------------------------------

METRO_FILE = Path(__file__).with_name("reference") / "metro_areas.csv"
# US resident population, 1 July 2025 (Census, nc-est2025-agesex-res.csv, all ages): about 5% live
# outside every metro and micro area; they are spread over the micro areas (small towns).
US_POPULATION_2025 = 341_784_857


@dataclass(frozen=True, eq=False)
class Metros:
    name: tuple[str, ...]
    kind: tuple[str, ...]  # "metro" or "micro"
    population: Int64Array
    lat: FloatArray
    lon: FloatArray

    def __len__(self) -> int:
        return len(self.name)

    @property
    def weights(self) -> FloatArray:
        """Chance of living in each area, with people outside any area added to the micros."""
        w = self.population.astype(np.float64)
        micro = np.array([k == "micro" for k in self.kind])
        rural = max(0, US_POPULATION_2025 - int(self.population.sum()))
        w[micro] += rural * w[micro] / w[micro].sum()
        return w / w.sum()


@cache
def load_metros(path: Path = METRO_FILE) -> Metros:
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return Metros(
        name=tuple(r["name"] for r in rows),
        kind=tuple(r["kind"] for r in rows),
        population=np.array([int(r["population"]) for r in rows], dtype=np.int64),
        lat=np.array([float(r["lat"]) for r in rows]),
        lon=np.array([float(r["lon"]) for r in rows]),
    )


def draw_metros(n: int, rng: np.random.Generator) -> npt.NDArray[np.int16]:
    """A home area (index into load_metros()) for each of `n` people or businesses."""
    metros = load_metros()
    return rng.choice(len(metros), size=n, p=metros.weights).astype(np.int16)


@dataclass(frozen=True)
class PopulationTargets:
    """The calibration targets the population is built to match."""

    age_shares: tuple[float, ...]  # one per AGE_BANDS entry, adding up to 1
    young_account_share: float
    digital_share: float
    business_under_5_share: float

    @classmethod
    def from_targets(cls, targets: Targets | None = None) -> PopulationTargets:
        t = targets or load_targets()

        def value(target_id: str) -> float:
            v = t.get(target_id).value
            assert v is not None  # noqa: S101 - numeric targets always have a value (loader)
            return v

        shares = [value(f"census_adult_share_{_slug(b)}") for b in AGE_BANDS]
        total = sum(shares)  # rounded to 4 decimals in the file, so rescale to add up to 1
        return cls(
            age_shares=tuple(s / total for s in shares),
            young_account_share=value("customer_young_account_share"),
            digital_share=value("digital_primary_share"),
            business_under_5_share=value("business_share_under_5_staff"),
        )


def _slug(band: str) -> str:
    return band.replace("-", "_").replace("+", "plus")


def age_band_of(age_years: Int64Array) -> Int8Array:
    """0 for 18-29 ... 6 for 80+."""
    return (np.searchsorted(_BAND_EDGES, age_years, side="right") - 1).astype(np.int8)


# --- Customers ------------------------------------------------------------------------------------


@dataclass(eq=False)
class Customers:
    """One row per retail customer. `account` is filled in when the accounts are opened."""

    birth_day: Int64Array  # day of birth on the run's clock (negative: before the run)
    opened_day: Int64Array  # account opening day (> 0 for customers who join during the run)
    closed_day: Int64Array  # NEVER, or the day they leave during the run
    channel: Int8Array  # Channel
    employment: Int8Array  # Employment (on day 0)
    devices: Int8Array  # phones, tablets and computers they bank from (0 for some branch users)
    typical_payment_cents: Int64Array  # their usual payment size (the middle of their range)
    amount_spread: FloatArray  # how much their payment sizes vary (log scale)
    payments_per_week: FloatArray
    logins_per_week: FloatArray
    usual_payee_count: Int64Array  # how many usual payees they will be given in `link`
    names: PersonNames
    metro: npt.NDArray[np.int16]  # home metro or micro area (index into load_metros())
    identity: Identities | None = None  # phones, devices, home address (scamsim.identity)
    account: Int64Array = field(default_factory=lambda: np.empty(0, dtype=np.int64))
    # Usual payees, packed: customer i's are payee_id[payee_start[i]:payee_start[i + 1]].
    payee_start: Int64Array = field(default_factory=lambda: np.zeros(1, dtype=np.int64))
    payee_id: Int64Array = field(default_factory=lambda: np.empty(0, dtype=np.int64))
    payee_kind: Int8Array = field(default_factory=lambda: np.empty(0, dtype=np.int8))
    # Payees set up before the run (scamsim.payees), filled in when behaviour is built in link.
    preset_payer: Int64Array = field(default_factory=lambda: np.empty(0, dtype=np.int64))
    preset_payee: Int64Array = field(default_factory=lambda: np.empty(0, dtype=np.int64))

    def __len__(self) -> int:
        return len(self.birth_day)

    def age_on(self, day: int) -> Int64Array:
        return np.floor((day - self.birth_day) / DAYS_PER_YEAR).astype(np.int64)

    def open_on(self, day: int) -> npt.NDArray[np.bool_]:
        return (self.opened_day <= day) & (day < self.closed_day)

    def payees_of(self, i: int) -> Int64Array:
        return self.payee_id[self.payee_start[i] : self.payee_start[i + 1]]


def build_customers(
    n_at_start: int, days: int, rng: np.random.Generator, targets: PopulationTargets
) -> Customers:
    """`n_at_start` customers on day 0, plus those who join during a `days`-long run.

    As many existing customers leave during the run as new ones join, so the bank keeps its size
    and its share of young accounts.
    """
    young = targets.young_account_share
    n_join = round(n_at_start * young * days / DAYS_PER_YEAR)
    n = n_at_start + n_join

    # Age (on day 0 for existing customers, on their joining day for new ones), by Census band.
    band = rng.choice(len(AGE_BANDS), size=n, p=targets.age_shares)
    lo = np.array([a for a, _ in _BAND_AGES])[band]
    hi = np.array([b for _, b in _BAND_AGES])[band]
    age_years = lo + rng.random(n) * (hi + 1 - lo)

    opened = np.empty(n, dtype=np.int64)
    # Existing customers: some young accounts, the rest older; nobody opened before turning 18.
    max_tenure_days = np.maximum(
        ((age_years[:n_at_start] - 18) * DAYS_PER_YEAR).astype(np.int64), 0
    )
    forced_young = max_tenure_days < YOUNG_DAYS  # 18-year-olds can only have young accounts
    forced = float(forced_young.mean()) if n_at_start else 0.0
    p_young = max(0.0, (young - forced) / max(1e-9, 1 - forced))
    is_young = forced_young | (rng.random(n_at_start) < p_young)
    young_age = rng.integers(0, YOUNG_DAYS, size=n_at_start)
    young_age = np.minimum(young_age, max_tenure_days)
    # Older accounts: 1 year plus a long tail (average about 9 years), never beyond turning 18.
    old_age = (YOUNG_DAYS + rng.exponential(8 * DAYS_PER_YEAR, size=n_at_start)).astype(np.int64)
    too_old = old_age > max_tenure_days
    old_age[too_old] = YOUNG_DAYS + (
        rng.random(int(too_old.sum())) * (max_tenure_days[too_old] - YOUNG_DAYS)
    ).astype(np.int64)
    opened[:n_at_start] = -np.where(is_young, young_age, old_age)
    # New customers join evenly through the run.
    opened[n_at_start:] = np.sort(rng.integers(1, max(days, 2), size=n_join))
    birth_day = np.round(opened * (np.arange(n) >= n_at_start) - age_years * DAYS_PER_YEAR).astype(
        np.int64
    )

    closed = np.full(n, NEVER, dtype=np.int64)
    leavers = rng.choice(n_at_start, size=min(n_join, n_at_start), replace=False)
    closed[leavers] = rng.integers(1, max(days, 2), size=len(leavers))

    band0 = age_band_of(np.floor(age_years).astype(np.int64))
    digital_p = np.array(DIGITAL_RELATIVE)[band0]
    scale = targets.digital_share / digital_p.mean() if n else 1.0
    digital_p = np.clip(digital_p * scale, 0, 0.98)
    channel = np.where(rng.random(n) < digital_p, Channel.DIGITAL, Channel.BRANCH).astype(np.int8)

    u = rng.random(n)
    employed = u < np.array(EMPLOYED_BY_BAND)[band0]
    retired = ~employed & (u < np.array(EMPLOYED_BY_BAND)[band0] + np.array(RETIRED_BY_BAND)[band0])
    employment = np.select(
        [employed, retired], [Employment.EMPLOYED, Employment.RETIRED], Employment.OTHER
    )

    digital = channel == Channel.DIGITAL
    devices = np.where(digital, 1 + rng.binomial(2, 0.4, size=n), rng.binomial(1, 0.5, size=n))
    personal = rng.lognormal(0.0, SPEND_SPREAD, size=n)
    typical = np.maximum(100, BASE_PAYMENT_CENTS * np.array(SPEND_BY_BAND)[band0] * personal)
    payments = rng.lognormal(np.log(6.0), 0.5, size=n) * np.where(digital, 1.0, 0.7)
    logins = np.where(
        digital, rng.lognormal(np.log(4.0), 0.6, size=n), rng.lognormal(np.log(0.3), 0.6, size=n)
    )
    return Customers(
        birth_day=birth_day,
        opened_day=opened,
        closed_day=closed,
        channel=channel,
        employment=employment.astype(np.int8),
        devices=devices.astype(np.int8),
        typical_payment_cents=np.round(typical).astype(np.int64),
        amount_spread=rng.uniform(0.5, 1.0, size=n),
        payments_per_week=payments,
        logins_per_week=logins,
        usual_payee_count=2 + rng.poisson(np.array(EXTRA_PAYEES_BY_BAND)[band0]),
        names=draw_people(n, rng),
        metro=draw_metros(n, rng),
    )


def build_links(
    counts: Int64Array,
    owners: Int64Array,
    pools: dict[AccountKind, Int64Array],
    mix: dict[AccountKind, float],
    rng: np.random.Generator,
) -> tuple[Int64Array, Int64Array, Int8Array]:
    """Give each owner `counts[i]` distinct links (payees, suppliers) drawn from `pools` by `mix`.

    Returns packed arrays (start, ids, kinds): owner i's links are ids[start[i]:start[i + 1]].
    Kinds whose pool is empty are skipped and the mix rescaled; an owner never links to itself,
    and duplicates are dropped (so a few owners end up with slightly fewer links than drawn).
    """
    kinds = [k for k in mix if len(pools.get(k, ())) > 0]
    if not kinds:
        return (
            np.zeros(len(counts) + 1, dtype=np.int64),
            np.empty(0, np.int64),
            np.empty(0, np.int8),
        )
    p = np.array([mix[k] for k in kinds])
    owner_index = np.repeat(np.arange(len(counts)), counts)
    which = rng.choice(len(kinds), size=len(owner_index), p=p / p.sum())
    ids = np.empty(len(owner_index), dtype=np.int64)
    for j, k in enumerate(kinds):
        pick = which == j
        ids[pick] = rng.choice(pools[k], size=int(pick.sum()))
    kind_codes = np.array([int(k) for k in kinds], dtype=np.int8)[which]
    keep = ids != owners[owner_index]  # nobody is their own payee or supplier
    order = np.lexsort((ids, owner_index))
    first = np.ones(len(order), dtype=bool)
    first[1:] = (owner_index[order][1:] != owner_index[order][:-1]) | (
        ids[order][1:] != ids[order][:-1]
    )
    order = order[first & keep[order]]
    start = np.zeros(len(counts) + 1, dtype=np.int64)
    np.cumsum(np.bincount(owner_index[order], minlength=len(counts)), out=start[1:])
    return start, ids[order], kind_codes[order]


# --- Small businesses -----------------------------------------------------------------------------


@dataclass(eq=False)
class Businesses:
    opened_day: Int64Array
    size: Int8Array  # BusinessSize
    staff_count: Int64Array
    typical_invoice_cents: Int64Array
    supplier_count: Int64Array
    names: BusinessNames
    metro: npt.NDArray[np.int16]
    account: Int64Array = field(default_factory=lambda: np.empty(0, dtype=np.int64))
    supplier_start: Int64Array = field(default_factory=lambda: np.zeros(1, dtype=np.int64))
    supplier_id: Int64Array = field(default_factory=lambda: np.empty(0, dtype=np.int64))
    # Staff, packed like suppliers: customers of this bank or people banking elsewhere.
    staff_start: Int64Array = field(default_factory=lambda: np.zeros(1, dtype=np.int64))
    staff_id: Int64Array = field(default_factory=lambda: np.empty(0, dtype=np.int64))
    # Payees set up before the run (scamsim.payees), filled in when behaviour is built in link.
    preset_payer: Int64Array = field(default_factory=lambda: np.empty(0, dtype=np.int64))
    preset_payee: Int64Array = field(default_factory=lambda: np.empty(0, dtype=np.int64))

    def __len__(self) -> int:
        return len(self.size)


def build_businesses(n: int, rng: np.random.Generator, targets: PopulationTargets) -> Businesses:
    micro = targets.business_under_5_share
    p = np.array([micro, *((1 - micro) * np.array(LARGER_SIZE_SPLIT))])
    size = rng.choice(len(_SIZE_STAFF), size=n, p=p / p.sum())
    lo = np.array([a for a, _ in _SIZE_STAFF])[size]
    hi = np.array([b for _, b in _SIZE_STAFF])[size]
    staff = rng.integers(lo, hi + 1)
    young = rng.random(n) < targets.young_account_share
    opened = -np.where(
        young,
        rng.integers(0, YOUNG_DAYS, size=n),
        YOUNG_DAYS + (rng.random(n) * 19 * DAYS_PER_YEAR).astype(np.int64),
    )
    invoice = BASE_INVOICE_CENTS * np.sqrt(staff) * rng.lognormal(0.0, 0.6, size=n)
    return Businesses(
        opened_day=opened.astype(np.int64),
        size=size.astype(np.int8),
        staff_count=staff.astype(np.int64),
        typical_invoice_cents=np.round(invoice).astype(np.int64),
        supplier_count=np.minimum(2 + rng.poisson(1 + staff / 4), 30).astype(np.int64),
        names=draw_businesses(n, rng),
        metro=draw_metros(n, rng),
    )


def assign_staff(
    businesses: Businesses,
    employed_here: Int64Array,
    people_elsewhere: Int64Array,
    rng: np.random.Generator,
) -> tuple[Int64Array, Int64Array]:
    """Staff for each business: about a quarter from employed customers of this bank (each works
    for at most one business here), the rest from people banking elsewhere."""
    total = int(businesses.staff_count.sum())
    here = rng.random(total) < STAFF_HERE_SHARE
    here &= np.cumsum(here) <= len(employed_here)  # can't employ more customers than exist
    ids = np.empty(total, dtype=np.int64)
    ids[here] = rng.choice(employed_here, size=int(here.sum()), replace=False)
    elsewhere = ~here
    if elsewhere.any():
        ids[elsewhere] = rng.choice(people_elsewhere, size=int(elsewhere.sum()))
    start = np.zeros(len(businesses) + 1, dtype=np.int64)
    np.cumsum(businesses.staff_count, out=start[1:])
    return start, ids


# --- Accounts at other banks ----------------------------------------------------------------------


# People at other banks per customer here. Each customer's friends, family, own accounts elsewhere
# and new payees are mostly their own people, so a person at another bank is paid by one or two of
# this bank's customers, not by dozens (Phase 2 correction, 7 Dec 2026: with a quarter of a person
# per customer, a genuine friend elsewhere had a median of 17 earlier payers here, a giveaway).
PEOPLE_ELSEWHERE_PER_CUSTOMER = 3


def outside_counts(customers: int, businesses: int) -> dict[AccountKind, int]:
    """How many accounts at other banks of each role the simulated bank's customers deal with."""
    return {
        AccountKind.BILLER: max(20, customers // 400),
        AccountKind.MERCHANT: max(100, customers // 50),
        AccountKind.EMPLOYER: max(50, customers // 100),
        AccountKind.SUPPLIER: max(50, businesses // 2),
        AccountKind.PERSON_ELSEWHERE: max(500, customers * PEOPLE_ELSEWHERE_PER_CUSTOMER),
        AccountKind.GOVERNMENT: 3,  # Social Security, a state pension fund, a federal pension
    }


# --- Checking the result against the targets ------------------------------------------------------


@dataclass(frozen=True)
class Check:
    name: str
    observed: float
    target: float
    low: float
    high: float

    @property
    def ok(self) -> bool:
        return self.low <= self.observed <= self.high


def young_share_on(customers: Customers, day: int) -> float:
    open_now = customers.open_on(day)
    young = open_now & (day - customers.opened_day < YOUNG_DAYS)
    return float(young.sum()) / max(1, int(open_now.sum()))


def checks(
    customers: Customers,
    businesses: Businesses | None,
    days: int,
    targets: Targets | None = None,
) -> list[Check]:
    """The population's figures next to their calibration targets and tolerances."""
    t = targets or load_targets()

    def target(target_id: str, name: str, observed: float) -> Check:
        tgt = t.get(target_id)
        assert tgt.value is not None  # noqa: S101 - numeric targets always have both
        assert tgt.tolerance is not None  # noqa: S101
        return Check(name, observed, tgt.value, tgt.tolerance.low, tgt.tolerance.high)

    open0 = customers.open_on(0)
    bands = age_band_of(customers.age_on(0)[open0])
    out = [
        target(f"census_adult_share_{_slug(b)}", f"customers aged {b}", float(np.mean(bands == i)))
        for i, b in enumerate(AGE_BANDS)
    ]
    for day, when in ((0, "day 0"), (days - 1, "last day")):
        out.append(
            target(
                "customer_young_account_share",
                f"young accounts, {when}",
                young_share_on(customers, day),
            )
        )
    metros = load_metros()
    top10 = np.isin(customers.metro[open0], np.argsort(-metros.population)[:10])
    out.append(
        target("census_share_top10_metros", "living in the 10 largest metros", float(top10.mean()))
    )
    out.append(
        target(
            "digital_primary_share",
            "mainly app or online",
            float(np.mean(customers.channel[open0] == Channel.DIGITAL)),
        )
    )
    if businesses is not None:
        out.append(
            target(
                "business_share_under_5_staff",
                "businesses with 1-4 staff",
                float(np.mean(businesses.size == BusinessSize.MICRO)),
            )
        )
    return out


def describe(customers: Customers, businesses: Businesses | None, accounts: Accounts) -> list[str]:
    """Plain-language facts about the population, for the command line and the PR."""
    open0 = customers.open_on(0)
    ages = customers.age_on(0)[open0]
    lines = [
        f"{int(open0.sum()):,} customers on day 0; {int((customers.opened_day > 0).sum()):,} join "
        f"and {int((customers.closed_day != NEVER).sum()):,} leave during the run",
        f"median age {int(np.median(ages))}; {np.mean(ages >= 60):.1%} aged 60+",
        f"usual payment size: median ${np.median(customers.typical_payment_cents) / 100:,.2f}, "
        f"top 1% above ${np.quantile(customers.typical_payment_cents, 0.99) / 100:,.2f}",
        f"usual payees per customer: average {np.diff(customers.payee_start).mean():.1f}",
        f"employed {np.mean(customers.employment == Employment.EMPLOYED):.1%}, "
        f"retired {np.mean(customers.employment == Employment.RETIRED):.1%}",
        f"devices: average {customers.devices.mean():.2f}; "
        f"{np.mean(customers.devices == 0):.1%} bank with no device",
        f"example customers: {', '.join(customers.names.full(i) for i in range(3))}",
    ]
    if businesses is not None:
        staff_here = np.isin(businesses.staff_id, customers.account).mean()
        lines += [
            f"{len(businesses):,} small businesses; "
            f"staff average {businesses.staff_count.mean():.1f} "
            f"({staff_here:.0%} bank here); suppliers average "
            f"{np.diff(businesses.supplier_start).mean():.1f}",
            f"example businesses: {', '.join(businesses.names.full(i) for i in range(3))}",
        ]
    lines.append(f"{len(accounts):,} accounts in all (including other banks' accounts)")
    return lines


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    """Build a run's population (no days simulated) and compare it with the targets."""
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from scamsim.agents.population import BusinessesPlugin, CustomersPlugin
    from scamsim.config import SIZES, load_config
    from scamsim.engine import MemorySink, Simulation
    from scamsim.schedule_guard import run_heavy_job

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--size", default="dev", help=f"one of {SIZES}, or a config file path")
    parser.add_argument("--seed", type=int, help="override the config's seed")
    args = parser.parse_args(argv)
    config = load_config(args.size)
    if args.seed is not None:
        config = replace(config, seed=args.seed)

    def work() -> None:
        sim = Simulation(config)
        world = sim.run(MemorySink(), days=0)
        people = next(p for p in sim.plugins if isinstance(p, CustomersPlugin)).table
        firms = next((p.table for p in sim.plugins if isinstance(p, BusinessesPlugin)), None)
        print(f"Population for '{config.name}' (seed {config.seed}, {config.days} days):")
        for line in describe(people, firms, world.accounts):
            print(f"  {line}")
        print("Against the calibration targets:")
        for c in checks(people, firms, config.days):
            mark = "OK  " if c.ok else "OUT "
            print(
                f"  {mark}{c.name:<28} {c.observed:7.1%}  "
                f"target {c.target:6.1%} [{c.low:.1%}, {c.high:.1%}]"
            )

    return run_heavy_job(f"population build ({config.name})", work, now)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
