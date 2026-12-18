"""Proposed risk-band cut-offs for the bank's live policy (Phase 4 step 2). Tune months only.

    uv run python -m models.scam.live_bands

The live policy (scamsim/live_bank.py) sorts every scored payment into a risk band by its Phase 4
calibrated probability (the chance it is reported as a scam or fraud within 60 days):

| Band | Payments (share of all scored payments) | What the bank does |
|---|---|---|
| very high | the top 0.1% | always held and called; never in the experiment |
| high | the next 0.4% (top 0.5%) | warned; experiment arm A, B or C |
| elevated | the next 0.5% (top 1%) | warned; experiment arm A, B or C |
| low | the rest | allowed |

The shares are Phase 3's three alert budgets (0.1%, 0.5%, 1%). Live, the bank can't rank a whole
month before deciding, so each budget becomes a fixed probability cut-off: the score at that
budget on the tune months (15-18). This script measures those cut-offs, then counts per band
(final rails only, where the bank warns or holds) the payments, the reported payments and, from
the simulation's hidden truth, the scam payments and cases by the bank's predicted scam group.
Those counts feed the power calculation (Phase 4 step 3).

The test months (19-24) are not read. All figures come from the calibrated simulation.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np

from features.build import read_parts
from features.definitions import NAMES
from models.scam.data import TUNE, Reports, days, run_end_ts
from models.scam.recalibrate import load_phase4
from scamsim.bank import FINAL_RAILS
from scamsim.scam_groups import GROUPS, predict_group

FEATURES = Path("data/features/full-seed20261129-24m-timing")
MODELS = Path("data/models/scam/full-seed20261129-24m-timing")
OUT = Path("docs/model_cards/scam_phase4_bands.json")
BUDGETS = (0.001, 0.005, 0.01)  # very high / high / elevated: top share of all scored payments
BAND_NAMES = ("low", "elevated", "high", "very high")
SCAM = 1


def cutoffs(p: np.ndarray, budgets: tuple[float, ...] = BUDGETS) -> list[float]:
    """The probability at each budget: payments scoring at or above it are (about) that top share.
    Returned from the smallest budget (highest cut-off) to the largest."""
    s = np.sort(p)[::-1]
    return [float(s[max(int(np.ceil(b * len(s))) - 1, 0)]) for b in budgets]


def band_of(p: np.ndarray, cuts: list[float]) -> np.ndarray:
    """0 low, 1 elevated, 2 high, 3 very high (cuts: very high, high, elevated)."""
    very, high, elevated = cuts
    return np.where(p >= very, 3, np.where(p >= high, 2, np.where(p >= elevated, 1, 0)))


def run(features: Path, models: Path, out: Path) -> dict[str, Any]:
    model = load_phase4(models / "phase4_calibrated.joblib")
    reports, end = Reports.load(features), run_end_ts(features)
    truth = read_parts(features / "truth", "scored")
    t_ids = np.asarray(truth["event_id"], dtype=np.int64)
    order = np.argsort(t_ids)
    t_ids, t_kind, t_case = (
        t_ids[order],
        np.asarray(truth["kind"])[order],
        np.asarray(truth["case"])[order],
    )
    cols: dict[str, list[np.ndarray]] = {
        k: [] for k in ("p", "rail", "label", "kind", "case", "group", "month")
    }
    for month in TUNE:
        for t in days(features, range(month, month + 1), reports, end):
            x = np.column_stack([t[n] for n in NAMES])
            cols["p"].append(model.score(x))
            cols["rail"].append(t["rail"].astype(np.int64))
            cols["label"].append(t["label"])
            pos = np.minimum(np.searchsorted(t_ids, t["event_id"]), len(t_ids) - 1)
            hit = t_ids[pos] == t["event_id"]
            cols["kind"].append(np.where(hit, t_kind[pos], 0))
            cols["case"].append(np.where(hit, t_case[pos], -1))
            cols["group"].append(
                predict_group(
                    t["on_call"],
                    t["remote_access"],
                    t["prior_payments_to_payee"],
                    t["amount_cents"],
                )
            )
            cols["month"].append(np.full(len(x), month))
    c = {k: np.concatenate(v) for k, v in cols.items()}
    cuts = cutoffs(c["p"])
    band = band_of(c["p"], cuts)
    final = np.isin(c["rail"], FINAL_RAILS)
    scam = c["kind"] == SCAM
    months = len(TUNE)
    per_band = []
    for b in range(4):
        inb = band == b
        f = inb & final
        row: dict[str, Any] = {
            "band": BAND_NAMES[b],
            "share_of_scored": float(inb.mean()),
            "final_rail_payments_per_month": float(f.sum() / months),
            "reported_per_month": float((f & c["label"]).sum() / months),
            "scam_payments_per_month (truth)": float((f & scam).sum() / months),
            "scam_cases_per_month (truth)": float(len(np.unique(c["case"][f & scam])) / months),
            "scam_cases_per_month_by_predicted_group (truth)": {
                g: float(len(np.unique(c["case"][f & scam & (c["group"] == i)])) / months)
                for i, g in enumerate(GROUPS)
            },
        }
        per_band.append(row)
    warned = (band >= 1) & (band <= 2) & final
    result = {
        "fitted_on_months": [TUNE.start, TUNE.stop - 1],
        "model": "phase4_calibrated.joblib",
        "budgets": {"very high": BUDGETS[0], "high": BUDGETS[1], "elevated": BUDGETS[2]},
        "cutoffs": {"very high": cuts[0], "high": cuts[1], "elevated": cuts[2]},
        "scored_payments_per_month": float(len(c["p"]) / months),
        "bands": per_band,
        "warned_scam_cases_per_month (truth, elevated + high)": float(
            len(np.unique(c["case"][warned & scam])) / months
        ),
        "status": "PROPOSED cut-offs; decided at Phase 4 review stop 1 with the power calculation",
        "note": "All figures come from the calibrated simulation. Tune months only.",
    }
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--features", type=Path, default=FEATURES)
    parser.add_argument("--models", type=Path, default=MODELS)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    print(json.dumps(run(args.features, args.models, args.out), indent=2))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
