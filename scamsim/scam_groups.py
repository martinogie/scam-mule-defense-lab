"""Broad scam groups, and the bank's rule for guessing a payment's group (Phase 4 step 1).

The bank can't see a scam's type when a payment is made, so a scam-specific warning (arms B and
C) has to be chosen from a guess. The guess is one of three broad groups, made by a fixed rule
from what the bank sees at that moment. Martins approved it on 16 Dec 2026, exactly as written
here; it was not changed after its accuracy was measured.

- **impersonation**: the phone is on a call, or a remote-access app is running.
- **investment / romance**: otherwise, if the customer has paid this payee before, or the
  payment is $5,000 or more.
- **purchase / job / invoice**: everything else.

Measured once on the tune months (15-18) against the hidden truth: 60% of scam payments get the
right group (69% impersonation, 62% investment/romance, 38% purchase/job/invoice), against 51% for
always guessing the biggest group. Purchase/job/invoice scams are often guessed as
investment/romance; a rule using the payer's account type (business) might help. That is recorded
as a limitation, not changed.

The rule is bank-visible logic (no hidden truth). `GROUP_OF_TYPE` maps each true scam type to its
group, for the simulator's agents and for evaluation.
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt

from scamsim.scams import TYPES

GROUPS = ("impersonation", "investment_romance", "purchase_job_invoice")
IMPERSONATION, INVESTMENT_ROMANCE, PURCHASE_JOB_INVOICE = 0, 1, 2
NO_GROUP = -1  # no guess made (the payment wasn't warned)
LARGE_CENTS = 500_000  # $5,000

GROUP_OF_TYPE: dict[str, int] = {
    "impersonation_bank": IMPERSONATION,
    "impersonation_government": IMPERSONATION,
    "impersonation_business": IMPERSONATION,
    "tech_support": IMPERSONATION,
    "investment": INVESTMENT_ROMANCE,
    "romance": INVESTMENT_ROMANCE,
    "purchase_non_delivery": PURCHASE_JOB_INVOICE,
    "job": PURCHASE_JOB_INVOICE,
    "invoice_redirection_bec": PURCHASE_JOB_INVOICE,
}
assert set(GROUP_OF_TYPE) == {t.id for t in TYPES}  # noqa: S101 - every scam type has a group


def predict_group(
    on_call: npt.ArrayLike,
    remote_access: npt.ArrayLike,
    prior_payments_to_payee: npt.ArrayLike,
    amount_cents: npt.ArrayLike,
) -> npt.NDArray[np.int8]:
    """The bank's guess of each payment's scam group (the approved rule; see the module text).

    Session signals that were not recorded (-1) count as "no"."""
    call = np.asarray(on_call) == 1
    remote = np.asarray(remote_access) == 1
    repeat = np.asarray(prior_payments_to_payee) >= 1
    large = np.asarray(amount_cents) >= LARGE_CENTS
    group = np.where(
        call | remote,
        IMPERSONATION,
        np.where(repeat | large, INVESTMENT_ROMANCE, PURCHASE_JOB_INVOICE),
    )
    return group.astype(np.int8)


def reported_types(
    true_type: npt.NDArray[np.int64], wrong_rate: float, rng: np.random.Generator
) -> npt.NDArray[np.int8]:
    """The scam type each victim names in their report: usually the true one; with chance
    `wrong_rate`, one of the other types at random (victims don't always know what happened)."""
    n, k = len(true_type), len(TYPES)
    wrong = rng.random(n) < wrong_rate
    other = (np.asarray(true_type) + rng.integers(1, k, size=n)) % k  # never the true type
    return np.where(wrong, other, true_type).astype(np.int8)
