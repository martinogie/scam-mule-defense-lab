"""Phase 5 step 3: score today's process and the rules on the tune months (15-18).

    uv run python -m models.mule.evaluate --run data/sim/full-seed20261129-24m

Needs the features folder (models/mule/features.py) and the mule forwards file, which this writes
the first time (one pass over the run's events; models/mule/timeline.py explains it). Model scores
from step 4 on are added by `--scores name=path.parquet` (columns day, account, score).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from models.mule.data import Split, read_rows
from models.mule.review import Result, ReviewSettings, Truth, rules_score, simulate
from models.mule.timeline import RunInfo, mule_forwards


def forwards_file(run: Path, features: Path) -> Path:
    """Every payment mules made as mules: account, ts, cents (written once, then reused)."""
    path = features.parent / f"{features.name}-forwards.parquet"
    if not path.exists():
        mules = pq.read_table(run / "truth" / "mules.parquet")["account"].to_numpy()
        acc, ts, cents = mule_forwards(run, mules.astype(np.int64))
        pq.write_table(pa.table({"account": acc, "ts": ts, "cents": cents}), path)
    return path


def evaluate(
    run: Path,
    features: Path,
    period: str = "tune",
    scores: dict[str, Path] | None = None,
    settings: ReviewSettings | None = None,
) -> list[Result]:
    settings = settings or ReviewSettings.approved()
    split = Split.of(RunInfo.load(run))
    days: tuple[int, int] = getattr(split, period)
    truth = Truth.load(run, forwards_file(run, features))
    known = pq.read_table(run / "bank" / "known_mules.parquet")
    ka = known["account"].to_numpy().astype(np.int64)
    kt = known["known_ts"].to_numpy().astype(np.int64)
    rows = read_rows(features, days)
    f = {name: rows[name].to_numpy() for name in rows.column_names}
    day, account = f["day"].astype(np.int64), f["account"].astype(np.int64)
    none = np.empty(0, dtype=np.int64)
    off = ReviewSettings(0, settings.confirms_mule, settings.wrongly_freezes, settings.seed)
    out = [
        simulate("today's process", days, none, none, np.empty(0), ka, kt, truth, off),
        simulate("rules", days, day, account, rules_score(f), ka, kt, truth, settings),
    ]
    for name, path in (scores or {}).items():
        s = pq.read_table(path)
        out.append(
            simulate(
                name,
                days,
                s["day"].to_numpy().astype(np.int64),
                s["account"].to_numpy().astype(np.int64),
                s["score"].to_numpy().astype(np.float64),
                ka,
                kt,
                truth,
                settings,
            )
        )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=Path, default=Path("data/sim/full-seed20261129-24m"))
    parser.add_argument("--features", type=Path, default=None)
    parser.add_argument("--period", choices=("build", "tune", "test"), default="tune")
    parser.add_argument("--scores", action="append", default=[], help="name=path.parquet")
    parser.add_argument("--json", type=Path, default=Path("docs/experiments/phase5_tune.json"))
    args = parser.parse_args(argv)
    features = args.features or Path("data/features") / f"mule-{args.run.name}"
    scores = dict(_pair(s) for s in args.scores)
    results = evaluate(args.run, features, args.period, scores)
    summary: dict[str, Any] = {
        "run": args.run.as_posix(),
        "period": args.period,
        "note": "All figures come from the calibrated simulation (synthetic data).",
        "results": [r.summary() for r in results],
    }
    args.json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    for r in results:
        s = r.summary()
        print(
            f"{s['name']:>18}: ${s['dollars_forwarded_before_freeze']:>12,} forwarded before freeze"
            f" | {s['mules_found_per_review_day']:.2f} mules/review day"
            f" | detect median {s['detect_days_median']} d"
        )
    return 0


def _pair(text: str) -> tuple[str, Path]:
    name, _, path = text.partition("=")
    return name, Path(path)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
