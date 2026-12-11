"""The offline version of the features: whole tables at once from a written run (Phase 3 step 2).

Same definitions as features/online.py (features/definitions.py), computed with sorted arrays
instead of a running memory: "the last time this customer added this payee before the payment" is
found by sorting every (customer, payee, time) and searching in it. Only events strictly earlier
than a payment count, exactly as in the live version; test_parity.py checks the two agree.
"""

from __future__ import annotations

from datetime import date

import numpy as np
import numpy.typing as npt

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
from features.online import Accounts, assemble
from scamsim.events import EventType

Table = dict[str, np.ndarray]
I64 = npt.NDArray[np.int64]
SHIFT = np.int64(1 << 30)  # group number x 2^30 + time: times stay below 2^30 s (34 years)


def _group(*keys: I64) -> tuple[I64, int]:
    """A small integer per distinct key (or pair of keys)."""
    stacked = np.stack(keys, axis=1) if len(keys) > 1 else keys[0][:, None]
    if len(stacked) == 0:
        return np.empty(0, np.int64), 0
    _, inverse = np.unique(stacked, axis=0, return_inverse=True)
    inverse = inverse.reshape(-1).astype(np.int64)
    return inverse, int(inverse.max()) + 1


def _keys(group: I64, ts: I64) -> I64:
    return group * SHIFT + ts


def _count_before(sorted_keys: I64, group: I64, t: I64, since: I64 | None = None) -> I64:
    """How many entries of the same group have a time in [since, t) (since=None: all before t)."""
    hi = np.searchsorted(sorted_keys, _keys(group, t), side="left")
    lo_t = np.zeros_like(t) if since is None else since
    lo = np.searchsorted(sorted_keys, _keys(group, np.maximum(lo_t, 0)), side="left")
    return (hi - lo).astype(np.int64)


