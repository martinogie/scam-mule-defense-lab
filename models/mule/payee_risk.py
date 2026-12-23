"""Phase 5 step 7: the payee's mule risk as a new input for the Phase 3 scam model (a challenger).

    uv run python -m models.mule.payee_risk refit   # monthly mule-model refits -> payee scores
    uv run python -m models.mule.payee_risk tune    # challenger vs frozen model, months 15-18
    uv run python -m models.mule.payee_risk fresh   # once, on Phase 4's fresh seed 20261220

In plain words. When a customer pays someone who banks with us, the receiving account may itself be
a mule. The mule model scores accounts every day; this module hands that score to the sending-side
scam model as one more input, `payee_mule_risk`: the payee's latest mule score from the day before
the payment or earlier (at most 30 days old). Payees at other banks, and accounts with no recent
score, have no value (LightGBM handles "missing" itself).

No look into the future, twice over:
- **Monthly expanding-window refits.** The mule scores for month m come from a mule LightGBM
  trained only on rows whose 60-day labels were known by the start of month m. A score is never
  produced by a model that saw later labels.
- **As of the previous day.** A payment on day d uses scores from days before d only.

The frozen Phase 3 files are never changed: their SHA-256 are checked against
docs/model_cards/scam_freeze.json before and after. The plan was committed before fitting
(docs/experiments/phase5_payee_risk_plan.md). Going live is Martins' decision.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import lightgbm as lgb
import numpy as np
import numpy.typing as npt
import pyarrow as pa
import pyarrow.parquet as pq

from features.definitions import NAMES
from models.mule.data import LABEL_DAYS, matrix, read_rows, sample_days
from models.mule.features import DAY, WARM_UP_DAYS
from models.mule.timeline import RunInfo
from models.scam.data import TUNE, Reports, days, run_end_ts
from models.scam.evaluate import BUDGETS, Window, auc, measure, score_window
from models.scam.train import LGBM_SETTINGS, Boosted, save

FEATURE = "payee_mule_risk"
STALE_DAYS = 30
MIN_POSITIVES = 20  # a month's refit needs at least this many labelled mule rows
DAY_BITS = 4096  # days fit in 12 bits
PHASE3 = Path("data/models/scam/full-seed20261129-24m-timing")
FREEZE = Path("docs/model_cards/scam_freeze.json")
FROZEN_FILES = {"model": "chosen.joblib", "calibrated": "chosen_calibrated.joblib"}
CHAMPION = "frozen Phase 3 model"
CHALLENGER = "with payee mule risk"

Floats = npt.NDArray[np.float64]


# ---- the mule scores, refitted monthly -------------------------------------------------------
def month_starts(run: Path) -> list[int]:
    info = RunInfo.load(run)
    month = info.month_of_day(np.arange(info.days))
    return [int(np.searchsorted(month, m)) for m in range(info.months + 1)]


def refit_scores(
    run: Path, features: Path, out: Path, last_model: Path, log: bool = True
) -> dict[str, Any]:
    """Score each month's candidate rows with a mule LightGBM trained only on rows whose labels
    were known by the month's first day. Writes day, account, score (and the training cut-off)."""
    starts = month_starts(run)
    parts, fits = [], []
    model: lgb.LGBMClassifier | None = None
    for k in range(len(starts) - 1):
        start, end = starts[k], starts[k + 1]
        cut = start - LABEL_DAYS
        if cut <= WARM_UP_DAYS:
            continue
        sample = sample_days(run, features, (WARM_UP_DAYS, cut))
        if sample.positives < MIN_POSITIVES:
            continue
        model = lgb.LGBMClassifier(**LGBM_SETTINGS)
        model.fit(sample.x, sample.y, sample_weight=sample.weight)
        try:
            rows = read_rows(features, (start, end))
        except ValueError:
            continue
        s = np.asarray(model.predict_proba(matrix(rows)), dtype=np.float64)[:, 1]
        parts.append(
            pa.table(
                {
                    "day": rows["day"],
                    "account": rows["account"],
                    "score": s,
                    "trained_before_day": np.full(rows.num_rows, cut, dtype=np.int64),
                }
            )
        )
        fits.append({"month": k + 1, "trained_before_day": cut, "positives": sample.positives})
        if log:
            print(f"month {k + 1}: trained on days < {cut} ({sample.positives} mules)", flush=True)
    if model is None or not parts:
        raise ValueError("no month had enough labelled mules to fit")
    pq.write_table(pa.concat_tables(parts), out)
    model.booster_.save_model(str(last_model))
    return {"refits": fits, "rows_scored": sum(p.num_rows for p in parts)}


