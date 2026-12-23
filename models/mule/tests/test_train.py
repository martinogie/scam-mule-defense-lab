"""Phase 5 step 4: LightGBM trains on the build sample and scores candidate rows."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import pytest

from models.mule import train
from models.mule.data import Sample, matrix, read_rows
from models.mule.features import FEATURES, build
from models.scam.train import LGBM_SETTINGS


def test_lightgbm_trains_and_scores(
    small_run: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    features = tmp_path / "f"
    build(small_run, features, first_day=0, log=False)
    rows = read_rows(features, (0, 100))
    x = matrix(rows)
    # The small run learns too few mules to train on: label busy receivers instead.
    y = (rows["new_senders_7"].to_numpy() >= 2).astype(np.int64)
    assert 0 < y.sum() < len(y)

    def fake_sample(run: Path, f: Path) -> Sample:
        return Sample(x, y, np.ones(len(y)), len(y), int(y.sum()))

    monkeypatch.setattr(train, "training_sample", fake_sample)
    monkeypatch.setitem(LGBM_SETTINGS, "n_estimators", 20)
    out = tmp_path / "info.json"
    models = tmp_path / "models"
    code = train.main(
        [
            "--run",
            str(small_run),
            "--features",
            str(features),
            "--models",
            str(models),
            "--period",
            "build",
            "--json",
            str(out),
        ]
    )
    assert code == 0
    info = json.loads(out.read_text(encoding="utf-8"))
    assert info["rows_trained_on"] == len(y)
    assert set(info["importance_gain_share"]) == set(FEATURES)
    assert info["importance_gain_share"]["new_senders_7"] > 0
    assert len(info["model_sha256"]) == 64
    scores = pq.read_table(next(models.glob("*-scores.parquet")))
    assert scores.column_names == ["day", "account", "score"]
    assert scores.num_rows == info["scored_rows"] == rows.num_rows
    s = scores["score"].to_numpy()
    assert ((s >= 0) & (s <= 1)).all()
