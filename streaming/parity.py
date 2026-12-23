"""The live-vs-offline check (Phase 6 step 4): for the same payments, the stream must give the
same features, scores and actions as the offline code.

    uv run python -m streaming.parity --tag dev-2m --run data/sim/dev-seed20261129-2m \\
        --features data/features/dev-seed20261129-2m --months 1-2 --whole-table

Compared, payment by payment, with what the stream processor recorded (`--record`):
1. **Features, exactly:** recomputed from the run's bank-visible events by features/online.py,
   the code that built the model's training data. Every one of the 25 numbers must be identical.
2. **Features, whole-table code** (`--whole-table`, small runs only: it holds every event in
   memory): features/offline.py computes running totals in a different order, so it may differ
   in the last decimal places; the Phase 3 tolerance (1e-6) applies, as in its own parity test.
3. **Scores:** the offline scorer on the recomputed features; must match to within 1e-9.
4. **Actions:** the Phase 4 cost policy on those scores; must be identical.
5. **The HTTP sample:** payments the processor also sent to the scoring service while it ran
   (stored in the processor's summary): features, score, action and version must all be equal.

Writes docs/experiments/phase6_parity_<tag>.json. All figures come from the calibrated
simulation (synthetic data).
"""

from __future__ import annotations

import argparse
import json
import platform
import time
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from features.definitions import NAMES
from features.offline import compute
from features.online import Accounts, OnlineFeatures
from scamsim.config import load_config
from scamsim.labels import BANK_EVENT_COLUMNS
from serving.scoring import Scorer
from streaming.events import day_files, month_range

SCORE_TOLERANCE = 1e-9
WHOLE_TABLE_TOLERANCE = 1e-6  # the Phase 3 parity test's tolerance (features/tests)
OUT = Path("docs/experiments")


def bank_reference(features: Path) -> Accounts:
    acc = pq.read_table(features / "bank" / "accounts.parquet")
    pay = pq.read_table(features / "bank" / "payees.parquet")
    opened = dict(zip(acc["account"].to_pylist(), acc["opened_day"].to_pylist(), strict=True))
    preset = frozenset(zip(pay["payer"].to_pylist(), pay["payee"].to_pylist(), strict=True))
    return Accounts(opened, preset)


def _table(t: pa.Table) -> dict[str, np.ndarray]:
    return {c: t.column(c).to_numpy() for c in t.column_names}


def online_reference(
    run: Path, months: range, accounts: Accounts, start: Any
) -> dict[str, np.ndarray]:
    """Day by day through the run's bank-visible events, with the training-data code."""
    online = OnlineFeatures(accounts, start)
    parts = [
        online.day(_table(pq.read_table(f, columns=list(BANK_EVENT_COLUMNS))))
        for f in day_files(run, months)
    ]
    return {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}


def whole_table_reference(
    run: Path, months: range, accounts: Accounts, start: Any
) -> dict[str, np.ndarray]:
    t = pa.concat_tables(
        [pq.read_table(f, columns=list(BANK_EVENT_COLUMNS)) for f in day_files(run, months)]
    )
    return compute(_table(t), accounts, start)


def live_decisions(folder: Path) -> dict[str, np.ndarray]:
    t = pa.concat_tables([pq.read_table(f) for f in sorted(folder.glob("*.parquet"))])
    d = _table(t)
    order = np.argsort(d["event_id"], kind="stable")
    return {k: v[order] for k, v in d.items()}


def align(
    ref: dict[str, np.ndarray], live: dict[str, np.ndarray]
) -> tuple[np.ndarray, dict[str, Any]]:
    """Row order of `ref` matching the live rows by payment id; lists payments only one side has."""
    rid, lid = ref["event_id"], live["event_id"]
    order = np.argsort(rid, kind="stable")
    common = np.intersect1d(rid, lid)
    info = {
        "payments_offline": len(rid),
        "payments_live": len(lid),
        "only_offline": len(np.setdiff1d(rid, lid)),
        "only_live": len(np.setdiff1d(lid, rid)),
        "duplicates_live": int(len(lid) - len(np.unique(lid))),
    }
    return order[np.isin(rid[order], common)], info


