"""Phase 5 step 2: daily mule features for the bank's own accounts, with no look into the future.

    uv run python -m models.mule.features --run data/sim/full-seed20261129-24m

How it works, in plain words. The builder reads the bank's events one day at a time, in order.
Before it reads day d, it writes the features for day d: everything it knows from days before d.
So a feature for day d can never use an event from day d or later, by construction. Known mules
work the same way: only accounts the bank had learned were mules by the end of day d-1 count
(`known_ts < start of day d`). The simulator's truth is never read here: only the `bank/` tree.

Which accounts get a row on day d (the "candidates"): the bank's own open accounts that received
money from someone new (a sender who had never paid them before) in the last 7 days, and that the
bank does not already know are mules (those are frozen already). Everyone else is not reviewed.

Windows: 7 and 30 days back. The first `WARM_UP_DAYS` (90) days only build history: the simulator
starts with no past, so at first every sender looks "new". Rows start on day 90.

What each feature means is in `FEATURES`. No age band (a giveaway in the simulator, see the step 1
report). The day an account closes is used only from that day on (closed accounts are dropped).

Busy counterparties (more than `HUB_DEGREE` links in 30 days, like big billers or employers) are
left out of the network features: they link almost everyone, so "two steps from a known mule"
through them would mean nothing.
"""

from __future__ import annotations

import argparse
import json
import random
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import igraph as ig
import numpy as np
import numpy.typing as npt
import pyarrow as pa
import pyarrow.parquet as pq
import scipy.sparse as sp

from scamsim.events import EventType, Rail

DAY = 86_400
HOUR = 3_600
WARM_UP_DAYS = 90
SHORT, LONG = 7, 30  # days
HUB_DEGREE = 50
COMMUNITY_EVERY = 7  # days: communities are found once a week, on the past 30 days
YOUNG_DAYS = 90
COMMUNITY_SEED = 20261222
CARD_RAILS = (int(Rail.CARD), int(Rail.CREDIT_CARD))
TS_BITS = 27  # seconds since the start fit in 27 bits for over four years

Ints = npt.NDArray[np.int64]
Floats = npt.NDArray[np.float64]

FEATURES: dict[str, str] = {
    "age_days": "days since the account was opened",
    "is_business": "1 for a business account",
    "in_n_7": "payments received, last 7 days",
    "in_senders_7": "different people who paid in, last 7 days",
    "new_senders_7": "people paying in for the first time, last 7 days",
    "in_usd_7": "dollars received, last 7 days",
    "new_sender_usd_7": "dollars from first-time senders, last 7 days",
    "outside_in_share_7": "share of dollars received from other banks' customers, last 7 days",
    "in_n_30": "payments received, last 30 days",
    "in_senders_30": "different people who paid in, last 30 days",
    "in_usd_30": "dollars received, last 30 days",
    "out_usd_7": "dollars sent out (not card spending), last 7 days",
    "out_payees_7": "different payees sent to (not card), last 7 days",
    "out_outside_share_7": "share of dollars sent to other banks, last 7 days",
    "out_in_ratio_7": "dollars out / dollars in, last 7 days",
    "fwd_24h_share_7": "share of money in that was followed by money out within 24 hours",
    "fwd_6h_share_7": "the same within 6 hours",
    "card_n_30": "card payments (everyday spending), last 30 days",
    "logins_30": "times seen in the app (logins and app payments), last 30 days",
    "devices_30": "different devices used, last 30 days",
    "device_share_max_30": "most other accounts seen on one of its devices, last 30 days",
    "ip_share_max_30": "most other accounts seen on one of its internet addresses, last 30 days",
    "phone_share": "other accounts registered to the same phone",
    "km_phone": "known mules registered to the same phone",
    "km_device_30": "known mules seen on one of its devices, last 30 days",
    "km_ip_30": "known mules seen on one of its internet addresses, last 30 days",
    "km_1hop_30": "known mules it paid or was paid by, last 30 days",
    "km_1hop_usd_30": "dollars to or from known mules, last 30 days",
    "km_2hop_30": "two-step payment paths to known mules (busy hubs left out), last 30 days",
    "degree_30": "different payment counterparties (busy hubs left out), last 30 days",
    "comm_size": "size of its payment community (found weekly on the last 30 days)",
    "comm_known_share": "share of its community's bank accounts that are known mules",
    "comm_young_share": "share of its community's bank accounts opened in the last 90 days",
}
COLUMNS = ("day", "account", *FEATURES)


