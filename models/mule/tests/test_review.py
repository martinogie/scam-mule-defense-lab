"""Phase 5 step 3: the review queue, the rules, the labels and the split."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from models.mule import data
from models.mule.data import LABEL_DAYS, Split, labels, read_rows, training_sample
from models.mule.evaluate import evaluate, main
from models.mule.features import DAY, HOUR, build
from models.mule.review import (
    LOOKALIKES,
    NEVER,
    OTHER,
    RECHECK_DAYS,
    REVIEW_HOUR,
    ReviewSettings,
    Truth,
    _uniform,
    lookalike_of,
    rule_points,
    rules_score,
    simulate,
)
from models.mule.timeline import RunInfo

E = np.empty(0, dtype=np.int64)
ALWAYS = ReviewSettings(per_day=2, confirms_mule=1.0, wrongly_freezes=0.0)


def truth(**kw: object) -> Truth:
    base: dict[str, object] = {
        "mule_account": np.array([1, 2], dtype=np.int64),
        "active_from": np.array([0, 0], dtype=np.int64),
        "first_money_ts": np.array([0, 5 * DAY], dtype=np.int64),
        "forward_account": np.array([1, 1, 2], dtype=np.int64),
        "forward_ts": np.array([1 * DAY, 3 * DAY, 6 * DAY], dtype=np.int64),
        "forward_cents": np.array([100_00, 200_00, 400_00], dtype=np.int64),
        "role": {7: "landlord"},
    }
    base.update(kw)
    return Truth(**base)  # type: ignore[arg-type]


def test_approved_settings_come_from_the_targets_file() -> None:
    s = ReviewSettings.approved()
    assert (s.per_day, s.confirms_mule, s.wrongly_freezes) == (10, 0.9, 0.02)


def test_todays_process_freezes_when_the_bank_learns() -> None:
    r = simulate(
        "today",
        (0, 10),
        E,
        E,
        np.empty(0),
        np.array([1]),
        np.array([2 * DAY]),
        truth(),
        ReviewSettings(0, 0.9, 0.02),
    )
    assert r.reviewed == 0
    assert r.dollars_forwarded == 700
    assert r.dollars_before_freeze == 100 + 400  # mule 1 frozen on day 2; mule 2 never
    assert r.mules_started == 2
    assert r.detect_days.tolist() == [2.0]


def test_the_queue_reviews_the_top_scores_and_freezes_at_noon() -> None:
    day = np.array([0, 0, 0, 2], dtype=np.int64)
    acc = np.array([1, 7, 9, 2], dtype=np.int64)
    score = np.array([0.9, 0.8, 0.1, 0.5])
    r = simulate("m", (0, 10), day, acc, score, E, E, truth(), ALWAYS)
    assert r.reviewed == 3  # two on day 0 (budget 2), one on day 2
    assert r.mules_found == 2
    assert r.false_alarms["landlord"] == 1
    assert r.false_alarms[OTHER] == 0
    # mule 1 frozen at noon of day 0: nothing forwarded; mule 2 frozen day 2, before its forward
    assert r.dollars_before_freeze == 0
    assert r.found_per_day == pytest.approx(0.2)
    s = r.summary()
    assert s["detected_in_period"] == 2
    assert s["detect_days_median"] == pytest.approx(0.25)  # 0.5 day, and 0 (before its money)


def test_the_queue_can_record_each_review_for_the_fraud_ops_queue() -> None:
    day = np.array([0, 0, 0, 2], dtype=np.int64)
    acc = np.array([1, 7, 9, 2], dtype=np.int64)
    picks: list[tuple[int, int, str]] = []
    simulate("m", (0, 10), day, acc, np.array([0.9, 0.8, 0.1, 0.5]), E, E, truth(), ALWAYS, picks)
    assert picks == [(0, 1, "frozen"), (0, 7, "cleared"), (2, 2, "frozen")]


def test_frozen_and_recently_cleared_accounts_leave_the_queue() -> None:
    day = np.array([0, 1, RECHECK_DAYS - 1, RECHECK_DAYS], dtype=np.int64)
    acc = np.array([7, 7, 7, 7], dtype=np.int64)
    s = ReviewSettings(per_day=1, confirms_mule=1.0, wrongly_freezes=0.0)
    r = simulate("m", (0, RECHECK_DAYS + 1), day, acc, np.ones(4), E, E, truth(), s)
    assert r.reviewed == 2  # day 0 and again after 30 days
    known = simulate(
        "m",
        (0, 5),
        day[:2],
        acc[:2],
        np.ones(2),
        np.array([7]),
        np.array([REVIEW_HOUR * HOUR]),
        truth(),
        s,
    )
    assert known.reviewed == 0  # already frozen by today's process


def test_honest_accounts_can_be_wrongly_frozen() -> None:
    s = ReviewSettings(per_day=1, confirms_mule=1.0, wrongly_freezes=1.0)
    r = simulate("m", (0, 3), np.array([0]), np.array([7]), np.ones(1), E, E, truth(), s)
    assert r.wrongly_frozen == 1
    assert sum(r.false_alarms.values()) == 0


def test_a_mule_not_yet_started_counts_as_honest() -> None:
    t = truth(active_from=np.array([5, 0], dtype=np.int64))
    r = simulate("m", (0, 3), np.array([0]), np.array([1]), np.ones(1), E, E, t, ALWAYS)
    assert r.mules_found == 0
    assert r.false_alarms[OTHER] == 1


def test_the_luck_of_a_review_is_fixed_per_account_and_day() -> None:
    a = np.arange(10_000, dtype=np.int64)
    u = _uniform(a, np.full(len(a), 3), 1)
    assert ((u >= 0) & (u < 1)).all()
    assert abs(u.mean() - 0.5) < 0.02
    assert np.array_equal(u, _uniform(a, np.full(len(a), 3), 1))
    assert not np.array_equal(u, _uniform(a, np.full(len(a), 4), 1))


def test_one_lookalike_type_per_account() -> None:
    roles = lookalike_of(
        [1, 1, 2, 3, 4],
        ["online seller", "landlord", "partner sharing a phone", "partner banking here", "x"],
    )
    assert roles == {1: "landlord", 2: LOOKALIKES[3]}


def test_rules_rank_by_rules_met_then_new_senders() -> None:
    f = {
        "age_days": np.array([10.0, 400, 10]),
        "new_senders_7": np.array([6.0, 9, 2]),
        "fwd_24h_share_7": np.array([0.9, 0.9, 0.1]),
        "km_device_30": np.array([1.0, 0, 0]),
        "km_phone": np.array([0.0, 0, 0]),
    }
    assert rule_points(f).tolist() == [4, 2, 1]
    assert np.argsort(-rules_score(f)).tolist() == [0, 1, 2]


def test_labels_are_learned_within_60_days_after_the_row() -> None:
    day = np.array([10, 10, 10, 10], dtype=np.int64)
    acc = np.array([1, 2, 3, 4], dtype=np.int64)
    known_acc = np.array([1, 2, 3], dtype=np.int64)
    known_ts = np.array([10 * DAY, (10 + LABEL_DAYS) * DAY, 9 * DAY], dtype=np.int64)
    assert labels(day, acc, known_acc, known_ts).tolist() == [1, 0, 0, 0]


def test_split_follows_the_months(small_run: Path) -> None:
    info = RunInfo.load(small_run)
    s = Split.of(info)
    assert s.build == (0, info.days)  # a 2-month run is all build
    assert s.tune == s.test == (info.days, info.days)
    assert s.mature_build_end() == info.days - LABEL_DAYS


def test_training_and_scoring_on_the_small_run(
    small_run: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(data, "LABEL_DAYS", 20)  # a 2-month run is too short for 60 days
    features = tmp_path / "f"
    build(small_run, features, first_day=0, log=False)
    with pytest.raises(ValueError, match="no feature rows"):
        read_rows(features, (500, 600))
    sample = training_sample(small_run, features)
    assert sample.x.shape[0] == len(sample.y) == len(sample.weight)
    assert sample.rows >= len(sample.y)
    results = evaluate(small_run, features, "build", settings=ALWAYS)
    assert [r.name for r in results] == ["today's process", "rules"]
    assert results[1].reviewed > 0
    scores = tmp_path / "s.parquet"
    rows = read_rows(features, (0, 100))
    pq.write_table(
        pa.table(
            {
                "day": rows["day"],
                "account": rows["account"],
                "score": pa.array(np.linspace(0, 1, rows.num_rows)),
            }
        ),
        scores,
    )
    out = tmp_path / "r.json"
    assert (
        main(
            [
                "--run",
                str(small_run),
                "--features",
                str(features),
                "--period",
                "build",
                "--scores",
                f"m={scores}",
                "--json",
                str(out),
            ]
        )
        == 0
    )
    names = [r["name"] for r in json.loads(out.read_text(encoding="utf-8"))["results"]]
    assert names == ["today's process", "rules", "m"]
    assert NEVER > 0
