"""Payee setup records (Phase 2 timing fix, approved by Martins on 11 Dec 2026).

At a real bank a customer sets up a payee before paying it electronically, and payees from years
ago are on file with an old "added" date. Before this fix the simulator only recorded a payee being
added on the new-payee path, so most genuine payments looked as if the payee had never been set up,
while nearly every scam payee had been added minutes before: an unrealistically clean signal.

- **Payees set up before the run** (`preset_pairs`): each customer's usual payees (friends, family,
  local businesses they use; not billers, whose bills are direct debits), their own account at
  another bank, a tenant's landlord, a business's suppliers, staff and the tax office. Only for
  accounts open on day 0. The bank's feature code treats these as "added long ago".
- **First use of a payee not yet set up** (`PayeeBook.ensure`): any other genuine electronic push
  payment gets a NEW_PAYEE event a few minutes before, e.g. paying a local shop by P2P for the first
  time, or a customer who joined during the run paying their usual payees.

Checks and direct debits (ACH to a biller) need no setup record: the payee is written on the check,
or the biller pulls the money.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import numpy.typing as npt

from scamsim.events import EventBatch, EventType, Rail
from scamsim.world import AccountKind, Accounts

Int64Array = npt.NDArray[np.int64]
BITS = 26  # account numbers (their opening order) fit in 26 bits: 67 million accounts
OURS = (AccountKind.CUSTOMER, AccountKind.BUSINESS)
PUSH_RAILS = (Rail.ACH, Rail.WIRE, Rail.P2P, Rail.RTP, Rail.FEDNOW)
FIRST_USE_GAP = (60, 30 * 60)  # seconds: a payee set up on the spot is added minutes before


def needs_setup(
    accounts: Accounts,
    event_type: npt.NDArray[np.int8],
    rail: npt.NDArray[np.int8],
    payee: Int64Array,
) -> npt.NDArray[np.bool_]:
    """Payments that need a payee setup record: electronic pushes, except direct debits."""
    pay = (event_type == EventType.PAYMENT) & np.isin(rail, PUSH_RAILS)
    out = np.zeros(len(pay), dtype=bool)
    rows = np.flatnonzero(pay)
    if len(rows):
        debit = (rail[rows] == Rail.ACH) & (accounts.kind(payee[rows]) == AccountKind.BILLER)
        out[rows] = ~debit
    return out


def pair_keys(accounts: Accounts, payer: Int64Array, payee: Int64Array) -> Int64Array:
    """One int64 per (payer, payee) pair."""
    return (accounts.number(payer) << BITS) + accounts.number(payee)


class PayeeBook:
    """Which (payer, payee) pairs a plug-in's genuine accounts have set up so far."""

    def __init__(self, accounts: Accounts, payer: Int64Array, payee: Int64Array) -> None:
        self.accounts = accounts
        self.known: Int64Array = np.unique(pair_keys(accounts, payer, payee))

    def _seen(self, keys: Int64Array) -> npt.NDArray[np.bool_]:
        if len(self.known) == 0:
            return np.zeros(len(keys), dtype=bool)
        pos = np.minimum(np.searchsorted(self.known, keys), len(self.known) - 1)
        return np.asarray(self.known[pos] == keys, dtype=bool)

    def _remember(self, keys: Int64Array) -> None:
        if len(keys):
            self.known = np.union1d(self.known, keys)

    def ensure(self, batch: EventBatch, day_start: int, rng: np.random.Generator) -> EventBatch:
        """The batch plus a NEW_PAYEE event before the first payment to each payee not yet set
        up. Draws random numbers only when there is something to add."""
        if len(batch) == 0:
            return batch
        acc = self.accounts
        added = np.flatnonzero(batch.event_type == EventType.NEW_PAYEE)
        self._remember(pair_keys(acc, batch.account_id[added], batch.counterparty_id[added]))
        need = needs_setup(acc, batch.event_type, batch.rail, batch.counterparty_id)
        # Only this bank's own customers and businesses: a tenant at another bank paying a landlord
        # here sets up the payee at their own bank, which this bank never sees.
        need &= np.isin(acc.kind(batch.account_id), OURS)
        rows = np.flatnonzero(need)
        if not len(rows):
            return batch
        rows = rows[np.argsort(batch.ts[rows], kind="stable")]
        keys = pair_keys(acc, batch.account_id[rows], batch.counterparty_id[rows])
        uniq, first = np.unique(keys, return_index=True)
        new = ~self._seen(uniq)
        if not new.any():
            return batch
        r = rows[first[new]]  # the earliest payment to each payee not yet set up
        pay_ts = batch.ts[r].copy()
        ts_col = batch.ts.copy()
        at_start = pay_ts <= day_start  # nothing fits before it: move the payment 1 s later
        ts_col[r[at_start]] += 1
        pay_ts[at_start] += 1
        gap = rng.integers(FIRST_USE_GAP[0], FIRST_USE_GAP[1] + 1, size=len(r))
        add_ts = np.maximum(pay_ts - gap, day_start)
        self._remember(uniq[new])
        extra = EventBatch.of(  # claim and session columns default to -1 (none)
            ts=add_ts,
            event_type=np.full(len(r), int(EventType.NEW_PAYEE)),
            account_id=batch.account_id[r],
            counterparty_id=batch.counterparty_id[r],
            amount_cents=np.zeros(len(r)),
            rail=np.full(len(r), -1),
            device=batch.device[r],
            ip=batch.ip[r],
        )
        # Appended, not sorted in: the engine sorts every day's events by time.
        return EventBatch.concat([replace(batch, ts=ts_col), extra])