def compare_features(
    ref: dict[str, np.ndarray], live: dict[str, np.ndarray], rows: np.ndarray, tolerance: float
) -> dict[str, Any]:
    keep = np.isin(live["event_id"], ref["event_id"][rows])
    out: dict[str, Any] = {
        "tolerance": tolerance,
        "rows_compared": len(rows),
        "per_feature": {},
    }
    worst = 0.0
    bad_rows = np.zeros(len(rows), np.bool_)
    for name in NAMES:
        a = np.asarray(ref[name][rows], np.float64)
        b = np.asarray(live[name][keep], np.float64)
        diff = np.abs(a - b)
        off = diff > tolerance if tolerance else a != b
        bad_rows |= off
        worst = max(worst, float(diff.max()) if len(diff) else 0.0)
        out["per_feature"][name] = {
            "mismatches": int(off.sum()),
            "max_abs_diff": float(diff.max()) if len(diff) else 0.0,
        }
    out["rows_with_any_mismatch"] = int(bad_rows.sum())
    out["max_abs_diff"] = worst
    out["first_mismatched_payments"] = ref["event_id"][rows][bad_rows][:10].tolist()
    return out


def check(
    tag: str,
    run: Path,
    features: Path,
    months: range,
    whole_table: bool,
    stream_dir: Path = Path("data/stream"),
    scorer: Scorer | None = None,
) -> dict[str, Any]:
    started = time.monotonic()
    config = json.loads((run / "manifest.json").read_text(encoding="utf-8"))["config"]
    start = load_config(config["name"]).start_date
    accounts = bank_reference(features)
    live = live_decisions(stream_dir / tag / "decisions")
    ref = online_reference(run, months, accounts, start)
    rows, counts = align(ref, live)
    keep = np.isin(live["event_id"], ref["event_id"][rows])
    result: dict[str, Any] = {
        "tag": tag,
        "run": run.name,
        "months": list(months),
        "note": "All figures come from the calibrated simulation (synthetic data).",
        "payments": counts,
        "features_vs_training_code": compare_features(ref, live, rows, 0.0),
    }
    if whole_table:
        whole = whole_table_reference(run, months, accounts, start)
        wrows, wcounts = align(whole, live)
        result["features_vs_whole_table_code"] = {
            **compare_features(whole, live, wrows, WHOLE_TABLE_TOLERANCE),
            "payments": wcounts,
        }
    scorer = scorer or Scorer()
    x = np.column_stack([ref[n][rows] for n in NAMES]).astype(np.float64)
    p_off = scorer.probability(x)
    p_live = np.asarray(live["p"][keep], np.float64)
    gap = np.abs(p_off - p_live)
    result["scores"] = {
        "tolerance": SCORE_TOLERANCE,
        "max_abs_diff": float(gap.max()) if len(gap) else 0.0,
        "mismatches": int((gap > SCORE_TOLERANCE).sum()),
    }
    acts_off = scorer.actions(
        p_off, ref["amount_cents"][rows], x[:, NAMES.index("rail")].astype(np.int64)
    )
    acts_live = [str(a) for a in live["action"][keep].tolist()]
    result["actions"] = {
        "mismatches": int(sum(a != b for a, b in zip(acts_off, acts_live, strict=True))),
        "counts_live": {
            a: int(n) for a, n in zip(*np.unique(acts_live, return_counts=True), strict=True)
        },
    }
    summary = json.loads((stream_dir / tag / "processor.json").read_text(encoding="utf-8"))
    sample = summary["http_sample"]
    result["http_sample"] = {
        "checked": sample["checked"],
        "matched": sample["matched"],
        "mismatches": len(sample["mismatches"]),
    }
    result["model_version"] = scorer.version
    # Windows and Linux maths libraries can differ in the last binary digit of log(), so the check
    # records where it ran; the official check runs inside the Linux service image (ADR 0008).
    result["platform"] = " ".join(
        (platform.system(), platform.machine(), "python", platform.python_version())
    )
    result["stream"] = {
        k: summary[k]
        for k in ("events", "scored", "events_per_second", "wall_seconds", "memory", "redis_db")
        if k in summary
    }
    f = result["features_vs_training_code"]
    result["passed"] = bool(
        counts["only_offline"] == counts["only_live"] == counts["duplicates_live"] == 0
        and f["rows_with_any_mismatch"] == 0
        and result["scores"]["mismatches"] == 0
        and result["actions"]["mismatches"] == 0
        and sample["checked"] > 0
        and sample["matched"] == sample["checked"]
        and (
            not whole_table or result["features_vs_whole_table_code"]["rows_with_any_mismatch"] == 0
        )
    )
    result["seconds"] = round(time.monotonic() - started, 1)
    return result


def main(argv: list[str] | None = None) -> int:  # pragma: no cover - reads full runs
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tag", required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--months", required=True)
    parser.add_argument("--whole-table", action="store_true")
    args = parser.parse_args(argv)
    result = check(args.tag, args.run, args.features, month_range(args.months), args.whole_table)
    out = OUT / f"phase6_parity_{args.tag}.json"
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {k: result[k] for k in ("payments", "scores", "actions", "http_sample", "passed")},
            indent=2,
        )
    )
    print(f"wrote {out}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
