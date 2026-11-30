"""The shared state of the simulated bank that every plug-in can see: its accounts.

Accounts are stored as columns (ADR 0007): account i's kind, opening day and owner are entry i of
each array. Ids are handed out in order (0, 1, 2, ...), so an id is also its row number and
looking one up costs nothing.

An account's opening day can be negative: most customers opened their accounts years before the
run starts. That matters because mule detection uses account age ("young" = opened within the
last 12 months, scamsim.calibration.YOUNG_ACCOUNT_MONTHS).

Later steps add more shared state here (devices in step 2, balances in step 3).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum

import numpy as np
import numpy.typing as npt

from scamsim.config import SimConfig

Int64Array = npt.NDArray[np.int64]


class AccountKind(IntEnum):
    CUSTOMER = 0  # a retail customer's account at the simulated bank
    BUSINESS = 1  # a small business's account at the simulated bank
    EXTERNAL = 2  # an account at another bank: where most scam money ends up


class Accounts:
    """Every account in the run, at this bank or elsewhere."""

    def __init__(self, capacity: int = 1024) -> None:
        self._count = 0
        self._kind = np.empty(capacity, dtype=np.int8)
        self._opened_day = np.empty(capacity, dtype=np.int64)
        self._owner = np.empty(capacity, dtype=np.int16)
        self.owner_names: list[str] = []  # owner code -> the plug-in that opened the account

    def __len__(self) -> int:
        return self._count

    def open(
        self, count: int, kind: AccountKind, opened_day: int | Int64Array, owner: str
    ) -> Int64Array:
        """Open `count` accounts and return their ids."""
        if count < 0:
            raise ValueError("can't open a negative number of accounts")
        days = np.broadcast_to(np.asarray(opened_day, dtype=np.int64), (count,))
        if owner not in self.owner_names:
            self.owner_names.append(owner)
        self._grow_to(self._count + count)
        ids = np.arange(self._count, self._count + count, dtype=np.int64)
        self._kind[ids] = kind
        self._opened_day[ids] = days
        self._owner[ids] = self.owner_names.index(owner)
        self._count += count
        return ids

    def _grow_to(self, needed: int) -> None:
        # Double the arrays when full, so opening accounts one at a time stays cheap overall.
        if needed <= len(self._kind):
            return
        size = max(needed, 2 * len(self._kind))
        for name in ("_kind", "_opened_day", "_owner"):
            old = getattr(self, name)
            new = np.empty(size, dtype=old.dtype)
            new[: self._count] = old[: self._count]
            setattr(self, name, new)

    def exists(self, ids: Int64Array) -> npt.NDArray[np.bool_]:
        return (ids >= 0) & (ids < self._count)

    def kind(self, ids: Int64Array) -> npt.NDArray[np.int8]:
        return self._kind[: self._count][ids]

    def opened_day(self, ids: Int64Array) -> Int64Array:
        return self._opened_day[: self._count][ids]

    def owner(self, ids: Int64Array) -> list[str]:
        return [self.owner_names[c] for c in self._owner[: self._count][ids]]

    def age_days(self, ids: Int64Array, day: int) -> Int64Array:
        return day - self.opened_day(ids)


@dataclass
class World:
    config: SimConfig
    accounts: Accounts = field(default_factory=Accounts)
