"""Scams (Phase 2 step 4): who gets targeted, how they are groomed, and what they lose.

**A scam case** is one victim and one scammer gang. Each case is planned when the run is set up:

1. **Who.** Each scam type has a yearly number of victims and an age preference (romance and tech
   support lean older, job and purchase scams younger). Victims are drawn from the customers open
   at the time; invoice redirection (business email compromise, BEC) targets small businesses.
   Together, 1.5% of retail customers lose money to a scam each year (`annual_scam_victim_rate`).
2. **How much.** Each victim's total loss comes from a long-tailed (log-normal) curve per type,
   fitted so the typical (median) loss matches the FTC and the average matches the FBI IC3. Victims
   aged 60+ lose more, as IC3 reports (20% of complaints, 37% of losses).
3. **How it unfolds (grooming).** After a contact, the scammer works on the victim for a while
   (minutes for bank impersonation, months for romance), then the payments start: often a small
   test payment first, then larger ones, each to a payee the victim has never paid before (a
   "new payee" comes first), mostly on rails that are fast and final.
4. **Failed approaches.** Most contacts don't end in a payment (FTC: only 22% of imposter reports
   involve a loss). They are recorded as approaches without payments.

The scammers plug-in (scamsim/agents/scammers.py) carries out every planned payment hour by hour.
Victims' reactions to warnings and blocks, and what the bank gets told and when, come in step 6;
mules (step 5) will receive some of the money. Unauthorised fraud (stolen cards and logins, not a
scam) is left to step 6 too, with the labels.

The settings below are model settings, tuned so the targets in scamsim/calibration_targets.yaml
are met (`figures` and `checks`).
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

from scamsim.events import Rail

Int64Array = npt.NDArray[np.int64]
FloatArray = npt.NDArray[np.float64]
HOUR, DAY = 3600, 86_400

# The six IC3 crime types the scam-mix targets compare against (shares are within these six).
IC3_TYPES = (
    "investment",
    "invoice_redirection_bec",
    "tech_support",
    "romance",
    "impersonation_government",
    "job",
)
_IC3_SLUG = {
    "investment": "investment",
    "invoice_redirection_bec": "bec",
    "tech_support": "tech_support",
    "romance": "romance",
    "impersonation_government": "government_impersonation",
    "job": "job",
}
# FTC "Imposter Scams" covers these (intel/taxonomy.yaml).
FTC_IMPOSTER = (
    "romance",
    "impersonation_government",
    "impersonation_bank",
    "impersonation_business",
    "tech_support",
)
# Businesses that business-impersonation scammers pretend to be (FTC ranks banks first).
BRANDS = ("online retailer", "tech company", "delivery firm", "utility", "phone company")


@dataclass(frozen=True)
class ScamType:
    id: str
    victims: float  # relative number of victims a year (IC3 complaint shares for the IC3 six)
    p_pay: float  # share of approaches that end in a payment
    median_loss: float  # dollars, for a victim under 60
    sigma: float  # spread of the log-normal loss curve (the long tail)
    age_weights: tuple[float, ...]  # relative chance of being picked, by age band 18-29 ... 80+
    grooming_days: tuple[float, float]  # from contact to first payment (min, max)
    payments: tuple[int, int]  # how many payments (min, max)
    gap_hours: tuple[float, float]  # between payments (min, max)
    growth: float  # each payment this much bigger than the last (escalation)
    test_payment: bool  # a small first payment to "show it works"
    rails: dict[Rail, float]
    business_victims: bool = False


# Age preference by band 18-29 ... 80+. The high-loss scams (investment, tech support, romance,
# government impersonation) reach people 60+ slightly more than younger ones; the frequent small
# ones (purchase, job, business impersonation) far less. That is how 60+ file 20% of complaints
# but carry 37% of losses (IC3), without implausibly many losing over $100,000.
_OLDER = (1.0, 1.0, 1.0, 1.0, 1.2, 1.14, 1.02)
_YOUNGER = (1.4, 1.2, 1.0, 0.85, 0.35, 0.33, 0.3)
_EVEN = (1.0, 1.0, 1.0, 1.0, 0.3, 0.28, 0.25)

TYPES: tuple[ScamType, ...] = (
    ScamType(
        "investment",
        0.3232,
        0.79,
        8_600,
        2.34,
        _OLDER,
        (7, 60),
        (3, 10),
        (72, 336),
        1.7,
        True,
        {Rail.WIRE: 0.35, Rail.ACH: 0.25, Rail.RTP: 0.2, Rail.P2P: 0.2},
    ),
    ScamType(
        "romance",
        0.1026,
        0.5,
        2_200,
        2.36,
        _OLDER,
        (20, 120),
        (2, 8),
        (96, 480),
        1.45,
        True,
        {Rail.P2P: 0.35, Rail.WIRE: 0.35, Rail.RTP: 0.3},
    ),
    ScamType(
        "impersonation_government",
        0.1436,
        0.15,
        420,
        2.88,
        _OLDER,
        (0, 0.2),
        (1, 3),
        (1, 24),
        1.0,
        False,
        {Rail.RTP: 0.4, Rail.P2P: 0.3, Rail.WIRE: 0.3},
    ),
    ScamType(
        "impersonation_bank",
        0.14,
        0.2,
        1_400,
        2.16,
        _EVEN,
        (0, 0.05),
        (1, 2),
        (0.15, 1),
        1.0,
        False,
        {Rail.RTP: 0.5, Rail.P2P: 0.25, Rail.FEDNOW: 0.15, Rail.WIRE: 0.1},
    ),
    ScamType(
        "impersonation_business",
        0.26,
        0.15,
        650,
        1.84,
        _EVEN,
        (0, 2),
        (1, 2),
        (1, 12),
        1.0,
        False,
        {Rail.P2P: 0.5, Rail.RTP: 0.3, Rail.CARD: 0.2},
    ),
    ScamType(
        "tech_support",
        0.2116,
        0.25,
        760,
        2.93,
        _OLDER,
        (0, 0.1),
        (1, 3),
        (2, 400),
        1.3,
        False,
        {Rail.WIRE: 0.45, Rail.RTP: 0.35, Rail.P2P: 0.2},
    ),
    ScamType(
        "job",
        0.1093,
        0.4,
        2_450,
        1.88,
        _YOUNGER,
        (3, 21),
        (1, 2),
        (6, 36),
        1.0,
        False,
        {Rail.P2P: 0.6, Rail.RTP: 0.4},
    ),
    ScamType(
        "purchase_non_delivery",
        0.4,
        0.6,
        130,
        1.08,
        _YOUNGER,
        (0, 3),
        (1, 1),
        (1, 1),
        1.0,
        False,
        {Rail.P2P: 0.55, Rail.CARD: 0.45},
    ),
    ScamType(
        "invoice_redirection_bec",
        0.1097,
        0.3,
        29_000,
        1.61,
        _EVEN,
        (5, 30),
        (1, 2),
        (24, 240),
        1.0,
        False,
        {Rail.WIRE: 0.65, Rail.ACH: 0.35},
        business_victims=True,
    ),
)
TYPE_IDS = tuple(t.id for t in TYPES)
OLDER_LOSS = (
    1.35  # victims aged 60+ lose this many times more (IC3: 20% of complaints, 37% of losses)
)
OLDER_SPREAD = 1.0  # same spread for 60+ (younger victims carry the thinner tails)
LOSS_CAP = 3_000_000  # dollars: no single victim loses more than this


@dataclass(eq=False)
class Cases:
    """One row per victim (a scam that cost money)."""

    type: Int64Array  # index into TYPES
    band: Int64Array  # victim's age band (businesses: -1)
    loss_cents: Int64Array
    victim: Int64Array = field(default_factory=lambda: np.empty(0, np.int64))  # account
    contact_day: Int64Array = field(default_factory=lambda: np.empty(0, np.int64))
    gang: Int64Array = field(default_factory=lambda: np.empty(0, np.int64))
    brand: Int64Array = field(
        default_factory=lambda: np.empty(0, np.int64)
    )  # business impersonation

    def __len__(self) -> int:
        return len(self.type)


def draw_losses(type_idx: Int64Array, band: Int64Array, rng: np.random.Generator) -> Int64Array:
    """Each victim's total loss in cents: log-normal per type, larger for 60+, capped."""
    median = np.array([t.median_loss for t in TYPES])[type_idx]
    sigma = np.array([t.sigma for t in TYPES])[type_idx]
    older = band >= 4
    # Older victims lose more in the middle of the range, but the very top of the tail is no
    # longer for them than for anyone else (IC3: 6% of 60+ complainants lost over $100,000).
    sigma = np.where(older, sigma * OLDER_SPREAD, sigma)
    dollars = (
        median
        * np.where(older, OLDER_LOSS, 1.0)
        * np.exp(sigma * rng.standard_normal(len(type_idx)))
    )
    cents: Int64Array = np.round(np.clip(dollars, 10, LOSS_CAP) * 100).astype(np.int64)
    return cents


