"""The scam model's two candidates, trained on the bank-visible labels (Phase 3 step 5).

Both are fixed in advance (docs/model_cards/scam_selection_rule.md); nothing here is tuned on the
test months. This module reads only the bank folder: it never sees the simulator's hidden truth
(models/scam/tests/test_leakage.py checks the source).

- **Logistic regression (baseline):** standardised features; counts, times and ages on a log scale;
  the rail as one column per rail; a "not recorded" column for each session signal.
- **LightGBM (challenger):** the raw features, the rail as a category.
- **Calibration:** isotonic regression on the tune months maps a model's score to a probability.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import joblib
import lightgbm as lgb
import numpy as np
import numpy.typing as npt
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from features.definitions import NAMES, SCORED_RAILS

Matrix = npt.NDArray[np.float64]
RAIL = NAMES.index("rail")
SESSION = [NAMES.index(n) for n in ("on_call", "remote_access", "confirm_s", "pasted")]
LOG_SCALE = [
    NAMES.index(n)
    for n in (
        "secs_since_payee_added",
        "prior_payments_to_payee",
        "payer_prior_payments",
        "payer_count_1h",
        "payer_count_24h",
        "payer_account_age_days",
        "payee_account_age_days",
        "payee_distinct_payers",
        "payee_payments_7d",
        "confirm_s",
    )
]
LGBM_SETTINGS: dict[str, Any] = {
    "n_estimators": 500,
    "learning_rate": 0.05,
    "num_leaves": 31,
    "min_child_samples": 200,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.8,
    "reg_lambda": 1.0,
    "random_state": 0,
    "verbose": -1,
}


class Scorer(Protocol):
    name: str

    def score(self, x: Matrix) -> npt.NDArray[np.float64]: ...


def linear_inputs(x: Matrix) -> Matrix:
    """The baseline's view of the features (see the module notes)."""
    x = x.copy()
    missing = np.column_stack([(x[:, c] < 0).astype(np.float64) for c in SESSION])
    for c in LOG_SCALE:
        x[:, c] = np.sign(x[:, c]) * np.log1p(np.abs(x[:, c]))
    for c in SESSION:
        x[:, c] = np.maximum(x[:, c], 0)
    rails = np.column_stack([(x[:, RAIL] == r).astype(np.float64) for r in SCORED_RAILS])
    return np.column_stack([np.delete(x, RAIL, axis=1), rails, missing])


@dataclass
class Logistic:
    model: Any
    name: str = "logistic regression"

    @staticmethod
    def fit(x: Matrix, y: npt.NDArray[np.int64], w: Matrix) -> Logistic:
        pipe = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000, C=1.0))
        pipe.fit(linear_inputs(x), y, logisticregression__sample_weight=w)
        return Logistic(pipe)

    def score(self, x: Matrix) -> npt.NDArray[np.float64]:
        return np.asarray(self.model.predict_proba(linear_inputs(x))[:, 1], dtype=np.float64)


@dataclass
class Boosted:
    model: Any
    name: str = "LightGBM"

    @staticmethod
    def fit(x: Matrix, y: npt.NDArray[np.int64], w: Matrix) -> Boosted:
        model = lgb.LGBMClassifier(**LGBM_SETTINGS)
        model.fit(x, y, sample_weight=w, categorical_feature=[RAIL])
        return Boosted(model)

    def score(self, x: Matrix) -> npt.NDArray[np.float64]:
        return np.asarray(self.model.predict_proba(x)[:, 1], dtype=np.float64)


@dataclass
class Calibrated:
    """A scorer whose scores are mapped to probabilities (isotonic regression)."""

    base: Any
    iso: IsotonicRegression

    @property
    def name(self) -> str:
        return f"{self.base.name}, calibrated"

    @staticmethod
    def fit(base: Any, x: Matrix, y: npt.NDArray[np.int64], w: Matrix) -> Calibrated:
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
        iso.fit(base.score(x), y, sample_weight=w)
        return Calibrated(base, iso)

    def score(self, x: Matrix) -> npt.NDArray[np.float64]:
        return np.asarray(self.iso.predict(self.base.score(x)), dtype=np.float64)


def save(model: object, path: Path) -> str:
    """Save a model and return the SHA-256 of the file (recorded when a model is frozen)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> Any:
    return joblib.load(path)
