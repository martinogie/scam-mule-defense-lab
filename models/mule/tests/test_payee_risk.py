"""Phase 5 step 7: payee mule risk uses only earlier scores from earlier-trained models."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pyarrow.parquet as pq
import pytest

from features.definitions import NAMES
from models.mule import data, payee_risk
from models.mule.features import DAY, build
from models.mule.payee_risk import RiskTable, Standard
from models.scam.train import LGBM_SETTINGS

NAN = float("nan")


def test_lookup_uses_the_previous_day_or_earlier_only() -> None:
    risk = RiskTable.of(
        np.array([10, 12, 15], dtype=np.int64),
        np.array([5, 5, 9], dtype=np.int64),
        np.array([0.3, 0.7, 0.9]),
    )
    payee = np.array([5, 5, 5, 5, 5, 5, 7, 9], dtype=np.int64)
    day = np.array([10, 11, 12, 13, 42, 43, 20, 15], dtype=np.int64)
    got = risk.lookup(payee, day)
    want = np.array([NAN, 0.3, 0.3, 0.7, 0.7, NAN, NAN, NAN])
    assert np.allclose(got, want, equal_nan=True)
    t = {"payee": payee, "ts": day * DAY + 5}
    assert np.allclose(risk.column(t), want, equal_nan=True)
    empty = RiskTable.of(np.empty(0, np.int64), np.empty(0, np.int64), np.empty(0))
    assert np.isnan(empty.lookup(payee, day)).all()


def test_the_frozen_model_never_sees_the_new_column() -> None:
    class Base:
        def score(self, x: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
            return np.asarray(x.sum(axis=1), dtype=np.float64)

    n = len(NAMES)
    x = np.ones((3, n + 1))
    assert np.allclose(Standard(Base()).score(x), n)


def test_frozen_hashes_catch_a_change(tmp_path: Path) -> None:
    for name in payee_risk.FROZEN_FILES.values():
        (tmp_path / name).write_bytes(name.encode())
    files = {
        k: hashlib.sha256(name.encode()).hexdigest() for k, name in payee_risk.FROZEN_FILES.items()
    }
    freeze = tmp_path / "freeze.json"
    freeze.write_text(json.dumps({"files": files}), encoding="utf-8")
    assert payee_risk.frozen_hashes(tmp_path, freeze) == files
    (tmp_path / "chosen.joblib").write_bytes(b"changed")
    with pytest.raises(ValueError, match="has changed"):
        payee_risk.frozen_hashes(tmp_path, freeze)


def test_monthly_refits_train_only_on_labels_known_before_the_month(
    small_run: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    features = tmp_path / "f"
    build(small_run, features, first_day=20, log=False)
    seen: list[tuple[int, int]] = []
    real = data.sample_days

    def spy(run: Path, f: Path, days: tuple[int, int]) -> data.Sample:
        seen.append(days)
        return real(run, f, days)

    def fake_labels(day: object, account: npt.NDArray[np.int64], ka: object, kt: object) -> object:
        return np.asarray(account % 3 == 0, dtype=np.int64)

    monkeypatch.setattr(payee_risk, "sample_days", spy)
    monkeypatch.setattr(data, "labels", fake_labels)
    monkeypatch.setattr(payee_risk, "LABEL_DAYS", 5)
    monkeypatch.setattr(payee_risk, "WARM_UP_DAYS", 20)
    monkeypatch.setattr(payee_risk, "MIN_POSITIVES", 1)
    monkeypatch.setitem(LGBM_SETTINGS, "n_estimators", 5)
    out, last = tmp_path / "s.parquet", tmp_path / "last.txt"
    info = payee_risk.refit_scores(small_run, features, out, last, log=False)
    starts = payee_risk.month_starts(small_run)
    assert seen == [(20, starts[1] - 5)]
    assert info["refits"] == [
        {
            "month": 2,
            "trained_before_day": starts[1] - 5,
            "positives": info["refits"][0]["positives"],
        }
    ]
    t = pq.read_table(out)
    day = t["day"].to_numpy()
    assert (day >= starts[1]).all()
    assert (t["trained_before_day"].to_numpy() + 5 <= day).all()
    assert last.exists()
    monkeypatch.setattr(payee_risk, "MIN_POSITIVES", 10**9)
    with pytest.raises(ValueError, match="no month"):
        payee_risk.refit_scores(small_run, features, out, last, log=False)
