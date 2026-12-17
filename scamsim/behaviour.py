"""Everyday money: what ordinary customers and small businesses do each day (Phase 2 step 3).

Everything here is drawn in bulk for all customers at once (ADR 0007), from each customer's habits
(scamsim.population) and the payment rails' rules (scamsim.rails):

Customers
- **Card spending** (debit or credit), mostly at shops in their own metro area, mostly in the
  afternoon; credit-card purchases run larger.
- **Bills** to their usual billers on a fixed day each month (by card, ACH or check), and a
  **rent or mortgage** payment for most; ACH and checks wait for a business day.
- **Pay**: salaries from an employer elsewhere (every other Friday, twice a month, or monthly) or
  from a small business here (its payroll, below); **Social Security** for retired customers on the
  second, third or fourth Wednesday, as the real schedule does.
- **Transfers to friends and family** by P2P app, now and then by instant payment; **moving money**
  to their own accounts elsewhere by ACH or instant payment.
- **New payees**: now and then a genuine first payment to someone new: a friend or seller, family
  support, a tradesperson, a landlord's deposit, a private car sale, tuition; small sums by P2P,
  large ones mostly by ACH or check, some by wire or instant payment.
- **House deposits**: a few customers a year wire a large sum to a title company they've never paid
  before. Real, and on purpose shaped like a scam payment (new payee, large, fast, final), so the
  scam model can't simply flag every big first-time transfer.
- **Logins**, mostly by app users.

Small businesses
- **Supplier invoices** each month (ACH, check or wire), extra checks, occasional instant payments.
- **Payroll** every other Friday to their staff, and **payroll taxes** to a public payer mid-month.

The settings below are tuned so the payments match the Federal Reserve's figures (scamsim/
calibration_targets.yaml, group "rails"): cards 79% of card, ACH and check payments by number
but 8% by value, and the average debit, credit, ACH and check payment. Matching the national ACH
average ($2,622) takes large business payments, as in the real economy, where most ACH dollars
are business and government payments.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np
import numpy.typing as npt

from scamsim.calibration import load_targets
from scamsim.events import SCAM_TYPES, SECONDS_PER_DAY, Claim, EventBatch, EventType, Rail
from scamsim.identity import BUSINESS_DEVICE, BUSINESS_IP
from scamsim.population import Businesses, Customers, Employment, age_band_of, load_metros
from scamsim.rails import is_business_day, next_business_day
from scamsim.world import AccountKind

Int64Array = npt.NDArray[np.int64]
FloatArray = npt.NDArray[np.float64]
HOUR = 3600


def _target(target_id: str) -> float:
    value = load_targets().get(target_id).value
    assert value is not None  # noqa: S101 - numeric assumptions
    return value


@dataclass(frozen=True)
class Settings:
    """Model settings for everyday behaviour, tuned against the Federal Reserve rail targets."""

    card_share_of_payments: float = 0.90  # of a customer's weekly payments, the share by card
    credit_card_holders: float = 0.65
    credit_share_for_holders: float = 0.48  # of a holder's card payments, the share on credit
    credit_size: float = 2.6  # credit-card purchases run larger than debit ones
    local_card_share: float = 0.85  # card payments at shops in the customer's own metro area
    local_business_card_share: float = 0.08  # card payments at small businesses banking here
    bill_by_card: float = 0.35
    bill_by_check: float = 0.08  # more for older customers (x3 for 70+)
    bill_median_cents: int = 9_000
    housing_share: float = 0.62  # customers with a rent or mortgage payment
    housing_median_cents: int = 150_000
    housing_by_check: float = 0.18
    monthly_pay_median_cents: int = 430_000  # take-home pay, before spending
    benefit_median_cents: int = 190_000  # monthly Social Security or pension
    friend_transfers_per_month: float = 1.6
    friend_median_cents: int = 6_500
    move_money_per_month: float = 0.8  # to the customer's own account elsewhere
    move_money_median_cents: int = 180_000
    move_money_instant: float = 0.35  # of those, by RTP or FedNow instead of ACH
    new_payees_per_month: float = 0.3
    consumer_checks_per_month: tuple[float, ...] = (0.05, 0.1, 0.15, 0.25, 0.45, 0.8, 1.1)
    house_deposits_per_year: float = 0.004
    house_deposit_median_cents: int = 3_500_000
    supplier_by_check: float = 0.10
    supplier_by_wire: float = 0.10
    invoice_scale: float = 7.0  # multiplies each business's typical invoice for supplier payments
    business_checks_per_month: float = 11.0
    business_check_median_cents: int = 240_000
    business_instant_per_month: float = 1.5
    business_instant_median_cents: int = 330_000
    payroll_median_cents: int = 170_000  # per member of staff, every other week
    payroll_tax_share: float = 0.25
    # Honest accounts that receive money from many unrelated people ("mule lookalikes"), so
    # "many senders" alone is no proof: landlords, online sellers, event organisers, and small
    # businesses that customers sometimes pay by P2P.
    landlord_share: float = 0.01  # customers who let out property
    tenants: tuple[int, int] = (2, 8)
    rent_median_cents: int = 120_000
    seller_share: float = 0.02  # customers selling things online
    sales_per_week: float = 2.0
    sale_median_cents: int = 8_000
    organiser_events_per_year: float = 0.02  # collecting for a trip, a gift, a team
    organiser_payers: tuple[int, int] = (8, 40)
    local_business_p2p: float = 0.12  # of payments to local businesses, made by P2P
    # Of those P2P payments, the share to a local business the customer already uses (one of their
    # usual payees, set up long ago); the rest go to a new one, set up on the spot (timing fix,
    # 11 Dec 2026: people pay the same hairdresser or cleaner by P2P again and again).
    local_p2p_usual: float = 0.8
    # Wrong disputes (genuine payments reported as fraud: forgotten purchases, a family member's
    # spending, "friendly fraud"). A model setting: no published rate is loaded.
    wrong_disputes_per_year: float = field(  # per customer (calibration_targets.yaml)
        default_factory=lambda: _target("wrong_disputes_per_year")
    )
    wrong_dispute_unauthorised_share: float = 0.7  # the rest are claimed as scams


SETTINGS = Settings()


def _profile(peaks: dict[int, float]) -> FloatArray:
    """24 hourly weights from a few anchor hours (linear in between), normalised."""
    hours = sorted(peaks)
    w = np.interp(np.arange(24), hours, [peaks[h] for h in hours])
    return w / w.sum()


CARD_HOURS = _profile({0: 0.2, 6: 0.6, 9: 2.5, 12: 5, 15: 5.5, 18: 6, 21: 2.5, 23: 0.6})
LOGIN_HOURS = _profile({0: 0.3, 6: 1.5, 8: 4, 12: 4, 17: 3, 20: 5, 23: 1})
P2P_HOURS = _profile({0: 0.2, 7: 1, 10: 3, 13: 4, 18: 5, 21: 3, 23: 0.5})
POSTING_HOURS = _profile({0: 0.1, 3: 0.2, 5: 3, 7: 4, 9: 1, 11: 0.2, 23: 0.1})  # ACH credits
BUSINESS_HOURS = _profile({0: 0.05, 7: 0.5, 9: 4, 12: 4, 15: 4, 17: 1.5, 20: 0.1, 23: 0.05})
_ANCHOR_FRIDAY = date(2025, 1, 3)


def times(rng: np.random.Generator, n: int, profile: FloatArray, day_start: int) -> Int64Array:
    hour = rng.choice(24, size=n, p=profile)
    return (day_start + hour * HOUR + rng.integers(0, HOUR, size=n)).astype(np.int64)


# --- How long after adding a new payee people pay it ---------------------------------------------
# (share, shortest, longest) bands in seconds; within a band the gap is spread evenly on a log
# scale. Genuine customers mostly pay at once too, so the gap overlaps with scams (whose victims are
# usually coached to pay at once, but not always): it is a weak signal, not a giveaway.
# Timing fix (approved 11 Dec 2026): some people add a payee a week or more before paying it (a
# landlord before the rent is due, a tradesperson before the job is done).
GENUINE_PAYEE_GAPS = (
    (0.45, 60, 15 * 60),
    (0.10, 15 * 60, HOUR),
    (0.17, HOUR, 8 * HOUR),
    (0.17, 24 * HOUR, 7 * 24 * HOUR),
    (0.11, 7 * 24 * HOUR, 30 * 24 * HOUR),
)
HOUSE_DEPOSIT_GAPS = ((0.4, 10 * 60, HOUR), (0.6, 24 * HOUR, 7 * 24 * HOUR))

# --- Genuine new payees: who they are, how much, and on which rail (Phase 2 correction, 7 Dec 2026)
# Not only small P2P payments to friends: tradespeople, a landlord's deposit, a private car sale,
# tuition. (purpose, share, payee kind, median cents, spread on a log scale)
NEW_PAYEE_PURPOSES: tuple[tuple[str, float, AccountKind, int, float], ...] = (
    ("friend, family or a seller", 0.55, AccountKind.PERSON_ELSEWHERE, 9_000, 0.9),
    ("family support", 0.10, AccountKind.PERSON_ELSEWHERE, 40_000, 0.8),
    ("tradesperson", 0.15, AccountKind.PERSON_ELSEWHERE, 150_000, 0.9),
    ("deposit to a landlord", 0.07, AccountKind.PERSON_ELSEWHERE, 180_000, 0.4),
    ("private car sale", 0.04, AccountKind.PERSON_ELSEWHERE, 900_000, 0.6),
    ("tuition or a firm", 0.09, AccountKind.SUPPLIER, 300_000, 0.8),
)
# The rail depends on the size: small sums by P2P, large ones mostly by ACH or check, some by wire
# or instant payment (approved target: 30% of personal first payments of $2,000+ by wire or
# instant).
# (from cents, shares for P2P, RTP, FedNow, ACH, wire, check)
NEW_PAYEE_RAILS: tuple[tuple[int, tuple[float, ...]], ...] = (
    (0, (0.80, 0.10, 0.02, 0.08, 0.00, 0.00)),
    (50_000, (0.45, 0.15, 0.04, 0.26, 0.02, 0.08)),
    (200_000, (0.08, 0.08, 0.03, 0.45, 0.08, 0.28)),
    (1_000_000, (0.00, 0.06, 0.04, 0.35, 0.25, 0.30)),
)
_NEW_PAYEE_RAIL_CODES = np.array(
    [Rail.P2P, Rail.RTP, Rail.FEDNOW, Rail.ACH, Rail.WIRE, Rail.CHECK], dtype=np.int64
)
NEW_PAYEE_POPULAR_SHARE = 0.12  # new payees who are popular outside payees (sellers, organisers)
POPULAR_PEOPLE_ELSEWHERE = 1 / 400  # share of people at other banks who are paid by many


def new_payee_rails(cents: FloatArray, rng: np.random.Generator) -> Int64Array:
    """A rail for each genuine first payment, by its size (NEW_PAYEE_RAILS)."""
    bounds = np.array([b for b, _ in NEW_PAYEE_RAILS])
    band = np.searchsorted(bounds, cents, side="right") - 1
    cum = np.cumsum(np.array([p for _, p in NEW_PAYEE_RAILS]), axis=1)
    cum /= cum[:, -1:]
    pick = (rng.random(len(cents))[:, None] > cum[band]).sum(axis=1)
    out: Int64Array = _NEW_PAYEE_RAIL_CODES[np.minimum(pick, len(_NEW_PAYEE_RAIL_CODES) - 1)]
    return out


def draw_gaps(
    rng: np.random.Generator, n: int, bands: tuple[tuple[float, float, float], ...]
) -> Int64Array:
    share = np.array([b[0] for b in bands])
    pick = rng.choice(len(bands), size=n, p=share / share.sum())
    lo = np.log(np.array([b[1] for b in bands]))[pick]
    hi = np.log(np.array([b[2] for b in bands]))[pick]
    gaps: Int64Array = np.exp(lo + rng.random(n) * (hi - lo)).astype(np.int64)
    return gaps


def waking(ts: int) -> int:
    """`ts` if between 07:00 and 23:00, else 08:00 the next morning (people pay while awake)."""
    hour = ts % SECONDS_PER_DAY // HOUR
    if 7 <= hour < 23:
        return ts
    day = ts // SECONDS_PER_DAY + (1 if hour >= 23 else 0)
    return day * SECONDS_PER_DAY + 8 * HOUR


def business_hours(ts: int, today: date, day: int) -> int:
    """`ts` moved into business hours (09:00-17:00) on a business day, for wires (`day` = today's
    run day, `today` its date)."""
    offset = ts // SECONDS_PER_DAY - day
    when = today + timedelta(days=int(offset))
    hour = ts % SECONDS_PER_DAY // HOUR
    if is_business_day(when) and 9 <= hour < 17:
        return ts
    if hour >= 17 or not is_business_day(when):
        when = next_business_day(when + timedelta(days=1) if is_business_day(when) else when)
    return (day + (when - today).days) * SECONDS_PER_DAY + 10 * HOUR


def _on_or_before_business_day(d: date) -> date:
    while not is_business_day(d):
        d -= timedelta(days=1)
    return d


def is_biweekly_payday(d: date, phase: int) -> bool:
    """Every other Friday (phase 0 or 1); paid the business day before if Friday is a holiday."""
    friday = d + timedelta(days=(4 - d.weekday()) % 7)
    on_cycle = ((friday - _ANCHOR_FRIDAY).days // 7) % 2 == phase
    return on_cycle and _on_or_before_business_day(friday) == d


def _month_end(d: date) -> date:
    return date(d.year + d.month // 12, d.month % 12 + 1, 1) - timedelta(days=1)


def is_semimonthly_payday(d: date) -> bool:
    return d in (
        _on_or_before_business_day(d.replace(day=15)),
        _on_or_before_business_day(_month_end(d)),
    )


def is_monthly_payday(d: date) -> bool:
    return d == _on_or_before_business_day(_month_end(d))


def social_security_day(d: date, week: int) -> bool:
    """Social Security pays on the 2nd, 3rd or 4th Wednesday, by the person's birthday."""
    first = d.replace(day=1)
    wednesday = first + timedelta(days=(2 - first.weekday()) % 7 + 7 * (week - 1))
    return _on_or_before_business_day(wednesday) == d


