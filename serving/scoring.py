"""Score a payment and choose the action (Phase 6 step 3). Used by both the stream processor and
the FastAPI service, so the two can never disagree.

For each scored payment:
1. **Chance of a scam report:** the frozen Phase 3 LightGBM model, through its Phase 4
   calibration (isotonic, fitted on the tune months 15-18). Both files are checked against their
   recorded SHA-256 before anything is scored; a changed file stops the service from starting.
2. **Action:** the Phase 4 cost policy. For every action it adds up the expected cost to everyone
   (bank, customer, receiving bank) and picks the cheapest (Martins, 16 Dec 2026). The choice is
   among allow / warning B / confirm payee / hold and call / block: "warning B on warned
   payments, C not targeted" (Martins, 20 Dec 2026), so warnings A and C are never offered.
   Only the rails the bank acts on (wire, P2P, RTP, FedNow) get an action; ACH and check
   payments are scored but always allowed (as in Phase 4).
3. **Reasons:** the three features that pushed this payment's score up the most, from LightGBM's
   own per-feature breakdown of the score (the same idea as SHAP, without another library).
   The service gives them on every response; the stream processor only where the bank acts.
4. **Version:** the first 12 characters of each file's SHA-256 (model, calibration, policy).

All figures come from the calibrated simulation (synthetic data). The payee's mule score is not
used (tested and rejected, Phase 5).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from features.definitions import MEANING, NAMES
from models.policy.cost_policy import Payments, expected_costs
from models.policy.costs import ACTIONS, ALLOW, BLOCK, CONFIRM, HOLD, WARN_B, measured
from models.refunds.regimes import US_TODAY
from models.scam.recalibrate import load_phase4
from scamsim.bank import FINAL_RAILS

MODEL_DIR = Path("data/models/scam/full-seed20261129-24m-timing")
FREEZE = Path("docs/model_cards/scam_freeze.json")
CALIBRATION = Path("docs/model_cards/scam_phase4_calibration.json")
ESTIMATES = Path("docs/experiments/phase4_estimates.json")
# The actions the live policy may choose (warnings A and C are never offered, see above).
LIVE_ACTIONS: tuple[int, ...] = (ALLOW, WARN_B, CONFIRM, HOLD, BLOCK)
OBJECTIVE = "total"  # the cost to everyone (Martins, 16 Dec 2026)
NOT_ACTED_ON = "allow (rail not acted on)"
TOP_REASONS = 3
Floats = npt.NDArray[np.float64]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


class ModelChanged(RuntimeError):
    """A model file is not the one that was frozen and evaluated."""


@dataclass(frozen=True)
class Decision:
    probability: float
    action: str
    acted_on: bool
    reasons: list[dict[str, Any]]


class Scorer:
    def __init__(self, models: Path = MODEL_DIR, docs: Path = Path(".")) -> None:
        model_file = models / "chosen.joblib"
        calibration_file = models / "phase4_calibrated.joblib"
        freeze = json.loads((docs / FREEZE).read_text(encoding="utf-8"))
        calibration = json.loads((docs / CALIBRATION).read_text(encoding="utf-8"))
        expected = {
            model_file: freeze["files"]["model"],
            calibration_file: calibration["sha256"],
        }
        for path, want in expected.items():
            got = sha256(path)
            if got != want:
                raise ModelChanged(f"{path} has SHA-256 {got}, the frozen file had {want}")
        self.model = load_phase4(calibration_file)
        self.booster = self.model.base.model.booster_
        self.params, _ = measured(docs / ESTIMATES)
        policy = json.dumps(
            {"params": asdict(self.params), "actions": LIVE_ACTIONS, "objective": OBJECTIVE},
            sort_keys=True,
        ).encode()
        self.version = (
            f"scam-lgbm-{freeze['files']['model'][:12]}"
            f"+cal-{calibration['sha256'][:12]}"
            f"+policy-{hashlib.sha256(policy).hexdigest()[:12]}"
        )

    def probability(self, x: Floats) -> Floats:
        """Calibrated chance that each payment will be reported as a scam within 60 days."""
        return np.asarray(self.model.score(np.asarray(x, np.float64)), np.float64)

    def actions(
        self, p: Floats, cents: npt.NDArray[np.int64], rails: npt.NDArray[np.int64]
    ) -> list[str]:
        """The cheapest live action per payment; rails the bank doesn't act on are allowed."""
        pay = Payments(p, cents / 100, np.zeros(len(p), np.bool_), 1)
        costs = expected_costs(self.params, US_TODAY, pay, OBJECTIVE)[:, LIVE_ACTIONS]
        chosen = np.asarray(LIVE_ACTIONS)[np.argmin(costs, axis=1)]
        acted = np.isin(rails, FINAL_RAILS)
        return [
            ACTIONS[a] if ok else NOT_ACTED_ON for a, ok in zip(chosen.tolist(), acted, strict=True)
        ]

    def reasons(self, x: Floats) -> list[list[dict[str, Any]]]:
        """The top features pushing each score up (log-odds points; LightGBM's breakdown)."""
        contrib = np.asarray(self.booster.predict(np.asarray(x, np.float64), pred_contrib=True))
        out = []
        for row, values in zip(contrib[:, : len(NAMES)], np.asarray(x), strict=True):
            top = [int(i) for i in np.argsort(-row)[:TOP_REASONS] if row[i] > 0]
            out.append(
                [
                    {
                        "feature": NAMES[i],
                        "meaning": MEANING[NAMES[i]],
                        "value": float(values[i]),
                        "push": round(float(row[i]), 4),
                    }
                    for i in top
                ]
            )
        return out

    def decide(
        self,
        x: Floats,
        cents: npt.NDArray[np.int64],
        rails: npt.NDArray[np.int64],
        reasons_for: str = "all",
    ) -> list[Decision]:
        """Probability, action and reasons for each payment.

        Reasons cost about 2 ms a payment, twenty times the score itself. The service always
        gives them (`reasons_for="all"`); the stream processor gives them only where the bank
        does something other than allow (`"actions"`), the payments a person may look at."""
        x = np.asarray(x, np.float64)
        p = self.probability(x)
        acts = self.actions(p, cents, rails)
        if reasons_for == "all":
            want = np.ones(len(p), np.bool_)
        elif reasons_for == "actions":
            want = np.array([a not in ("allow", NOT_ACTED_ON) for a in acts], np.bool_)
        else:
            raise ValueError(reasons_for)
        reasons: list[list[dict[str, Any]]] = [[] for _ in range(len(p))]
        if want.any():
            for i, r in zip(np.flatnonzero(want), self.reasons(x[want]), strict=True):
                reasons[int(i)] = r
        return [
            Decision(float(pi), a, a != NOT_ACTED_ON, r)
            for pi, a, r in zip(p.tolist(), acts, reasons, strict=True)
        ]
