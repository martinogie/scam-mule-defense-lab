"""The simulated bank's decisions on outgoing payments (Phase 2 step 6): allow, warn, hold, block.

The bank sees only what a real bank sees: the events themselves (who pays whom, how much, on which
rail, after adding which new payee), its own memory of past events, the reports customers file and
the notices other banks send. It never sees which payments are scams, which accounts are mules, or
how people truly react: that hidden truth lives in scamsim.truth, which this module must not import
(scamsim/tests/test_truth.py checks).

The policy here is a **stand-in**, simple rules so that warnings, holds and blocks exist and people
can react to them. Phase 3-4 replace it with the scam model and the expected-cost policy.

- **Block** a payment to a payee the bank has on its own blocklist (payees named in reports).
- **Hold and call** a first payment to a new payee of $10,000 or more on a fast, final rail.
- **Warn** a first payment to a new payee of $1,000 or more on a fast, final rail.
  "First payment" = the payee was added as a new payee in the last 24 hours.

**Warning arms** (the Phase 4 experiment): each customer is assigned once, by a fixed rule on their
account number, to arm A (generic warning), B (scam-specific warning) or C (scam-specific warning
plus a 30-minute delay). The bank knows each customer's arm; it does not know the effect.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import IntEnum

import numpy as np
import numpy.typing as npt

from scamsim.events import Claim, EventBatch, EventType, Rail
from scamsim.scam_groups import NO_GROUP, predict_group
from scamsim.world import AccountKind, World

Int64Array = npt.NDArray[np.int64]
Int8Array = npt.NDArray[np.int8]
DAY = 86_400
FINAL_RAILS = (int(Rail.WIRE), int(Rail.P2P), int(Rail.RTP), int(Rail.FEDNOW))
WARN_CENTS = 100_000  # $1,000
HOLD_CENTS = 1_000_000  # $10,000
FIRST_PAYMENT_WINDOW = DAY


class Action(IntEnum):
    ALLOW = 0
    WARN = 1
    HOLD = 2  # hold the payment and call the customer
    BLOCK = 3


class Arm(IntEnum):
    GENERIC = 0  # A
    SPECIFIC = 1  # B
    SPECIFIC_DELAY = 2  # C


def arm_of(accounts: Int64Array, seed: int) -> Int8Array:
    """Each customer's warning arm, fixed for the whole run (a hash of seed and account number)."""
    out = np.empty(len(accounts), dtype=np.int8)
    for i, a in enumerate(accounts.tolist()):
        h = hashlib.sha256(f"{seed}:{a}".encode()).digest()
        out[i] = h[0] % 3
    return out


@dataclass
class Decisions:
    """The bank's decisions, one row per payment it didn't simply allow (bank-visible)."""

    ts: list[int] = field(default_factory=list)
    account: list[int] = field(default_factory=list)
    counterparty: list[int] = field(default_factory=list)
    cents: list[int] = field(default_factory=list)
    rail: list[int] = field(default_factory=list)
    action: list[int] = field(default_factory=list)
    arm: list[int] = field(default_factory=list)
    group: list[int] = field(default_factory=list)  # the bank's guess of the scam group
    went_ahead: list[bool] = field(default_factory=list)
    band: list[int] = field(default_factory=list)  # live policy's risk band (-1: stand-in rules)
    score: list[float] = field(default_factory=list)  # live policy's probability (-1: stand-in)

    def __len__(self) -> int:
        return len(self.ts)


