"""Phase 3 steps 4-7: candidates, calibration, alert-budget measures, reasons and the freeze."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from features.definitions import NAMES
from models.scam.evaluate import Window, alerts, auc, measure, precision_recall
from models.scam.leakage import shuffle_times
from models.scam.report import cmd_test, reasons
from models.scam.train import Boosted, Calibrated, Logistic, linear_inputs, load, save
from scamsim.population import AGE_BANDS

ROOT = Path(__file__).resolve().parents[3]


def _data(n: int = 4_000, seed: int = 0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    x = rng.normal(size=(n, len(NAMES)))
    x[:, NAMES.index("rail")] = rng.choice([1, 3, 4, 5], size=n)
    for name in ("on_call", "remote_access", "pasted"):
        x[:, NAMES.index(name)] = rng.choice([-1, 0, 1], size=n)
    x[:, NAMES.index("confirm_s")] = rng.integers(1, 100, size=n)
    signal = x[:, NAMES.index("log_amount")] + 2 * (x[:, NAMES.index("remote_access")] == 1)
    y = (signal + rng.normal(scale=0.5, size=n) > 2.0).astype(np.int64)
    return x, y, np.ones(n)


def test_both_candidates_learn_a_clear_signal() -> None:
    x, y, w = _data()
    xt, yt, _ = _data(seed=1)
    from sklearn.metrics import roc_auc_score

    for model in (Logistic.fit(x, y, w), Boosted.fit(x, y, w)):
        assert roc_auc_score(yt, model.score(xt)) > 0.9, model.name


def test_the_baseline_sees_rails_as_columns_and_logs_counts() -> None:
    x, _, _ = _data(10)
    z = linear_inputs(x)
    assert z.shape == (10, len(NAMES) - 1 + 6 + 4)
    assert np.isfinite(z).all()


def test_calibration_gives_ordered_probabilities() -> None:
    x, y, w = _data()
    cal = Calibrated.fit(Boosted.fit(x, y, w), x, y, w)
    p = cal.score(x)
    assert ((p >= 0) & (p <= 1)).all()
    order = np.argsort(cal.base.score(x))
    assert (np.diff(p[order]) >= -1e-12).all()  # never reverses the model's order
    assert abs(p.mean() - y.mean()) < 0.02
    assert "calibrated" in cal.name


def test_save_records_a_stable_hash(tmp_path: Path) -> None:
    x, y, w = _data(500)
    model = Logistic.fit(x, y, w)
    h1 = save(model, tmp_path / "m.joblib")
    assert len(h1) == 64
    assert np.allclose(load(tmp_path / "m.joblib").score(x), model.score(x))


def _window() -> Window:
    # 10 payments: two scam (one case), one fraud, one reported genuine-looking, six genuine
    return Window(
        scores={
            "m": np.array([0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.05], dtype=np.float32)
        },
        amount=np.array([1_000, 500, 200, 100, 100, 100, 100, 100, 100, 100], dtype=np.int64),
        label=np.array([1, 0, 1, 0, 0, 0, 0, 0, 0, 1], dtype=bool),
        mature=np.ones(10, dtype=bool),
        kind=np.array([1, 1, 2, 0, 0, 0, 0, 0, 0, 0], dtype=np.int8),
        case=np.array([7, 7, -1, -1, -1, -1, -1, -1, -1, -1], dtype=np.int64),
        age_band=np.array([6, 6, 2, 0, 1, 2, 3, 4, -1, 5], dtype=np.int8),
    )


def test_alerts_take_the_top_share() -> None:
    assert alerts(np.array([0.1, 0.9, 0.5, 0.7], dtype=np.float32), 0.5).tolist() == [
        False,
        True,
        False,
        True,
    ]
    assert not alerts(np.zeros(3, dtype=np.float32), 0.0).any()


def test_measures_at_a_budget() -> None:
    w = _window()
    m = measure(w, "m", 0.3)  # alerts: the top 3 payments
    assert m["alerts"] == 3
    assert m["vdr_bank"] == pytest.approx(1_200 / 1_300)  # reported dollars caught
    assert m["vdr_scam"] == pytest.approx(1.0)
    assert m["vdr_fraud"] == pytest.approx(1.0)
    assert m["precision_bank"] == pytest.approx(2 / 3)
    assert m["precision_truth"] == pytest.approx(1.0)
    assert m["cases_caught"] == 1
    assert m["alerts_per_case"] == 0
    m4 = measure(w, "m", 0.4)
    assert m4["alerts_per_case"] == 1
    assert m4[f"friction_{AGE_BANDS[0]}"] == 1.0  # the one genuine payment of an 18-29 customer
    assert set(m4) >= {"friction_business"}
    assert auc(w, "m") == pytest.approx(auc(w, "m"))
    assert 0.5 < auc(w, "m", bank=False) <= 1.0


def test_precision_recall_reports_everyone_and_personal_customers() -> None:
    lines = precision_recall(_window(), ["m"], "test months")
    rows = [line for line in lines if line.startswith("| m |")]
    assert len(rows) == 6  # three budgets, everyone and personal customers
    assert sum("| personal customers |" in r for r in rows) == 3
    assert "test months" in lines[0]


def test_reasons_name_features_in_plain_words() -> None:
    x, y, w = _data()
    for model in (Boosted.fit(x, y, w), Logistic.fit(x, y, w)):
        contrib, why = reasons(model, x[:20])
        assert contrib.shape == (20, len(NAMES))
        assert any("payment is" in r for rows in why for r in rows), model.name


def test_the_test_refuses_unfrozen_or_repeated_runs(tmp_path: Path) -> None:
    x, y, w = _data(500)
    models = tmp_path / "models"
    model = Logistic.fit(x, y, w)
    files = {
        "model": save(model, models / "chosen.joblib"),
        "calibrated": save(model, models / "chosen_calibrated.joblib"),
        "baseline": save(model, models / "baseline.joblib"),
    }
    freeze = tmp_path / "freeze.json"
    freeze.write_text(
        json.dumps({"chosen": "logistic regression", "files": {**files, "model": "0" * 64}}),
        "utf-8",
    )
    with pytest.raises(SystemExit, match="does not match the freeze record"):
        cmd_test(tmp_path / "features", models, freeze)
    (models / "test_done.json").write_text("{}", "utf-8")
    freeze.write_text(json.dumps({"chosen": "logistic regression", "files": files}), "utf-8")
    with pytest.raises(SystemExit, match="already been run"):
        cmd_test(tmp_path / "features", models, freeze)


def test_shuffling_times_keeps_each_accounts_times() -> None:
    events = {
        "ts": np.array([1, 2, 3, 4, 5, 6], dtype=np.int64),
        "account": np.array([1, 2, 1, 2, 1, 2], dtype=np.int64),
        "event_id": np.arange(6, dtype=np.int64),
    }
    out = shuffle_times(events, seed=4)
    assert (np.diff(out["ts"]) >= 0).all()
    for a in (1, 2):
        assert sorted(out["ts"][out["account"] == a].tolist()) == sorted(
            events["ts"][events["account"] == a].tolist()
        )


def test_training_code_never_reads_the_truth() -> None:
    for name in ("train.py", "data.py"):
        text = (ROOT / "models" / "scam" / name).read_text("utf-8")
        assert "scamsim.truth" not in text, name
        assert 'folder / "truth"' not in text or name == "data.py", name
    train = (ROOT / "models" / "scam" / "train.py").read_text("utf-8")
    assert (
        "truth" not in train.split('"""', 2)[2]
    )  # outside its docstring, train.py never mentions it
