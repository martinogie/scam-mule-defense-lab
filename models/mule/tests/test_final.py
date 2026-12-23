"""Phase 5 step 6: the choice is frozen once, and each run is tested once."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from models.mule import final as final_test


def tune_file(tmp_path: Path, lgbm_dollars: int) -> Path:
    def r(name: str, dollars: int, found: float) -> dict[str, Any]:
        return {
            "name": name,
            "dollars_forwarded_before_freeze": dollars,
            "mules_found_per_review_day": found,
        }

    p = tmp_path / "tune.json"
    results = [r("today's process", 900, 0), r("rules", 500, 1.0), r("lightgbm", lgbm_dollars, 2.0)]
    p.write_text(json.dumps({"results": results}), encoding="utf-8")
    return p


def test_freeze_records_hashes_and_refuses_twice(tmp_path: Path) -> None:
    models = tmp_path / "m"
    models.mkdir()
    (models / f"lightgbm-{final_test.MAIN_RUN}.txt").write_text("model", encoding="utf-8")
    rule = tmp_path / "rule.md"
    rule.write_text("rule", encoding="utf-8")
    out = tmp_path / "frozen.json"
    r = final_test.freeze(tune_file(tmp_path, 300), models, rule, out)
    assert r["chosen"] == "lightgbm"
    assert r["model_sha256"] == final_test.sha256(models / f"lightgbm-{final_test.MAIN_RUN}.txt")
    assert json.loads(out.read_text(encoding="utf-8")) == r
    with pytest.raises(FileExistsError):
        final_test.freeze(tune_file(tmp_path, 300), models, rule, out)


def test_rules_win_when_close_and_need_no_scores(tmp_path: Path) -> None:
    models = tmp_path / "m"
    models.mkdir()
    rule = tmp_path / "rule.md"
    rule.write_text("rule", encoding="utf-8")
    r = final_test.freeze(tune_file(tmp_path, 490), models, rule, tmp_path / "f.json")
    assert r["chosen"] == "rules"
    assert "model_file" not in r
    assert final_test.score_test(r, tmp_path, tmp_path, tmp_path, tmp_path / "x") is None


def test_changed_model_file_is_refused(tmp_path: Path) -> None:
    f = tmp_path / "model.txt"
    f.write_text("model", encoding="utf-8")
    record = {"chosen": "lightgbm", "model_file": str(f), "model_sha256": "0" * 64}
    with pytest.raises(ValueError, match="changed since the freeze"):
        final_test.score_test(record, tmp_path, tmp_path, tmp_path, tmp_path / "x")


def test_each_run_is_tested_once(
    small_run: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    models = tmp_path / "m"
    models.mkdir()
    monkeypatch.setattr(final_test, "RULE", tmp_path / "rule.md")
    final_test.RULE.write_text("rule", encoding="utf-8")
    final_test.freeze(tune_file(tmp_path, 490), models, final_test.RULE, tmp_path / "f.json")

    class Fake:
        def summary(self) -> dict[str, Any]:
            return {"name": "rules"}

    monkeypatch.setattr(final_test, "evaluate", lambda run, f, period, scores: [Fake()])
    out = tmp_path / "test.json"
    s = final_test.run_test(small_run, tmp_path, tmp_path, models, out)
    assert s["chosen"] == "rules"
    assert s["results"] == [{"name": "rules"}]
    with pytest.raises(FileExistsError, match="already been run"):
        final_test.run_test(small_run, tmp_path, tmp_path, models, out)
    (models / f"test-done-{small_run.name}.json").unlink()
    final_test.RULE.write_text("a different rule", encoding="utf-8")
    with pytest.raises(ValueError, match="rule changed"):
        final_test.run_test(small_run, tmp_path, tmp_path, models, out)