def draw_bands(
    type_idx: Int64Array, band_shares: FloatArray, rng: np.random.Generator
) -> Int64Array:
    """Victims' age bands: the customers' age profile x each type's age preference."""
    out = np.full(len(type_idx), -1, dtype=np.int64)
    for i, t in enumerate(TYPES):
        pick = type_idx == i
        if t.business_victims or not pick.any():
            continue
        w = band_shares * np.array(t.age_weights)
        out[pick] = rng.choice(len(w), size=int(pick.sum()), p=w / w.sum())
    return out


def victims_per_year(retail_customers: float, rate: float) -> FloatArray:
    """Expected victims a year per type, scaled so retail victims are `rate` of customers."""
    weights = np.array([t.victims for t in TYPES])
    retail = np.array([not t.business_victims for t in TYPES])
    out: FloatArray = weights * retail_customers * rate / weights[retail].sum()
    return out


def sample_cases(n: int, band_shares: FloatArray, rng: np.random.Generator) -> Cases:
    """A large calibration sample of victims (no accounts or dates): checks the settings."""
    expected = victims_per_year(1.0, 1.0)
    type_idx = rng.choice(len(TYPES), size=n, p=expected / expected.sum())
    band = draw_bands(type_idx, band_shares, rng)
    cases = Cases(type_idx, band, draw_losses(type_idx, band, rng))
    cases.brand = draw_brands(type_idx, rng)
    return cases


