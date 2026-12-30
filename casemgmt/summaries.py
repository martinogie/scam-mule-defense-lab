"""Template case summaries for the fraud-ops queue (Phase 7 step 5). No AI: fixed sentences
filled with the facts, so the same item always reads the same way and every sentence can be traced
to a number the bank holds."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

RAILS = {0: "debit card", 1: "ACH", 2: "wire", 3: "P2P", 4: "RTP", 5: "FedNow", 6: "check"}


def dollars(cents: int | float) -> str:
    return f"${cents / 100:,.2f}"


def _ago(seconds: float) -> str:
    if seconds < 3600:
        return f"{max(round(seconds / 60), 1)} minutes"
    if seconds < 2 * 86400:
        return f"{round(seconds / 3600)} hours"
    return f"{round(seconds / 86400)} days"


def held_payment(
    amount_cents: int, f: Mapping[str, float], probability: float, reasons: Sequence[str]
) -> str:
    """One paragraph about a held payment. `f` holds the scoring features (features/definitions.py)
    and `reasons` the scoring service's top reasons, in plain words."""
    rail = RAILS.get(int(f["rail"]), "an unknown rail")
    parts = [f"Held {dollars(amount_cents)} by {rail}."]
    since = f["secs_since_payee_added"]
    if f["first_payment_to_payee"] >= 1:
        added = f" added {_ago(since)} before" if since >= 0 else ""
        parts.append(f"First payment to this payee (payee{added}).")
    else:
        parts.append(f"Payment {int(f['prior_payments_to_payee']) + 1} to this payee.")
    usual = f["amount_vs_usual"]
    if usual > math.log(2):
        parts.append(f"About {math.exp(usual):.0f} times this customer's usual payment.")
    signs = []
    if f["on_call"] == 1:
        signs.append("on a phone call while paying")
    if f["remote_access"] == 1:
        signs.append("a remote-access app was running")
    if f["pasted"] == 1:
        signs.append("the payee's details were pasted")
    if f["new_device_login_24h"] == 1:
        signs.append("a login from a new device in the last day")
    if signs:
        parts.append("Session: " + "; ".join(signs) + ".")
    if f["payee_reported_before"] >= 1:
        parts.append("Someone has reported a payment to this payee before.")
    parts.append(f"Customer's account is {int(f['payer_account_age_days'])} days old.")
    parts.append(f"Chance of a scam report: {probability:.1%}.")
    if reasons:
        plain = [r.split(" (")[0] for r in reasons]  # drop the technical notes in brackets
        parts.append("Top reasons: " + "; ".join(plain) + ".")
    return " ".join(parts)


def mule_review(
    score: float,
    account_age_days: int,
    senders_7d: int,
    in_cents_7d: int,
    out_within_day_share: float,
) -> str:
    senders = "1 person" if senders_7d == 1 else f"{senders_7d} different people"
    return (
        f"Mule review: score {score:.3f}. Account {account_age_days} days old. "
        f"{senders} paid in {dollars(in_cents_7d)} in the last 7 days; "
        f"{out_within_day_share:.0%} of money in left again within a day."
    )


def sanctions_hit(
    screened_name: str,
    who: str,
    listed_name: str,
    source: str,
    method: str,
    score: float,
    birth_years: Sequence[int],
    countries: Sequence[str],
) -> str:
    details = []
    if birth_years:
        details.append("born " + ", ".join(str(y) for y in birth_years))
    if countries:
        details.append("countries " + ", ".join(c.upper() for c in countries))
    listed = f" ({'; '.join(details)})" if details else " (no birth year or country listed)"
    return (
        f"Sanctions screening: {who} name '{screened_name}' matched '{listed_name}' on the "
        f"{source.upper()} list{listed}, by {method}, score {score:.2f}."
    )