class Bank:
    # The stand-in rules decide each plug-in's batch as it comes; see scamsim/live_bank.py.
    live = False

    def __init__(self, world: World, seed: int) -> None:
        self.world = world
        self.seed = seed
        self.new_payees: dict[tuple[int, int], int] = {}  # (payer, payee) -> when added
        self._staged: list[tuple[int, int, int]] = []  # new payees seen this step (committed later)
        self.blocklist: set[int] = set()  # payees named in customers' reports
        self._reported: list[int] = []  # payees reported this step (blocked from the next)
        self.decisions = Decisions()
        self._arms: dict[int, int] = {}
        # Payments to each recent new payee so far (for the scam-group guess). A payee not in the
        # new-payee memory was added long ago, so the customer has very likely paid it before.
        self.paid_to_new: dict[tuple[int, int], int] = {}

    def arm(self, account: int) -> int:
        if account not in self._arms:
            self._arms[account] = int(arm_of(np.array([account]), self.seed)[0])
        return self._arms[account]

    def decide(self, batch: EventBatch) -> tuple[Int8Array, Int8Array, Int8Array]:
        """For each event: the action (ALLOW for everything the bank doesn't look at), the warning
        arm, and the bank's guess of the scam group (scamsim.scam_groups; NO_GROUP if allowed)."""
        n = len(batch)
        action = np.zeros(n, dtype=np.int8)
        arm = np.full(n, -1, dtype=np.int8)
        group = np.full(n, NO_GROUP, dtype=np.int8)
        if n == 0:
            return action, arm, group
        e = batch
        # New payees in this batch count straight away for this batch's own payments.
        local: dict[tuple[int, int], int] = {}
        for k in np.flatnonzero(e.event_type == EventType.NEW_PAYEE):
            key = (int(e.account_id[k]), int(e.counterparty_id[k]))
            local[key] = int(e.ts[k])
            self._staged.append((key[0], key[1], int(e.ts[k])))
        pay = (e.event_type == EventType.PAYMENT) & np.isin(e.rail, FINAL_RAILS)
        rows = np.flatnonzero(pay)
        if not len(rows):
            return action, arm, group
        ours = np.isin(
            self.world.accounts.kind(e.account_id[rows]),
            [int(AccountKind.CUSTOMER), int(AccountKind.BUSINESS)],
        )
        for k in rows[ours].tolist():
            payer, payee, ts, cents = (
                int(e.account_id[k]),
                int(e.counterparty_id[k]),
                int(e.ts[k]),
                int(e.amount_cents[k]),
            )
            added = local.get((payer, payee), self.new_payees.get((payer, payee)))
            prior = self.paid_to_new.get((payer, payee), 0) if added is not None else 1
            if added is not None:
                self.paid_to_new[(payer, payee)] = prior + 1
            if payee in self.blocklist:
                action[k] = Action.BLOCK
            else:
                first = added is not None and 0 <= ts - added <= FIRST_PAYMENT_WINDOW
                if first and cents >= HOLD_CENTS:
                    action[k] = Action.HOLD
                elif first and cents >= WARN_CENTS:
                    action[k] = Action.WARN
            if action[k] != Action.ALLOW:
                arm[k] = self.arm(payer)
                group[k] = predict_group(
                    e.on_call[k], e.remote_access[k], prior, e.amount_cents[k]
                )[()]
        return action, arm, group

    def record(
        self,
        batch: EventBatch,
        rows: Int64Array,
        action: Int8Array,
        arm: Int8Array,
        went_ahead: npt.NDArray[np.bool_],
        group: Int8Array | None = None,
        band: Int8Array | None = None,
        score: npt.NDArray[np.float64] | None = None,
    ) -> None:
        d = self.decisions
        for j, k in enumerate(rows.tolist()):
            d.ts.append(int(batch.ts[k]))
            d.account.append(int(batch.account_id[k]))
            d.counterparty.append(int(batch.counterparty_id[k]))
            d.cents.append(int(batch.amount_cents[k]))
            d.rail.append(int(batch.rail[k]))
            d.action.append(int(action[k]))
            d.arm.append(int(arm[k]))
            d.group.append(int(group[k]) if group is not None else NO_GROUP)
            d.went_ahead.append(bool(went_ahead[j]))
            d.band.append(int(band[k]) if band is not None else -1)
            d.score.append(float(score[k]) if score is not None else -1.0)

    def learn(self, batch: EventBatch) -> None:
        """Reports name payees: the bank blocks further payments to them (from the next step on).

        Only reports of final payments (wire, P2P, instant) put a payee on the blocklist. A disputed
        card payment goes through the card network's chargeback instead, and one dispute is no
        reason to block a shop everyone else pays.
        """
        reports = (
            (batch.event_type == EventType.REPORT)
            & np.isin(batch.claim, [int(Claim.SCAM), int(Claim.UNAUTHORISED)])
            & np.isin(batch.rail, FINAL_RAILS)
        )
        self._reported.extend(batch.counterparty_id[reports].tolist())

    def commit(self, now: int) -> None:
        """End of a step: new payees seen this step join the memory; old ones are forgotten."""
        for payer, payee, ts in self._staged:
            self.new_payees[(payer, payee)] = ts
        self._staged.clear()
        self.blocklist.update(self._reported)
        self._reported.clear()
        if len(self.new_payees) > 200_000:  # forget payees added long ago (keeps memory small)
            cutoff = now - 2 * FIRST_PAYMENT_WINDOW
            self.new_payees = {k: v for k, v in self.new_payees.items() if v >= cutoff}
            self.paid_to_new = {k: v for k, v in self.paid_to_new.items() if k in self.new_payees}
