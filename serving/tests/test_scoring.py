"""Phase 6 step 3: scores, actions, reasons and version, the same for the stream and the service."""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pytest

from features.definitions import NAMES
from models.policy.cost_policy import Payments, expected_costs
from models.policy.costs import ACTIONS, WARN_A, WARN_C, measured
from models.refunds.regimes import US_TODAY
from scamsim.bank import FINAL_RAILS
from scamsim.events import Rail
from serving.scoring import ESTIMATES, LIVE_ACTIONS, NOT_ACTED_ON, ModelChanged, Scorer
from serving.tests.conftest import training_data


@pytest.fixture(scope="module")
def scorer(frozen: tuple[Path, Path]) -> Scorer:
    return Scorer(*frozen)


def test_refuses_a_model_that_is_not_the_frozen_one(
    frozen: tuple[Path, Path], tmp_path: Path
) -> None:
    models, docs = frozen
    changed = tmp_path / "models"
    shutil.copytree(models, changed)
    with (changed / "chosen.joblib").open("ab") as f:
        f.write(b"\0")
    with pytest.raises(ModelChanged, match="frozen file"):
        Scorer(changed, docs)


def test_version_names_every_file(scorer: Scorer) -> None:
    assert scorer.version.startswith("scam-lgbm-")
    assert "+cal-" in scorer.version
    assert "+policy-" in scorer.version


def test_actions_are_the_cost_policy_without_warnings_a_and_c(scorer: Scorer) -> None:
    p = np.array([0.0, 1e-4, 1e-3, 0.01, 0.05, 0.3, 0.9, 0.3])
    cents = np.array(
        [5_000, 200_000, 900_000, 1_500_000, 3_000_000, 5_000_000, 9_000_000, 5_000_000]
    )
    rails = np.array([int(Rail.WIRE)] * 7 + [int(Rail.ACH)])
    got = scorer.actions(p, cents, rails)
    params, _ = measured(ESTIMATES)
    costs = expected_costs(
        params, US_TODAY, Payments(p, cents / 100, np.zeros(8, bool), 1), "total"
    )
    for i in range(7):
        best = min(LIVE_ACTIONS, key=lambda a: costs[i, a])
        assert got[i] == ACTIONS[best]
    assert got[7] == NOT_ACTED_ON
    assert ACTIONS[WARN_A] not in got
    assert ACTIONS[WARN_C] not in got
    assert "allow" in got
    assert len(set(got)) > 2


def test_decide_gives_probability_action_and_reasons(scorer: Scorer) -> None:
    x, _ = training_data(50, seed=3)
    x[:, NAMES.index("rail")] = [int(r) for r in (Rail.WIRE, Rail.ACH)] * 25
    cents = np.full(50, 250_000)
    rails = x[:, NAMES.index("rail")].astype(np.int64)
    decisions = scorer.decide(x, cents, rails)
    assert all(0.0 <= d.probability <= 1.0 for d in decisions)
    assert np.allclose([d.probability for d in decisions], scorer.probability(x))
    assert [d.acted_on for d in decisions] == [int(r) in FINAL_RAILS for r in rails]
    with_reasons = [d for d in decisions if d.reasons]
    assert with_reasons, "some payment has a feature pushing its score up"
    for d in with_reasons:
        assert len(d.reasons) <= 3
        assert all(r["push"] > 0 and r["feature"] in NAMES and r["meaning"] for r in d.reasons)
    only_actions = scorer.decide(x, cents, rails, reasons_for="actions")
    assert all(not d.reasons for d in only_actions if d.action.startswith("allow"))
    with pytest.raises(ValueError, match="some"):
        scorer.decide(x, cents, rails, reasons_for="some")
