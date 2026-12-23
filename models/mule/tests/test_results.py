"""Phase 5 step 8: the results report is written from the saved figures."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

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
    assert "wrongly froze 2 honest accounts" in text
    assert "tested and rejected" in text
    assert "Going live" not in text


def test_decision_cites_where_scam_money_goes() -> None:
    p: dict[str, Any] = {
        "train": {"rows": 10, "rows_with_payee_risk": 3},
        "tune": window(),
        "fresh": {"all_6_months": window()},
    }
    share = {"share_dollars_to_this_bank": 0.05}
    text = "\n".join(results.recommendation(p, {"all_months": share, "test_19_24": share}))
    assert "only 5.0% of victims' scam dollars" in text
    assert results.recommendation(None) == []


def test_measure_payee_banks(tmp_path: Path) -> None:
    """Two scam payments, one to an account here ($30) and one elsewhere ($70): 30% here.
    Genuine payments and non-payment scam events are ignored."""
    for tree, table in (
        (
            "truth",
            pa.table({"event_id": [1, 2, 3, 4], "source": ["scammers"] * 3 + ["customers"]}),
        ),
        (
            "bank",
            pa.table(
                {
                    "event_id": [1, 2, 3, 4],
                    "event_type": [0, 0, 1, 0],
                    "counterparty": [10, 99, 10, 10],
                    "amount_cents": [3_000, 7_000, 50_000, 90_000],
                }
            ),
        ),
    ):
        folder = tmp_path / tree / "events" / "month=19"
        folder.mkdir(parents=True)
        pq.write_table(table, folder / "part.parquet")
    pq.write_table(pa.table({"account": [10, 11]}), tmp_path / "bank" / "accounts.parquet")
    found = results.measure_payee_banks(tmp_path)
    assert found["test_19_24"]["scam_payments"] == 2
    assert found["test_19_24"]["share_dollars_to_this_bank"] == 0.3
    assert found["tune_15_18"]["share_dollars_to_this_bank"] == 0.0
    exp = tmp_path / "exp"
    exp.mkdir()
    out = tmp_path / "r.md"
    assert (
        results.main(
            ["--experiments", str(exp), "--out", str(out), "--measure-payee-banks", str(tmp_path)]
        )
        == 0
    )
    assert (exp / "phase5_payee_banks.json").exists()
