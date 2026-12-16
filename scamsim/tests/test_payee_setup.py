"""Payee setup records and timing (timing fix, approved 11 Dec 2026)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import numpy as np

from scamsim.behaviour import GENUINE_PAYEE_GAPS, draw_gaps
from scamsim.calibrate import PayeeTimingSink
from scamsim.config import load_config
from scamsim.engine import Simulation, TeeSink
from scamsim.events import EventBatch, EventType, Rail
from scamsim.payees import FIRST_USE_GAP, PayeeBook, needs_setup
from scamsim.scam_plan import LONG_SETUP_DAYS, LONG_SETUP_SHARE, SCAM_PAYEE_GAPS
from scamsim.world import AccountKind, Accounts

DAY = 86_400


def _accounts() -> tuple[Accounts, np.ndarray, np.ndarray]:
    acc = Accounts()
    acc.add_owner("t", "T")
    me = acc.open(3, AccountKind.CUSTOMER, 0, "t")
    acc.add_owner("u", "U")
    bill = acc.open(1, AccountKind.BILLER, 0, "u")
    return acc, me, bill


def _batch(ts: list[int], payer: list[int], payee: list[int], rail: list[int]) -> EventBatch:
    n = len(ts)
    return EventBatch.of(
        ts=ts,
        event_type=np.full(n, int(EventType.PAYMENT)),
        account_id=payer,
        counterparty_id=payee,
        amount_cents=np.full(n, 5_000),
        rail=rail,
    )


def test_checks_and_direct_debits_need_no_setup() -> None:
    acc, me, bill = _accounts()
    b = _batch(
        [10, 20, 30, 40],
        [me[0]] * 4,
        [me[1], bill[0], bill[0], me[1]],
        [Rail.P2P, Rail.ACH, Rail.WIRE, Rail.CHECK],
    )
    assert needs_setup(acc, b.event_type, b.rail, b.counterparty_id).tolist() == [
        True,
        False,  # a direct debit: the biller pulls the money
        True,  # a wire to a biller is a push
        False,  # a check
    ]


def test_first_use_adds_a_setup_record_once() -> None:
    acc, me, _ = _accounts()
    book = PayeeBook(acc, np.array([me[0]]), np.array([me[2]]))  # me[0] -> me[2] set up before
    start = 5 * DAY
    b = _batch(
        [start, start + 3_000, start + 9_000],
        [me[0], me[0], me[0]],
        [me[1], me[1], me[2]],
        [Rail.P2P, Rail.P2P, Rail.RTP],
    )
    out = book.ensure(b, start, np.random.default_rng(0))
    adds = out.event_type == EventType.NEW_PAYEE
    assert adds.sum() == 1  # only me[1], and only once; me[2] was set up before the run
    pay = (out.event_type == EventType.PAYMENT) & (out.counterparty_id == me[1])
    assert out.ts[adds][0] < out.ts[pay].min()  # strictly before the first payment
    assert out.ts[adds][0] >= start
    assert out.ts[pay].min() == start + 1  # a payment at the very start moves 1 s later
    rng = np.random.default_rng(1)
    again = book.ensure(_batch([start + DAY], [me[0]], [me[1]], [Rail.P2P]), start + DAY, rng)
    assert (again.event_type == EventType.NEW_PAYEE).sum() == 0  # remembered


def test_timing_settings_aim_at_the_approved_targets() -> None:
    """Settings check (large sample, before the minutes-long first-use setups dilute it): the
    genuine new-payee gaps put about 28% over 24 h and 11% over 7 days; scams in long-grooming
    types get a week-plus setup now and then."""
    rng = np.random.default_rng(0)
    g = draw_gaps(rng, 200_000, GENUINE_PAYEE_GAPS)
    assert 0.20 <= (g > DAY).mean() <= 0.40
    assert 0.06 <= (g >= 7 * DAY).mean() <= 0.15
    assert g.max() <= 30 * DAY
    s = draw_gaps(rng, 200_000, SCAM_PAYEE_GAPS)
    assert 0.05 <= (s > DAY).mean() <= 0.15
    assert 0 < LONG_SETUP_SHARE < 0.15
    assert LONG_SETUP_DAYS[0] == 7
    assert FIRST_USE_GAP[1] <= 3_600


def test_every_genuine_push_has_a_setup_record_in_a_dev_run() -> None:
    """Structural check (dev run, structure only): no genuine electronic payment without a payee
    setup record, and the three timing figures are measured."""
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins

    sim = Simulation(replace(load_config("dev"), months=2))
    sink = PayeeTimingSink(sim, warm_up=20)
    sim.run(TeeSink(sink))
    assert sink.pushes > 10_000
    assert sink.without_setup == 0
    f = sink.figures()
    assert sink.genuine > 100
    assert 0.0 < f["genuine_first_payee_added_over_24h_share"] < 1.0
    assert 0.0 <= f["genuine_first_payee_added_7d_share"] < 1.0
    assert sink.scam > 0
    assert 0.0 <= f["scam_first_payee_added_over_24h_share"] <= 1.0
    customers: Any = sim.world.table("customers")
    assert len(customers.preset_payer) > 0