def due_days_covered(d: date) -> list[int]:
    """Days of the month whose payments land today: on a business day, everything that fell due
    since the previous business day (weekends and holidays roll forward)."""
    if not is_business_day(d):
        return []
    days, back = [d.day], d - timedelta(days=1)
    while not is_business_day(back):
        days.append(back.day)
        back -= timedelta(days=1)
    return [x for x in days if x <= 28]


class _Batch:
    """Collects columns for one day and makes an EventBatch."""

    def __init__(self) -> None:
        self.parts: list[tuple[Int64Array, ...]] = []

    def add(
        self,
        ts: Int64Array,
        kind: EventType,
        payer: Int64Array,
        payee: Int64Array,
        cents: Int64Array | FloatArray,
        rail: Rail | Int64Array,
        device: Int64Array | None = None,
        ip: Int64Array | None = None,
        claim: Int64Array | None = None,
        reported_type: Int64Array | None = None,
    ) -> None:
        n = len(ts)
        keeps_amount = kind in (EventType.PAYMENT, EventType.REPORT)
        if n == 0:
            return
        self.parts.append(
            (
                ts,
                np.full(n, int(kind)),
                payer,
                payee,
                np.maximum(1, np.round(cents)).astype(np.int64)
                if keeps_amount
                else np.zeros(n, np.int64),
                np.broadcast_to(np.asarray(rail, dtype=np.int64), (n,))
                if keeps_amount
                else np.full(n, -1),
                np.full(n, -1, dtype=np.int64) if device is None else device,
                np.full(n, -1, dtype=np.int64) if ip is None else ip,
                np.full(n, -1, dtype=np.int64) if claim is None else claim,
                np.full(n, -1, dtype=np.int64) if reported_type is None else reported_type,
            )
        )

    def build(self) -> EventBatch:
        if not self.parts:
            return EventBatch.empty()
        cols = [np.concatenate([p[i] for p in self.parts]) for i in range(10)]
        return EventBatch.of(
            ts=cols[0],
            event_type=cols[1],
            account_id=cols[2],
            counterparty_id=cols[3],
            amount_cents=cols[4],
            rail=cols[5],
            device=cols[6],
            ip=cols[7],
            claim=cols[8],
            reported_type=cols[9],
        )


