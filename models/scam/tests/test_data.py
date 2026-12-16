"""Phase 3 step 3: bank-visible labels within 60 days, label maturity and the time split."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from features.definitions import NAMES, ROW_COLUMNS
from models.scam.data import (
    DAY,
    MATURITY_DAYS,
    TEST,
    TRAIN,
    TUNE,
    Reports,
    Truth,
    days,
    run_end_ts,
    training_sample,
    training_sample_by_month,
)


def _write(path: Path, table: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.table({k: pa.array(v) for k, v in table.items()}), path)


def _features(
    ts: list[int], payee: list[int], cents: list[int], rail: int = 4
) -> dict[str, np.ndarray]:
    n = len(ts)
    t: dict[str, np.ndarray] = {
        "event_id": np.arange(n, dtype=np.int64) + ts[0],
        "ts": np.array(ts, dtype=np.int64),
        "payer": np.full(n, 1, dtype=np.int64),
        "payee": np.array(payee, dtype=np.int64),
        "amount_cents": np.array(cents, dtype=np.int64),
    }
    for name in NAMES:
        t[name] = np.full(n, float(rail) if name == "rail" else 0.0)
    assert tuple(t) == (*ROW_COLUMNS, *NAMES)
    return t


def _run(tmp: Path) -> Path:
    folder = tmp / "run"
    _write(
        folder / "bank/features/month=01/2025-01-01.parquet",
        _features([100, 200, 300], [9, 9, 8], [5_000, 6_000, 7_000]),
    )
    _write(
        folder / "bank/features/month=02/2025-02-01.parquet", _features([31 * DAY + 5], [7], [100])
    )
    _write(
        folder / "bank/reports.parquet",
        {
            "payer": [1, 1, 1],
            "payee": [9, 8, 7],
            "amount_cents": [5_000, 7_000, 100],
            "rail": [4, 4, 4],
            "report_ts": [100 + 10 * DAY, 300 + 61 * DAY, 31 * DAY + 50],
            "claim": [1, 2, 1],
        },
    )
    _write(
        folder / "truth/scored.parquet",
        {"event_id": [100, 101], "kind": [1, 2], "case": [4, -1], "scam_type": [0, -1]},
    )
    (folder / "manifest.json").write_text(json.dumps({"config": {"months": 2}}), "utf-8")
    return folder


def test_a_payment_is_reported_only_within_60_days(tmp_path: Path) -> None:
    folder = _run(tmp_path)
    reports = Reports.load(folder)
    t = _features([100, 200, 300], [9, 9, 8], [5_000, 6_000, 7_000])
    # first: reported after 10 days; second: different amount, never reported; third: after 61 days
    assert reports.reported_within(t).tolist() == [True, False, False]
    assert reports.reported_within(t, days=62).tolist() == [True, False, True]
    other_rail = _features([100], [9], [5_000], rail=2)
    assert reports.reported_within(other_rail).tolist() == [False]


def test_a_report_before_the_payment_does_not_label_it(tmp_path: Path) -> None:
    reports = Reports.load(_run(tmp_path))
    later = _features([100 + 20 * DAY], [9], [5_000])
    assert reports.reported_within(later).tolist() == [False]


def test_maturity_and_months(tmp_path: Path) -> None:
    folder = _run(tmp_path)
    end = run_end_ts(folder)
    assert end == 32 * DAY
    out = list(days(folder, range(1, 3), Reports.load(folder), end))
    assert [int(t["month"][0]) for t in out] == [1, 2]
    assert not out[0]["mature"].any()  # nothing is 60 days old by the end of day 32
    big = list(days(folder, range(1, 3), Reports.load(folder), 200 * DAY))
    assert big[0]["mature"].all()
    assert big[1]["label"].tolist() == [True]


def test_the_split_is_out_of_time() -> None:
    assert (min(TRAIN), max(TRAIN), min(TUNE), max(TUNE), min(TEST), max(TEST)) == (
        1,
        14,
        15,
        18,
        19,
        24,
    )
    assert MATURITY_DAYS == 60


def test_training_sample_keeps_every_positive_and_reweights(tmp_path: Path) -> None:
    folder = _run(tmp_path)
    (folder / "manifest.json").write_text(json.dumps({"config": {"months": 2}}), "utf-8")
    # make everything mature by pretending the run is long: put a far-future day file in month 2
    _write(folder / "bank/features/month=02/2025-12-31.parquet", _features([300 * DAY], [5], [100]))
    x, y, w, total = training_sample(folder, range(1, 2), negative_share=0.5, seed=1)
    assert total == 3
    assert y.sum() == 1  # the one payment reported within 60 days
    assert x.shape[1] == len(NAMES)
    assert set(np.round(w, 6).tolist()) <= {1.0, 2.0}


def test_labels_are_shuffled_before_the_sampling(tmp_path: Path) -> None:
    """Leakage check (Martins, 8 Dec 2026): labels shuffled among each day's mature payments before
    the sampling, so the number of positives is kept and they can land on any payment."""
    folder = _run(tmp_path)
    _write(folder / "bank/features/month=02/2025-12-31.parquet", _features([300 * DAY], [5], [100]))
    real = training_sample_by_month(folder, range(1, 2), negative_share=1.0, seed=1)
    labelled_rows = set()
    for s in range(20):
        _, y, _w, total, month = training_sample_by_month(
            folder, range(1, 2), negative_share=1.0, seed=1, shuffle_seed=s
        )
        assert total == real[3] == 3
        assert y.sum() == real[1].sum() == 1  # same number of positives
        assert set(month.tolist()) == {1}
        labelled_rows.add(int(np.flatnonzero(y)[0]))
    assert len(labelled_rows) > 1  # the label moves between payments


def test_truth_keeps_cases_for_scam_victims(tmp_path: Path) -> None:
    truth = Truth.load(_run(tmp_path))
    assert truth.kind == {100: 1, 101: 2}
    assert truth.case == {100: 4}


def test_the_shuffle_pass_bar() -> None:
    """Approved 11 Dec 2026, before the run: shuffled vs shuffled 0.45-0.55, vs real below 0.75."""
    from models.scam.evaluate import Window
    from models.scam.report import shuffle_verdict, shuffled_tune_labels

    assert shuffle_verdict([0.50, 0.52, 0.48, 0.51, 0.49], [0.60, 0.70, 0.65, 0.55, 0.58])[0]
    assert not shuffle_verdict([0.58, 0.60, 0.57, 0.59, 0.61], [0.60] * 5)[0]  # too high
    assert not shuffle_verdict([0.50] * 5, [0.80, 0.78, 0.76, 0.79, 0.74])[0]  # learns real labels
    assert "PASS" in shuffle_verdict([0.5] * 5, [0.5] * 5)[1]
    w = Window(
        label=np.array([True, False, False, True, False]),
        mature=np.array([True, True, True, True, False]),
    )
    y = shuffled_tune_labels(w, 3)
    assert y.sum() == 2  # the same number of positives
    assert not y[4]  # immature rows are left alone
