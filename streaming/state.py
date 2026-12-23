"""The live features, kept in Redis (Phase 6 step 2).

The same features as features/online.py, from the same memory ("who has this customer paid",
"who has paid this payee", "which devices has this customer used"), but the memory lives in Redis
so the scoring service and the stream processor share it and it outlives a restart.

**How a batch of events is handled** (the stream processor):
1. *Read once:* everything the batch needs is fetched from Redis in one round trip.
2. *Work in Python:* events are handled in time order. As in features/online.py, all payments
   at the same second are scored first and only then remembered, so nothing at or after a
   payment's own time can influence its features.
3. *Write once:* every change, plus "the last event applied", goes back in one transaction.
   After a crash the processor starts after that event, so nothing is counted twice.

All arithmetic is done here in Python and stored exactly (floats as their shortest exact text).
Redis is never asked to add up numbers itself: its own decimal arithmetic would round
differently from the offline code and break the live-vs-offline match.

**Keys** (account numbers are the run's neutral ids):
- `p:<payer>` hash: `t` recent payments [[ts, dollars], ...] (last 24 h), `n` scored payments,
  `s` sum of log amounts, `d` time of the latest login from a never-seen device.
- `q:<payer>` hash, per payee: `c:<payee>` "count|last log amount", `a:<payee>` when the payee was
  added, `s:<payee>` set up before the run.
- `yp:<payee>` set: everyone who has paid this payee (non-card rails).
- `yt:<payee>` sorted set: payments into this payee (score = time), trimmed to 7 days.
- `rp` hash: payee -> time of the first report naming it.
- `dv:<account>` set: devices seen.
- `od` hash: the bank's own accounts -> day opened. `meta` hash: run, start date, last event.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from features.definitions import (
    ADDED_CAP,
    DAY,
    HOUR,
    LOGIN_WINDOW,
    NEW_PAYEE_WINDOW,
    NON_CARD_RAILS,
    PAYEE_WINDOW,
    SCORED_RAILS,
)
from scamsim.events import EventType
from streaming.events import Event

PAY, LOGIN, NEW_PAYEE, REPORT = (
    int(EventType.PAYMENT),
    int(EventType.LOGIN),
    int(EventType.NEW_PAYEE),
    int(EventType.REPORT),
)
_SCORED = frozenset(SCORED_RAILS)
_NON_CARD = frozenset(NON_CARD_RAILS)
META = "meta"
OPENED = "od"
REPORTED = "rp"
CHUNK = 5_000  # fields per command when loading the reference data


def _payer(a: int) -> str:
    return f"p:{a}"


def _pairs(a: int) -> str:
    return f"q:{a}"


def _payee_payers(b: int) -> str:
    return f"yp:{b}"


def _payee_times(b: int) -> str:
    return f"yt:{b}"


def _devices(a: int) -> str:
    return f"dv:{a}"


def _num(x: float) -> str:
    return repr(float(x))


def _int(v: Any) -> int | None:
    return None if v is None else int(v)


def is_scored(e: Event, opened: dict[int, int]) -> bool:
    """A payment the model scores: by one of the bank's own accounts, on a non-card rail."""
    return e.event_type == PAY and e.rail in _SCORED and e.account in opened


# --- loading the bank's reference data -----------------------------------------------------------


def load_reference(
    r: Any,
    opened: dict[int, int],
    preset: Iterable[tuple[int, int]],
    run: str,
    start: date,
) -> None:
    """Put the bank's own records into an empty Redis database: its accounts (day opened) and the
    payees its customers had set up before the run."""
    if r.exists(META):
        raise RuntimeError("this Redis database already holds a run; use another --db")
    items = list(opened.items())
    for i in range(0, len(items), CHUNK):
        r.hset(OPENED, mapping=dict(items[i : i + CHUNK]))
    by_payer: dict[int, list[int]] = defaultdict(list)
    for a, b in preset:
        by_payer[a].append(b)
    pipe = r.pipeline(transaction=False)
    for n, (a, payees) in enumerate(by_payer.items(), 1):
        pipe.hset(_pairs(a), mapping={f"s:{b}": 1 for b in payees})
        if n % CHUNK == 0:
            pipe.execute()
    pipe.execute()
    r.hset(META, mapping={"run": run, "start": start.isoformat(), "offset": -1, "events": 0})


