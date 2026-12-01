"""Measuring a run against the calibration targets, without keeping its events in memory.

`RailSink` adds up payments by rail as the engine hands it each day, so it can watch a full-size
run. `rail_checks` compares the totals with the Federal Reserve targets (group "rails"):

- shares of card, ACH and check payments by number and by value (the Fed counts only these three,
  so P2P, wires and instant payments are left out of the shares);
- average debit card, credit card, ACH, check and RTP payment.

The full set of calibration tests (every target, in CI) comes in Phase 2 step 8.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from scamsim.calibration import Targets, load_targets
from scamsim.engine import DayResult
from scamsim.events import EventType, Rail
from scamsim.population import Check

RAILS = len(Rail)


@dataclass
class RailSink:
    count: np.ndarray = field(default_factory=lambda: np.zeros(RAILS, dtype=np.int64))
    cents: np.ndarray = field(default_factory=lambda: np.zeros(RAILS, dtype=np.float64))
    days: int = 0

    def write_day(self, result: DayResult) -> None:
        e = result.events
        pay = e.event_type == EventType.PAYMENT
        self.count += np.bincount(e.rail[pay], minlength=RAILS)
        self.cents += np.bincount(e.rail[pay], weights=e.amount_cents[pay], minlength=RAILS)
        self.days += 1

    def end_month(self, month: int) -> None:
        pass

    def close(self) -> None:
        pass


def rail_figures(sink: RailSink) -> dict[str, float]:
    """The simulated value of every rail target, by target id."""
    n, v = sink.count, sink.cents
    cards = [Rail.CARD, Rail.CREDIT_CARD]
    groups = {"cards": cards, "ach": [Rail.ACH], "checks": [Rail.CHECK]}
    total_n = sum(n[r].sum() for r in groups.values())
    total_v = sum(v[r].sum() for r in groups.values())

    def average(rail: Rail) -> float:
        return float(v[rail] / n[rail] / 100) if n[rail] else float("nan")

    out = {}
    for name, rails in groups.items():
        out[f"frps_count_share_{name}"] = (
            float(n[rails].sum() / total_n) if total_n else float("nan")
        )
        out[f"frps_value_share_{name}"] = (
            float(v[rails].sum() / total_v) if total_v else float("nan")
        )
    out["frps_average_debit_card"] = average(Rail.CARD)
    out["frps_average_credit_card"] = average(Rail.CREDIT_CARD)
    out["frps_average_ach"] = average(Rail.ACH)
    out["frps_average_check"] = average(Rail.CHECK)
    out["rtp_average_payment"] = average(Rail.RTP)
    return out


def rail_checks(sink: RailSink, targets: Targets | None = None) -> list[Check]:
    t = targets or load_targets()
    checks = []
    for target_id, observed in rail_figures(sink).items():
        tgt = t.get(target_id)
        assert tgt.value is not None  # noqa: S101 - rail targets are numbers
        assert tgt.tolerance is not None  # noqa: S101
        checks.append(
            Check(tgt.description, observed, tgt.value, tgt.tolerance.low, tgt.tolerance.high)
        )
    return checks
