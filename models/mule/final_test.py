"""Phase 5 step 6: freeze the chosen mule model, then the one-time test on months 19-24.

    uv run python -m models.mule.final_test freeze
    uv run python -m models.mule.final_test test --run data/sim/full-seed20261129-24m
    uv run python -m models.mule.final_test test --run data/sim/full-seed20261130-24m

`freeze` applies the committed rule (docs/model_cards/mule_selection_rule.md) to the tune results
(docs/experiments/phase5_tune.json) and records the choice with the SHA-256 of the chosen model's
file and of the rule itself, in data/models/mule/frozen.json (copied to
docs/experiments/phase5_frozen.json).
It refuses to run twice.

`test` scores months 19-24 of one run with the frozen model (trained on seed 20261129's build months
only, never refitted), checks the model file's hash first, and runs the review queue with today's
process and the rules alongside. Each run is tested once: a second try is refused. Results go to
docs/experiments/phase5_test_<seed>.json.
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

from models.mule import graphsage
from models.mule.data import Split, matrix, read_rows
from models.mule.evaluate import evaluate
from models.mule.report import choose
from models.mule.timeline import RunInfo

MODELS = Path("data/models/mule")
RULE = Path("docs/model_cards/mule_selection_rule.md")
MAIN_RUN = "full-seed20261129-24m"
MODEL_FILES = {"lightgbm": "lightgbm-{run}.txt", "graphsage": "graphsage-{run}.pt"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze(tune: Path, models: Path, rule: Path, out: Path) -> dict[str, Any]:
    frozen = models / "frozen.json"
    if frozen.exists():
        raise FileExistsError(f"already frozen: {frozen}")
    results = json.loads(tune.read_text(encoding="utf-8"))["results"]
    winner, why = choose(results)
    record: dict[str, Any] = {
        "chosen": winner,
        "why": why,
        "selection_rule_sha256": sha256(rule),
        "tune": {r["name"]: r for r in results},
    }
    if winner in MODEL_FILES:
        f = models / MODEL_FILES[winner].format(run=MAIN_RUN)
        record["model_file"] = f.as_posix()
        record["model_sha256"] = sha256(f)
    text = json.dumps(record, indent=2) + "\n"
    frozen.write_text(text, encoding="utf-8")
    out.write_text(text, encoding="utf-8")
    return record


def score_test(
    record: dict[str, Any], run: Path, features: Path, snapshots: Path, out: Path
) -> Path | None:
    """The frozen model's scores for the test months (None for the rules: they need no scores)."""
    chosen = record["chosen"]
    if chosen == "rules":
        return None
    model_file = Path(record["model_file"])
    if sha256(model_file) != record["model_sha256"]:
        raise ValueError(f"{model_file} changed since the freeze")
    days = Split.of(RunInfo.load(run)).test
    if chosen == "lightgbm":
        rows = read_rows(features, days)
        s = lgb.Booster(model_file=str(model_file)).predict(matrix(rows))
        pq.write_table(
            pa.table({"day": rows["day"], "account": rows["account"], "score": np.asarray(s)}), out
        )
    else:
        model, scaler = graphsage.load(model_file)
        graphsage.score(model, scaler, features, snapshots, days, out)
    return out


def test(run: Path, features: Path, snapshots: Path, models: Path, out: Path) -> dict[str, Any]:
    record = json.loads((models / "frozen.json").read_text(encoding="utf-8"))
    done = models / f"test-done-{run.name}.json"
    if done.exists():
        raise FileExistsError(f"the one-time test has already been run on {run.name}")
    if sha256(RULE) != record["selection_rule_sha256"]:
        raise ValueError("the selection rule changed since the freeze")
    path = score_test(record, run, features, snapshots, models / f"{run.name}-test-scores.parquet")
    scores = {record["chosen"]: path} if path is not None else {}
    results = evaluate(run, features, "test", scores)
    summary: dict[str, Any] = {
        "run": run.name,
        "seed": RunInfo.load(run).seed,
        "period": "test",
        "chosen": record["chosen"],
        "note": "All figures come from the calibrated simulation (synthetic data).",
        "results": [r.summary() for r in results],
    }
    text = json.dumps(summary, indent=2) + "\n"
    out.write_text(text, encoding="utf-8")
    done.write_text(text, encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=("freeze", "test"))
    parser.add_argument("--run", type=Path, default=Path("data/sim") / MAIN_RUN)
    parser.add_argument("--features", type=Path, default=None)
    parser.add_argument("--models", type=Path, default=MODELS)
    parser.add_argument("--experiments", type=Path, default=Path("docs/experiments"))
    args = parser.parse_args(argv)
    if args.action == "freeze":
        r = freeze(
            args.experiments / "phase5_tune.json",
            args.models,
            RULE,
            args.experiments / "phase5_frozen.json",
        )
        print(f"frozen: {r['chosen']} ({r['why']})")
        return 0
    features = args.features or Path("data/features") / f"mule-{args.run.name}"
    snapshots = features.parent / f"{features.name}-snapshots"
    seed = RunInfo.load(args.run).seed
    s = test(
        args.run, features, snapshots, args.models, args.experiments / f"phase5_test_{seed}.json"
    )
    for r in s["results"]:
        print(
            f"{r['name']:>18}: ${r['dollars_forwarded_before_freeze']:>12,} before freeze"
            f" | {r['mules_found_per_review_day']:.2f} mules/review day"
        )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
