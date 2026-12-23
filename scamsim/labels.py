"""What the bank can see, and what only the simulator knows (Phase 2 step 6).

Two kinds of table come out of a run (written to separate places by step 7):

**Bank-visible** (what the bank's models, Phases 3-5, may use):
- events: every payment, login, new payee, report and notice, with neutral identifiers;
- decisions: the bank's own warnings, holds and blocks, each customer's warning arm, and whether
  the payment went ahead;
- known mules: accounts the bank has learned are mules, when and how (a customer's report it can
  trace to one of its own accounts, or another bank's notice). Many are learned late or never.

**Truth** (only for building and checking the simulation, never for the models):
- which plug-in made each event (so which payments are scams, mule forwards or fraud), the scam
  cases, the mule roster, and the hidden warning effects (scamsim.truth).

**Neutral identifiers.** Inside the simulator an account number tells its owner: "M-000001" is a
mule account, and controllers' devices sit in their own number range. A model could learn those
patterns instead of real behaviour, so the bank-visible tables replace every account, device,
internet address and phone with a keyed scramble of it: the same account always gets the same
neutral number, but the number reveals nothing. scamsim/tests/test_labels.py checks that no truth
leaks into the bank-visible tables.

This module must not import scamsim.truth (scamsim/tests/test_truth.py checks).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

from scamsim.bank import Decisions
from scamsim.engine import DayResult
from scamsim.events import SESSION_COLUMNS, Claim, EventType
from scamsim.world import AccountKind, World

Int64Array = npt.NDArray[np.int64]
DAY = 86_400
TRACE_DAYS = 2  # the bank's investigation from a customer's report to marking the payee a mule

BANK_EVENT_COLUMNS = (
    "event_id",
    "ts",
    "event_type",
    "account",
    "counterparty",
    "amount_cents",
    "rail",
    "device",
    "ip",
    "claim",
    "reported_type",  # the scam type named in a scam report (Phase 4 step 1); -1 otherwise
    *SESSION_COLUMNS,  # what the app saw while the payment was made (Phase 3 step 1)
)
BANK_DECISION_COLUMNS = (
    "ts",
    "account",
    "counterparty",
    "amount_cents",
    "rail",
    "action",
    "arm",
    "group",  # the bank's guess of the scam group (scamsim.scam_groups); -1 if none
    "went_ahead",
    "band",  # the live policy's risk band (scamsim.live_bank.RiskBand); -1 under the stand-in
    "score",  # the live policy's probability of a report within 60 days; -1 under the stand-in
)
ACCOUNT_COLUMNS = ("account", "kind", "opened_day", "closed_day", "phone")
KNOWN_MULE_COLUMNS = ("account", "known_ts", "how")
TRUTH_EVENT_COLUMNS = ("event_id", "source")
HOW = {1: "a customer's report, traced", 2: "another bank's notice"}


class Pseudonyms:
    """A keyed scramble: the same number always maps to the same neutral number; -1 stays -1."""

    def __init__(self, seed: int) -> None:
        self.key = np.uint64((seed * 0x9E3779B97F4A7C15 + 0x5DEECE66D) % (1 << 64))

    def __call__(self, values: npt.ArrayLike) -> Int64Array:
        x = np.asarray(values, dtype=np.int64)
        z = x.astype(np.uint64) ^ self.key
        with np.errstate(over="ignore"):
            z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
            z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
            z = z ^ (z >> np.uint64(31))
        out = (z >> np.uint64(1)).astype(np.int64)  # positive 63-bit numbers
        return np.where(x < 0, -1, out)


def bank_events(r: DayResult, ids: Pseudonyms) -> dict[str, np.ndarray]:
    e = r.events
    return {
        "event_id": r.event_id,
        "ts": e.ts,
        "event_type": e.event_type,
        "account": ids(e.account_id),
        "counterparty": ids(e.counterparty_id),
        "amount_cents": e.amount_cents,
        "rail": e.rail,
        "device": ids(e.device),
        "ip": ids(e.ip),
        "claim": e.claim,
        "reported_type": e.reported_type,
        **{name: getattr(e, name) for name in SESSION_COLUMNS},
    }


def bank_decisions(d: Decisions, ids: Pseudonyms) -> dict[str, np.ndarray]:
    return {
        "ts": np.array(d.ts, dtype=np.int64),
        "account": ids(d.account),
        "counterparty": ids(d.counterparty),
        "amount_cents": np.array(d.cents, dtype=np.int64),
        "rail": np.array(d.rail, dtype=np.int8),
        "action": np.array(d.action, dtype=np.int8),
        "arm": np.array(d.arm, dtype=np.int8),
        "group": np.array(d.group, dtype=np.int8),
        "went_ahead": np.array(d.went_ahead, dtype=bool),
        "band": np.array(d.band, dtype=np.int8),
        "score": np.array(d.score, dtype=np.float64),
    }


def bank_accounts_table(world: World, ids: Pseudonyms) -> dict[str, np.ndarray]:
    """The bank's own accounts as its records show them (Phase 5): customer or business, the day
    opened, the day closed and the registered phone (neutral numbers).

    - **No age band.** Accounts that mules open themselves have no record in the customers'
      table, so an age band would be missing for exactly those accounts: a giveaway a real bank
      (which checks every customer's ID) never has. Phase 5 leaves it out (see
      docs/reviews/phase5_step1_data.md).
    - **The closing day is known only from that day on.** Features must not use it before
      (models/mule checks).
    """
    kinds = (AccountKind.CUSTOMER, AccountKind.BUSINESS)
    ours = np.concatenate([world.accounts.ids(kind=k) for k in kinds])
    names = np.array(["customer", "business"], dtype=object)
    return {
        "account": ids(ours),
        "kind": names[world.accounts.kind(ours).astype(np.int64)],
        "opened_day": world.accounts.opened_day(ours).astype(np.int64),
        "closed_day": world.accounts.closed_day(ours).astype(np.int64),
        "phone": ids(world.accounts.phone(ours)),
    }


def truth_events(r: DayResult) -> dict[str, np.ndarray]:
    """Which plug-in made each event (truth only)."""
    return {
        "event_id": r.event_id,
        "source": np.array([r.plugins[i] for i in r.source], dtype=object),
    }


@dataclass
class KnownMules:
    """The bank learns an account is a mule from things it can see (raw account numbers inside)."""

    first: dict[int, tuple[int, int]] = field(default_factory=dict)  # account -> (when, how)

    def write_day(self, r: DayResult, world: World) -> None:
        e = r.events
        ours = (AccountKind.CUSTOMER, AccountKind.BUSINESS)
        # 1. A customer reports a payment that went to one of this bank's own accounts: traced.
        rep = np.flatnonzero(
            (e.event_type == EventType.REPORT)
            & np.isin(e.claim, [int(Claim.SCAM), int(Claim.UNAUTHORISED)])
        )
        if len(rep):
            here = np.isin(world.accounts.kind(e.counterparty_id[rep]), [int(k) for k in ours])
            for k in rep[here].tolist():
                self._learn(int(e.counterparty_id[k]), int(e.ts[k]) + TRACE_DAYS * DAY, 1)
        # 2. Another bank's notice names one of this bank's accounts.
        for k in np.flatnonzero(e.event_type == EventType.BANK_NOTICE).tolist():
            self._learn(int(e.account_id[k]), int(e.ts[k]), 2)

    def _learn(self, account: int, when: int, how: int) -> None:
        if account not in self.first or when < self.first[account][0]:
            self.first[account] = (when, how)

    def table(self, ids: Pseudonyms) -> dict[str, np.ndarray]:
        accounts = np.array(sorted(self.first), dtype=np.int64)
        return {
            "account": ids(accounts),
            "known_ts": np.array([self.first[a][0] for a in accounts.tolist()], dtype=np.int64),
            "how": np.array([HOW[self.first[a][1]] for a in accounts.tolist()], dtype=object),
        }