def _read(path: Path) -> dict[str, np.ndarray]:
    return {k: np.asarray(v) for k, v in pq.read_table(path).to_pydict().items()}


@dataclass
class Accounts:
    """The bank's own accounts (bank/accounts), with a dense row number for each."""

    account: Ints  # sorted pseudonyms
    is_business: Ints
    opened_day: Ints
    closed_day: Ints  # -1 = still open
    phone: Ints

    @staticmethod
    def load(path: Path) -> Accounts:
        t = _read(path)
        order = np.argsort(t["account"])
        return Accounts(
            account=t["account"][order].astype(np.int64),
            is_business=(t["kind"][order] == "business").astype(np.int64),
            opened_day=t["opened_day"][order].astype(np.int64),
            closed_day=t["closed_day"][order].astype(np.int64),
            phone=t["phone"][order].astype(np.int64),
        )

    def __len__(self) -> int:
        return len(self.account)

    def index(self, ids: Ints) -> Ints:
        """Row number of each id, or -1 if it is not one of the bank's own accounts."""
        pos = np.searchsorted(self.account, ids)
        pos = np.minimum(pos, len(self.account) - 1)
        return np.where(self.account[pos] == ids, pos, -1).astype(np.int64)

    def open_on(self, day: int) -> npt.NDArray[np.bool_]:
        """Open at the start of `day`, as the bank knows then (a closing is known from its day)."""
        closed = (self.closed_day >= 0) & (self.closed_day <= day)
        return (self.opened_day < day) & ~closed


@dataclass
class KnownMules:
    """The bank's known-mule list (bank/known_mules): who, and when the bank learned."""

    index: Ints  # account row numbers (only the bank's own accounts)
    known_ts: Ints

    @staticmethod
    def load(path: Path, accounts: Accounts) -> KnownMules:
        t = _read(path)
        idx = accounts.index(t["account"].astype(np.int64))
        keep = idx >= 0
        return KnownMules(idx[keep], t["known_ts"].astype(np.int64)[keep])

    def as_of(self, day: int, n: int) -> npt.NDArray[np.bool_]:
        """Who was known by the end of day-1. Nothing learned on day `day` or later."""
        known = np.zeros(n, dtype=bool)
        known[self.index[self.known_ts < day * DAY]] = True
        return known


@dataclass
class Day:
    """One day's events, cut down to what the features need."""

    day: int
    # payments into the bank's own accounts
    in_to: Ints
    in_from: Ints  # raw id of the payer
    in_from_ours: npt.NDArray[np.bool_]
    in_ts: Ints
    in_cents: Ints
    in_new: npt.NDArray[np.bool_]  # first payment ever from this payer to this account
    # payments out of the bank's own accounts, not card spending
    out_from: Ints
    out_to: Ints
    out_to_ours: npt.NDArray[np.bool_]
    out_ts: Ints
    out_cents: Ints
    card_n: Ints  # card payments per account (length = number of accounts)
    # devices and addresses seen per account (logins and payments)
    seen_acc: Ints
    seen_device: Ints
    seen_ip: Ints


def _pair_keys(a: Ints, b: Ints) -> npt.NDArray[np.uint64]:
    """One 64-bit key per (payer, payee) pair; collisions are vanishingly rare."""
    x = a.astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15)
    return x ^ b.astype(np.uint64)


