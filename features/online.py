"""The live version of the features: one event at a time, in time order (Phase 3 step 2).

`OnlineFeatures` keeps a small memory per account and per payee (recent payment times, who has paid
whom, which devices a customer has used, which payees were reported). For each scored payment it
reads that memory as it stood just before the payment, then updates it. Events that share the same
second are scored first and only then remembered, so nothing at or after a payment's own time can
influence its features. This is how the scoring service will work in Phase 6.
"""

from __future__ import annotations

import math
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import date

import numpy as np
import numpy.typing as npt

from features.definitions import (
    ADDED_CAP,
    DAY,
    HOUR,
    LOGIN_WINDOW,
    NAMES,
    NEW_PAYEE_WINDOW,
    NON_CARD_RAILS,
    PAYEE_WINDOW,
    ROW_COLUMNS,
    SCORED_RAILS,
)
from scamsim.events import EventType

Table = dict[str, np.ndarray]
_SCORED = frozenset(SCORED_RAILS)
_NON_CARD = frozenset(NON_CARD_RAILS)
PAY, LOGIN, NEW_PAYEE, REPORT = (
    int(EventType.PAYMENT),
    int(EventType.LOGIN),
    int(EventType.NEW_PAYEE),
    int(EventType.REPORT),
)


@dataclass
class Accounts:
    """What the bank knows about its own accounts: when each was opened (day number), and the
    payees its customers had set up before the history starts (payer, payee): those count as
    "added long ago" (secs_since_payee_added at its cap), not "never added"."""

    opened_day: dict[int, int]
    preset: frozenset[tuple[int, int]] = frozenset()

    def ours(self, account: int) -> bool:
        return account in self.opened_day


@dataclass
class _Payer:
    times: deque[tuple[int, float]] = field(default_factory=deque)  # (ts, dollars), last 24 h
    n: int = 0
    sum_log: float = 0.0


class OnlineFeatures:
    def __init__(self, accounts: Accounts, start: date) -> None:
        self.accounts = accounts
        self.start_weekday = start.weekday()
        self.payer: dict[int, _Payer] = defaultdict(_Payer)
        self.pair_count: dict[tuple[int, int], int] = defaultdict(int)
        self.pair_last_log: dict[tuple[int, int], float] = {}
        self.added: dict[tuple[int, int], int] = {}
        self.payee_payers: dict[int, set[int]] = defaultdict(set)
        self.payee_times: dict[int, deque[int]] = defaultdict(deque)
        self.reported: dict[int, int] = {}
        self.devices: dict[int, set[int]] = defaultdict(set)
        self.new_device_at: dict[int, int] = {}

    # --- reading the memory -------------------------------------------------------------------

    def _row(self, ts: int, payer: int, payee: int, cents: int, rail: int) -> list[float]:
        p = self.payer[payer]
        while p.times and p.times[0][0] < ts - DAY:
            p.times.popleft()
        count_1h = sum(1 for t, _ in p.times if t >= ts - HOUR)
        dollars_24h = sum(d for _, d in p.times)
        pair = (payer, payee)
        log_amount = math.log(cents / 100)
        prior = self.pair_count.get(pair, 0)
        added = self.added.get(pair)
        if added is None:
            since = float(ADDED_CAP) if pair in self.accounts.preset else -1.0
        else:
            since = float(min(ts - added, ADDED_CAP))
        times = self.payee_times.get(payee)
        if times is not None:
            while times and times[0] < ts - PAYEE_WINDOW:
                times.popleft()
        payee_opened = self.accounts.opened_day.get(payee)
        reported = self.reported.get(payee)
        new_dev = self.new_device_at.get(payer)
        day = ts // DAY
        return [
            log_amount,
            float(rail),
            float((ts % DAY) // HOUR),
            float((self.start_weekday + day) % 7 >= 5),
            float(added is not None and ts - added <= NEW_PAYEE_WINDOW),
            since,
            float(prior == 0),
            float(prior),
            log_amount - self.pair_last_log[pair] if pair in self.pair_last_log else 0.0,
            log_amount - p.sum_log / p.n if p.n else 0.0,
            float(p.n),
            float(count_1h),
            float(len(p.times)),
            math.log1p(dollars_24h),
            float(day - self.accounts.opened_day.get(payer, day)),
            float(payee_opened is not None),
            float(day - payee_opened) if payee_opened is not None else -1.0,
            float(len(self.payee_payers.get(payee, ()))),
            float(len(times)) if times is not None else 0.0,
            float(reported is not None and reported < ts),
            float(new_dev is not None and ts - new_dev <= LOGIN_WINDOW),
        ]

    # --- updating the memory ------------------------------------------------------------------

    def _remember(
        self, kind: int, ts: int, a: int, b: int, cents: int, rail: int, dev: int
    ) -> None:
        if kind == PAY and rail in _NON_CARD:
            self.payee_payers[b].add(a)
            self.payee_times[b].append(ts)
            if rail in _SCORED and self.accounts.ours(a):
                p = self.payer[a]
                p.times.append((ts, cents / 100))
                p.n += 1
                p.sum_log += math.log(cents / 100)
                self.pair_count[(a, b)] += 1
                self.pair_last_log[(a, b)] = math.log(cents / 100)
        elif kind == NEW_PAYEE:
            self.added[(a, b)] = ts
        elif kind == REPORT:
            self.reported.setdefault(b, ts)
        elif kind == LOGIN and dev >= 0 and dev not in self.devices[a]:
            self.devices[a].add(dev)
            self.new_device_at[a] = ts

    def day(self, events: Table) -> Table:
        """Features for the day's scored payments (events: bank-visible columns, in time order)."""
        ts, kind, acct, other = (
            events[k].tolist() for k in ("ts", "event_type", "account", "counterparty")
        )
        cents, rail, dev = (events[k].tolist() for k in ("amount_cents", "rail", "device"))
        session = [events[k] for k in ("on_call", "remote_access", "confirm_s", "pasted")]
        rows: list[list[float]] = []
        keep: list[int] = []
        n, i = len(ts), 0
        while i < n:
            j = i
            while j < n and ts[j] == ts[i]:
                j += 1
            for k in range(i, j):  # score everything at this second first ...
                if kind[k] == PAY and rail[k] in _SCORED and self.accounts.ours(acct[k]):
                    rows.append(self._row(ts[k], acct[k], other[k], cents[k], rail[k]))
                    keep.append(k)
            for k in range(i, j):  # ... then remember it
                self._remember(kind[k], ts[k], acct[k], other[k], cents[k], rail[k], dev[k])
            i = j
        return assemble(events, np.array(keep, dtype=np.int64), rows, session)


def assemble(
    events: Table,
    keep: npt.NDArray[np.int64],
    rows: list[list[float]] | npt.NDArray[np.float64],
    session: list[np.ndarray],
) -> Table:
    """One table: the row columns, the computed features, then the four session signals."""
    out: Table = {
        "event_id": events["event_id"][keep],
        "ts": events["ts"][keep],
        "payer": events["account"][keep],
        "payee": events["counterparty"][keep],
        "amount_cents": events["amount_cents"][keep],
    }
    computed = np.asarray(rows, dtype=np.float64).reshape(len(keep), len(NAMES) - 4)
    for c, name in enumerate(NAMES[:-4]):
        out[name] = computed[:, c]
    for name, values in zip(NAMES[-4:], session, strict=True):
        out[name] = values[keep].astype(np.float64)
    assert tuple(out) == (*ROW_COLUMNS, *NAMES)  # noqa: S101 - the shared definition's order
    return out
