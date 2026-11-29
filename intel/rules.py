"""Keyword rules: a first, fully explainable guess at each story's scam type.

How it works, in plain words: each scam type has a group of telltale phrases ("signals"). The rules
check which groups appear in a story, then apply the tie-break rules from intel/taxonomy.yaml, in
order, to pick one type. Every guess lists the signals that fired, so a person can always see why.
If nothing fits, the answer is "unknown" (the rules don't guess blindly).

These rules are deliberately simple. Their two jobs in Phase 1:
1. help pick a labelling sample that covers every type (step 4), and
2. act as the baseline the small text model must beat (step 7).
Their accuracy is measured only on Martins' hand labels, never assumed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

UNKNOWN = "unknown"

# Someone claiming to be someone they're not: "posing as", "said he was from", "pretending to be".
_CLAIM = (
    r"(?:pos(?:ed|ing) as|pretend\w* to be|claim\w* to be|imperson\w*|"
    r"said (?:he|she|they) (?:was|were|is|are)(?: from| with| calling from)?|"
    r"stat\w* (?:he|she|they) (?:was|were)(?: from| with)?|"
    r"identif\w* (?:himself|herself|themselves) as|calling from|call(?:ed)? from|"
    r"text(?:ed)?(?: message)? from|fake|spoof\w*)"
)
_GAP = r"[^.!?\n]{0,40}"  # a short stretch of words in the same sentence


def _rx(*patterns: str) -> re.Pattern[str]:
    return re.compile("|".join(f"(?:{p})" for p in patterns), re.IGNORECASE)


SIGNALS: dict[str, re.Pattern[str]] = {
    # --- Who pressed send (the Regulation E line) ---------------------------------------------
    "unauthorised": _rx(
        r"\bunauthori[sz]ed\b",
        r"\b(?:did not|didn'?t|never) authori[sz]e",
        r"\bi (?:did not|didn'?t|never) (?:make|send|initiate|approve) (?:th(?:is|ese|e)|any) "
        r"(?:transactions?|transfers?|charges?|purchases?|payments?)",
        r"\b(?:card|wallet|phone) (?:was |had been )?(?:stolen|lost|skimmed|cloned|compromised)",
        r"\bstolen (?:debit |credit )?card\b",
        r"\bsomeone (?:hacked|accessed|got into|logged in(?:to)?|broke into) my (?:account|app)",
        r"\baccount (?:was |had been |got )?(?:hacked|compromised|taken over)",
        r"\baccount takeover\b",
        r"\bidentity theft\b",
        r"\bwithout my (?:knowledge|permission|consent|authori[sz]ation)\b",
    ),
    "code_shared": _rx(
        r"\b(?:gave|shared|provided|read|told)\b" + _GAP + r"\b(?:one[- ]time|verification|"
        r"security|confirmation|6[- ]digit|six[- ]digit|authentication)? ?(?:code|passcode|otp)\b",
        r"\b(?:code|otp|passcode) (?:that )?(?:was |were |just |had been )*(?:sent|texted)\b",
        r"\breads? (?:it|the code|them) (?:out|back|to (?:him|her|them))\b",
        r"\b(?:gave|shared|provided)\b" + _GAP + r"\b(?:login|password|username|credentials)\b",
    ),
    "criminal_sent": _rx(
        r"\b(?:they|he|she|the scammers?|the caller|the fraudsters?|someone)\b(?: then)? "
        r"(?:sent|transferred|withdrew|moved|took|made|drained|zelled|initiated)\b",
        r"\b(?:they|he|she|the scammers?|the caller|the fraudsters?|someone)\b[^.!?\n]{0,30}"
        r"\b(?:sends|transfers|withdraws|moves|takes|drains|empties)\b",
        r"\blog(?:s|ged)? in(?:to)?\b[^.!?\n]{0,40}\b(?:sends?|sent|transfer\w*|mov(?:es|ed))\b",
    ),
    "self_sent": _rx(
        r"\bi (?:then |also |eventually )?(?:sent|transferred|paid|wired|zelled|moved|"
        r"deposited|bought|purchased|withdrew)\b",
        r"\b(?:told|instructed|asked|convinced|persuaded|directed|pressured|coached) me to "
        r"(?:send|transfer|move|wire|pay|withdraw|buy|purchase|deposit|zelle)\b",
    ),
    # --- Scam types --------------------------------------------------------------------------
    "impersonation_bank": _rx(
        _CLAIM + _GAP + r"\b(?:bank|fraud (?:department|team|dept|prevention)|credit union|"
        r"chase|wells fargo|bank of america|capital one|citi(?:bank)?|navy federal|us bank|"
        r"pnc|truist|td bank|zelle)\b",
        r"\bsafe (?:account|wallet)\b",
        r"\bprotect (?:my|the) (?:money|funds|account) by (?:moving|transferring|sending)",
    ),
    "impersonation_government": _rx(
        _CLAIM + _GAP + r"\b(?:irs|internal revenue|social security|ssa|ftc|federal trade "
        r"commission|fbi|dea|police|sheriff|marshals?|customs|border patrol|homeland security|"
        r"treasury|government|court|medicare)\b",
        r"\b(?:warrant for (?:my|your) arrest|social security number (?:was|had been) "
        r"(?:suspended|compromised|used))\b",
    ),
    "impersonation_business": _rx(
        _CLAIM + _GAP + r"\b(?:amazon|apple|paypal|walmart|best buy|usps|ups|fedex|dhl|"
        r"utility|electric company|comcast|xfinity|at&t|verizon|t-mobile|netflix|coinbase|"
        r"cash app|venmo|ebay)\b",
    ),
    "tech_support": _rx(
        r"\btech(?:nical)? support\b",
        r"\b(?:computer|laptop|pc) (?:was |had been )?(?:hacked|infected|locked|frozen)\b",
        r"\bpop[- ]?up\b",
        r"\bremote (?:access|control)\b",
        r"\b(?:anydesk|teamviewer|ultraviewer|screen ?connect|screen ?shar\w*)\b",
        r"\b(?:microsoft|apple|geek squad|norton|mcafee) (?:support|technician|refund)\b",
    ),
    "invoice_redirection_bec": _rx(
        r"\binvoice\b",
        r"\b(?:vendor|supplier)\b" + _GAP + r"\b(?:bank|account|payment|wire)\b",
        r"\b(?:changed|updated|new) (?:bank(?:ing)?|wire|payment|account|remittance) "
        r"(?:details|instructions|information|info)\b",
        r"\bwire instructions\b",
        r"\b(?:title company|closing (?:costs|funds)|escrow)\b",
        r"\bbusiness email\b",
    ),
    "investment": _rx(
        r"\b(?:trading|investment|crypto(?:currency)?|forex|bitcoin|mining) "
        r"(?:platform|app|site|website|account|exchange|opportunity|scheme|pool)\b",
        r"\binvest(?:ed|ing|ment)?\b" + _GAP + r"\b(?:crypto|bitcoin|usdt|returns?|profits?|"
        r"gold|platform)\b",
        r"\b(?:profits?|earnings|gains|balance)\b" + _GAP + r"\b(?:withdraw|withdrawal)\b",
        r"\b(?:withdraw|withdrawal)\w*\b" + _GAP + r"\b(?:fee|tax|deposit (?:first|more))\b",
        r"\bpig butcher\w*\b",
    ),
    "romance": _rx(
        r"\bdating (?:app|site|website)\b",
        r"\bmet (?:him|her|them|someone|a (?:man|woman))\b" + _GAP + r"\b(?:online|tinder|hinge|"
        r"bumble|facebook|instagram|whatsapp|telegram|linkedin|social media|dating)\b",
        r"\b(?:online (?:relationship|boyfriend|girlfriend)|romance|romantic)\b",
        r"\b(?:my )?(?:boyfriend|girlfriend|fianc[eé]e?|partner) (?:i met|whom i met|online)\b",
        r"\b(?:fell in love|in love with)\b",
        r"\b(?:partner|boyfriend|girlfriend|man|woman|someone|person) (?:i )?met online\b",
        r"\bnever (?:met|seen|been seen)\b[^.!?\n]{0,15}\bin person\b",
    ),
    "job": _rx(
        r"\bjob (?:offer|scam|opportunity|interview|posting)\b",
        r"\bwork(?:ing)? from home\b",
        r"\bremote (?:job|position|role|work)\b",
        r"\b(?:recruiter|employer|onboarding)\b",
        r"\b(?:tasks?|optimi[sz]ation|order) (?:app|platform|job|work)\b",
        r"\b(?:mystery|secret) shopper\b",
        r"\b(?:buy|purchase) (?:equipment|supplies|office)\b",
    ),
    "purchase_non_delivery": _rx(
        r"\bnever (?:received|got|arrived|delivered|shipped|sent (?:me )?(?:the|my))\b",
        r"\b(?:did not|didn'?t) (?:receive|get) (?:the|my|any) (?:item|order|product|goods|"
        r"merchandise|puppy|dog|tickets?|car|vehicle|package|furniture)\b",
        r"\b(?:facebook marketplace|marketplace|craigslist|offerup|mercari)\b",
        r"\bfake (?:website|online store|seller|listing)\b",
        r"\b(?:rental|apartment) (?:deposit|listing)\b",
    ),
    "other_scam": _rx(
        r"\b(?:lottery|sweepstakes|publishers clearing house|you (?:have )?won)\b",
        r"\b(?:grandson|granddaughter|grandparent|bail money|kidnapp\w*)\b",
        r"\b(?:sextortion|blackmail\w*|extort\w*)\b",
        r"\b(?:inheritance|government grant|advance fee)\b",
    ),
    # --- Supporting signals ------------------------------------------------------------------
    "says_scam": _rx(r"\b(?:scam(?:med|mers?)?|fraudsters?|con artists?|tricked|swindl\w*)\b"),
    "not_a_scam": _rx(
        r"\b(?:overdraft|nsf|non[- ]sufficient funds)\b",
        r"\b(?:monthly|maintenance|service|late|annual|wire) fees?\b",
        r"\binterest (?:rate|charges?)\b",
        r"\b(?:closed|froze|restricted|locked) my account\b",
        r"\baccount (?:was |has been )?(?:closed|frozen|restricted|locked)\b",
        r"\bhold on (?:my )?(?:funds|deposit|check|money)\b",
        r"\bcustomer service\b",
        r"\bcredit (?:limit|score|report)\b",
    ),
    "mule_recruitment": _rx(
        r"\bmoney mule\b",
        r"\b(?:receive|accept|collect) (?:money|funds|payments|transfers|checks)\b"
        + _GAP
        + r"\b(?:send|forward|transfer|wire|pass)\b",
        r"\b(?:deposit|cash)\w* (?:a |the |several )?checks?\b"
        + _GAP
        + r"\b(?:send|wire|transfer|forward|buy gift cards)\b",
        r"\bpayment process(?:ing|or) (?:job|role|position|agent|assistant)\b",
        r"\b(?:forward|pass) (?:the|it|them|the money|the funds) (?:on|to)\b",
    ),
}

# The lie that got the money decides, in this order (taxonomy tie-break 2 and 3): impersonating
# the bank beats an investment pitch; an investment platform beats a romance (pig butchering);
# changed payment details beat a look-alike company email.
TYPE_PRIORITY: tuple[str, ...] = (
    "impersonation_bank",
    "impersonation_government",
    "invoice_redirection_bec",
    "tech_support",
    "impersonation_business",
    "investment",
    "romance",
    "job",
    "purchase_non_delivery",
    "other_scam",
)
_IMPERSONATION = {"impersonation_bank", "impersonation_government", "impersonation_business"}


@dataclass(frozen=True)
class Guess:
    scam_type: str  # a taxonomy id, or "unknown"
    reason: str  # which tie-break decided, in plain words
    signals: tuple[str, ...]  # every signal group that fired
    mule_recruitment: bool


def signals_in(story: str) -> set[str]:
    return {name for name, pattern in SIGNALS.items() if pattern.search(story)}


def classify(story: str) -> Guess:
    """Guess one story's scam type by keywords and the taxonomy's tie-break rules."""
    found = signals_in(story)
    mule = "mule_recruitment" in found
    fired = tuple(sorted(found))

    def guess(scam_type: str, reason: str) -> Guess:
        return Guess(scam_type, reason, fired, mule)

    # 1. Who pressed send? The criminal moving the money (stolen card, taken-over account, or a
    #    one-time code the customer was tricked into sharing) is unauthorised fraud.
    if {"code_shared", "criminal_sent"} <= found and "self_sent" not in found:
        return guess("unauthorised_fraud", "criminal sent the money after a shared code or login")
    if "unauthorised" in found and "self_sent" not in found and not found & _IMPERSONATION:
        return guess("unauthorised_fraud", "money taken without the customer's agreement")

    # 2-3. The customer sent it: classify by the lie that got the money.
    for scam_type in TYPE_PRIORITY:
        if scam_type in found:
            return guess(scam_type, f"lie that got the money: {scam_type}")

    # 4. Clearly a scam, customer sent the money, but no named type fits.
    if "says_scam" in found and "self_sent" in found:
        return guess("other_scam", "a scam the customer paid, no named type matched")
    if "unauthorised" in found:
        return guess("unauthorised_fraud", "money taken without the customer's agreement")
    # 5. Only complaint signals (fees, frozen account, customer service), no scam or fraud words.
    if "not_a_scam" in found and "says_scam" not in found:
        return guess("not_a_scam", "only fee or account-handling complaints")
    return guess(UNKNOWN, "no rule matched")
