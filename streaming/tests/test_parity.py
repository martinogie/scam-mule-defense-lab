"""The live-vs-offline check's month-by-month pieces (the full check runs on real runs only)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from streaming.parity import LiveRows, align, live_decisions, merge


def test_merge_adds_counts_keeps_the_worst_and_the_first_ten() -> None:
    a: dict[str, Any] = {
        "payments": {"payments_live": 3, "only_live": 0},
        "scores": {"tolerance": 1e-9, "max_abs_diff": 0.5, "mismatches": 1},
        "features": {"first_mismatched_payments": list(range(8))},
        "actions": {"counts_live": {"allow": 2}},
    }
    b: dict[str, Any] = {
        "payments": {"payments_live": 4, "only_live": 1},
        "scores": {"tolerance": 1e-9, "max_abs_diff": 0.2, "mismatches": 2},
        "features": {"first_mismatched_payments": list(range(100, 105))},
        "actions": {"counts_live": {"allow": 1, "warn B": 1}},
    }
    total = merge(merge(None, a), b)
    assert total["payments"] == {"payments_live": 7, "only_live": 1}
    assert total["scores"] == {"tolerance": 1e-9, "max_abs_diff": 0.5, "mismatches": 3}
    assert total["features"]["first_mismatched_payments"] == [*range(8), 100, 101]
    assert total["actions"]["counts_live"] == {"allow": 3, "warn B": 1}
    assert a["payments"]["payments_live"] == 3  # the first part is copied, not changed


def test_live_rows_hand_out_id_ranges_in_order(tmp_path: Path) -> None:
    for k, ids in enumerate(([3, 1, 5], [7, 9], [11])):
        pq.write_table(
            pa.table({"event_id": ids, "p": [float(i) for i in ids]}),
            tmp_path / f"part-{k}.parquet",
        )
    assert live_decisions(tmp_path)["event_id"].tolist() == [1, 3, 5, 7, 9, 11]
    rows = LiveRows(tmp_path)
    assert rows.upto(4)["event_id"].tolist() == [1, 3]
    assert rows.upto(8)["p"].tolist() == [5.0, 7.0]
    assert rows.upto(8)["event_id"].tolist() == []
    assert rows.upto(None)["event_id"].tolist() == [9, 11]


def test_align_lists_payments_only_one_side_has() -> None:
    ref = {"event_id": np.array([4, 2, 6])}
    live = {"event_id": np.array([2, 4, 8, 8])}
    rows, info = align(ref, live)
    assert ref["event_id"][rows].tolist() == [2, 4]
    assert info["only_offline"] == 1
    assert info["only_live"] == 1
    assert info["duplicates_live"] == 1
