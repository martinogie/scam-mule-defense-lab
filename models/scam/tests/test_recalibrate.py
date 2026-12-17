"""The Phase 4 calibration: fixes overstated probabilities and is chosen on held-out months."""

from __future__ import annotations

import numpy as np

from models.scam.recalibrate import Isotonic, Platt, held_out, reliability


def _months(n: int = 4, size: int = 20_000) -> tuple[list[np.ndarray], list[np.ndarray]]:
    rng = np.random.default_rng(0)
    raw, y = [], []
    for _ in range(n):
        s = rng.uniform(0, 1, size)
        raw.append(s)
        y.append(rng.random(size) < 0.6 * s**2)  # the raw score overstates the true chance
    return raw, y


def test_both_methods_bring_probabilities_down_to_what_happens() -> None:
    raw, y = _months()
    r, yy = np.concatenate(raw), np.concatenate(y)
    top = r > 0.8
    for method in (Isotonic, Platt):
        p = method.fit(r, yy).prob(r)
        assert abs(p[top].mean() - yy[top].mean()) < 0.03, method.__name__
        assert np.all(np.diff(p[np.argsort(r)]) >= -1e-9)  # still in score order


def test_held_out_fits_predict_every_month_and_give_a_loss() -> None:
    raw, y = _months()
    preds, loss = held_out(raw, y, "isotonic")
    assert len(preds) == sum(len(r) for r in raw)
    assert 0 < loss < 1


def test_reliability_table_has_a_row_per_used_band() -> None:
    p = np.array([0.0005, 0.005, 0.3, 0.7])
    lines = reliability({"a": p, "b": p / 2}, np.array([False, False, True, True]))
    assert len(lines) == 2 + 4
    assert "share reported" in lines[0]