@dataclass
class RiskTable:
    """Look up a payee's latest mule score from before a given day."""

    accounts: npt.NDArray[np.int64]  # sorted, distinct
    keys: npt.NDArray[np.int64]  # sorted: account row x 4096 + day
    score: Floats

    @staticmethod
    def load(path: Path) -> RiskTable:
        t = pq.read_table(path, columns=["day", "account", "score"])
        return RiskTable.of(
            t["day"].to_numpy().astype(np.int64),
            t["account"].to_numpy().astype(np.int64),
            t["score"].to_numpy().astype(np.float64),
        )

    @staticmethod
    def of(day: npt.NDArray[np.int64], account: npt.NDArray[np.int64], score: Floats) -> RiskTable:
        accounts, idx = np.unique(account, return_inverse=True)
        keys = idx.astype(np.int64) * DAY_BITS + day
        order = np.argsort(keys, kind="stable")
        return RiskTable(accounts, keys[order], score[order])

    def lookup(self, payee: npt.NDArray[np.int64], day: npt.NDArray[np.int64]) -> Floats:
        out = np.full(len(payee), np.nan)
        if len(self.accounts) == 0 or len(payee) == 0:
            return out
        pos = np.minimum(np.searchsorted(self.accounts, payee), len(self.accounts) - 1)
        found = self.accounts[pos] == payee
        before = day - 1  # scores from the previous day or earlier
        k = np.searchsorted(self.keys, pos * DAY_BITS + before, side="right") - 1
        k_ok = np.maximum(k, 0)
        hit_day = self.keys[k_ok] % DAY_BITS
        ok = (
            found
            & (k >= 0)
            & (self.keys[k_ok] // DAY_BITS == pos)
            & (before - hit_day < STALE_DAYS)
        )
        out[ok] = self.score[k_ok[ok]]
        return out

    def column(self, t: dict[str, np.ndarray]) -> Floats:
        return self.lookup(t["payee"].astype(np.int64), t["ts"].astype(np.int64) // DAY)


# ---- the challenger --------------------------------------------------------------------------
@dataclass
class Standard:
    """The frozen model, given only the standard inputs (it never sees the new column)."""

    base: Any
    name: str = CHAMPION

    def score(self, x: npt.NDArray[np.float64]) -> Floats:
        return np.asarray(self.base.score(x[:, : len(NAMES)]), dtype=np.float64)


def challenger_sample(
    folder: Path, months: range, risk: RiskTable, negative_share: float = 0.02, seed: int = 0
) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.int64], Floats, int]:
    """Exactly Phase 3's training sample (same rows, same random draws), plus the new column."""
    reports, end = Reports.load(folder), run_end_ts(folder)
    rng = np.random.default_rng(seed)
    xs, ys, ws, with_risk = [], [], [], 0
    for t in days(folder, months, reports, end):
        m, label = t["mature"], t["label"]
        keep = m & (label | (rng.random(len(m)) < negative_share))
        r = risk.column(t)[keep]
        with_risk += int(np.isfinite(r).sum())
        xs.append(np.column_stack([*(t[n][keep] for n in NAMES), r]))
        ys.append(label[keep].astype(np.int64))
        ws.append(np.where(label[keep], 1.0, 1.0 / negative_share))
    return np.concatenate(xs), np.concatenate(ys), np.concatenate(ws), with_risk


def frozen_hashes(folder: Path = PHASE3, freeze: Path = FREEZE) -> dict[str, str]:
    """Check the frozen Phase 3 files are untouched; returns their hashes."""
    want = json.loads(freeze.read_text(encoding="utf-8"))["files"]
    got = {}
    for key, name in FROZEN_FILES.items():
        got[key] = hashlib.sha256((folder / name).read_bytes()).hexdigest()
        if got[key] != want[key]:
            raise ValueError(f"frozen Phase 3 file {name} has changed")
    return got


