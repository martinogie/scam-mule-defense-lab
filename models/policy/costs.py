"""What each action costs and how often it stops a scam (Phase 4 step 6).

The costs and the assumed stop chances are Martins' approved values (16 Dec 2026,
docs/reviews/phase4_cost_proposal.md). The three warning stop rates and the genuine give-up rates
are the experiment's measured values (docs/experiments/phase4_estimates.json, main seed), as
decided at review stop 2 (19 Dec 2026):

- starting value: the main seed's estimate;
- range (tornado chart): the wider of its 95% confidence interval and the 3-seed range.

Arm B's lift over arm A is NOT statistically significant on the main seed (+4.3 points,
-1.1 to +9.8). Every output that uses B's stop rate says so.

The share of a blocked case's loss that a block actually prevents is an approved assumption
(Martins, 19 Dec 2026): 50%, range 25-100%. Reason: in the simulator a blocked scammer often comes
back with a new account, smaller payments or another rail.

Likewise the share of an uncovered hold's loss actually prevented (Martins, 19 Dec 2026): 85%,
range 60-100%. A hold's chance of stopping a scam is the call's stop rate times this share.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, fields, replace
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from models.policy.experiment import wilson

ESTIMATES = Path("docs/experiments/phase4_estimates.json")
Floats = npt.NDArray[np.float64]

# The actions, in the order used by every cost array.
ACTIONS = ("allow", "warn A", "warn B", "warn C", "confirm payee", "hold and call", "block")
ALLOW, WARN_A, WARN_B, WARN_C, CONFIRM, HOLD, BLOCK = range(len(ACTIONS))
B_NOT_SIGNIFICANT = (
    "Arm B's lift over arm A is not statistically significant on the main seed "
    "(+4.3 points, 95% interval -1.1 to +9.8)."
)


@dataclass(frozen=True)
class Params:
    """One set of assumptions. Dollars unless stated."""

    staff_per_hour: float = 45.0
    hold_minutes: float = 12.0
    warning_genuine: float = 0.25  # seconds of time and mild annoyance
    delay_genuine: float = 3.0  # extra cost of arm C's 30-minute delay
    confirm_genuine: float = 0.50
    held_genuine: float = 10.0  # annoyance while a held payment waits for the call
    blocked_genuine: float = 40.0  # complaint handling and the chance the customer leaves
    gives_up: float = 8.0  # lost goodwill and activity when a genuine customer gives up
    case_handling: float = 120.0  # handling one reported scam case
    stop_a: float = 0.133  # measured (main seed)
    stop_b: float = 0.176  # measured (main seed); lift over A not significant
    stop_c: float = 0.238  # measured (main seed)
    stop_confirm: float = 0.15
    stop_hold: float = 0.70
    give_up_a: float = 0.030  # measured share of warned genuine payments given up
    give_up_b: float = 0.039
    give_up_c: float = 0.079
    scale_up: float = 2.0  # true scams per reported scam (the model predicts reported ones)
    # Share of a blocked case's loss actually prevented (approved 19 Dec 2026, range 25-100%):
    # in the simulator a blocked scammer often retries with a new account, smaller amounts or
    # another rail.
    stop_block: float = 0.5
    # Share of an uncovered hold's loss actually prevented (approved 19 Dec 2026, range 60-100%):
    # higher than for blocks because staff explained the scam, but a coached victim may be
    # talked round or sent to another bank.
    hold_share_prevented: float = 0.85

    def stop(self) -> Floats:
        """Chance each action stops a scam payment."""
        s = (
            0.0,
            self.stop_a,
            self.stop_b,
            self.stop_c,
            self.stop_confirm,
            self.stop_hold * self.hold_share_prevented,
            self.stop_block,
        )
        return np.array(s)

    def genuine_customer(self) -> Floats:
        """What a genuine customer bears when the action hits their payment."""
        w = self.warning_genuine
        c = (0.0, w, w, w + self.delay_genuine, self.confirm_genuine, self.held_genuine, 0.0)
        return np.array(c)

    def genuine_bank(self) -> Floats:
        """What the bank bears when the action hits a genuine payment."""
        g = self.gives_up
        b = (0.0, self.give_up_a * g, self.give_up_b * g, self.give_up_c * g, 0.0, 0.0)
        return np.array((*b, self.blocked_genuine))

    def staff(self) -> Floats:
        """Staff cost of the action on any payment (the bank pays)."""
        hold = self.hold_minutes / 60 * self.staff_per_hour
        return np.array((0.0, 0.0, 0.0, 0.0, 0.0, hold, 0.0))


# (low, high) for every assumption: the approved ranges, or the measured ones.
APPROVED_RANGES: dict[str, tuple[float, float]] = {
    "staff_per_hour": (30.0, 70.0),
    "hold_minutes": (6.0, 25.0),
    "warning_genuine": (0.05, 1.0),
    "delay_genuine": (1.0, 10.0),
    "confirm_genuine": (0.10, 2.0),
    "held_genuine": (3.0, 30.0),
    "blocked_genuine": (15.0, 150.0),
    "gives_up": (2.0, 30.0),
    "case_handling": (50.0, 300.0),
    "stop_confirm": (0.05, 0.30),
    "stop_hold": (0.50, 0.85),
    "scale_up": (1.5, 3.0),
    "stop_block": (0.25, 1.0),
    "hold_share_prevented": (0.60, 1.0),
}

LABELS = {
    "staff_per_hour": "Staff cost per hour",
    "hold_minutes": "Staff minutes per hold",
    "warning_genuine": "Warning, genuine customer",
    "delay_genuine": "30-minute delay, genuine customer",
    "confirm_genuine": "Confirm payee, genuine customer",
    "held_genuine": "Held genuine payment",
    "blocked_genuine": "Blocked genuine payment",
    "gives_up": "Genuine customer gives up",
    "case_handling": "Handling a reported scam case",
    "stop_a": "Stop rate, warning A (measured)",
    "stop_b": "Stop rate, warning B (measured; lift not significant)",
    "stop_c": "Stop rate, warning C (measured)",
    "stop_confirm": "Stop rate, confirm payee",
    "stop_hold": "Stop rate, hold and call",
    "give_up_a": "Genuine give-up rate, warning A (measured)",
    "give_up_b": "Genuine give-up rate, warning B (measured)",
    "give_up_c": "Genuine give-up rate, warning C (measured)",
    "scale_up": "True scams per reported scam",
    "stop_block": "Share of a blocked case's loss prevented",
    "hold_share_prevented": "Share of an uncovered hold's loss prevented",
}
MEASURED = ("stop_a", "stop_b", "stop_c", "give_up_a", "give_up_b", "give_up_c")
# One-line reasons for assumptions approved after the cost proposal.
REASONS = {
    "stop_block": "approved 19 Dec 2026: in the simulator a blocked scammer often retries with a "
    "new account, smaller amounts or another rail",
    "hold_share_prevented": "approved 19 Dec 2026: staff explained the scam, but a coached victim "
    "may be talked round or sent to another bank",
}


def measured(path: Path = ESTIMATES) -> tuple[Params, dict[str, tuple[float, float]]]:
    """The experiment's stop and give-up rates: main-seed values and their ranges (the wider of
    the 95% interval and the range across the three seeds)."""
    runs: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    main = runs[0]
    values: dict[str, float] = {}
    ranges: dict[str, tuple[float, float]] = {}
    for arm, letter in enumerate("abc"):
        m = main["main"]
        lo, hi = m["rate_ci"][arm]
        seeds = [r["main"]["rate"][arm] for r in runs]
        values[f"stop_{letter}"] = m["rate"][arm]
        ranges[f"stop_{letter}"] = (min(lo, *seeds), max(hi, *seeds))
        g = main["guardrails"]["overall"]
        glo, ghi = wilson(g["gave_up"][arm], g["n"][arm])
        gseeds = [r["guardrails"]["overall"]["rate"][arm] for r in runs]
        values[f"give_up_{letter}"] = g["rate"][arm]
        ranges[f"give_up_{letter}"] = (min(glo, *gseeds), max(ghi, *gseeds))
    return replace(Params(), **values), ranges


def all_ranges(measured_ranges: dict[str, tuple[float, float]]) -> dict[str, tuple[float, float]]:
    out = {**APPROVED_RANGES, **measured_ranges}
    names = [f.name for f in fields(Params)]
    return {k: out[k] for k in names if k in out}
