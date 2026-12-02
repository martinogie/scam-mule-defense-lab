"""Shared identifiers: phone numbers, devices and internet addresses (Phase 2 step 5).

Accounts that share a phone, a device or a login address (IP) are often linked. In mule networks a
controller runs several accounts and logs in to them from their own device; that is a key signal for
Phase 5's network work. But sharing alone isn't proof, so genuine customers share too:

- **Households:** about a quarter of customers live with a partner who also banks here. Partners
  always log in from the same home internet address, sometimes share a tablet, and now and then
  share a phone number.
- **Mobile networks:** logins away from home come through the phone carrier, whose addresses are
  shared by many unrelated customers.

Mules (scamsim.mules) get their own identifiers there; this module covers customers and businesses.
Every identifier is a plain number from its own range, so numbers never collide across kinds.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

Int64Array = npt.NDArray[np.int64]

# Number ranges, one per kind of identifier (customers', businesses', mules' and controllers').
CUSTOMER_PHONE, CUSTOMER_DEVICE, HOME_IP, MOBILE_IP = 10**9, 2 * 10**9, 3 * 10**9, 4 * 10**9
BUSINESS_PHONE, BUSINESS_DEVICE, BUSINESS_IP = 5 * 10**9, 6 * 10**9, 7 * 10**9
MULE_PHONE, MULE_DEVICE, MULE_IP = 8 * 10**9, 9 * 10**9, 10 * 10**9
CONTROLLER_PHONE, CONTROLLER_DEVICE, CONTROLLER_IP = 11 * 10**9, 12 * 10**9, 13 * 10**9
FRAUD_DEVICE, FRAUD_IP = 14 * 10**9, 15 * 10**9  # criminals behind account takeovers

# Model settings for genuine sharing.
HOUSEHOLD_SHARE = 0.25  # customers living with a partner who also banks here
SHARED_DEVICE = 0.3  # of partners, those who also share a device (a family tablet)
SHARED_PHONE = 0.05  # of partners, those who registered the same phone number
MOBILE_LOGINS = 0.3  # logins from the phone network rather than home
MOBILE_IPS_PER_CUSTOMER = 1.0  # carrier addresses are reused, so strangers sometimes share one


@dataclass(eq=False)
class Identities:
    phone: Int64Array
    device_a: Int64Array  # main device (-1: none, e.g. a branch-only customer)
    device_b: Int64Array  # second device, possibly a partner's shared tablet (-1: none)
    home_ip: Int64Array
    partner: Int64Array  # row of the partner who banks here (-1: none)

    def login(self, rows: Int64Array, rng: np.random.Generator) -> tuple[Int64Array, Int64Array]:
        """The device and internet address of logins by customers `rows`."""
        second = (rng.random(len(rows)) < 0.3) & (self.device_b[rows] >= 0)
        device = np.where(second, self.device_b[rows], self.device_a[rows])
        mobile = rng.random(len(rows)) < MOBILE_LOGINS
        pool = max(1, int(len(self.phone) * MOBILE_IPS_PER_CUSTOMER))
        ip = np.where(mobile, MOBILE_IP + rng.integers(0, pool, len(rows)), self.home_ip[rows])
        return device.astype(np.int64), ip.astype(np.int64)


def assign(
    metro: npt.NDArray[np.int16], devices: npt.NDArray[np.int8], rng: np.random.Generator
) -> Identities:
    """Phones, devices and home addresses for customers, with partners in the same metro paired."""
    n = len(metro)
    rows = np.arange(n, dtype=np.int64)
    partner = np.full(n, -1, dtype=np.int64)
    coupled = rows[rng.random(n) < HOUSEHOLD_SHARE]
    # Pair couples within the same metro area: sort by metro (random order inside), pair neighbours.
    order = coupled[np.lexsort((rng.random(len(coupled)), metro[coupled]))]
    a, b = order[0:-1:2], order[1::2]
    same = metro[a] == metro[b]
    a, b = a[same], b[same]
    partner[a], partner[b] = b, a
    household = rows.copy()
    household[b] = a  # partners share one home
    phone = CUSTOMER_PHONE + rows
    share_phone = rng.random(len(a)) < SHARED_PHONE
    phone[b[share_phone]] = phone[a[share_phone]]
    device_a = np.where(devices >= 1, CUSTOMER_DEVICE + 2 * rows, -1)
    device_b = np.where(devices >= 2, CUSTOMER_DEVICE + 2 * rows + 1, -1)
    share_device = (rng.random(len(a)) < SHARED_DEVICE) & (device_a[a] >= 0)
    device_b[b[share_device]] = device_a[a[share_device]]  # the family tablet
    return Identities(
        phone, device_a.astype(np.int64), device_b.astype(np.int64), HOME_IP + household, partner
    )
