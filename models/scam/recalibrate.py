"""A new probability calibration for Phase 4, fitted on the tune months (15-18) only.

    uv run python -m models.scam.recalibrate

Why: the calibration frozen in Phase 3 was fitted on a sample (every reported payment + 2% of the
rest, weighted 50). At the top that sample is thin, so the frozen probabilities run high (0.2-1
band: 0.37 predicted against 0.29 reported on the tune months). Phase 4's expected-cost policy
needs probabilities it can multiply by dollars, so a new calibration is fitted here on EVERY
tune-month payment, with no sampling.

What it does NOT change: the frozen Phase 3 model, its frozen calibration and the Phase 3 test
results. It reads the frozen model's raw scores and fits a separate mapping from score to
probability, saved beside the frozen files with its own hash.

How the method is chosen (fixed before fitting): isotonic regression and Platt scaling (a logistic
curve on the log-odds of the raw score) are each fitted on three tune months and scored on the
fourth, four times over. The one with the lower average log loss on the held-out months wins. It is
then refitted on all four months. The before/after reliability tables use the held-out fits, so
they show how the calibration does on payments it did not see.

The probability means: the chance the payment is reported as a scam or unauthorised fraud within
60 days. Scams that are never reported don't count, so the true scam probability is higher.
Reads only months 15-18. Training code never imports this module's outputs.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss

from models.scam.data import TUNE
from models.scam.evaluate import score_window
from models.scam.report import FEATURES, FREEZE, MODELS, write
from models.scam.train import load, save

OUT = Path("docs/model_cards/scam_phase4_calibration.json")
EDGES = (0.0, 0.001, 0.01, 0.05, 0.2, 0.5, 1.0001)
EPS = 1e-7
Floats = npt.NDArray[np.float64]


def _logit(p: Floats) -> Floats:
    p = np.clip(p, EPS, 1 - EPS)
    return np.asarray(np.log(p / (1 - p)), dtype=np.float64)


@dataclass
class Isotonic:
    iso: IsotonicRegression
    name: str = "isotonic"

    @staticmethod
    def fit(raw: Floats, y: npt.NDArray[np.bool_]) -> Isotonic:
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
        iso.fit(raw, y.astype(np.float64))
        return Isotonic(iso)

    def prob(self, raw: Floats) -> Floats:
        return np.asarray(self.iso.predict(raw), dtype=np.float64)


@dataclass
class Platt:
    lr: LogisticRegression
    name: str = "Platt"

    @staticmethod
    def fit(raw: Floats, y: npt.NDArray[np.bool_]) -> Platt:
        lr = LogisticRegression(C=1e6, max_iter=1000)
        lr.fit(_logit(raw).reshape(-1, 1), y.astype(np.int64))
        return Platt(lr)

    def prob(self, raw: Floats) -> Floats:
        return np.asarray(self.lr.predict_proba(_logit(raw).reshape(-1, 1))[:, 1], dtype=np.float64)


METHODS: dict[str, Any] = {"isotonic": Isotonic, "Platt": Platt}


@dataclass
class PhaseFourCalibration:
    """The frozen Phase 3 model's raw score, mapped to a probability by the chosen method."""

    base: Any
    mapping: Any

    @property
    def name(self) -> str:
        return f"{self.base.name}, Phase 4 calibration ({self.mapping.name})"

    def score(self, x: Floats) -> Floats:
        p = self.mapping.prob(np.asarray(self.base.score(x), dtype=np.float64))
        return np.asarray(p, dtype=np.float64)


def load_phase4(path: Path) -> PhaseFourCalibration:
    """Load phase4_calibrated.joblib from any module.

    The file was saved while this module ran as a script, so it names its classes as
    `__main__.PhaseFourCalibration` (and `__main__.Isotonic`). The frozen file is kept unchanged
    (its SHA-256 is recorded); instead, those names are made available before loading it.
    """
    import __main__

    for cls in (PhaseFourCalibration, Isotonic, Platt):
        if not hasattr(__main__, cls.__name__):
            setattr(__main__, cls.__name__, cls)
    model: PhaseFourCalibration = load(path)
    return model


def reliability(probs: dict[str, Floats], y: npt.NDArray[np.bool_]) -> list[str]:
    """Per probability band: payments, mean predicted per column, and the share reported."""
    names = list(probs)
    head = "| band (by the frozen calibration) | payments | " + " | ".join(
        f"{n}: mean predicted" for n in names
    )
    lines = [head + " | share reported |", "|---|---|" + "---|" * (len(names) + 1)]
    ref = probs[names[0]]
    for lo, hi in itertools.pairwise(EDGES):
        m = (ref >= lo) & (ref < hi)
        if not m.any():
            continue
        cells = " | ".join(f"{probs[n][m].mean():.4f}" for n in names)
        lines.append(f"| {lo:g}-{min(hi, 1):g} | {int(m.sum()):,} | {cells} | {y[m].mean():.4f} |")
    return lines