def _by_group(
    ids: Int64Array, group: npt.NDArray[np.int16], groups: int
) -> tuple[Int64Array, Int64Array]:
    """Accounts sorted by group; group g's accounts are sorted_ids[start[g]:start[g + 1]]."""
    order = np.argsort(group, kind="stable")
    start = np.searchsorted(group[order], np.arange(groups + 1))
    return ids[order], start


def nearest_with(start: Int64Array) -> npt.NDArray[np.int16]:
    """For each metro area, itself if it has accounts of this kind, else the nearest area that does
    (people in a small town without shops shop in the nearest city)."""
    metros = load_metros()
    has = np.flatnonzero(np.diff(start) > 0)
    if len(has) == 0:
        return np.arange(len(metros), dtype=np.int16)
    lat, lon = np.radians(metros.lat), np.radians(metros.lon)
    # Distance on a flat projection is plenty for "nearest city".
    dx = (lon[:, None] - lon[None, has]) * np.cos((lat[:, None] + lat[None, has]) / 2)
    dy = lat[:, None] - lat[None, has]
    return has[np.argmin(dx * dx + dy * dy, axis=1)].astype(np.int16)


def _pick_local(
    rng: np.random.Generator,
    metro: npt.NDArray[np.int16],
    ids: Int64Array,
    start: Int64Array,
    local_p: float,
) -> Int64Array:
    """For each person, an account in their own metro (chance `local_p`, if any) or anywhere."""
    n = len(metro)
    count = start[metro + 1] - start[metro]
    local = (rng.random(n) < local_p) & (count > 0)
    pick = rng.integers(0, len(ids), size=n)
    pick[local] = start[metro[local]] + (rng.random(int(local.sum())) * count[local]).astype(
        np.int64
    )
    return ids[pick]