def compare(folder: Path, months: range, models: dict[str, Any], risk: RiskTable) -> dict[str, Any]:
    w: Window = score_window(folder, months, models, extra=risk.column)
    out: dict[str, Any] = {"scored_payments": len(w.amount)}
    for name in models:
        out[name] = {
            "auc_bank": round(auc(w, name), 4),
            **{
                f"budget_{b:g}": {k: round(v, 4) for k, v in measure(w, name, b).items()}
                for b in BUDGETS
            },
        }
    return out


def _load_champion(folder: Path) -> Standard:
    return Standard(joblib.load(folder / FROZEN_FILES["model"]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=("refit", "tune", "fresh"))
    parser.add_argument("--run", type=Path, default=Path("data/sim/full-seed20261129-24m"))
    parser.add_argument(
        "--phase3", type=Path, default=Path("data/features/full-seed20261129-24m-timing")
    )
    parser.add_argument("--fresh-run", type=Path, default=Path("data/sim/full-seed20261220-6m"))
    parser.add_argument(
        "--fresh-phase3", type=Path, default=Path("data/features/full-seed20261220-6m")
    )
    parser.add_argument("--models", type=Path, default=Path("data/models/mule"))
    parser.add_argument(
        "--json", type=Path, default=Path("docs/experiments/phase5_payee_risk.json")
    )
    args = parser.parse_args(argv)
    m = args.models
    m.mkdir(parents=True, exist_ok=True)
    scores, last = m / "payee-risk-scores.parquet", m / "payee-risk-mule-lightgbm-last.txt"
    record: dict[str, Any] = (
        json.loads(args.json.read_text(encoding="utf-8")) if args.json.exists() else {}
    )
    record["note"] = "All figures come from the calibrated simulation (synthetic data)."
    before = frozen_hashes()
    if args.action == "refit":
        features = Path("data/features") / f"mule-{args.run.name}"
        record["refit"] = refit_scores(args.run, features, scores, last)
    elif args.action == "tune":
        risk = RiskTable.load(scores)
        x, y, w, with_risk = challenger_sample(args.phase3, range(1, 15), risk)
        challenger = Boosted.fit(x, y, w)
        challenger.name = CHALLENGER
        sha = save(challenger, m / "payee-risk-challenger.joblib")
        models = {CHAMPION: _load_champion(PHASE3), CHALLENGER: challenger}
        record["train"] = {
            "rows": len(y),
            "reported": int(y.sum()),
            "rows_with_payee_risk": with_risk,
            "challenger_sha256": sha,
        }
        record["tune"] = compare(args.phase3, TUNE, models, risk)
    else:
        done = m / "payee-risk-fresh-done.json"
        if done.exists():
            raise FileExistsError("the fresh-seed comparison has already been run")
        features = Path("data/features") / f"mule-{args.fresh_run.name}"
        rows = read_rows(features, (0, 10_000))
        s = lgb.Booster(model_file=str(last)).predict(matrix(rows))
        risk = RiskTable.of(
            rows["day"].to_numpy().astype(np.int64),
            rows["account"].to_numpy().astype(np.int64),
            np.asarray(s, dtype=np.float64),
        )
        challenger = joblib.load(m / "payee-risk-challenger.joblib")
        if (
            hashlib.sha256((m / "payee-risk-challenger.joblib").read_bytes()).hexdigest()
            != record["train"]["challenger_sha256"]
        ):
            raise ValueError("the challenger changed since the tune comparison")
        models = {CHAMPION: _load_champion(PHASE3), CHALLENGER: challenger}
        record["fresh"] = {
            "seed": 20261220,
            "mule_model": "the last monthly refit on seed 20261129 (no refit on the fresh seed)",
            "all_6_months": compare(args.fresh_phase3, range(1, 7), models, risk),
            "months_4_6_with_scores": compare(args.fresh_phase3, range(4, 7), models, risk),
        }
        done.write_text(json.dumps(record["fresh"], indent=2) + "\n", encoding="utf-8")
    record["frozen_phase3_sha256"] = before
    if frozen_hashes() != before:  # pragma: no cover - would mean this module wrote to them
        raise ValueError("a frozen Phase 3 file changed during the run")
    args.json.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"{args.action} done -> {args.json}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
