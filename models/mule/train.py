"""Phase 5 step 4: LightGBM on the mule features, trained on the build months only.

    uv run python -m models.mule.train --run data/sim/full-seed20261129-24m

Settings are Phase 3's, unchanged (models/scam/train.py LGBM_SETTINGS), fixed in advance in
docs/model_cards/mule_selection_rule.md: no tuning. Trained on every positive row of the mature
build days (labels known by the end of month 14) and 5% of the others, weighted 20. Then it scores
every candidate row of the tune months, for the review queue (models/mule/evaluate.py).
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from models.mule.data import Split, matrix, read_rows, training_sample
from models.mule.features import FEATURES
from models.mule.timeline import RunInfo
from models.scam.train import LGBM_SETTINGS


def fit(run: Path, features: Path) -> tuple[lgb.LGBMClassifier, dict[str, Any]]:
    sample = training_sample(run, features)
    model = lgb.LGBMClassifier(**LGBM_SETTINGS)
    model.fit(sample.x, sample.y, sample_weight=sample.weight)
    gain = model.booster_.feature_importance(importance_type="gain")
    order = np.argsort(-gain)
    info = {
        "rows_before_sampling": sample.rows,
        "positive_rows": sample.positives,
        "rows_trained_on": len(sample.y),
        "settings": LGBM_SETTINGS,
        "importance_gain_share": {
            list(FEATURES)[i]: round(float(gain[i] / max(gain.sum(), 1e-12)), 4) for i in order
        },
    }
    return model, info


def score(model: lgb.LGBMClassifier, features: Path, days: tuple[int, int], out: Path) -> int:
    """Score every candidate row in `days`; write day, account, score."""
    rows = read_rows(features, days)
    s = np.asarray(model.predict_proba(matrix(rows)), dtype=np.float64)[:, 1]
    pq.write_table(pa.table({"day": rows["day"], "account": rows["account"], "score": s}), out)
    return int(rows.num_rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=Path, default=Path("data/sim/full-seed20261129-24m"))
    parser.add_argument("--features", type=Path, default=None)
    parser.add_argument("--models", type=Path, default=Path("data/models/mule"))
    parser.add_argument("--period", choices=("build", "tune"), default="tune")
    parser.add_argument("--json", type=Path, default=Path("docs/experiments/phase5_lightgbm.json"))
    args = parser.parse_args(argv)
    features = args.features or Path("data/features") / f"mule-{args.run.name}"
    args.models.mkdir(parents=True, exist_ok=True)
    model, info = fit(args.run, features)
    model_file = args.models / f"lightgbm-{args.run.name}.txt"
    model.booster_.save_model(str(model_file))
    split = Split.of(RunInfo.load(args.run))
    scores = args.models / f"lightgbm-{args.run.name}-{args.period}-scores.parquet"
    info["scored_rows"] = score(model, features, getattr(split, args.period), scores)
    info["model_sha256"] = hashlib.sha256(model_file.read_bytes()).hexdigest()
    info["note"] = "All figures come from the calibrated simulation (synthetic data)."
    args.json.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print(
        f"trained on {info['rows_trained_on']:,} rows ({info['positive_rows']:,} positive);"
        f" scores -> {scores}"
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
