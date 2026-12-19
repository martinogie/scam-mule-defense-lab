"""Who pays for a scam payment that gets through, under three refund regimes (Phase 4 step 6).

Approved by Martins on 16 Dec 2026 (docs/reviews/phase4_cost_proposal.md). Rules are summarised,
dated December 2026, and are not legal advice:

- **US today:** under Regulation E a customer who authorised the payment has no refund right.
  The sending bank pays a little goodwill (5%, range 0-15%).
- **Voluntary refund:** the sending bank refunds half (50%, range 25-100%).
- **UK-style split:** since October 2024 the sending and receiving banks each pay 50%, up to a
  cap of GBP 85,000 per claim. The customer pays anything above the cap. The cap is converted at
  an assumed 1.27 US dollars to the pound.

The total lost is the same under every regime; only who pays it changes.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

Floats = npt.NDArray[np.float64]
USD_PER_GBP = 1.27  # assumption, December 2026
UK_CAP_DOLLARS = 85_000 * USD_PER_GBP


@dataclass(frozen=True)
class Regime:
    name: str
    sending_share: float  # share of the loss our bank pays (as the sending bank)
    receiving_share: float  # share the receiving bank pays
    cap: float = float("inf")  # the shares apply up to this many dollars per payment

    def split(self, loss: Floats) -> tuple[Floats, Floats, Floats]:
        """Dollars paid by the sending bank, the receiving bank and the customer."""
        loss = np.asarray(loss, dtype=np.float64)
        covered = np.minimum(loss, self.cap)
        sending = self.sending_share * covered
        receiving = self.receiving_share * covered
        return sending, receiving, loss - sending - receiving


US_TODAY = Regime("US today", 0.05, 0.0)
VOLUNTARY = Regime("voluntary refund", 0.50, 0.0)
UK_SPLIT = Regime("UK-style 50/50", 0.50, 0.50, UK_CAP_DOLLARS)
REGIMES = (US_TODAY, VOLUNTARY, UK_SPLIT)

# Approved ranges for the tornado chart: (low, high) of the sending bank's share.
SENDING_SHARE_RANGE = {US_TODAY.name: (0.0, 0.15), VOLUNTARY.name: (0.25, 1.0)}
