"""Phase 4 step 6: who pays for a scam payment that gets through."""

from __future__ import annotations

import numpy as np
import pytest

from models.refunds.regimes import UK_CAP_DOLLARS, UK_SPLIT, US_TODAY, VOLUNTARY


def test_every_regime_splits_the_whole_loss() -> None:
    loss = np.array([0.0, 100.0, 50_000.0, 500_000.0])
    for regime in (US_TODAY, VOLUNTARY, UK_SPLIT):
        send, recv, cust = regime.split(loss)
        assert send + recv + cust == pytest.approx(loss)
        assert (cust >= 0).all()


def test_us_today_and_the_voluntary_refund() -> None:
    send, recv, cust = US_TODAY.split(np.array([1_000.0]))
    assert (send[0], recv[0], cust[0]) == pytest.approx((50.0, 0.0, 950.0))
    send, recv, cust = VOLUNTARY.split(np.array([1_000.0]))
    assert (send[0], recv[0], cust[0]) == pytest.approx((500.0, 0.0, 500.0))


def test_the_uk_split_stops_at_the_cap() -> None:
    send, recv, cust = UK_SPLIT.split(np.array([10_000.0, 2 * UK_CAP_DOLLARS]))
    assert (send[0], recv[0], cust[0]) == pytest.approx((5_000.0, 5_000.0, 0.0))
    assert send[1] == pytest.approx(UK_CAP_DOLLARS / 2)
    assert cust[1] == pytest.approx(UK_CAP_DOLLARS)  # the customer pays above the cap
