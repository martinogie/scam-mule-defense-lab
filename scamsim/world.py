"""The shared state of the simulated bank that every plug-in can see: its accounts.

**Account numbers belong to plug-ins.** Each plug-in has its own prefix and its own counter:
customers C-000001, C-000002, ...; businesses B-...; scammers S-...; mules M-...; later the AML
Lab's launderers L-... (ADR 0007). So an account's number never depends on which other plug-ins
exist or in what order they run: reordering the config's plug-in list changes nothing.

Inside the program a number is stored as one whole number, so it fits in fast NumPy arrays:
prefix code x 10^12 + the plug-in's counter (C-000001 is 3_000_000_000_001, because C is the 3rd
letter). `account_label` turns it back into "C-000001" for people.

An account's opening day can be negative: most customers opened their accounts years before the
run starts. That matters because mule detection uses account age ("young" = opened within the
last 12 months, scamsim.calibration.YOUNG_ACCOUNT_MONTHS).

Balances are not tracked: payments are drawn from each customer's habits, no calibration target
needs them, and mules (step 5) keep track of the money they hold themselves.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import IntEnum

import numpy as np
import numpy.typing as npt

from scamsim.config import SimConfig

Int64Array = npt.NDArray[np.int64]

NAMESPACE_SIZE = 10**12  # room for a trillion accounts per plug-in
PREFIX = re.compile(r"[A-Z]{1,3}")


NEVER = np.iinfo(np.int64).max  # "closed_day" of an account that stays open


class AccountKind(IntEnum):
    CUSTOMER = 0  # a retail customer's account at the simulated bank
    BUSINESS = 1  # a small business's account at the simulated bank
    EXTERNAL = 2  # another bank's account, role not described: where most scam money ends up
    # Accounts at other banks with a known role (Phase 2 step 2), e.g. so payees can be billers:
    PERSON_ELSEWHERE = 3  # a private person banking elsewhere (friends, family, staff)
    BILLER = 4  # utilities, phone, insurance, card issuers, landlords
    MERCHANT = 5  # shops and online stores paid by card
    EMPLOYER = 6  # employers banking elsewhere, paying salaries in
    SUPPLIER = 7  # businesses elsewhere: suppliers, title companies, dealers
    GOVERNMENT = 8  # Social Security and other public payers of benefits and pensions

    @property
    def at_this_bank(self) -> bool:
        return self in (AccountKind.CUSTOMER, AccountKind.BUSINESS)


def prefix_code(prefix: str) -> int:
    """'A' -> 1 ... 'Z' -> 26, 'AA' -> 28 ...: each prefix gets its own block of numbers."""
    if not PREFIX.fullmatch(prefix):
        raise ValueError(f"account prefix {prefix!r} must be 1-3 capital letters")
    code = 0
    for letter in prefix:
        code = code * 27 + ord(letter) - ord("A") + 1
    return code


def _prefix_of(code: int) -> str:
    letters = ""
    while code:
        code, digit = divmod(code, 27)
        letters = chr(ord("A") + digit - 1) + letters
    return letters


def account_label(account_id: int) -> str:
    """3_000_000_000_001 -> 'C-000001'."""
    code, number = divmod(int(account_id), NAMESPACE_SIZE)
    return f"{_prefix_of(code)}-{number:06d}"


def account_id(label: str) -> int:
    """'C-000001' -> 3_000_000_000_001."""
    prefix, _, number = label.partition("-")
    return prefix_code(prefix) * NAMESPACE_SIZE + int(number)


class Accounts:
    """Every account in the run, at this bank or elsewhere."""

    def __init__(self, capacity: int = 1024) -> None:
        self._count = 0
        self._id = np.empty(capacity, dtype=np.int64)
        self._kind = np.empty(capacity, dtype=np.int8)
        self._opened_day = np.empty(capacity, dtype=np.int64)
        self._owner = np.empty(capacity, dtype=np.int16)
        self._closed_day = np.empty(capacity, dtype=np.int64)
        self._phone = np.empty(capacity, dtype=np.int64)  # registered phone number id (-1: none)
        self._owners: dict[str, int] = {}  # plug-in name -> prefix code
        self._owner_names: list[str] = []
        self._opened: dict[str, int] = {}  # plug-in name -> accounts opened so far
        self._index: tuple[Int64Array, Int64Array] | None = None  # sorted ids -> rows

    def __len__(self) -> int:
        return self._count

    def add_owner(self, name: str, prefix: str) -> None:
        """Give plug-in `name` its own block of account numbers, e.g. prefix 'C'."""
        code = prefix_code(prefix)
        if name in self._owners or code in self._owners.values():
            raise ValueError(f"plug-in name {name!r} or prefix {prefix!r} is already taken")
        self._owners[name] = code
        self._owner_names.append(name)
        self._opened[name] = 0

    def open(
        self,
        count: int,
        kind: AccountKind,
        opened_day: int | Int64Array,
        owner: str,
        closed_day: int | Int64Array = NEVER,
    ) -> Int64Array:
        """Open `count` accounts numbered from `owner`'s own counter; return their numbers.

        Opening and closing days may lie inside the run (customers who join or leave later): the
        account exists in the register from the start, so numbering never depends on timing, and
        `is_open` says whether it can be used on a given day.
        """
        if count < 0:
            raise ValueError("can't open a negative number of accounts")
        if owner not in self._owners:
            raise KeyError(f"{owner!r} has no account prefix (Accounts.add_owner)")
        first = self._opened[owner] + 1
        ids = self._owners[owner] * NAMESPACE_SIZE + np.arange(first, first + count, dtype=np.int64)
        rows = np.arange(self._count, self._count + count)
        self._grow_to(self._count + count)
        self._id[rows] = ids
        self._kind[rows] = kind
        self._opened_day[rows] = np.broadcast_to(np.asarray(opened_day, dtype=np.int64), (count,))
        self._owner[rows] = self._owner_names.index(owner)
        self._closed_day[rows] = np.broadcast_to(np.asarray(closed_day, dtype=np.int64), (count,))
        self._phone[rows] = -1
        self._count += count
        self._opened[owner] += count
        self._index = None
        return ids

    def _grow_to(self, needed: int) -> None:
        # Double the arrays when full, so opening accounts in small batches stays cheap overall.
        if needed <= len(self._id):
            return
        size = max(needed, 2 * len(self._id))
        for name in ("_id", "_kind", "_opened_day", "_owner", "_closed_day", "_phone"):
            old = getattr(self, name)
            new = np.empty(size, dtype=old.dtype)
            new[: self._count] = old[: self._count]
            setattr(self, name, new)

    def _sorted(self) -> tuple[Int64Array, Int64Array]:
        # Account numbers aren't row numbers any more, so look them up in a sorted copy
        # (binary search, done for a whole array of numbers at once). Rebuilt after new opens.
        if self._index is None:
            rows = np.argsort(self._id[: self._count], kind="stable")
            self._index = (self._id[: self._count][rows], rows)
        return self._index

    def _find(self, ids: Int64Array) -> tuple[Int64Array, npt.NDArray[np.bool_]]:
        ids = np.asarray(ids, dtype=np.int64)
        sorted_ids, rows = self._sorted()
        if len(sorted_ids) == 0:
            return np.zeros(ids.shape, dtype=np.int64), np.zeros(ids.shape, dtype=bool)
        pos = np.minimum(np.searchsorted(sorted_ids, ids), len(sorted_ids) - 1)
        return rows[pos], sorted_ids[pos] == ids

    def _rows(self, ids: Int64Array) -> Int64Array:
        rows, found = self._find(ids)
        if not found.all():
            raise KeyError("an account number that was never opened")
        return rows

    def number(self, ids: Int64Array) -> Int64Array:
        """A small number per account (the order it was opened in): stable for the whole run, so
        pairs of accounts can be packed into one int64 (scamsim.payees)."""
        return self._rows(np.asarray(ids, dtype=np.int64))

    def exists(self, ids: Int64Array) -> npt.NDArray[np.bool_]:
        return self._find(ids)[1]

    def ids(self, kind: AccountKind | None = None, owner: str | None = None) -> Int64Array:
        """All account numbers, smallest first (so never in plug-in order), optionally filtered."""
        sorted_ids, rows = self._sorted()
        keep = np.ones(len(rows), dtype=bool)
        if kind is not None:
            keep &= self._kind[rows] == kind
        if owner is not None:
            keep &= self._owner[rows] == self._owner_names.index(owner)
        return sorted_ids[keep]

    def kind(self, ids: Int64Array) -> npt.NDArray[np.int8]:
        return self._kind[self._rows(ids)]

    def opened_day(self, ids: Int64Array) -> Int64Array:
        return self._opened_day[self._rows(ids)]

    def set_phone(self, ids: Int64Array, phones: Int64Array) -> None:
        """Record the phone number each account registered (shared numbers are a network signal)."""
        self._phone[self._rows(ids)] = phones

    def phone(self, ids: Int64Array) -> Int64Array:
        return self._phone[self._rows(ids)]

    def closed_day(self, ids: Int64Array) -> Int64Array:
        return self._closed_day[self._rows(ids)]

    def is_open(self, ids: Int64Array, day: int) -> npt.NDArray[np.bool_]:
        """Open on `day`: opened on or before it, and not yet closed."""
        rows = self._rows(ids)
        return (self._opened_day[rows] <= day) & (day < self._closed_day[rows])

    def owner(self, ids: Int64Array) -> list[str]:
        return [self._owner_names[c] for c in self._owner[self._rows(ids)]]

    def age_days(self, ids: Int64Array, day: int) -> Int64Array:
        return day - self.opened_day(ids)


@dataclass
class World:
    """Everything plug-ins share: the accounts, and tables plug-ins publish during setup.

    Published tables let one plug-in read another's set-up facts (e.g. small businesses choosing
    staff among employed customers) without depending on plug-in order: tables can only be
    published during `setup` and read from `link` on, when every plug-in's setup is finished.
    The engine moves `phase` along: "setup" -> "link" -> "run".
    """

    config: SimConfig
    accounts: Accounts = field(default_factory=Accounts)
    phase: str = "setup"
    _tables: dict[str, object] = field(default_factory=dict)

    def publish(self, name: str, table: object) -> None:
        if self.phase != "setup":
            raise RuntimeError(f"table {name!r}: tables can only be published during setup")
        if name in self._tables:
            raise RuntimeError(f"table {name!r} was already published")
        self._tables[name] = table

    def table(self, name: str) -> object | None:
        """A table another plug-in published, or None if that plug-in isn't in this run."""
        if self.phase == "setup":
            raise RuntimeError("tables can be read from the link phase on, not during setup")
        return self._tables.get(name)
