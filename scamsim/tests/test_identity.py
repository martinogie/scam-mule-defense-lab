"""Shared identifiers: households share honestly; mule networks share through their controller."""

from __future__ import annotations

import numpy as np
import pytest

from scamsim.identity import (
    CONTROLLER_DEVICE,
    CUSTOMER_PHONE,
    HOME_IP,
    HOUSEHOLD_SHARE,
    MOBILE_IP,
    assign,
)
from scamsim.randomness import stream


def test_partners_share_a_home_and_sometimes_a_device_or_phone() -> None:
    rng = stream(1, "id")
    metro = rng.integers(0, 50, size=40_000).astype(np.int16)
    devices = rng.integers(0, 3, size=40_000).astype(np.int8)
    ids = assign(metro, devices, stream(2, "id"))
    coupled = np.flatnonzero(ids.partner >= 0)
    assert len(coupled) / 40_000 == pytest.approx(HOUSEHOLD_SHARE, abs=0.02)
    p = ids.partner[coupled]
    assert np.all(ids.partner[p] == coupled)  # pairs point at each other
    assert np.all(metro[coupled] == metro[p])  # in the same metro area
    assert np.all(ids.home_ip[coupled] == ids.home_ip[p])  # one home
    shared_phone = np.mean(ids.phone[coupled] == ids.phone[p])
    assert 0.0 < shared_phone < 0.12
    tablet = (ids.device_b[coupled] == ids.device_a[p]) | (ids.device_b[p] == ids.device_a[coupled])
    shared_device = float(np.mean(tablet & (ids.device_a[coupled] >= 0)))
    assert 0.1 < shared_device < 0.5
    alone = ids.partner < 0
    assert len(np.unique(ids.home_ip[alone])) == int(alone.sum())  # nobody else's home
    assert ids.phone.min() >= CUSTOMER_PHONE


def test_logins_come_from_home_or_the_phone_network() -> None:
    rng = stream(3, "id")
    metro = np.zeros(1_000, dtype=np.int16)
    ids = assign(metro, np.full(1_000, 2, dtype=np.int8), rng)
    device, ip = ids.login(np.arange(1_000, dtype=np.int64), stream(4, "login"))
    mobile = (ip >= MOBILE_IP) & (ip < MOBILE_IP + 10**9)
    assert 0.2 < mobile.mean() < 0.4
    assert np.all((ip[~mobile] >= HOME_IP) & (ip[~mobile] < HOME_IP + 10**9))
    assert np.all(device < CONTROLLER_DEVICE)
