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

Later steps add more shared state here (devices in step 2, balances in step 3).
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


class AccountKind(IntEnum):
    CUSTOMER = 0  # a retail customer's account at the simulated bank
    BUSINESS = 1  # a small business's account at the simulated bank
    EXTERNAL = 2  # an account at another bank: where most scam money ends up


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
        self, count: int, kind: AccountKind, opened_day: int | Int64Array, owner: str
    ) -> Int64Array:
        """Open `count` accounts numbered from `owner`'s own counter; return their numbers."""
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
        self._count += count
        self._opened[owner] += count
        self._index = None
        return ids

    def _grow_to(self, needed: int) -> None:
        # Double the arrays when full, so opening accounts in small batches stays cheap overall.
        if needed <= len(self._id):
            return
        size = max(needed, 2 * len(self._id))
        for name in ("_id", "_kind", "_opened_day", "_owner"):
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

    def owner(self, ids: Int64Array) -> list[str]:
        return [self._owner_names[c] for c in self._owner[self._rows(ids)]]

    def age_days(self, ids: Int64Array, day: int) -> Int64Array:
        return day - self.opened_day(ids)


@dataclass
class World:
    config: SimConfig
    accounts: Accounts = field(default_factory=Accounts)
