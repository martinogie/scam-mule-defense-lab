"""Phase 5 tune report and the committed selection rule."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from models.mule.features import FEATURES
from models.mule.report import choose, main
from models.mule.review import LOOKALIKES, OTHER


def result(name: str, dollars: float, per_day: float) -> dict[str, Any]:
    return {
        "name": name,
        "dollars_forwarded_before_freeze": dollars,
        "dollars_forwarded_no_freeze": 1_000_000,
        "mules_found_per_review_day": per_day,
        "reviewed": 100,
        "detect_days_median": 3.0,
        "detect_days_p90": None,
        "detected_in_period": 5,
        "mules_started": 9,
        "false_alarms": {k: 1 for k in (*LOOKALIKES, OTHER)},
        "wrongly_frozen": 0,
    }


def test_the_rule_picks_fewest_dollars_above_the_floor() -> None:
    today = result("today's process", 900_000, 0)
    assert choose([today, result("rules", 500_000, 2), result("lightgbm", 300_000, 3)])[0] == (
        "lightgbm"
    )
    # within 5%: the simpler one wins
    winner, why = choose([result("rules", 310_000, 2), result("lightgbm", 300_000, 3)])
    assert winner == "rules"
    assert "within 5%" in why
    # finds fewer mules per day than the rules: not eligible
    winner, why = choose([result("rules", 500_000, 2), result("lightgbm", 100_000, 1)])
    assert winner == "rules"
    assert "fewer mules" in why
    with pytest.raises(ValueError, match="rules"):
        choose([result("lightgbm", 1, 1)])


def test_report_is_written(tmp_path: Path) -> None:
    tune = {
        "results": [
            result("today's process", 900_000, 0),
            result("rules", 500_000, 2),
            result("lightgbm", 300_000, 3),
        ]
    }
    lgbm = {
        "rows_before_sampling": 1000,
        "positive_rows": 10,
        "rows_trained_on": 60,
        "importance_gain_share": {n: 1 / len(FEATURES) for n in FEATURES},
    }
    feats = {"rows": 5000, "first_day": 90, "last_day": 730, "seconds": 600, "bytes": 1e8}
    for name, data in (
        ("phase5_tune.json", tune),
        ("phase5_lightgbm.json", lgbm),
        ("phase5_features.json", feats),
    ):
        (tmp_path / name).write_text(json.dumps(data), encoding="utf-8")
    out = tmp_path / "r.md"
    assert main(["--experiments", str(tmp_path), "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "calibrated simulation" in text
    assert "**lightgbm**" in text
    assert "$300,000" in text
    assert "GraphSAGE has not been trained" in text
    sage = {
        "settings": {"layers": 2, "hidden": 32, "epochs": 8},
        "snapshots_trained_on": 40,
        "rows_trained_on": 800_000,
        "positive_rows": 900,
        "train_seconds": 1200,
        "loss_by_epoch": [0.05, 0.04],
        "edge_inputs": ["log_payments", "money_in"],
    }
    tune["results"].append(result("graphsage", 290_000, 3))
    (tmp_path / "phase5_tune.json").write_text(json.dumps(tune), encoding="utf-8")
    (tmp_path / "phase5_graphsage.json").write_text(json.dumps(sage), encoding="utf-8")
    assert main(["--experiments", str(tmp_path), "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "40 weekly snapshots" in text
    assert "graphsage was lowest, but lightgbm is within 5%" in text
