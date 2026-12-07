"""The scam model's features, defined once for the live and the offline code (Phase 3 step 2).

Which payments are scored: every outgoing payment by one of this bank's own customers or businesses
on a rail where the money can't simply be clawed back by the card network (ACH, wire, check, P2P,
RTP, FedNow). Card payments are left out: card disputes (chargebacks) already protect them.

Every feature uses only what the bank could see BEFORE the payment (events with an earlier time;
events at the same second don't count, in either version). Nothing comes from the simulator's
hidden truth. The customer's age is deliberately not a feature (friction by age is measured
instead).

Two implementations compute exactly these features:
- features/online.py: one account at a time, in time order, as a live system would (Phase 6 runs it
  against the event stream);
- features/offline.py: whole tables at once from a written run (Parquet), for training.
features/tests/test_parity.py checks that both give the same numbers.
"""

from __future__ import annotations

from dataclasses import dataclass

from scamsim.events import Rail

HOUR, DAY = 3_600, 86_400
SCORED_RAILS = (
    int(Rail.ACH),
    int(Rail.WIRE),
    int(Rail.CHECK),
    int(Rail.P2P),
    int(Rail.RTP),
    int(Rail.FEDNOW),
)
NON_CARD_RAILS = SCORED_RAILS  # payments counted in a payee's history (card payments go to shops)
NEW_PAYEE_WINDOW = DAY  # "a payee added in the last 24 hours"
ADDED_CAP = 30 * DAY  # seconds since a payee was added, capped at 30 days
PAYEE_WINDOW = 7 * DAY  # payments into the payee in the last 7 days
LOGIN_WINDOW = DAY  # a login from a never-seen device in the last 24 hours


@dataclass(frozen=True)
class Feature:
    name: str
    meaning: str  # plain English, also used for the model's reasons


FEATURES: tuple[Feature, ...] = (
    Feature("log_amount", "how large the payment is (log of dollars)"),
    Feature("rail", "the payment rail (ACH, wire, check, P2P, RTP, FedNow)"),
    Feature("hour", "hour of the day it was sent"),
    Feature("weekend", "sent on a Saturday or Sunday"),
    Feature("payee_new_24h", "the payee was added in the last 24 hours"),
    Feature(
        "secs_since_payee_added", "seconds since the payee was added (capped at 30 days; -1 never)"
    ),
    Feature("first_payment_to_payee", "the first payment ever to this payee"),
    Feature("prior_payments_to_payee", "earlier payments by this customer to this payee"),
    Feature("escalation", "log of this amount over the last amount to the same payee"),
    Feature(
        "amount_vs_usual", "log of this amount over the customer's usual (mean of earlier payments)"
    ),
    Feature("payer_prior_payments", "earlier scored payments by this customer"),
    Feature("payer_count_1h", "the customer's payments in the last hour"),
    Feature("payer_count_24h", "the customer's payments in the last 24 hours"),
    Feature("payer_amount_24h", "dollars the customer sent in the last 24 hours (log)"),
    Feature("payer_account_age_days", "days since the customer opened the account"),
    Feature("payee_at_bank", "the payee banks here too"),
    Feature(
        "payee_account_age_days", "days since the payee opened their account here (-1 elsewhere)"
    ),
    Feature("payee_distinct_payers", "how many different people have paid this payee before"),
    Feature("payee_payments_7d", "payments into this payee in the last 7 days"),
    Feature("payee_reported_before", "someone has reported a payment to this payee"),
    Feature("new_device_login_24h", "a login from a never-seen device in the last 24 hours"),
    Feature("on_call", "the phone was on a call while paying (-1 not recorded)"),
    Feature("remote_access", "a remote-access app was running (-1 not recorded)"),
    Feature("confirm_s", "seconds on the confirm screen (-1 not recorded)"),
    Feature("pasted", "the payee's details were pasted (-1 not recorded)"),
)
NAMES: tuple[str, ...] = tuple(f.name for f in FEATURES)
MEANING = {f.name: f.meaning for f in FEATURES}
# Columns kept next to the features (identify the payment; for evaluation, never model inputs).
ROW_COLUMNS = ("event_id", "ts", "payer", "payee", "amount_cents")
