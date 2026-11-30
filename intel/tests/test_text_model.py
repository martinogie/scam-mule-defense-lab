"""The text model and the final scoring, run end to end on small fake data. Offline."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from intel import text_model as tm
from intel.labels import Label
from intel.rules import UNKNOWN
from intel.tests.test_labelling import _row, fake_rows
from intel.tests.test_labels import make_labelled
from scamsim.schedule_guard import CHICAGO

TUESDAY = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
MONDAY_MORNING = datetime(2026, 11, 30, 9, 0, tzinfo=CHICAGO)


def test_normalise_turns_masks_into_words() -> None:
    assert (
        tm.normalise("I sent {$1,200.00} to XXXX on XX/XX/2025")
        == "i sent  amount  to  masked  on  masked / masked /2025"
    )


def test_training_set_leaves_out_labelled_unknown_and_repeat_templates() -> None:
    rows = [_row(1, "investment story a", "no", ""), _row(2, "investment story b", "no", ""),
            _row(3, "labelled story", "no", ""), _row(4, "slow app", "no", "")]  # fmt: skip
    rows += [_row(10 + i, "campaign letter", "yes", "tabc") for i in range(5)]
    guesses = {"1": "investment", "2": "investment", "3": "romance", "4": UNKNOWN}
    guesses |= {str(10 + i): "not_a_scam" for i in range(5)}
    texts, types = tm.training_set(rows, guesses, exclude={"3"})
    assert sorted(zip(types, texts, strict=True)) == [
        ("investment", "investment story a"), ("investment", "investment story b"),
        ("not_a_scam", "campaign letter"),  # five copies, counted once
    ]  # fmt: skip


def test_training_set_caps_each_type() -> None:
    rows = [_row(i, f"story {i}", "no", "") for i in range(1, 51)]
    texts, types = tm.training_set(
        rows, {str(i): "investment" for i in range(1, 51)}, set(), cap=10
    )
    assert len(texts) == 10
    assert set(types) == {"investment"}


def test_wilson_range() -> None:
    low, high = tm.wilson(19, 38)
    assert low == pytest.approx(0.3485, abs=0.0005)
    assert high == pytest.approx(0.6515, abs=0.0005)
    assert tm.wilson(0, 0) == (0.0, 0.0)
    assert tm.wilson(38, 38)[1] == pytest.approx(1.0)


def _label(cid: str, scam_type: str, *, split: str = "test", group: str = "random",
           confidence: str = "sure", mule: str = "no") -> Label:  # fmt: skip
    return Label(cid, scam_type, mule, confidence, group, split)


def test_evaluate_separates_random_balanced_sure_and_unsure() -> None:
    items = [
        tm.Scored(_label("1", "investment"), "investment"),  # random, sure, right
        tm.Scored(
            _label("2", "romance", confidence="unsure"), "investment"
        ),  # random, unsure, wrong
        tm.Scored(_label("3", "romance", group="balanced"), "romance"),  # balanced, right
        tm.Scored(_label("4", "job", group="balanced"), UNKNOWN),  # balanced, rules gave up
        tm.Scored(_label("5", "job", split="tuning"), "job"),  # tuning: never scored
    ]
    scores = tm.evaluate(items)
    assert scores["overall_random_test"]["n"] == 2
    assert scores["overall_random_test"]["accuracy"] == 0.5
    assert scores["random_test_by_confidence"]["sure"]["accuracy"] == 1.0
    assert scores["random_test_by_confidence"]["unsure"]["accuracy"] == 0.0
    assert scores["all_test"]["n"] == 4
    assert scores["coverage"] == 0.75
    assert scores["per_type_all_test"]["romance"] == {
        "support": 2,
        "precision": 1.0,
        "recall": 0.5,
        "f1": 0.667,
    }
    assert scores["per_type_all_test"]["job"]["recall"] == 0.0
    assert scores["confusion_all_test"]["romance"] == {"investment": 1, "romance": 1}


def test_evaluate_with_no_stories_in_a_group() -> None:
    scores = tm.evaluate([tm.Scored(_label("1", "investment", confidence="sure"), "investment")])
    assert scores["random_test_by_confidence"]["unsure"] == {
        "n": 0, "correct": 0, "accuracy": None, "range_95": [0.0, 0.0]
    }  # fmt: skip


def test_mule_scores() -> None:
    labels = [_label("1", "job", mule="yes"), _label("2", "job", mule="yes"), _label("3", "job"),
              _label("4", "job", split="tuning", mule="yes")]  # fmt: skip
    scores = tm.mule_scores(labels, {"1": True, "2": False, "3": True, "4": True})
    assert scores == {
        "labelled_yes": 2,
        "flagged": 2,
        "true_positives": 1,
        "precision": 0.5,
        "recall": 0.5,
    }
    none = tm.mule_scores([_label("1", "job")], {"1": False})
    assert (none["precision"], none["recall"]) == (None, None)


def test_run_end_to_end_writes_model_results_and_a_numbers_only_report(tmp_path: Path) -> None:
    make_labelled(tmp_path)  # fake stories, every one labelled "investment"
    report = tmp_path / "classifier_results.md"
    results = tm.run(tmp_path, report)
    assert results["chosen_c"] in tm.C_VALUES
    assert set(results["tuning_accuracy_by_c"]) == {str(c) for c in tm.C_VALUES}
    assert results["rules"]["overall_random_test"]["n"] == 38
    assert results["model"]["all_test"]["n"] == 150
    assert results["labels"] == {"total": 200, "sure": 150, "unsure": 50}
    assert (tmp_path / "models" / "scam_type_text_model.joblib").exists()
    saved = json.loads((tmp_path / "reports" / "classifier_step7.json").read_text(encoding="utf-8"))
    assert saved["chosen_c"] == results["chosen_c"]
    text = report.read_text(encoding="utf-8")
    assert "## Accuracy" in text
    assert "Overall (38 random test stories)" in text
    assert "Case" not in text  # numbers only: no story text


def test_command_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert tm.main(["--data-dir", str(tmp_path)], now=MONDAY_MORNING) == 0
    assert "Text model training not started" in capsys.readouterr().out
    make_labelled(tmp_path)
    monkeypatch.setattr(tm, "REPORT_FILE", tmp_path / "report.md")
    real_run = tm.run
    monkeypatch.setattr(tm, "run", lambda data_dir: real_run(data_dir, tmp_path / "report.md"))
    assert tm.main(["--data-dir", str(tmp_path)], now=TUESDAY) == 0
    assert "Overall (random test)" in capsys.readouterr().out
    assert len(fake_rows()) > 0


def test_report_shows_n_a_for_an_empty_group() -> None:
    scored = [tm.Scored(_label("1", "investment"), "investment")]  # no unsure labels at all
    block = tm.evaluate(scored)
    results = {
        "run_at": "2026-11-29 00:00 UTC",
        "labels": {"total": 1, "sure": 1, "unsure": 0},
        "training": {"stories": 10, "by_type": {"investment": 10}, "cap_per_type": 10},
        "tuning_accuracy_by_c": {"1.0": 1.0},
        "chosen_c": 1.0,
        "rules": block,
        "model": block,
        "mule_rules": tm.mule_scores([scored[0].label], {"1": False}),
    }
    text = tm.render_report(results)
    assert "n/a (0 stories)" in text
    assert "`investment`" in text