def draw_brands(type_idx: Int64Array, rng: np.random.Generator) -> Int64Array:
    """Which kind of business a business-impersonation scammer pretends to be (-1 otherwise)."""
    brand = np.full(len(type_idx), -1, dtype=np.int64)
    business = type_idx == TYPE_IDS.index("impersonation_business")
    brand[business] = rng.choice(
        len(BRANDS), size=int(business.sum()), p=[0.32, 0.26, 0.18, 0.13, 0.11]
    )
    return brand


# --- Figures for the calibration targets ---------------------------------------------------------


def figures(cases: Cases, retail_customer_years: float | None = None) -> dict[str, float]:
    """The simulated value of each scam target, by target id (and a few for the review).

    A figure with nothing to measure (say, no job-scam victims in a tiny run) is NaN.
    """
    with warnings.catch_warnings(), np.errstate(divide="ignore", invalid="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)
        return _figures(cases, retail_customer_years)


def _figures(cases: Cases, retail_customer_years: float | None) -> dict[str, float]:
    t, loss = cases.type, cases.loss_cents / 100
    out: dict[str, float] = {}
    ic3 = np.isin(t, [TYPE_IDS.index(x) for x in IC3_TYPES])
    for name in IC3_TYPES:
        k = TYPE_IDS.index(name)
        slug = _IC3_SLUG[name]
        out[f"ic3_count_share_{slug}"] = float(np.mean(t[ic3] == k))
        out[f"ic3_loss_share_{slug}"] = float(loss[t == k].sum() / loss[ic3].sum())
        out[f"ic3_average_loss_{slug}"] = float(loss[t == k].mean())
    imposter = np.isin(t, [TYPE_IDS.index(x) for x in FTC_IMPOSTER])
    out["ftc_median_loss_investment"] = float(np.median(loss[t == TYPE_IDS.index("investment")]))
    out["ftc_median_loss_imposter"] = float(np.median(loss[imposter]))
    out["ftc_median_loss_online_shopping"] = float(
        np.median(loss[t == TYPE_IDS.index("purchase_non_delivery")])
    )
    out["ftc_median_loss_job"] = float(np.median(loss[t == TYPE_IDS.index("job")]))
    # Approaches = victims / p_pay per type; FTC "share reporting a loss" = victims / approaches.
    p = np.array([x.p_pay for x in TYPES])
    counts = np.bincount(t, minlength=len(TYPES))
    approaches = counts / p
    imp_idx = [TYPE_IDS.index(x) for x in FTC_IMPOSTER]
    out["ftc_share_reporting_loss_imposter"] = float(
        counts[imp_idx].sum() / approaches[imp_idx].sum()
    )
    inv = TYPE_IDS.index("investment")
    out["ftc_share_reporting_loss_investment"] = float(counts[inv] / approaches[inv])
    retail = cases.band >= 0
    older = retail & (cases.band >= 4)
    out["ic3_60plus_share_of_complaints"] = float(older.sum() / retail.sum())
    out["ic3_60plus_share_of_losses"] = float(loss[older].sum() / loss[retail].sum())
    out["ic3_60plus_share_lost_over_100k"] = float(np.mean(loss[older] > 100_000))
    bank, business = TYPE_IDS.index("impersonation_bank"), TYPE_IDS.index("impersonation_business")
    gov = TYPE_IDS.index("impersonation_government")
    out["ftc_business_to_government_impersonation_ratio"] = float(
        (loss[t == bank].sum() + loss[t == business].sum()) / loss[t == gov].sum()
    )
    impersonation_losses = loss[(t == bank) | (t == business)].sum()
    out["bank_share_of_business_impersonation"] = float(
        loss[t == bank].sum() / impersonation_losses
    )
    out["largest_other_brand_share"] = float(
        max(loss[(t == business) & (cases.brand == b)].sum() for b in range(len(BRANDS)))
        / impersonation_losses
    )
    if retail_customer_years:
        out["annual_scam_victim_rate"] = float(retail.sum() / retail_customer_years)
    return out
