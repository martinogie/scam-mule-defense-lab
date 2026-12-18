"""Events: what happens in the simulated bank (payments, logins, new payees), stored as columns.

A full run produces hundreds of millions of events. One Python object per event would be far too
slow and too big, so a day's events are held as a few NumPy arrays of equal length, one per field
(ADR 0007). Row i of every array is event i. The rare agents (scammers, mules), who act a few times
a day, can still build events one at a time with `Event` and turn them into a batch with
`EventBatch.from_events`.

Times are whole seconds since the start of the run (day 0, 00:00 bank time), so ordering events and
working out "how long since" is simple arithmetic. Money is in whole cents, never floating point.

Truth labels (which events are part of a scam) are added in Phase 2 step 6.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, fields
from enum import IntEnum
from typing import Any

import numpy as np
import numpy.typing as npt

SECONDS_PER_DAY = 86_400
NO_ACCOUNT = -1  # for fields that don't apply, e.g. the counterparty of a login
NO_RAIL = -1

Int64Array = npt.NDArray[np.int64]
Int8Array = npt.NDArray[np.int8]


class EventType(IntEnum):
    PAYMENT = 0
    LOGIN = 1
    NEW_PAYEE = 2  # a customer adds someone new to pay: a classic early sign of a scam
    # What the bank is told (Phase 2 step 6): bank-visible labels, arriving late or never.
    REPORT = (
        3  # a customer reports one of their payments (counterparty, amount, rail: that payment)
    )
    BANK_NOTICE = 4  # another bank says one of our accounts received money its customer reported


class Claim(IntEnum):
    """What a REPORT or BANK_NOTICE says (bank-visible; it can be wrong)."""

    SCAM = 1  # "I was tricked into sending it"
    UNAUTHORISED = 2  # "I didn't send it" (stolen card or login)
    RECEIVED_FRAUD = 3  # another bank: this account received money reported to them


class Rail(IntEnum):
    """Payment networks. Their speeds, running days and recall rules are in scamsim/rails.py."""

    CARD = 0  # debit card
    ACH = 1
    WIRE = 2
    P2P = 3
    RTP = 4
    FEDNOW = 5
    CHECK = 6
    CREDIT_CARD = 7


DTYPES: dict[str, type[np.generic]] = {
    "ts": np.int64,
    "event_type": np.int8,
    "account_id": np.int64,
    "counterparty_id": np.int64,
    "amount_cents": np.int64,
    "rail": np.int8,
    # Who was behind the screen (Phase 2 step 5): the device and internet address (IP) used, for
    # logins. -1 when unknown or not applicable (a salary paid in, a card payment at a shop).
    "device": np.int64,
    "ip": np.int64,
    "claim": np.int8,  # REPORT and BANK_NOTICE only (Claim); -1 otherwise
    # The scam type the customer names in a scam report (index into scamsim.scams.TYPES; it can
    # be wrong). Scam reports only (claim SCAM); -1 everywhere else (Phase 4 step 1).
    "reported_type": np.int8,
    # Session signals (Phase 3 step 1, scamsim.session): online payments by this bank's own
    # customers only; -1 everywhere else. 1/0 flags, and seconds on the confirm screen.
    "on_call": np.int8,
    "remote_access": np.int8,
    "confirm_s": np.int16,
    "pasted": np.int8,
}
SESSION_COLUMNS = ("on_call", "remote_access", "confirm_s", "pasted")
SCAM_TYPES = 9  # len(scamsim.scams.TYPES); checked in scamsim/tests (no import here: no cycle)
# Columns a producer may leave out (then -1 for every event).
OPTIONAL = {
    "device": -1,
    "ip": -1,
    "claim": -1,
    "reported_type": -1,
    **dict.fromkeys(SESSION_COLUMNS, -1),
}


@dataclass(frozen=True)
class Event:
    """One event, for agents that act one at a time."""

    ts: int
    event_type: EventType
    account_id: int
    counterparty_id: int = NO_ACCOUNT
    amount_cents: int = 0
    rail: int = NO_RAIL
    device: int = -1
    ip: int = -1
    claim: int = -1
    reported_type: int = -1
    on_call: int = -1
    remote_access: int = -1
    confirm_s: int = -1
    pasted: int = -1


@dataclass(frozen=True, eq=False)
class EventBatch:
    """Many events as columns. Build one with `EventBatch.of(...)` or `from_events`."""

    ts: Int64Array
    event_type: Int8Array
    account_id: Int64Array
    counterparty_id: Int64Array
    amount_cents: Int64Array
    rail: Int8Array
    device: Int64Array
    ip: Int64Array
    claim: Int8Array
    reported_type: Int8Array
    on_call: Int8Array
    remote_access: Int8Array
    confirm_s: npt.NDArray[np.int16]
    pasted: Int8Array

    def __post_init__(self) -> None:
        lengths = {len(getattr(self, name)) for name in DTYPES}
        if len(lengths) > 1:
            raise ValueError(f"event columns have different lengths: {sorted(lengths)}")
        for name, dtype in DTYPES.items():
            if getattr(self, name).dtype != dtype:
                raise TypeError(f"column {name} must be {np.dtype(dtype)}; use EventBatch.of()")

    @classmethod
    def of(cls, **columns: Any) -> EventBatch:
        """Build a batch from any array-likes, converting each column to its proper type.

        `device` and `ip` may be left out; they are then -1 (unknown) for every event.
        """
        missing = set(DTYPES) - set(columns) - set(OPTIONAL)
        unknown = set(columns) - set(DTYPES)
        if missing or unknown:
            raise ValueError(f"missing columns {sorted(missing)}, unknown {sorted(unknown)}")
        n = len(np.asarray(columns["ts"]))
        for name, default in OPTIONAL.items():
            columns.setdefault(name, np.full(n, default))
        return cls(**{k: np.asarray(columns[k], dtype=d) for k, d in DTYPES.items()})

    @classmethod
    def empty(cls) -> EventBatch:
        return cls.of(**{name: [] for name in DTYPES})

    @classmethod
    def from_events(cls, events: Sequence[Event]) -> EventBatch:
        return cls.of(**{n: [getattr(e, n) for e in events] for n in DTYPES})

    @staticmethod
    def concat(batches: Sequence[EventBatch]) -> EventBatch:
        if not batches:
            return EventBatch.empty()
        return EventBatch(**{n: np.concatenate([getattr(b, n) for b in batches]) for n in DTYPES})

    def __len__(self) -> int:
        return len(self.ts)

    def take(self, rows: npt.NDArray[np.intp]) -> EventBatch:
        """The events at positions `rows`, in that order."""
        return EventBatch(**{n: getattr(self, n)[rows] for n in DTYPES})

    def columns(self) -> dict[str, npt.NDArray[Any]]:
        return {f.name: getattr(self, f.name) for f in fields(self)}

    def same_as(self, other: EventBatch) -> bool:
        return all(np.array_equal(getattr(self, n), getattr(other, n)) for n in DTYPES)

    def problems(self, day: int) -> list[str]:
        """Rule breaks in a batch meant for `day`. Empty means the batch is fine.

        The engine checks every plug-in's batch with this, so a bug in one agent type is caught
        the day it happens, with the plug-in's name, instead of corrupting the output quietly.
        """
        out = []
        start = day * SECONDS_PER_DAY
        if np.any((self.ts < start) | (self.ts >= start + SECONDS_PER_DAY)):
            out.append(f"times outside day {day}")
        if np.any(~np.isin(self.event_type, [int(t) for t in EventType])):
            out.append("unknown event type")
        if np.any(self.account_id < 0):
            out.append("event without an account")
        pay = self.event_type == EventType.PAYMENT
        if np.any(pay & (self.amount_cents <= 0)):
            out.append("payment with no positive amount")
        if np.any(pay & ~np.isin(self.rail, [int(r) for r in Rail])):
            out.append("payment without a valid rail")
        report = self.event_type == EventType.REPORT
        notice = self.event_type == EventType.BANK_NOTICE
        needs_other = pay | (self.event_type == EventType.NEW_PAYEE) | report
        if np.any(needs_other & (self.counterparty_id < 0)):
            out.append("payment, new payee or report without a counterparty")
        if np.any(needs_other & (self.counterparty_id == self.account_id)):
            out.append("account paying itself")
        if np.any(
            report & ((self.amount_cents <= 0) | ~np.isin(self.rail, [int(r) for r in Rail]))
        ):
            out.append("report without the reported payment's amount and rail")
        if np.any(report & ~np.isin(self.claim, [int(Claim.SCAM), int(Claim.UNAUTHORISED)])):
            out.append("report without a scam or unauthorised claim")
        if np.any(
            notice & ((self.claim != Claim.RECEIVED_FRAUD) | (self.counterparty_id != NO_ACCOUNT))
        ):
            out.append("bank notice must name only our account and say it received fraud money")
        plain = ~pay & ~report & ~notice
        if np.any(plain & ((self.amount_cents != 0) | (self.rail != NO_RAIL))):
            out.append("amount or rail on an event that isn't a payment")
        if np.any(plain & (self.claim != -1)) or np.any(pay & (self.claim != -1)):
            out.append("claim on an event that isn't a report or notice")
        scam_report = report & (self.claim == Claim.SCAM)
        if np.any(~scam_report & (self.reported_type != -1)):
            out.append("a reported scam type on an event that isn't a scam report")
        if np.any(scam_report & ((self.reported_type < 0) | (self.reported_type >= SCAM_TYPES))):
            out.append("scam report without a valid reported scam type")
        if np.any((self.event_type == EventType.LOGIN) & (self.counterparty_id != NO_ACCOUNT)):
            out.append("login with a counterparty")
        flags = (self.on_call, self.remote_access, self.pasted)
        if any(np.any(~pay & (f != -1)) for f in (*flags, self.confirm_s)):
            out.append("session signals on an event that isn't a payment")
        if any(np.any(~np.isin(f, [-1, 0, 1])) for f in flags) or np.any(
            (self.confirm_s != -1) & ((self.confirm_s < 1) | (self.confirm_s > 3_600))
        ):
            out.append("session signal out of range")
        return out
