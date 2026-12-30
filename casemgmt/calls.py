"""Simulated answers to the hold-and-call phone call (Phase 7 step 5).

When the bank holds a payment it calls the customer. Here the call is simulated from what the
simulation knows about who really made the payment, never from the scoring model:
- a genuine customer or business confirms and gives a purpose;
- a scam victim who was coached by the scammer insists it is genuine and repeats a cover story;
- a scam victim who was not coached describes what happened, and the story shows the scam;
- after a stolen login (unauthorised fraud) the real customer says they did not make it;
- a mule forwarding money says it is their own money.

Wording stays at the level of public consumer guidance (hard rule 7): what victims commonly say,
not how anyone could get around a bank's checks. The plan: docs/experiments/phase7_queue_plan.md.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Literal

Shows = Literal["genuine", "scam", "unauthorised", "mule"]

# What the call reveals. A coached victim's answer "shows" genuine: that is the point of coaching.
GENUINE_PERSON = (
    "Yes, that's me. It's the deposit on the house; the closing is this week.",
    "Yes, I'm paying my brother back for the car. I added him yesterday.",
    "That's right, it's for the contractor doing our kitchen.",
    "Yes, I'm moving money to my new account at another bank.",
    "Yes, it's my daughter's tuition; the college sent the details.",
)
GENUINE_BUSINESS = (
    "Yes, that's our new supplier; we switched this month.",
    "Correct, it's a one-off equipment purchase; I have the quote here.",
    "Yes, payroll for the new site; the account was set up last week.",
)
COACHED = {
    "investment": "It's my own investment and I know what I'm doing. Please just send it.",
    "romance": "It's for a friend overseas who needs help with medical bills. It's fine.",
    "impersonation_government": "It's a personal payment. I can't discuss it; please release it.",
    "impersonation_bank": "Yes, I want it sent. It's to my other account; nobody asked me to.",
    "impersonation_business": "It's a payment I owe a company. Everything is in order.",
    "tech_support": "It's for a service I bought. I'm sure, please send it now.",
    "job": "It's part of my new job; my employer asked me to process it.",
    "purchase_non_delivery": "I'm buying something from a seller online; it's a good deal.",
    "invoice_redirection_bec": "Yes, the supplier sent us their new bank details by email.",
}
UNCOACHED = {
    "investment": "A man I met online showed me a trading app where my money keeps growing. "
    "He says I need to pay a fee to withdraw it.",
    "romance": "Someone I've been talking to online for months needs money to fly here to meet "
    "me. I've never met him in person.",
    "impersonation_government": "Someone from a government office called. They said I owe back "
    "taxes and will be arrested today unless I pay.",
    "impersonation_bank": "Your fraud team called me. They said my account was hacked and I must "
    "move my savings to a safe account straight away.",
    "impersonation_business": "A company I deal with called about a refund they sent me by "
    "mistake. They asked me to send the difference back.",
    "tech_support": "A pop-up said my computer was infected. The technician has remote access "
    "and told me to make this transfer.",
    "job": "I got a job online. They sent me a check and asked me to send part of it on.",
    "purchase_non_delivery": "I'm paying a seller I found on social media. They only take "
    "instant transfers, and they said it has to be today.",
    "invoice_redirection_bec": "We got an email saying the supplier changed banks. We haven't "
    "called them to check.",
}
UNAUTHORISED = "No, I didn't make that payment. I don't recognise that payee at all."
MULE = (
    "It's my money. I'm sending it to a friend who lent me some.",
    "I sold something online; this is my share going to a partner.",
)


@dataclass(frozen=True)
class CallAnswer:
    text: str
    shows: Shows  # what a reasonable reviewer would conclude from the answer alone


def _pick(options: tuple[str, ...], key: str) -> str:
    """The same answer for the same payment every time (no random state to carry around)."""
    n = int(hashlib.sha256(key.encode()).hexdigest()[:8], 16)
    return options[n % len(options)]


def answer(
    source: str,
    key: str,
    *,
    scam_type: str | None = None,
    coached: bool = False,
) -> CallAnswer:
    """The customer's answer when the bank calls about a held payment.

    `source` is the simulation plug-in that made the payment (customers, businesses, scammers,
    fraudsters, mules); `key` is any stable id of the payment.
    """
    if source == "customers":
        return CallAnswer(_pick(GENUINE_PERSON, key), "genuine")
    if source == "businesses":
        return CallAnswer(_pick(GENUINE_BUSINESS, key), "genuine")
    if source == "fraudsters":
        return CallAnswer(UNAUTHORISED, "unauthorised")
    if source == "mules":
        return CallAnswer(_pick(MULE, key), "genuine")
    if source == "scammers":
        if scam_type not in COACHED:
            raise ValueError(f"unknown scam type {scam_type!r}")
        if coached:
            return CallAnswer(COACHED[scam_type], "genuine")
        return CallAnswer(UNCOACHED[scam_type], "scam")
    raise ValueError(f"unknown source {source!r}")