def held_out(
    raw: list[Floats], y: list[npt.NDArray[np.bool_]], method: str
) -> tuple[Floats, float]:
    """Fit on all months but one and predict the one left out; return predictions and log loss."""
    preds, losses = [], []
    for k in range(len(raw)):
        fit_raw = np.concatenate([r for j, r in enumerate(raw) if j != k])
        fit_y = np.concatenate([v for j, v in enumerate(y) if j != k])
        p = METHODS[method].fit(fit_raw, fit_y).prob(raw[k])
        preds.append(p)
        losses.append(log_loss(y[k], np.clip(p, EPS, 1 - EPS), labels=[False, True]))
    return np.concatenate(preds), float(np.mean(losses))


def run(features: Path, models: Path, freeze: Path, out: Path) -> list[str]:
    record = json.loads(freeze.read_text("utf-8"))
    for key, file in (("model", "chosen.joblib"), ("calibrated", "chosen_calibrated.joblib")):
        if hashlib.sha256((models / file).read_bytes()).hexdigest() != record["files"][key]:
            raise SystemExit(f"{file} does not match the Phase 3 freeze record; stopping.")
    chosen, frozen = load(models / "chosen.joblib"), load(models / "chosen_calibrated.joblib")
    raw, frozen_p, y = [], [], []
    for month in TUNE:  # one window per month, for the held-out fits
        w = score_window(features, range(month, month + 1), {"raw": chosen, "frozen": frozen})
        m = w.mature
        raw.append(w.scores["raw"][m].astype(np.float64))
        frozen_p.append(w.scores["frozen"][m].astype(np.float64))
        y.append(w.label[m])
    yy = np.concatenate(y)
    before = np.concatenate(frozen_p)
    held = {name: held_out(raw, y, name) for name in METHODS}
    chosen_method = min(held, key=lambda n: held[n][1])
    mapping = METHODS[chosen_method].fit(np.concatenate(raw), yy)
    sha = save(PhaseFourCalibration(chosen, mapping), models / "phase4_calibrated.joblib")
    frozen_loss = log_loss(yy, np.clip(before, EPS, 1 - EPS), labels=[False, True])
    meta = {
        "fitted_on_months": [TUNE.start, TUNE.stop - 1],
        "payments": len(yy),
        "reported": int(yy.sum()),
        "method": chosen_method,
        "choice": "lower mean log loss on the held-out tune month (fit on 3, score the 4th)",
        "held_out_log_loss": {n: held[n][1] for n in held},
        "frozen_calibration_log_loss": float(frozen_loss),
        "file": "phase4_calibrated.joblib",
        "sha256": sha,
        "base_model_sha256": record["files"]["model"],
        "meaning": "chance the payment is reported as a scam or unauthorised fraud within 60 days",
    }
    out.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    probs = {"frozen (Phase 3)": before, **{f"{n} (held out)": held[n][0] for n in held}}
    return [
        f"Tune months 15-18: {len(yy):,} scored payments, {int(yy.sum()):,} reported within "
        "60 days. The test months 19-24 were not read; the frozen Phase 3 files are unchanged "
        "(hashes checked).",
        "",
        "**Reliability, before and after** (each new method is fitted on three tune months "
        "and shown on the fourth, so these are payments it did not see; bands are set by the "
        "frozen calibration):",
        "",
        *reliability(probs, yy),
        "",
        "**Log loss** (lower is better): frozen calibration "
        f"{frozen_loss:.5f}; held out: " + ", ".join(f"{n} {held[n][1]:.5f}" for n in held) + ".",
        "",
        f"**Chosen: {chosen_method}** (lower held-out log loss, the rule set before fitting). "
        "Refitted on all four tune months and saved as phase4_calibrated.joblib "
        f"(sha256 {sha[:12]}).",
        "",
        "The probability is the chance the payment is reported as a scam or unauthorised fraud "
        "within 60 days. Unreported scams are not counted, so the true scam probability is higher.",
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--features", type=Path, default=FEATURES)
    parser.add_argument("--models", type=Path, default=MODELS)
    parser.add_argument("--freeze", type=Path, default=FREEZE)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--reviews", type=Path, default=Path("docs/reviews"))
    args = parser.parse_args(argv)
    lines = run(args.features, args.models, args.freeze, args.out)
    write(
        args.reviews / "phase4_calibration.md",
        "Phase 4 preparation: probability calibration on the tune months",
        lines,
    )
    print("\n".join(lines))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