class CustomerBehaviour:
    """Daily payments for every customer. Built once in `link`; `day()` draws one day."""

    def __init__(
        self,
        c: Customers,
        pools: dict[AccountKind, Int64Array],
        merchant_metro: npt.NDArray[np.int16],
        business_metro: npt.NDArray[np.int16],
        metros: int,
        rng: np.random.Generator,
        s: Settings = SETTINGS,
    ) -> None:
        self.c, self.s, n = c, s, len(c)
        self.pools = pools
        self.merchants, self.merchant_start = _by_group(
            pools[AccountKind.MERCHANT], merchant_metro, metros
        )
        self.locals, self.local_start = _by_group(
            pools[AccountKind.BUSINESS], business_metro, metros
        )
        self.shop_metro = nearest_with(self.merchant_start)[c.metro]  # where each customer shops
        self.local_metro = nearest_with(self.local_start)[c.metro]
        band = age_band_of(c.age_on(0))
        self.credit_share = np.where(
            rng.random(n) < s.credit_card_holders, s.credit_share_for_holders, 0.0
        )
        # Pay: who pays them, and when (0/1 every other Friday, 2 twice a month, 3 monthly).
        employed = c.employment == Employment.EMPLOYED
        self.employer = np.where(employed, rng.choice(pools[AccountKind.EMPLOYER], size=n), -1)
        self.schedule = rng.choice(4, size=n, p=[0.3, 0.3, 0.25, 0.15])
        monthly = (
            s.monthly_pay_median_cents
            * rng.lognormal(0, 0.45, size=n)
            * np.sqrt(
                c.typical_payment_cents
                / max(1.0, float(np.median(c.typical_payment_cents)) if n else 1.0)
            )
        )
        self.pay = monthly * np.choose(self.schedule, [12 / 26, 12 / 26, 0.5, 1.0])
        retired = c.employment == Employment.RETIRED
        gov = pools[AccountKind.GOVERNMENT]
        self.benefit_payer = np.where(retired, gov[0] if len(gov) else -1, -1)
        self.benefit = s.benefit_median_cents * rng.lognormal(0, 0.35, size=n)
        self.ss_week = 2 + (np.arange(n) % 3)
        # Bills: one row per (customer, biller) usual payee, plus the rent or mortgage.
        owner = np.repeat(np.arange(n), np.diff(c.payee_start))
        is_bill = c.payee_kind == AccountKind.BILLER
        b_owner, b_payee = owner[is_bill], c.payee_id[is_bill]
        housing_owner = np.flatnonzero(rng.random(n) < s.housing_share)
        first_biller: dict[int, int] = {}
        for o, p in zip(b_owner.tolist(), b_payee.tolist(), strict=True):
            first_biller.setdefault(o, p)
        housing_owner = np.array(
            [o for o in housing_owner.tolist() if o in first_biller], dtype=np.int64
        )
        housing_payee = np.array([first_biller[o] for o in housing_owner.tolist()], dtype=np.int64)
        old = band[b_owner] >= 5
        check_p = np.where(old, s.bill_by_check * 3, s.bill_by_check)
        u = rng.random(len(b_owner))
        b_rail = np.where(
            u < s.bill_by_card,
            Rail.CARD,
            np.where(u < s.bill_by_card + check_p, Rail.CHECK, Rail.ACH),
        )
        h_old = band[housing_owner] >= 5
        h_rail = np.where(
            rng.random(len(housing_owner))
            < np.where(h_old, s.housing_by_check * 2, s.housing_by_check),
            Rail.CHECK,
            Rail.ACH,
        )
        self.bill_owner = np.concatenate([b_owner, housing_owner])
        self.bill_payee = np.concatenate([b_payee, housing_payee])
        self.bill_cents = np.concatenate(
            [
                s.bill_median_cents * rng.lognormal(0, 0.7, size=len(b_owner)),
                s.housing_median_cents * rng.lognormal(0, 0.35, size=len(housing_owner)),
            ]
        )
        self.bill_rail = np.concatenate([b_rail, h_rail]).astype(np.int64)
        self.bill_day = rng.integers(1, 29, size=len(self.bill_owner))
        # Friends and family: usual payees who are people, here or elsewhere.
        is_friend = np.isin(c.payee_kind, [AccountKind.CUSTOMER, AccountKind.PERSON_ELSEWHERE])
        self.friend_owner_start = np.zeros(n + 1, dtype=np.int64)
        np.cumsum(np.bincount(owner[is_friend], minlength=n), out=self.friend_owner_start[1:])
        self.friends = c.payee_id[is_friend]
        self.friend_rate = s.friend_transfers_per_month * rng.lognormal(0, 0.6, size=n) / 30
        # Usual local businesses (paid by P2P now and then), packed like the friends above.
        is_biz = c.payee_kind == AccountKind.BUSINESS
        self.usual_biz_start = np.zeros(n + 1, dtype=np.int64)
        np.cumsum(np.bincount(owner[is_biz], minlength=n), out=self.usual_biz_start[1:])
        self.usual_biz = c.payee_id[is_biz]
        self.own_elsewhere = rng.choice(pools[AccountKind.PERSON_ELSEWHERE], size=n)
        self.mover = rng.random(n) < 0.4
        self.check_rate = np.array(s.consumer_checks_per_month)[band] / 21
        self.house_age = (c.age_on(0) >= 25) & (c.age_on(0) <= 65)
        self.base = int(c.account[0]) if n else 0  # customer accounts are numbered in row order
        # Today's card payments (payer, shop, cents, rail), so a wrong dispute names a real one.
        self._card_today: tuple[Int64Array, ...] = (np.empty(0, np.int64),) * 4
        self.skip_salary = np.zeros(n, dtype=bool)
        # Payments decided on one day but due on a later one (a first payment to a new payee).
        self.pending_ts: list[int] = []
        self.pending_payer: list[int] = []
        self.pending_payee: list[int] = []
        self.pending_cents: list[int] = []
        self.pending_rail: list[int] = []
        # Mule lookalikes (genuine). Senders: people at other banks and other customers here.
        self.strangers = pools[AccountKind.PERSON_ELSEWHERE]
        self.neighbours = c.account[c.opened_day <= 0]
        landlords = np.flatnonzero(rng.random(n) < s.landlord_share)
        k_t = rng.integers(s.tenants[0], s.tenants[1] + 1, size=len(landlords))
        self.rent_payee = np.repeat(landlords, k_t)
        local = rng.random(len(self.rent_payee)) < 0.3
        self.rent_payer = np.where(
            local & (len(self.neighbours) > 0),
            rng.choice(self.neighbours, size=len(self.rent_payee)) if len(self.neighbours) else 0,
            rng.choice(self.strangers, size=len(self.rent_payee)),
        )
        self_pay = self.rent_payer == c.account[self.rent_payee]  # nobody pays rent to themselves
        self.rent_payer[self_pay] = rng.choice(self.strangers, size=int(self_pay.sum()))
        self.rent_cents = s.rent_median_cents * rng.lognormal(0, 0.3, len(self.rent_payee))
        self.rent_day = rng.integers(1, 6, size=len(self.rent_payee))
        self.rent_rail = np.where(
            rng.random(len(self.rent_payee)) < 0.5, int(Rail.ACH), int(Rail.P2P)
        )
        self.seller = rng.random(n) < s.seller_share
        self.organisers: set[int] = set()  # accounts that have collected for a group event
        # Wrong disputes waiting to be filed: (when, account, payee, cents, rail, claim).
        self.disputes: list[tuple[int, int, int, int, int, int]] = []

    def preset_payees(self) -> tuple[Int64Array, Int64Array]:
        """(payer, payee) pairs set up before the run (scamsim.payees): usual payees other than
        billers (bills are direct debits), the customer's own account elsewhere, and a tenant's
        landlord here. Only customers already at the bank on day 0. No random draws."""
        c, n = self.c, len(self.c)
        day0 = c.opened_day <= 0
        owner = np.repeat(np.arange(n), np.diff(c.payee_start))
        keep = (c.payee_kind != AccountKind.BILLER) & day0[owner]
        rows0 = np.flatnonzero(day0)
        tenant = self.rent_payer - self.base  # tenants who bank here (customer accounts in order)
        here = (tenant >= 0) & (tenant < n)
        here[here] = day0[tenant[here]]
        payer = np.concatenate([c.account[owner[keep]], c.account[rows0], self.rent_payer[here]])
        payee = np.concatenate(
            [c.payee_id[keep], self.own_elsewhere[rows0], c.account[self.rent_payee[here]]]
        )
        ok = payer != payee
        return payer[ok].astype(np.int64), payee[ok].astype(np.int64)

    def exclude_from_salary(self, accounts: Int64Array) -> None:
        """Customers paid by a small business here (its payroll) get no outside salary."""
        rows = accounts - self.base
        rows = rows[(rows >= 0) & (rows < len(self.c))]
        self.skip_salary[rows] = True

    def day(self, day: int, d: date, rng: np.random.Generator) -> EventBatch:
        c, s, out = self.c, self.s, _Batch()
        start = day * SECONDS_PER_DAY
        open_now = c.open_on(day)
        rows = np.flatnonzero(open_now)
        if len(rows) == 0:
            return EventBatch.empty()
        business = is_business_day(d)
        weekend = d.weekday() >= 5
        # Card spending.
        rate = c.payments_per_week[rows] / 7 * s.card_share_of_payments * (1.1 if weekend else 1.0)
        payer_rows = np.repeat(rows, rng.poisson(rate))
        k = len(payer_rows)
        credit = rng.random(k) < self.credit_share[payer_rows]
        cents = (
            c.typical_payment_cents[payer_rows]
            * rng.lognormal(0, c.amount_spread[payer_rows])
            * np.where(credit, s.credit_size, 1.0)
        )
        payee = _pick_local(
            rng,
            self.shop_metro[payer_rows],
            self.merchants,
            self.merchant_start,
            s.local_card_share,
        )
        at_local = (rng.random(k) < s.local_business_card_share) & (len(self.locals) > 0)
        if at_local.any():
            payee[at_local] = _pick_local(
                rng, self.local_metro[payer_rows[at_local]], self.locals, self.local_start, 1.0
            )
        card_rail = np.where(
            at_local & (rng.random(k) < s.local_business_p2p),
            Rail.P2P,
            np.where(credit, Rail.CREDIT_CARD, Rail.CARD),
        )
        p2p = np.flatnonzero(card_rail == Rail.P2P)
        if len(p2p):  # mostly a local business they already use
            who = payer_rows[p2p]
            have = self.usual_biz_start[who + 1] - self.usual_biz_start[who]
            usual = (rng.random(len(p2p)) < s.local_p2p_usual) & (have > 0)
            pick = self.usual_biz_start[who[usual]] + (
                rng.random(int(usual.sum())) * have[usual]
            ).astype(np.int64)
            payee = np.asarray(payee).copy()
            payee[p2p[usual]] = self.usual_biz[pick]
        out.add(
            times(rng, k, CARD_HOURS, start),
            EventType.PAYMENT,
            c.account[payer_rows],
            payee,
            cents,
            card_rail,
        )
        on_card = card_rail != Rail.P2P
        self._card_today = (
            c.account[payer_rows][on_card],
            np.asarray(payee)[on_card],
            np.maximum(1, np.round(cents[on_card])).astype(np.int64),
            card_rail[on_card].astype(np.int64),
        )
        # Logins.
        login_rows = np.repeat(rows, rng.poisson(c.logins_per_week[rows] / 7))
        no_id = np.full(len(login_rows), -1, dtype=np.int64)
        device, ip = c.identity.login(login_rows, rng) if c.identity is not None else (no_id, no_id)
        out.add(
            times(rng, len(login_rows), LOGIN_HOURS, start),
            EventType.LOGIN,
            c.account[login_rows],
            np.full(len(login_rows), -1),
            np.zeros(len(login_rows)),
            Rail.CARD,
            device,
            ip,
        )
        # Card bills run on their day even at weekends; ACH and check bills wait for a business day.
        due_today = np.isin(self.bill_day, [d.day] if d.day <= 28 else [])
        due_rolled = np.isin(self.bill_day, due_days_covered(d))
        bills = np.flatnonzero(
            open_now[self.bill_owner] & np.where(self.bill_rail == Rail.CARD, due_today, due_rolled)
        )
        out.add(
            times(rng, len(bills), POSTING_HOURS, start),
            EventType.PAYMENT,
            c.account[self.bill_owner[bills]],
            self.bill_payee[bills],
            self.bill_cents[bills] * rng.lognormal(0, 0.1, len(bills)),
            self.bill_rail[bills],
        )
        if business:
            # Salaries.
            paid = (
                (self.schedule == 0) & is_biweekly_payday(d, 0)
                | (self.schedule == 1) & is_biweekly_payday(d, 1)
                | (self.schedule == 2) & is_semimonthly_payday(d)
                | (self.schedule == 3) & is_monthly_payday(d)
            )
            pr = np.flatnonzero(open_now & paid & (self.employer >= 0) & ~self.skip_salary)
            out.add(
                times(rng, len(pr), POSTING_HOURS, start),
                EventType.PAYMENT,
                self.employer[pr],
                c.account[pr],
                self.pay[pr] * rng.lognormal(0, 0.05, len(pr)),
                Rail.ACH,
            )
            ss = np.zeros(len(c), dtype=bool)
            for week in (2, 3, 4):
                if social_security_day(d, week):
                    ss |= self.ss_week == week
            br = np.flatnonzero(open_now & ss & (self.benefit_payer >= 0))
            out.add(
                times(rng, len(br), POSTING_HOURS, start),
                EventType.PAYMENT,
                self.benefit_payer[br],
                c.account[br],
                self.benefit[br],
                Rail.ACH,
            )
            # Checks written by customers.
            cr = np.repeat(rows, rng.poisson(self.check_rate[rows]))
            out.add(
                times(rng, len(cr), BUSINESS_HOURS, start),
                EventType.PAYMENT,
                c.account[cr],
                rng.choice(self.pools[AccountKind.BILLER], size=len(cr)),
                15_000 * rng.lognormal(0, 0.9, len(cr)),
                Rail.CHECK,
            )
            # House deposits: the title company is added as a new payee, then a large wire, often
            # within the hour, often days later once the closing date is set.
            hr = rows[
                self.house_age[rows] & (rng.random(len(rows)) < s.house_deposits_per_year / 252)
            ]
            if len(hr):
                title = rng.choice(self.pools[AccountKind.SUPPLIER], size=len(hr))
                t0 = np.minimum(times(rng, len(hr), BUSINESS_HOURS, start), start + 15 * HOUR)
                out.add(t0, EventType.NEW_PAYEE, c.account[hr], title, np.zeros(len(hr)), Rail.WIRE)
                gaps = draw_gaps(rng, len(hr), HOUSE_DEPOSIT_GAPS)
                wire_ts = np.array([business_hours(int(t), d, day) for t in t0 + gaps])
                cents = s.house_deposit_median_cents * rng.lognormal(0, 0.5, len(hr))
                self._later(wire_ts, c.account[hr], title, cents, np.full(len(hr), int(Rail.WIRE)))
        # Transfers to friends and family.
        fr = np.repeat(rows, rng.poisson(self.friend_rate[rows]))
        nfr = self.friend_owner_start[fr + 1] - self.friend_owner_start[fr]
        fr = fr[nfr > 0]
        if len(fr):
            pick = self.friend_owner_start[fr] + (
                rng.random(len(fr))
                * (self.friend_owner_start[fr + 1] - self.friend_owner_start[fr])
            ).astype(np.int64)
            friend = self.friends[pick]
            frow = friend - self.base
            here = (frow >= 0) & (frow < len(c))
            ok = ~here | open_now[np.clip(frow, 0, max(len(c) - 1, 0))]
            fr, friend = fr[ok], friend[ok]
            u = rng.random(len(fr))
            rail = np.where(u < 0.96, Rail.P2P, np.where(u < 0.985, Rail.RTP, Rail.FEDNOW))
            out.add(
                times(rng, len(fr), P2P_HOURS, start),
                EventType.PAYMENT,
                c.account[fr],
                friend,
                s.friend_median_cents * rng.lognormal(0, 0.9, len(fr)),
                rail,
            )
        # Moving money to their own account elsewhere.
        mr = rows[self.mover[rows] & (rng.random(len(rows)) < s.move_money_per_month / 30)]
        instant = rng.random(len(mr)) < s.move_money_instant
        if not business:
            mr, instant = mr[instant], instant[instant]  # ACH waits for a business day
        rail = np.where(
            instant, np.where(rng.random(len(mr)) < 0.7, Rail.RTP, Rail.FEDNOW), Rail.ACH
        )
        out.add(
            times(rng, len(mr), P2P_HOURS, start),
            EventType.PAYMENT,
            c.account[mr],
            self.own_elsewhere[mr],
            s.move_money_median_cents * rng.lognormal(0, 1.0, len(mr)),
            rail,
        )
        # Genuine new payees: someone new, then a first payment. Most people pay straight away,
        # some later that day, some days later (the gap is no shortcut for the scam model). Who
        # they are sets the size, and the size the rail (NEW_PAYEE_PURPOSES, NEW_PAYEE_RAILS).
        nr = rows[rng.random(len(rows)) < s.new_payees_per_month / 30]
        if len(nr):
            who, cents = self._new_payees(len(nr), rng)
            rail = new_payee_rails(cents, rng)
            t0 = times(rng, len(nr), P2P_HOURS, start)
            out.add(t0, EventType.NEW_PAYEE, c.account[nr], who, np.zeros(len(nr)), Rail.P2P)
            pay_ts = np.array(
                [waking(int(t)) for t in t0 + draw_gaps(rng, len(nr), GENUINE_PAYEE_GAPS)]
            )
            slow = np.isin(rail, [Rail.ACH, Rail.WIRE, Rail.CHECK])  # wait for business hours
            pay_ts[slow] = [business_hours(int(t), d, day) for t in pay_ts[slow]]
            self._later(pay_ts, c.account[nr], who, cents, rail)
        self._lookalikes(day, d, rng, open_now, rows, start, out)
        self._wrong_disputes(day, rng, open_now, start, out)
        # Payments set up on earlier days that fall due today (if the payer is still a customer).
        if self.pending_ts:
            ts = np.array(self.pending_ts, dtype=np.int64)
            due = (ts >= start) & (ts < start + SECONDS_PER_DAY)
            if due.any():
                payer = np.array(self.pending_payer, dtype=np.int64)[due]
                # Payers at other banks are always open; customers must still be with the bank.
                # The same goes for a customer being paid (an organiser may close the account
                # while friends are still paying in).
                payee = np.array(self.pending_payee, dtype=np.int64)[due]
                ok = self._still_here(payer, open_now) & self._still_here(payee, open_now)
                cols = [
                    np.array(x, dtype=np.int64)[due][ok]
                    for x in (
                        self.pending_ts,
                        self.pending_payee,
                        self.pending_cents,
                        self.pending_rail,
                    )
                ]
                out.add(cols[0], EventType.PAYMENT, payer[ok], cols[1], cols[2], cols[3])
                keep = ~due & (ts >= start)
                for name in (
                    "pending_ts",
                    "pending_payer",
                    "pending_payee",
                    "pending_cents",
                    "pending_rail",
                ):
                    setattr(
                        self, name, np.array(getattr(self, name), dtype=np.int64)[keep].tolist()
                    )
        return out.build()

    def _still_here(
        self, accounts: Int64Array, open_now: npt.NDArray[np.bool_]
    ) -> npt.NDArray[np.bool_]:
        """True unless the account is one of our customers and not open today."""
        here = (accounts >= self.base) & (accounts < self.base + len(self.c))
        return ~here | open_now[np.where(here, accounts - self.base, 0)]

    def _lookalikes(
        self,
        day: int,
        d: date,
        rng: np.random.Generator,
        open_now: npt.NDArray[np.bool_],
        rows: Int64Array,
        start: int,
        out: _Batch,
    ) -> None:
        """Genuine accounts paid by many people: rent, online sales, money for a group event."""
        c, s = self.c, self.s

        def open_payer(payer: Int64Array) -> npt.NDArray[np.bool_]:
            here = (payer >= self.base) & (payer < self.base + len(c))
            return ~here | open_now[np.where(here, payer - self.base, 0)]

        # Rent: each tenant pays on their day (P2P any day; ACH waits for a business day).
        due = np.where(
            self.rent_rail == int(Rail.P2P),
            self.rent_day == d.day,
            np.isin(self.rent_day, due_days_covered(d)),
        )
        r = np.flatnonzero(due & open_now[self.rent_payee] & open_payer(self.rent_payer))
        out.add(
            times(rng, len(r), P2P_HOURS, start),
            EventType.PAYMENT,
            self.rent_payer[r],
            c.account[self.rent_payee[r]],
            self.rent_cents[r],
            self.rent_rail[r],
        )
        # Online sales: strangers pay the seller by P2P.
        sellers = rows[self.seller[rows]]
        buyers_of = np.repeat(sellers, rng.poisson(s.sales_per_week / 7, len(sellers)))
        if len(buyers_of):
            payer = rng.choice(self.strangers, size=len(buyers_of))
            out.add(
                times(rng, len(buyers_of), P2P_HOURS, start),
                EventType.PAYMENT,
                payer,
                c.account[buyers_of],
                s.sale_median_cents * rng.lognormal(0, 0.9, len(buyers_of)),
                Rail.P2P,
            )
        # Event organisers: 8-40 friends and acquaintances pay their share over the next few days.
        organisers = rows[rng.random(len(rows)) < s.organiser_events_per_year / 365]
        for o in organisers.tolist():
            self.organisers.add(int(c.account[o]))
            k = int(rng.integers(s.organiser_payers[0], s.organiser_payers[1] + 1))
            local = rng.random(k) < 0.5
            payer = np.where(
                local, rng.choice(self.neighbours, size=k), rng.choice(self.strangers, size=k)
            )
            payer = payer[payer != c.account[o]]
            when = start + (rng.random(len(payer)) * 4 * SECONDS_PER_DAY).astype(np.int64)
            ts = np.array([waking(int(t)) for t in when], dtype=np.int64)
            self._later(
                ts,
                payer,
                np.full(len(payer), c.account[o]),
                6_000 * rng.lognormal(0, 0.5, len(payer)),
                np.full(len(payer), int(Rail.P2P)),
            )

    def _wrong_disputes(
        self,
        day: int,
        rng: np.random.Generator,
        open_now: npt.NDArray[np.bool_],
        start: int,
        out: _Batch,
    ) -> None:
        """Now and then a customer disputes one of their own genuine card payments, days later."""
        c, s = self.c, self.s
        payer, shop, cents, rail = self._card_today
        per_payment = s.wrong_disputes_per_year / 365 / max(1e-9, np.mean(c.payments_per_week) / 7)
        for r in np.flatnonzero(rng.random(len(payer)) < per_payment).tolist():
            claim = 2 if rng.random() < s.wrong_dispute_unauthorised_share else 1
            when = (
                start + int(rng.integers(1, 31)) * SECONDS_PER_DAY + int(rng.integers(9, 20)) * HOUR
            )
            self.disputes.append(
                (when, int(payer[r]), int(shop[r]), int(cents[r]), int(rail[r]), claim)
            )
        due = [d for d in self.disputes if start <= d[0] < start + SECONDS_PER_DAY]
        self.disputes = [d for d in self.disputes if d[0] >= start + SECONDS_PER_DAY]
        due = [d for d in due if open_now[d[1] - self.base]]
        if due:
            cols = np.array(due, dtype=np.int64)
            # A wrong "scam" claim names some scam type too. Picked from the report itself (no
            # random draw, so nothing else in the run changes); 9 = number of scam types.
            named = (cols[:, 1] * 2_654_435_761 + cols[:, 0]) % SCAM_TYPES
            out.add(
                cols[:, 0],
                EventType.REPORT,
                cols[:, 1],
                cols[:, 2],
                cols[:, 3],
                cols[:, 4],
                claim=cols[:, 5],
                reported_type=np.where(cols[:, 5] == int(Claim.SCAM), named, -1),
            )

    def _later(
        self,
        ts: Int64Array,
        payer: Int64Array,
        payee: Int64Array,
        cents: FloatArray,
        rail: Int64Array,
    ) -> None:
        """Queue payments for their due time (today's are sent at the end of today's draw)."""
        self.pending_ts += ts.tolist()
        self.pending_payer += payer.tolist()
        self.pending_payee += payee.tolist()
        self.pending_cents += np.round(cents).astype(np.int64).tolist()
        self.pending_rail += rail.tolist()

    def _new_payees(self, n: int, rng: np.random.Generator) -> tuple[Int64Array, FloatArray]:
        """Who `n` new payees are and what the first payment to each is (NEW_PAYEE_PURPOSES).
        People at other banks are mostly someone nobody here has paid; a few are popular payees
        (sellers, organisers, local trades) whom many customers pay."""
        share = np.array([p[1] for p in NEW_PAYEE_PURPOSES])
        purpose = rng.choice(len(NEW_PAYEE_PURPOSES), size=n, p=share / share.sum())
        who = np.empty(n, dtype=np.int64)
        cents = np.empty(n, dtype=np.float64)
        people = self.pools[AccountKind.PERSON_ELSEWHERE]
        popular = people[: max(1, int(len(people) * POPULAR_PEOPLE_ELSEWHERE))]
        for i, (_, _, kind, median, spread) in enumerate(NEW_PAYEE_PURPOSES):
            k = np.flatnonzero(purpose == i)
            if not len(k):
                continue
            pool = self.pools.get(kind, people)
            if len(pool) == 0:
                pool = people
            who[k] = rng.choice(pool, size=len(k))
            if kind == AccountKind.PERSON_ELSEWHERE:
                fame = rng.random(len(k)) < NEW_PAYEE_POPULAR_SHARE
                who[k[fame]] = rng.choice(popular, size=int(fame.sum()))
            cents[k] = median * rng.lognormal(0, spread, len(k))
        return who, cents