@dataclass
class FeatureBuilder:
    """Reads days in order; `features(d)` uses only what was read before day d."""

    accounts: Accounts
    known: KnownMules
    days: deque[Day] = field(default_factory=lambda: deque(maxlen=LONG))
    seen_pairs: npt.NDArray[np.uint64] = field(default_factory=lambda: np.empty(0, dtype=np.uint64))
    community: dict[int, int] = field(default_factory=dict)  # account row -> community id
    community_day: int = -1
    next_day: int = 0
    last: dict[str, Any] = field(default_factory=dict)  # day d's full working, for `snapshot`

    # ---- reading one day ------------------------------------------------------------------
    def add_day(self, day: int, events: pa.Table) -> None:
        if day != self.next_day:
            raise ValueError(f"days must come in order: expected {self.next_day}, got {day}")
        if events.num_rows and int(np.min(events["ts"].to_numpy())) < day * DAY:
            raise ValueError(f"day {day} has events from before it")
        self.next_day = day + 1
        et = events["event_type"].to_numpy()
        acc = events["account"].to_numpy().astype(np.int64)
        cp = events["counterparty"].to_numpy().astype(np.int64)
        ts = events["ts"].to_numpy().astype(np.int64)
        cents = events["amount_cents"].to_numpy().astype(np.int64)
        rail = events["rail"].to_numpy().astype(np.int64)
        device = events["device"].to_numpy().astype(np.int64)
        ip = events["ip"].to_numpy().astype(np.int64)
        ia, ic = self.accounts.index(acc), self.accounts.index(cp)
        pay = et == int(EventType.PAYMENT)

        inb = pay & (ic >= 0) & (ia != ic)
        keys = _pair_keys(acc[inb], cp[inb])
        new = ~np.isin(keys, self.seen_pairs)
        self.seen_pairs = np.union1d(self.seen_pairs, keys)

        card = pay & (ia >= 0) & np.isin(rail, CARD_RAILS)
        out = pay & (ia >= 0) & ~np.isin(rail, CARD_RAILS) & (ia != ic)
        seen = (ia >= 0) & ((device >= 0) | (ip >= 0))
        self.days.append(
            Day(
                day=day,
                in_to=ic[inb],
                in_from=acc[inb],
                in_from_ours=ia[inb] >= 0,
                in_ts=ts[inb],
                in_cents=cents[inb],
                in_new=new,
                out_from=ia[out],
                out_to=cp[out],
                out_to_ours=ic[out] >= 0,
                out_ts=ts[out],
                out_cents=cents[out],
                card_n=np.bincount(ia[card], minlength=len(self.accounts)).astype(np.int64),
                seen_acc=ia[seen],
                seen_device=device[seen],
                seen_ip=ip[seen],
            )
        )

    # ---- features for day d ---------------------------------------------------------------
    def _window(self, d: int, back: int) -> list[Day]:
        return [x for x in self.days if d - back <= x.day < d]

    def features(self, d: int) -> dict[str, np.ndarray]:
        """One row per candidate account for day d, from days before d only."""
        if d != self.next_day:
            raise ValueError(f"features for day {d} must come right after reading day {d - 1}")
        n = len(self.accounts)
        known = self.known.as_of(d, n)
        short, long_ = self._window(d, SHORT), self._window(d, LONG)
        cat = _Concat(short)
        cat30 = _Concat(long_)

        new_senders = _distinct_count(cat.in_to[cat.in_new], cat.in_from[cat.in_new], n)
        cand = (new_senders > 0) & self.accounts.open_on(d) & ~known
        rows = np.flatnonzero(cand)
        f: dict[str, np.ndarray] = {}
        f["age_days"] = (d - self.accounts.opened_day).astype(np.float64)
        f["is_business"] = self.accounts.is_business.astype(np.float64)
        f["in_n_7"] = np.bincount(cat.in_to, minlength=n).astype(np.float64)
        f["in_senders_7"] = _distinct_count(cat.in_to, cat.in_from, n)
        f["new_senders_7"] = new_senders
        in_usd = _sum(cat.in_to, cat.in_cents, n) / 100
        f["in_usd_7"] = in_usd
        f["new_sender_usd_7"] = _sum(cat.in_to[cat.in_new], cat.in_cents[cat.in_new], n) / 100
        outside_in = _sum(cat.in_to[~cat.in_from_ours], cat.in_cents[~cat.in_from_ours], n) / 100
        f["outside_in_share_7"] = _share(outside_in, in_usd)
        f["in_n_30"] = np.bincount(cat30.in_to, minlength=n).astype(np.float64)
        f["in_senders_30"] = _distinct_count(cat30.in_to, cat30.in_from, n)
        f["in_usd_30"] = _sum(cat30.in_to, cat30.in_cents, n) / 100
        out_usd = _sum(cat.out_from, cat.out_cents, n) / 100
        f["out_usd_7"] = out_usd
        f["out_payees_7"] = _distinct_count(cat.out_from, cat.out_to, n)
        out_outside = _sum(cat.out_from[~cat.out_to_ours], cat.out_cents[~cat.out_to_ours], n)
        f["out_outside_share_7"] = _share(out_outside / 100, out_usd)
        f["out_in_ratio_7"] = _share(out_usd, in_usd)
        for hours in (24, 6):
            fwd = _forwarded_within(cat, hours * HOUR, d, n)
            f[f"fwd_{hours}h_share_7"] = np.minimum(_share(fwd / 100, in_usd), 1.0)
        f["card_n_30"] = (
            np.sum([x.card_n for x in long_], axis=0).astype(np.float64)
            if long_
            else np.zeros(n, dtype=np.float64)
        )
        self._identity_features(f, cat30, known, d, n)
        self._network_features(f, cat30, known, d, n)
        self.last.update(day=d, f=f, cat=cat30, cand=cand)
        out: dict[str, np.ndarray] = {
            "day": np.full(len(rows), d, dtype=np.int64),
            "account": self.accounts.account[rows],
        }
        for name in FEATURES:
            out[name] = f[name][rows].astype(np.float32)
        return out

    def _identity_features(
        self,
        f: dict[str, np.ndarray],
        cat: _Concat,
        known: npt.NDArray[np.bool_],
        d: int,
        n: int,
    ) -> None:
        f["logins_30"] = np.bincount(cat.login_acc, minlength=n).astype(np.float64)
        f["devices_30"] = _distinct_count(
            cat.seen_acc[cat.seen_device >= 0], cat.seen_device[cat.seen_device >= 0], n
        )
        for name, ident in (("device", cat.seen_device), ("ip", cat.seen_ip)):
            ok = ident >= 0
            share, km = _shared(cat.seen_acc[ok], ident[ok], known, n)
            f[f"{name}_share_max_30"] = share
            f[f"km_{name}_30"] = km
        phone = self.accounts.phone
        has = (phone >= 0) & (self.accounts.opened_day < d)  # no account opened later
        share, km = _shared(np.flatnonzero(has), phone[has], known, n)
        f["phone_share"] = share  # most other accounts on its one phone = how many share it
        f["km_phone"] = km

    def _network_features(
        self,
        f: dict[str, np.ndarray],
        cat: _Concat,
        known: npt.NDArray[np.bool_],
        d: int,
        n: int,
    ) -> None:
        # Payment links of the last 30 days: our account <-> anyone (raw ids for outsiders).
        a = np.concatenate([cat.in_to, cat.out_from])
        other = np.concatenate([cat.in_from, cat.out_to])
        cents = np.concatenate([cat.in_cents, cat.out_cents])
        other_idx = self.accounts.index(other)
        # Nodes: our accounts are 0..n-1; outsiders get numbers from n up.
        outsiders, inv = np.unique(other[other_idx < 0], return_inverse=True)
        b = other_idx.copy()
        b[other_idx < 0] = n + inv
        size = n + len(outsiders)
        g = sp.coo_matrix((np.ones(len(a)), (a, b)), shape=(size, size)).tocsr()
        g = ((g + g.T) > 0).astype(np.float64)
        g = (g - sp.diags(g.diagonal())).tocsr()  # no links to itself
        g.eliminate_zeros()
        degree = np.asarray(g.sum(axis=1)).ravel()
        hub = degree > HUB_DEGREE
        self.last.update(b=b, hub=hub, outsiders=outsiders)
        k = np.zeros(size)
        k[:n] = known
        f["km_1hop_30"] = np.asarray(g @ k).ravel()[:n]
        km_cents = np.where(np.concatenate([known, np.zeros(len(outsiders), bool)])[b], cents, 0)
        f["km_1hop_usd_30"] = np.bincount(a, weights=km_cents, minlength=n)[:n] / 100
        not_hub = sp.diags((~hub).astype(np.float64))
        two = g @ (not_hub @ (g @ k))  # paths through ordinary (non-hub) middle nodes
        f["km_2hop_30"] = np.asarray(two).ravel()[:n]
        f["degree_30"] = np.asarray(g @ (~hub).astype(np.float64)).ravel()[:n]
        # Communities: refreshed once a week from the last 30 days (before the refresh day).
        if self.community_day < 0 or d - self.community_day >= COMMUNITY_EVERY:
            self.community = _communities(
                g, hub, n, np.concatenate([self.accounts.account, outsiders])
            )
            self.community_day = d
        comm = np.full(n, -1, dtype=np.int64)
        if self.community:
            rows = np.fromiter(self.community.keys(), dtype=np.int64)
            comm[rows] = np.fromiter(self.community.values(), dtype=np.int64)
        has = comm >= 0
        m = int(comm.max()) + 1 if has.any() else 1
        members = np.bincount(comm[has], minlength=m).astype(np.float64)
        km = np.bincount(comm[has], weights=known[has], minlength=m)
        young = (d - self.accounts.opened_day) < YOUNG_DAYS
        yg = np.bincount(comm[has], weights=young[has], minlength=m)
        f["comm_size"] = np.where(has, members[np.maximum(comm, 0)], 0.0)
        f["comm_known_share"] = np.where(has, _share(km, members)[np.maximum(comm, 0)], 0.0)
        f["comm_young_share"] = np.where(has, _share(yg, members)[np.maximum(comm, 0)], 0.0)

    # ---- the weekly graph snapshot for GraphSAGE ----------------------------------------------
    def snapshot(self) -> dict[str, np.ndarray]:
        """The 30-day payment network as it stood at the start of the last `features` day:
        every link between nodes that are not busy hubs, with how many payments, how many
        dollars, the link's age in days (since its first payment in the 30 days, so at most 30),
        whether it was a brand-new link (first payment ever, money in), and which way money went.
        Nodes are the bank's own accounts (with all their features that day) and outsiders (no
        features, only a flag). Only what `features(d)` already used: nothing from day d on."""
        w = self.last
        d, f, cat, cand = w["day"], w["f"], w["cat"], w["cand"]
        b, hub, outsiders = w["b"], w["hub"], w["outsiders"]
        n = len(self.accounts)
        a = np.concatenate([cat.in_to, cat.out_from])
        inbound = np.concatenate([np.ones(len(cat.in_to), bool), np.zeros(len(cat.out_from), bool)])
        ts = np.concatenate([cat.in_ts, cat.out_ts])
        cents = np.concatenate([cat.in_cents, cat.out_cents]).astype(np.float64)
        new = np.concatenate([cat.in_new, np.zeros(len(cat.out_from), bool)])
        keep = ~hub[a] & ~hub[b] & (a != b)
        a, b, inbound, ts, cents, new = (
            a[keep],
            b[keep],
            inbound[keep],
            ts[keep],
            cents[keep],
            new[keep],
        )
        _, first, inv = np.unique(
            _pair_keys(a, b * 2 + inbound), return_index=True, return_inverse=True
        )
        count = np.bincount(inv).astype(np.float64)
        usd = np.bincount(inv, weights=cents) / 100
        first_ts = np.full(len(first), np.iinfo(np.int64).max, dtype=np.int64)
        np.minimum.at(first_ts, inv, ts)
        new_any = np.bincount(inv, weights=new.astype(np.float64)) > 0
        ea, eb, ein = a[first], b[first], inbound[first]
        nodes = np.unique(np.concatenate([ea, eb, np.flatnonzero(cand)]))
        ours = nodes < n
        x = np.zeros((len(nodes), len(FEATURES)), dtype=np.float32)
        for j, name in enumerate(FEATURES):
            x[ours, j] = f[name][nodes[ours]]
        raw = np.concatenate([self.accounts.account, outsiders])[nodes]
        age = np.minimum(d - first_ts // DAY, LONG).astype(np.float32)
        edge = np.column_stack([np.log1p(count), np.log1p(usd), age / LONG, new_any, ein])
        return {
            "day": np.array([d], dtype=np.int64),
            "node_account": raw.astype(np.int64),
            "node_ours": ours,
            "x": x,
            "src": np.searchsorted(nodes, ea).astype(np.int32),
            "dst": np.searchsorted(nodes, eb).astype(np.int32),
            "edge": edge.astype(np.float32),
        }


def is_snapshot_day(d: int, first_day: int) -> bool:
    """Snapshots are taken once a week, on the days communities are refreshed."""
    return d >= first_day and (d - first_day) % COMMUNITY_EVERY == 0


def write_snapshot(builder: FeatureBuilder, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    snap = builder.snapshot()
    np.savez_compressed(folder / f"day={int(snap['day'][0]):04d}.npz", **snap)  # type: ignore[arg-type]


class _Concat:
    """The window's days stuck together."""

    def __init__(self, days: list[Day]) -> None:
        def cat(name: str, dtype: Any) -> np.ndarray:
            parts = [getattr(x, name) for x in days]
            return np.concatenate(parts) if parts else np.empty(0, dtype=dtype)

        self.in_to = cat("in_to", np.int64)
        self.in_from = cat("in_from", np.int64)
        self.in_from_ours = cat("in_from_ours", bool)
        self.in_ts = cat("in_ts", np.int64)
        self.in_cents = cat("in_cents", np.int64)
        self.in_new = cat("in_new", bool)
        self.out_from = cat("out_from", np.int64)
        self.out_to = cat("out_to", np.int64)
        self.out_to_ours = cat("out_to_ours", bool)
        self.out_ts = cat("out_ts", np.int64)
        self.out_cents = cat("out_cents", np.int64)
        self.seen_acc = cat("seen_acc", np.int64)
        self.seen_device = cat("seen_device", np.int64)
        self.seen_ip = cat("seen_ip", np.int64)
        self.login_acc = self.seen_acc  # every sighting is a login or a payment in the app


def _sum(idx: Ints, values: npt.NDArray[Any], n: int) -> Floats:
    return np.bincount(idx, weights=values.astype(np.float64), minlength=n)[:n]


def _share(part: Floats, whole: Floats) -> Floats:
    return np.divide(part, whole, out=np.zeros_like(part, dtype=np.float64), where=whole > 0)


def _first_of_each_pair(a: Ints, b: Ints) -> Ints:
    """Row numbers of the first occurrence of each different (a, b) pair. One 64-bit key per
    pair, sorted once: much faster than sorting pairs of columns on millions of rows."""
    _, first = np.unique(_pair_keys(a, b), return_index=True)
    return np.asarray(first, dtype=np.int64)


def _distinct_count(idx: Ints, other: Ints, n: int) -> Floats:
    """Number of different `other` values per account."""
    if len(idx) == 0:
        return np.zeros(n)
    first = _first_of_each_pair(idx, other)
    return np.bincount(idx[first], minlength=n).astype(np.float64)


def _shared(acc: Ints, ident: Ints, known: npt.NDArray[np.bool_], n: int) -> tuple[Floats, Floats]:
    """For each account: the most other accounts on one of its identifiers (device, address,
    phone), and how many known mules share one of them."""
    share = np.zeros(n)
    km = np.zeros(n)
    if len(acc) == 0:
        return share, km
    first = _first_of_each_pair(acc, ident)
    a, ids = acc[first], ident[first]
    _, inv, counts = np.unique(ids, return_inverse=True, return_counts=True)
    known_on = np.bincount(inv, weights=known[a].astype(np.float64))
    np.maximum.at(share, a, counts[inv] - 1.0)
    np.add.at(km, a, known_on[inv] - known[a])  # known mules other than itself
    return share, km


def _forwarded_within(cat: _Concat, gap: int, d: int, n: int) -> Floats:
    """Cents sent out within `gap` seconds after each payment in (out to day d's start only)."""
    if len(cat.in_to) == 0 or len(cat.out_from) == 0:
        return np.zeros(n)
    shift = np.int64(1) << np.int64(TS_BITS)
    okey = cat.out_from * shift + cat.out_ts
    order = np.argsort(okey)
    okey, ocents = okey[order], cat.out_cents[order]
    cum = np.concatenate([[0], np.cumsum(ocents)])
    end = np.minimum(cat.in_ts + gap, d * DAY - 1)
    lo = np.searchsorted(okey, cat.in_to * shift + cat.in_ts, side="right")
    hi = np.searchsorted(okey, cat.in_to * shift + end, side="right")
    after = np.minimum(cum[hi] - cum[lo], cat.in_cents).astype(np.float64)
    return np.bincount(cat.in_to, weights=after, minlength=n)[:n]


def _communities(g: sp.csr_matrix, hub: npt.NDArray[np.bool_], n: int, raw: Ints) -> dict[int, int]:
    """Communities (Louvain, igraph) of the 30-day payment network without busy hubs.
    Returns community ids for the bank's own accounts that have at least one link.

    The method's result depends on the order it meets the nodes, so nodes are put in order of
    their (pseudonymous) ids: the communities then don't change with how rows are numbered, e.g.
    when accounts opened later are left out of the table (the cut-off test)."""
    keep = ~hub
    sub = g[keep][:, keep].tocoo()
    upper = sub.row < sub.col
    if not upper.any():
        return {}
    kept = np.flatnonzero(keep)
    u, v = kept[sub.row[upper]], kept[sub.col[upper]]
    linked = np.unique(np.concatenate([u, v]))
    linked = linked[np.argsort(raw[linked], kind="stable")]
    pos = np.empty(len(raw), dtype=np.int64)
    pos[linked] = np.arange(len(linked))
    pu, pv = pos[u], pos[v]
    a, b = np.minimum(pu, pv), np.maximum(pu, pv)
    order = np.lexsort((b, a))
    edges = np.stack([a[order], b[order]], axis=1)
    graph = ig.Graph(n=len(linked), edges=edges.tolist())
    # igraph shuffles the nodes with its random generator: fix it, so a run repeats exactly.
    ig.set_random_number_generator(random.Random(COMMUNITY_SEED))  # noqa: S311 - not security
    try:
        membership = np.asarray(graph.community_multilevel().membership, dtype=np.int64)
    finally:
        ig.set_random_number_generator(random)
    ours = linked < n
    return dict(zip(linked[ours].tolist(), membership[ours].tolist(), strict=True))


# ---- running over a whole output folder ------------------------------------------------------
def day_files(run: Path) -> list[Path]:
    return sorted((run / "bank" / "events").rglob("*.parquet"))


EVENT_COLUMNS = [
    "ts",
    "event_type",
    "account",
    "counterparty",
    "amount_cents",
    "rail",
    "device",
    "ip",
]


def build(
    run: Path,
    out: Path,
    *,
    first_day: int = WARM_UP_DAYS,
    last_day: int | None = None,
    log: bool = True,
    snapshots: Path | None = None,
) -> dict[str, Any]:
    """Write one Parquet file per simulated month of candidate rows into `out` (and the weekly
    graph snapshots into `snapshots`, if given)."""
    accounts = Accounts.load(run / "bank" / "accounts.parquet")
    known = KnownMules.load(run / "bank" / "known_mules.parquet", accounts)
    builder = FeatureBuilder(accounts, known)
    files = day_files(run)
    last = len(files) if last_day is None else min(last_day, len(files))
    out.mkdir(parents=True, exist_ok=False)
    pending: list[pa.Table] = []
    month = None
    rows_total = 0
    start = time.time()

    def flush() -> None:
        nonlocal pending
        if pending:
            pq.write_table(pa.concat_tables(pending), out / f"{month}.parquet", compression="zstd")
            pending = []

    for d, path in enumerate(files[:last]):
        if d >= first_day:
            m = path.parent.name
            if m != month:
                flush()
                month = m
            table = pa.table(builder.features(d))
            rows_total += table.num_rows
            pending.append(table)
            if snapshots is not None and is_snapshot_day(d, first_day):
                write_snapshot(builder, snapshots)
        builder.add_day(d, pq.read_table(path, columns=EVENT_COLUMNS))
        if log and d % 30 == 0:
            print(f"day {d}: {rows_total:,} rows, {time.time() - start:.0f} s", flush=True)
    flush()
    summary = {
        "run": run.as_posix(),
        "first_day": first_day,
        "last_day": last,
        "rows": rows_total,
        "seconds": round(time.time() - start, 1),
        "bytes": sum(p.stat().st_size for p in out.glob("*.parquet")),
        "features": FEATURES,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def build_snapshots(
    run: Path, out: Path, *, first_day: int = WARM_UP_DAYS, last_day: int | None = None
) -> int:
    """Only the weekly snapshots (for a run whose features were built before snapshots existed).
    Features are worked out on snapshot days only; they match the full build's, because the
    communities are refreshed on the same days."""
    accounts = Accounts.load(run / "bank" / "accounts.parquet")
    builder = FeatureBuilder(
        accounts, KnownMules.load(run / "bank" / "known_mules.parquet", accounts)
    )
    files = day_files(run)
    last = len(files) if last_day is None else min(last_day, len(files))
    written = 0
    for d, path in enumerate(files[:last]):
        if is_snapshot_day(d, first_day):
            builder.features(d)
            write_snapshot(builder, out)
            written += 1
        builder.add_day(d, pq.read_table(path, columns=EVENT_COLUMNS))
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=Path, default=Path("data/sim/full-seed20261129-24m"))
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--days", type=int, default=None, help="stop early (timing runs)")
    parser.add_argument("--first-day", type=int, default=WARM_UP_DAYS, help="first row day")
    parser.add_argument("--snapshots", action="store_true", help="also write graph snapshots")
    parser.add_argument("--snapshots-only", action="store_true", help="only graph snapshots")
    args = parser.parse_args(argv)
    out = args.out or Path("data/features") / f"mule-{args.run.name}"
    snaps = out.parent / f"{out.name}-snapshots"
    if args.snapshots_only:
        k = build_snapshots(args.run, snaps, first_day=args.first_day, last_day=args.days)
        print(f"{k} snapshots -> {snaps}")
        return 0
    s = build(
        args.run,
        out,
        first_day=args.first_day,
        last_day=args.days,
        snapshots=snaps if args.snapshots else None,
    )
    print(f"{s['rows']:,} rows in {s['seconds']} s, {s['bytes'] / 1e6:.0f} MB -> {out}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