@dataclass(frozen=True)
class Reference:
    """What the processor and the service keep in their own memory: the accounts table never
    changes during a run, so it is read once at start."""

    run: str
    start: date
    opened: dict[int, int]

    @staticmethod
    def read(r: Any) -> Reference:
        meta = r.hgetall(META)
        if not meta:
            raise RuntimeError("no run loaded in this Redis database (run streaming.setup)")
        opened = {int(k): int(v) for k, v in r.hgetall(OPENED).items()}
        return Reference(_s(meta[b"run"]), date.fromisoformat(_s(meta[b"start"])), opened)


def _s(v: bytes | str) -> str:
    return v.decode() if isinstance(v, bytes) else v


# --- one batch ------------------------------------------------------------------------------------


@dataclass
class _Payer:
    times: list[list[float]] = field(default_factory=list)  # [ts, dollars], oldest first
    n: int = 0
    sum_log: float = 0.0
    new_device_at: int | None = None


@dataclass
class _Pair:
    count: int = 0
    last_log: float | None = None
    added: int | None = None
    preset: bool = False


class Batch:
    """The part of the Redis memory that a run of events needs, read in one round trip, changed in
    Python, and written back in one transaction (`write`)."""

    def __init__(self, r: Any, ref: Reference, events: Sequence[Event]) -> None:
        self.r, self.ref = r, ref
        self.start_weekday = ref.start.weekday()
        self.events = events
        opened = ref.opened
        scored = [e for e in events if is_scored(e, opened)]
        payers = {e.account for e in scored} | {
            e.account for e in events if e.event_type == LOGIN and e.device >= 0
        }
        pairs = {(e.account, e.counterparty) for e in scored}
        payees = {e.counterparty for e in scored}
        joins = {
            (e.counterparty, e.account)
            for e in events
            if e.event_type == PAY and e.rail in _NON_CARD
        }
        logins = {(e.account, e.device) for e in events if e.event_type == LOGIN and e.device >= 0}
        # ... one round trip for all of it.
        pipe = r.pipeline(transaction=False)
        payer_list, pair_list, payee_list = sorted(payers), sorted(pairs), sorted(payees)
        join_list, login_list = sorted(joins), sorted(logins)
        for a in payer_list:
            pipe.hmget(_payer(a), "t", "n", "s", "d")
        for a, b in pair_list:
            pipe.hmget(_pairs(a), f"c:{b}", f"a:{b}", f"s:{b}")
        for b in payee_list:
            pipe.scard(_payee_payers(b))
            pipe.hget(REPORTED, b)
        for e in scored:
            pipe.zcount(_payee_times(e.counterparty), e.ts - PAYEE_WINDOW, "+inf")
        for b, a in join_list:
            pipe.sismember(_payee_payers(b), a)
        for a, d in login_list:
            pipe.sismember(_devices(a), d)
        got = iter(pipe.execute())
        self.payer: dict[int, _Payer] = {}
        for a in payer_list:
            t, n, s, d = next(got)
            self.payer[a] = _Payer(
                json.loads(t) if t else [],
                int(n) if n else 0,
                float(s) if s else 0.0,
                _int(d),
            )
        self.pair: dict[tuple[int, int], _Pair] = {}
        for key in pair_list:
            c, added, preset = next(got)
            count, last = (0, None)
            if c:
                cs, ls = _s(c).split("|")
                count, last = int(cs), float(ls)
            self.pair[key] = _Pair(count, last, _int(added), bool(preset))
        self.payers_count: dict[int, int] = {}
        self.reported: dict[int, int | None] = {}
        for b in payee_list:
            self.payers_count[b] = int(next(got))
            self.reported[b] = _int(next(got))
        self.recent_in_redis = {e.event_id: int(next(got)) for e in scored}
        known_join = {key: bool(next(got)) for key in join_list}
        known_device = {key: bool(next(got)) for key in login_list}
        # What this batch changes (written back by `write`).
        self._joined: set[tuple[int, int]] = {k for k, v in known_join.items() if v}
        self._new_joins: list[tuple[int, int]] = []
        self._seen_device: set[tuple[int, int]] = {k for k, v in known_device.items() if v}
        self._new_devices: list[tuple[int, int]] = []
        self._new_times: dict[int, list[tuple[int, int]]] = defaultdict(list)  # payee -> (id, ts)
        self._added: dict[tuple[int, int], int] = {}
        self._reports: dict[int, int] = {}
        self._dirty_payers: set[int] = set()
        self._dirty_pairs: set[tuple[int, int]] = set()
        self._login_only: dict[int, int] = {}

    # --- reading -------------------------------------------------------------------------------

    def row(self, e: Event) -> list[float]:
        """The 21 computed features of a scored payment, as the memory stood just before it
        (the same arithmetic as features.online.OnlineFeatures._row)."""
        ts, payer, payee, cents, rail = e.ts, e.account, e.counterparty, e.amount_cents, e.rail
        p = self.payer[payer]
        while p.times and p.times[0][0] < ts - DAY:
            p.times.pop(0)
        count_1h = sum(1 for t, _ in p.times if t >= ts - HOUR)
        dollars_24h = sum(d for _, d in p.times)
        pr = self.pair[(payer, payee)]
        log_amount = math.log(cents / 100)
        prior = pr.count
        added = self._added.get((payer, payee), pr.added)
        if added is None:
            since = float(ADDED_CAP) if pr.preset else -1.0
        else:
            since = float(min(ts - added, ADDED_CAP))
        in_batch = sum(1 for _, t in self._new_times.get(payee, ()) if t >= ts - PAYEE_WINDOW)
        recent = self.recent_in_redis.get(e.event_id, 0) + in_batch
        payee_opened = self.ref.opened.get(payee)
        reported = self.reported.get(payee)
        new_dev = p.new_device_at
        day = ts // DAY
        payer_opened = self.ref.opened.get(payer, day)
        return [
            log_amount,
            float(rail),
            float((ts % DAY) // HOUR),
            float((self.start_weekday + day) % 7 >= 5),
            float(added is not None and ts - added <= NEW_PAYEE_WINDOW),
            since,
            float(prior == 0),
            float(prior),
            log_amount - pr.last_log if pr.last_log is not None else 0.0,
            log_amount - p.sum_log / p.n if p.n else 0.0,
            float(p.n),
            float(count_1h),
            float(len(p.times)),
            math.log1p(dollars_24h),
            float(day - payer_opened),
            float(payee_opened is not None),
            float(day - payee_opened) if payee_opened is not None else -1.0,
            float(self.payers_count.get(payee, 0)),
            float(recent),
            float(reported is not None and reported < ts),
            float(new_dev is not None and ts - new_dev <= LOGIN_WINDOW),
        ]

    # --- remembering ---------------------------------------------------------------------------

    def remember(self, e: Event) -> None:
        """Add one event to the memory (the same rules as OnlineFeatures._remember)."""
        kind, a, b = e.event_type, e.account, e.counterparty
        if kind == PAY and e.rail in _NON_CARD:
            if (b, a) not in self._joined:
                self._joined.add((b, a))
                self._new_joins.append((b, a))
                if b in self.payers_count:
                    self.payers_count[b] += 1
            self._new_times[b].append((e.event_id, e.ts))
            if e.rail in _SCORED and a in self.ref.opened:
                p = self.payer[a]
                dollars = e.amount_cents / 100
                p.times.append([e.ts, dollars])
                p.n += 1
                p.sum_log += math.log(dollars)
                pr = self.pair[(a, b)]
                pr.count += 1
                pr.last_log = math.log(dollars)
                self._dirty_payers.add(a)
                self._dirty_pairs.add((a, b))
        elif kind == NEW_PAYEE:
            self._added[(a, b)] = e.ts
        elif kind == REPORT:
            if b in self.reported and self.reported[b] is None:
                self.reported[b] = e.ts
            self._reports.setdefault(b, e.ts)
        elif kind == LOGIN and e.device >= 0 and (a, e.device) not in self._seen_device:
            self._seen_device.add((a, e.device))
            self._new_devices.append((a, e.device))
            self.payer[a].new_device_at = e.ts
            self._login_only[a] = e.ts

    def run(self) -> list[tuple[Event, list[float]]]:
        """Handle the batch in time order; return each scored payment with its features. Every
        payment at one second is scored before any of them is remembered."""
        out: list[tuple[Event, list[float]]] = []
        events, opened = self.events, self.ref.opened
        n, i = len(events), 0
        while i < n:
            j = i
            while j < n and events[j].ts == events[i].ts:
                j += 1
            for k in range(i, j):
                e = events[k]
                if is_scored(e, opened):
                    out.append((e, self.row(e)))
            for k in range(i, j):
                self.remember(events[k])
            i = j
        return out

    # --- writing back ---------------------------------------------------------------------------

    def write(self, offset: int, events_done: int) -> None:
        """Every change and the last applied Kafka offset, in one transaction."""
        pipe = self.r.pipeline(transaction=True)
        self._write_changes(pipe)
        pipe.hset(META, mapping={"offset": offset})
        pipe.hincrby(META, "events", events_done)
        pipe.execute()

    def _write_changes(self, pipe: Any) -> None:
        for a in self._dirty_payers | set(self._login_only):
            p = self.payer[a]
            fields: dict[str, Any] = {}
            if a in self._dirty_payers:
                fields = {"t": json.dumps(p.times), "n": p.n, "s": _num(p.sum_log)}
            if p.new_device_at is not None:
                fields["d"] = p.new_device_at
            pipe.hset(_payer(a), mapping=fields)
        for a, b in self._dirty_pairs:
            pr = self.pair[(a, b)]
            assert pr.last_log is not None  # noqa: S101 - set when the pair became dirty
            pipe.hset(_pairs(a), f"c:{b}", f"{pr.count}|{_num(pr.last_log)}")
        for (a, b), ts in self._added.items():
            pipe.hset(_pairs(a), f"a:{b}", ts)
        joins: dict[int, list[int]] = defaultdict(list)
        for b, a in self._new_joins:
            joins[b].append(a)
        for b, members in joins.items():
            pipe.sadd(_payee_payers(b), *members)
        newest = max((e.ts for e in self.events), default=0)
        for b, times in self._new_times.items():
            key = _payee_times(b)
            pipe.zadd(key, {str(i): t for i, t in times})
            # Nothing older than 7 days before the newest event can count again.
            pipe.zremrangebyscore(key, "-inf", f"({newest - PAYEE_WINDOW}")
        for b, ts in self._reports.items():
            pipe.hsetnx(REPORTED, b, ts)
        devices: dict[int, list[int]] = defaultdict(list)
        for a, d in self._new_devices:
            devices[a].append(d)
        for a, ds in devices.items():
            pipe.sadd(_devices(a), *ds)


def features_now(r: Any, ref: Reference, payment: Event) -> list[float]:
    """The scoring service's view: one payment's features from the memory as it stands now."""
    if not is_scored(payment, ref.opened):
        raise ValueError("not a scored payment: the payer must bank here and the rail be non-card")
    return Batch(r, ref, [payment]).row(payment)
