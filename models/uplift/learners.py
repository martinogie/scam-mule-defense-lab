"""The uplift models, with the settings fixed in docs/experiments/phase4_uplift_plan.md.

- ``PerArm``: one LightGBM classifier per arm. Used as the two-model uplift baseline (stop
  chance under each arm; uplift = the difference) and as the genuine give-up model.
- ``forest``: EconML's causal forest, which estimates the B-A and C-A uplift directly.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import numpy.typing as npt

Floats = npt.NDArray[np.float64]
ARMS = 3
CHUNK = 50_000  # rows per prediction call, to keep memory flat on large sets
TREES = 1_000  # causal forest size (the plan); tests use fewer


def lgbm_settings(seed: int, trees: int = 300) -> dict[str, Any]:
    return {
        "n_estimators": trees,
        "learning_rate": 0.03,
        "num_leaves": 15,
        "min_child_samples": 40,
        "subsample": 0.8,
        "subsample_freq": 1,
        "colsample_bytree": 0.8,
        "random_state": seed,
        "n_jobs": 2,
        "verbose": -1,
    }


class PerArm:
    """A classifier of the outcome for each arm (the 'two-model' approach, one per arm)."""

    def __init__(self, seed: int) -> None:
        self.seed = seed
        self.models: list[Any] = []

    def fit(self, x: Floats, arm: npt.NDArray[np.int64], y: npt.NDArray[np.bool_]) -> PerArm:
        from lightgbm import LGBMClassifier

        self.models = []
        for a in range(ARMS):
            m = arm == a
            model = LGBMClassifier(**lgbm_settings(self.seed + a))
            model.fit(x[m], y[m].astype(int))
            self.models.append(model)
        return self

    def predict(self, x: Floats) -> Floats:
        """Chance of the outcome under each arm: shape (rows, 3)."""
        out = np.empty((len(x), ARMS))
        for a, model in enumerate(self.models):
            for lo in range(0, len(x), CHUNK):
                out[lo : lo + CHUNK, a] = model.predict_proba(x[lo : lo + CHUNK])[:, 1]
        return out


class Forest:
    """EconML causal forest: B-A and C-A uplift, arm A the control."""

    def __init__(self, seed: int, trees: int | None = None) -> None:
        self.seed, self.trees = seed, trees or TREES
        self.model: Any = None

    def fit(self, x: Floats, arm: npt.NDArray[np.int64], y: npt.NDArray[np.bool_]) -> Forest:
        from econml.dml import CausalForestDML
        from lightgbm import LGBMRegressor
        from sklearn.dummy import DummyClassifier

        self.model = CausalForestDML(
            model_y=LGBMRegressor(**lgbm_settings(self.seed, trees=100)),
            # The arms were randomised: the chance of each arm is its share.
            model_t=DummyClassifier(strategy="prior"),
            discrete_treatment=True,
            categories=[0, 1, 2],
            cv=3,
            n_estimators=self.trees,
            min_samples_leaf=20,
            honest=True,
            random_state=self.seed,
            n_jobs=2,
        )
        self.model.fit(y.astype(float), arm, X=x)
        return self

    def predict(self, x: Floats) -> Floats:
        """Uplift of B over A and of C over A: shape (rows, 2)."""
        parts = [
            np.asarray(self.model.const_marginal_effect(x[lo : lo + CHUNK]), np.float64)
            for lo in range(0, len(x), CHUNK)
        ]
        return np.concatenate(parts).reshape(len(x), ARMS - 1)
