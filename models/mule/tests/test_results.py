"""Phase 5 step 8: the results report is written from the saved figures."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from models.mule import results
from models.mule.review import LOOKALIKES, OTHER
from models.scam.evaluate import BUDGETS


def r(name: str, dollars: int, found: float = 1.0) -> dict[str, Any]:
    return {
        "name": name,
        "dollars_forwarded_before_freeze": dollars,
        "dollars_forwarded_no_freeze": 1_000_000,
        "mules_found_per_review_day": found,
        "wrongly_frozen": 2,
        "detect_days_median": 10.0,
        "detect_days_p90": None,
        "false_alarms": {k: 1 for k in (*LOOKALIKES, OTHER)},
    }


def window() -> dict[str, Any]:
    m = {f"budget_{b:g}": {"vdr_bank": 0.9, "vdr_scam": 0.5} for b in BUDGETS}
    return {
        "scored_payments": 100,
        "frozen Phase 3 model": {"auc_bank": 0.99, **m},
        "with payee mule risk": {"auc_bank": 0.995, **m},
    }


def test_results_report(tmp_path: Path) -> None:
    exp = tmp_path / "exp"
    exp.mkdir()
    out = tmp_path / "r.md"
    assert results.main(["--experiments", str(exp), "--out", str(out)]) == 0
    assert "has not been run" in out.read_text(encoding="utf-8")
    tune = {"rules": r("rules", 500), "lightgbm": r("lightgbm", 300)}
    files: dict[str, Any] = {
        "phase5_frozen.json": {"chosen": "lightgbm", "why": "fewest", "tune": tune},
        "phase5_step1.json": {"delay_days": {"median": 17}, "known_list": {}},
        "phase5_payee_risk.json": {
            "train": {"rows": 10, "rows_with_payee_risk": 3},
            "refit": {"refits": [1, 2]},
            "tune": window(),
            "fresh": {"all_6_months": window(), "months_4_6_with_scores": window()},
        },
    }
    for seed, d in zip(results.SEEDS, (300_000, 310_000, 290_000), strict=True):
        files[f"phase5_test_{seed}.json"] = {
            "seed": seed,
            "results": [r("today's process", 900_000, 0), r("rules", 500_000), r("lightgbm", d)],
        }
    for name, data in files.items():
        (exp / name).write_text(json.dumps(data), encoding="utf-8")
    assert results.main(["--experiments", str(exp), "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "calibrated simulation" in text
    assert "$290,000 to $310,000" in text
    assert "Fresh seed 20261220" in text
    assert "| landlord | 3 | 3 |" in text