def _last_before(sorted_keys: I64, group: I64, t: I64) -> I64:
    """Index of the latest entry of the same group strictly before t (-1 if none)."""
    if len(sorted_keys) == 0:
        return np.full(len(t), -1, dtype=np.int64)
    pos = np.searchsorted(sorted_keys, _keys(group, t), side="left") - 1
    ok = (pos >= 0) & (sorted_keys[np.maximum(pos, 0)] // SHIFT == group)
    return np.where(ok, pos, -1)


def compute(events: Table, accounts: Accounts, start: date) -> Table:
    """Features for every scored payment in `events` (bank-visible columns, in time order)."""
    e = events
    ts, kind, acct, other = e["ts"], e["event_type"], e["account"], e["counterparty"]
    rail, cents = e["rail"], e["amount_cents"]
    ours_ids = np.array(sorted(accounts.opened_day), dtype=np.int64)
    opened = np.array([accounts.opened_day[a] for a in ours_ids.tolist()], dtype=np.int64)
    is_ours = np.isin(acct, ours_ids)
    pay = kind == EventType.PAYMENT
    non_card = pay & np.isin(rail, NON_CARD_RAILS)
    scored = non_card & np.isin(rail, SCORED_RAILS) & is_ours
    s = np.flatnonzero(scored)
    t, payer, payee = ts[s], acct[s], other[s]
    log_amount = np.log(cents[s] / 100)
    n = len(s)

    # Pair (customer, payee) numbering shared by payments and new-payee events.
    added_rows = np.flatnonzero(kind == EventType.NEW_PAYEE)
    pairs_all, _ = _group(
        np.concatenate([payer, acct[added_rows]]), np.concatenate([payee, other[added_rows]])
    )
    pair_s, pair_add = pairs_all[:n], pairs_all[n:]

    # Payee added: the latest new-payee event for the pair strictly before the payment.
    add_keys = np.sort(_keys(pair_add, ts[added_rows]))
    last_add = _last_before(add_keys, pair_s, t)
    added_at = np.full(n, -1, dtype=np.int64)
    found = last_add >= 0
    added_at[found] = add_keys[last_add[found]] % SHIFT
    has_added = last_add >= 0
    preset = np.zeros(n, dtype=bool)
    if accounts.preset and n:
        # Payees set up before the history starts count as added long ago (at the cap).
        known = np.array(sorted(accounts.preset), dtype=np.int64)
        pp, _ = _group(np.concatenate([payer, known[:, 0]]), np.concatenate([payee, known[:, 1]]))
        preset = np.isin(pp[:n], pp[n:])
    since = np.where(
        has_added, np.minimum(t - added_at, ADDED_CAP), np.where(preset, ADDED_CAP, -1)
    ).astype(np.float64)
    new_24h = has_added & (t - added_at <= NEW_PAYEE_WINDOW)

    # Earlier scored payments to the same payee: count and the last amount.
    order = np.lexsort((t, pair_s))
    pair_keys = _keys(pair_s, t)[order]
    prior = _count_before(pair_keys, pair_s, t)
    last_pair = _last_before(pair_keys, pair_s, t)
    last_log = np.where(last_pair >= 0, log_amount[order][np.maximum(last_pair, 0)], 0.0)
    escalation = np.where(last_pair >= 0, log_amount - last_log, 0.0)

    # The customer's own history of scored payments.
    payer_g, _ = _group(payer)
    order = np.lexsort((t, payer_g))
    payer_keys = _keys(payer_g, t)[order]
    n_before = _count_before(payer_keys, payer_g, t)
    start_pos = np.searchsorted(payer_keys, _keys(payer_g, np.zeros_like(t)), side="left")
    upto = start_pos + n_before
    cum_log = np.concatenate([[0.0], np.cumsum(log_amount[order])])
    cum_dollars = np.concatenate([[0.0], np.cumsum(cents[s][order] / 100)])
    mean_log = np.where(
        n_before > 0, (cum_log[upto] - cum_log[start_pos]) / np.maximum(n_before, 1), 0.0
    )
    vs_usual = np.where(n_before > 0, log_amount - mean_log, 0.0)
    count_1h = _count_before(payer_keys, payer_g, t, t - HOUR)
    count_24h = _count_before(payer_keys, payer_g, t, t - DAY)
    lo_24h = upto - count_24h
    dollars_24h = cum_dollars[upto] - cum_dollars[lo_24h]

    # Account ages (what the bank knows about its own accounts).
    day = t // DAY
    payer_open = opened[np.searchsorted(ours_ids, payer)]
    payee_here = np.isin(payee, ours_ids)
    payee_pos = np.minimum(np.searchsorted(ours_ids, payee), max(len(ours_ids) - 1, 0))
    payee_age = np.where(payee_here, day - opened[payee_pos] if len(ours_ids) else -1, -1)

    # Who pays the payee: distinct earlier payers (first payment per pair), payments in 7 days.
    inflow = np.flatnonzero(non_card)
    in_payee_all, _ = _group(np.concatenate([other[inflow], payee]))
    in_payee, payee_g = in_payee_all[: len(inflow)], in_payee_all[len(inflow) :]
    in_pair, _ = _group(other[inflow], acct[inflow])
    first = np.unique(in_pair, return_index=True)[1]  # first payment of each (payee, payer) pair
    first_keys = np.sort(_keys(in_payee[first], ts[inflow][first]))
    distinct = _count_before(first_keys, payee_g, t)
    flow_keys = np.sort(_keys(in_payee, ts[inflow]))
    in_7d = _count_before(flow_keys, payee_g, t, t - PAYEE_WINDOW)

    # Reports naming the payee, strictly earlier.
    rep = np.flatnonzero(kind == EventType.REPORT)
    rep_payee_all, _ = _group(np.concatenate([other[rep], payee]))
    rep_keys = np.sort(_keys(rep_payee_all[: len(rep)], ts[rep]))
    reported = _count_before(rep_keys, rep_payee_all[len(rep) :], t) > 0

    # Logins from a device the customer had never used before (its first appearance).
    log_rows = np.flatnonzero((kind == EventType.LOGIN) & (e["device"] >= 0))
    dev_pair, _ = _group(acct[log_rows], e["device"][log_rows])
    first_dev = np.unique(dev_pair, return_index=True)[1]
    new_dev_rows = log_rows[np.sort(first_dev)]
    dev_acct_all, _ = _group(np.concatenate([acct[new_dev_rows], payer]))
    dev_keys = np.sort(_keys(dev_acct_all[: len(new_dev_rows)], ts[new_dev_rows]))
    new_device = _count_before(dev_keys, dev_acct_all[len(new_dev_rows) :], t, t - LOGIN_WINDOW) > 0

    weekday = (start.weekday() + day) % 7
    rows = np.column_stack(
        [
            log_amount,
            rail[s].astype(np.float64),
            ((t % DAY) // HOUR).astype(np.float64),
            (weekday >= 5).astype(np.float64),
            new_24h.astype(np.float64),
            since,
            (prior == 0).astype(np.float64),
            prior.astype(np.float64),
            escalation,
            vs_usual,
            n_before.astype(np.float64),
            count_1h.astype(np.float64),
            count_24h.astype(np.float64),
            np.log1p(dollars_24h),
            (day - payer_open).astype(np.float64),
            payee_here.astype(np.float64),
            payee_age.astype(np.float64),
            distinct.astype(np.float64),
            in_7d.astype(np.float64),
            reported.astype(np.float64),
            new_device.astype(np.float64),
        ]
    )
    session = [e[k] for k in ("on_call", "remote_access", "confirm_s", "pasted")]
    return assemble(e, s, rows, session)
