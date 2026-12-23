"""A tiny stand-in for the frozen model, so the scoring tests run in CI (the real model files are
git-ignored). Same classes and file layout as the real ones; SHA-256 recorded the same way."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np
import pytest

from features.definitions import NAMES
from models.scam.recalibrate import Isotonic, PhaseFourCalibration
from models.scam.train import Boosted
from serving.scoring import CALIBRATION, ESTIMATES, FREEZE, sha256

ROOT = Path(__file__).resolve().parents[2]
RAIL = NAMES.index("rail")


def training_data(n: int = 3_000, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    x = rng.normal(size=(n, len(NAMES)))
    x[:, RAIL] = rng.integers(1, 7, n)
    x[:, NAMES.index("payee_new_24h")] = rng.integers(0, 2, n)
    y = (x[:, NAMES.index("payee_new_24h")] + rng.normal(scale=0.7, size=n) > 1.2).astype(int)
    return x, y


@pytest.fixture(scope="session")
def frozen(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """(models folder, docs root) holding a tiny model, its calibration and their records."""
    root = tmp_path_factory.mktemp("frozen")
    models, docs = root / "models", root / "docs"
    models.mkdir()
    x, y = training_data()
    clf = lgb.LGBMClassifier(n_estimators=20, num_leaves=7, verbose=-1, random_state=0)
    clf.fit(x, y, categorical_feature=[RAIL])
    base = Boosted(clf)
    joblib.dump(base, models / "chosen.joblib")
    joblib.dump(
        PhaseFourCalibration(base, Isotonic.fit(base.score(x), y.astype(bool))),
        models / "phase4_calibrated.joblib",
    )
    for rel in (FREEZE, CALIBRATION, ESTIMATES):
        (docs / rel).parent.mkdir(parents=True, exist_ok=True)
    (docs / FREEZE).write_text(json.dumps({"files": {"model": sha256(models / "chosen.joblib")}}))
    (docs / CALIBRATION).write_text(
        json.dumps({"sha256": sha256(models / "phase4_calibrated.joblib")})
    )
    shutil.copy(ROOT / ESTIMATES, docs / ESTIMATES)
    return models, docs