class BusinessBehaviour:
    """Daily payments for every small business."""

    def __init__(
        self,
        b: Businesses,
        pools: dict[AccountKind, Int64Array],
        rng: np.random.Generator,
        s: Settings = SETTINGS,
    ) -> None:
        self.b, self.s, self.pools = b, s, pools
        n = len(b)
        owner = np.repeat(np.arange(n), np.diff(b.supplier_start))
        self.sup_owner, self.sup_payee = owner, b.supplier_id
        u = rng.random(len(owner))
        self.sup_rail = np.where(
            u < s.supplier_by_wire,
            Rail.WIRE,
            np.where(u < s.supplier_by_wire + s.supplier_by_check, Rail.CHECK, Rail.ACH),
        ).astype(np.int64)
        self.sup_cents = (
            b.typical_invoice_cents[owner]
            * s.invoice_scale
            * rng.lognormal(0, 0.6, len(owner))
            * np.where(self.sup_rail == Rail.WIRE, 3.0, 1.0)
        )
        self.sup_day = rng.integers(1, 29, size=len(owner))
        staff_owner = np.repeat(np.arange(n), np.diff(b.staff_start))
        self.staff_owner, self.staff_pay = (
            staff_owner,
            s.payroll_median_cents * rng.lognormal(0, 0.35, len(staff_owner)),
        )
        self.phase = np.arange(n) % 2
        self.tax_day = 15
        gov = pools.get(AccountKind.GOVERNMENT, np.empty(0, np.int64))
        self.tax_payee = int(gov[0]) if len(gov) else -1
        self.staff_open: npt.NDArray[np.bool_] | None = None

    def preset_payees(self) -> tuple[Int64Array, Int64Array]:
        """(payer, payee) pairs set up before the run (scamsim.payees): usual suppliers, staff
        and the tax office, for businesses open on day 0. No random draws."""
        b = self.b
        day0 = b.opened_day <= 0
        sup = day0[self.sup_owner]
        st = day0[self.staff_owner]
        tax = np.flatnonzero(day0) if self.tax_payee >= 0 else np.empty(0, dtype=np.int64)
        payer = np.concatenate(
            [b.account[self.sup_owner[sup]], b.account[self.staff_owner[st]], b.account[tax]]
        )
        payee = np.concatenate(
            [self.sup_payee[sup], b.staff_id[st], np.full(len(tax), self.tax_payee)]
        )
        ok = payer != payee
        return payer[ok].astype(np.int64), payee[ok].astype(np.int64)

    def day(
        self, day: int, d: date, rng: np.random.Generator, staff_open: npt.NDArray[np.bool_]
    ) -> EventBatch:
        b, s, out = self.b, self.s, _Batch()
        start = day * SECONDS_PER_DAY
        n = len(b)
        if n == 0:
            return EventBatch.empty()
        if is_business_day(d):
            due = np.flatnonzero(np.isin(self.sup_day, due_days_covered(d)))
            out.add(
                times(rng, len(due), BUSINESS_HOURS, start),
                EventType.PAYMENT,
                b.account[self.sup_owner[due]],
                self.sup_payee[due],
                self.sup_cents[due] * rng.lognormal(0, 0.2, len(due)),
                self.sup_rail[due],
            )
            cr = np.repeat(np.arange(n), rng.poisson(s.business_checks_per_month / 21, n))
            out.add(
                times(rng, len(cr), BUSINESS_HOURS, start),
                EventType.PAYMENT,
                b.account[cr],
                rng.choice(self.pools[AccountKind.SUPPLIER], size=len(cr)),
                s.business_check_median_cents * rng.lognormal(0, 1.0, len(cr)),
                Rail.CHECK,
            )
            paying = np.array([is_biweekly_payday(d, 0), is_biweekly_payday(d, 1)])[self.phase]
            st = np.flatnonzero(paying[self.staff_owner] & staff_open)
            out.add(
                times(rng, len(st), POSTING_HOURS, start),
                EventType.PAYMENT,
                b.account[self.staff_owner[st]],
                b.staff_id[st],
                self.staff_pay[st],
                Rail.ACH,
            )
            if d == next_business_day(d.replace(day=self.tax_day)) and self.tax_payee >= 0:
                monthly_payroll = (
                    np.bincount(self.staff_owner, weights=self.staff_pay, minlength=n) * 26 / 12
                )
                out.add(
                    times(rng, n, BUSINESS_HOURS, start),
                    EventType.PAYMENT,
                    b.account,
                    np.full(n, self.tax_payee),
                    monthly_payroll * s.payroll_tax_share,
                    Rail.ACH,
                )
            rows_b = np.arange(n, dtype=np.int64)
            out.add(
                times(rng, n, BUSINESS_HOURS, start),
                EventType.LOGIN,
                b.account,
                np.full(n, -1),
                np.zeros(n),
                Rail.CARD,
                BUSINESS_DEVICE + rows_b,
                BUSINESS_IP + rows_b,
            )
        ir = np.repeat(np.arange(n), rng.poisson(s.business_instant_per_month / 30, n))
        payee = rng.choice(self.pools[AccountKind.SUPPLIER], size=len(ir))
        out.add(
            times(rng, len(ir), BUSINESS_HOURS, start),
            EventType.PAYMENT,
            b.account[ir],
            payee,
            s.business_instant_median_cents * rng.lognormal(0, 1.0, len(ir)),
            np.where(rng.random(len(ir)) < 0.75, Rail.RTP, Rail.FEDNOW),
        )
        return out.build()
