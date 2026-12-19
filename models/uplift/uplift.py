"""Phase 4 step 7: uplift models, Qini curves and the targeted warning policy.

    uv run python -m models.uplift.uplift --runs <main run> <replicate> <replicate>

Follows docs/experiments/phase4_uplift_plan.md (committed before any model was fitted): train
on two experiment seeds, score the third (three times), then compare warning policies on the
held-out predictions. It never reads the hidden warning effects; scamsim/experiment_truth.py
--uplift checks the held-out predictions against them afterwards.

All figures come from the calibrated simulation (synthetic data).
"""

from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from models.policy.costs import B_NOT_SIGNIFICANT, Params
from models.policy.experiment import AGE_BANDS, BAND_FLAG, OVERALL_FLAG
from models.uplift import policy as pol
from models.uplift.data import INPUTS, Units, concat, load_units
from models.uplift.learners import Forest, PerArm
from models.uplift.qini import bootstrap_qini, qini_coefficient, qini_curve, top_share_lift

RUNS = tuple(Path(f"data/live/full-seed{s}-27m") for s in (20261217, 20261218, 20261219))
PREDICTIONS = Path("data/uplift/predictions.npz")
Floats = npt.NDArray[np.float64]
POLICIES = ("all A", "all B", "all C", "average effects", "two-model", "causal forest")
TARGETED = ("two-model", "causal forest")
PAIRS = (("C over A", 2), ("B over A", 1))
CURVE_POINTS = 101


def held_out(u: Units) -> dict[str, Floats]:
    """Leave one seed out: every unit is predicted by models that never saw its seed."""
    n = len(u)
    out = {
        "stop_two_model": np.zeros((n, 3)),
        "uplift_forest": np.zeros((n, 2)),
        "give_up": np.zeros((n, 3)),
        "stop_average": np.zeros((n, 3)),
        "give_up_average": np.zeros((n, 3)),
    }
    for s in np.unique(u.seed).tolist():
        train, test = u.seed != s, u.seed == s
        scam, genuine = train & u.scam, train & ~u.scam
        print(f"held-out seed {s}: fitting on {int(scam.sum())} scam cases", flush=True)
        two = PerArm(seed=s).fit(u.x[scam], u.arm[scam], u.y[scam])
        forest = Forest(seed=s).fit(u.x[scam], u.arm[scam], u.y[scam])
        give = PerArm(seed=s).fit(u.x[genuine], u.arm[genuine], u.y[genuine])
        out["stop_two_model"][test] = two.predict(u.x[test])
        out["uplift_forest"][test] = forest.predict(u.x[test])
        out["give_up"][test] = give.predict(u.x[test])
        for a in range(3):
            out["stop_average"][test, a] = u.y[scam & (u.arm == a)].mean()
            out["give_up_average"][test, a] = u.y[genuine & (u.arm == a)].mean()
    return out


def stop_forest(pred: dict[str, Floats]) -> Floats:
    """Stop chance under each arm from the forest: arm A's (two-model) plus the forest's uplift."""
    base = pred["stop_two_model"][:, :1]
    return np.clip(np.column_stack([base, base + pred["uplift_forest"]]), 0.0, 1.0)


def uplift_scores(pred: dict[str, Floats]) -> dict[str, dict[str, Floats]]:
    two = pred["stop_two_model"]
    return {
        "C over A": {
            "two-model": two[:, 2] - two[:, 0],
            "causal forest": pred["uplift_forest"][:, 1],
        },
        "B over A": {
            "two-model": two[:, 1] - two[:, 0],
            "causal forest": pred["uplift_forest"][:, 0],
        },
    }


def qini_results(u: Units, pred: dict[str, Floats]) -> dict[str, Any]:
    scores = uplift_scores(pred)
    out: dict[str, Any] = {}
    for pair, arm in PAIRS:
        m = u.scam & np.isin(u.arm, (0, arm))
        treated = u.arm[m] == arm
        y = u.y[m]
        res: dict[str, Any] = {"cases": int(m.sum()), "overall_lift": _lift(y, treated)}
        for model, sc in scores[pair].items():
            s = sc[m]
            share, gain = qini_curve(s, y, treated)
            grid = np.linspace(0, 1, CURVE_POINTS)
            res[model] = {
                "qini": qini_coefficient(s, y, treated),
                "qini_95": bootstrap_qini(s, y, treated),
                "qini_by_seed": {
                    int(k): qini_coefficient(
                        s[u.seed[m] == k], y[u.seed[m] == k], treated[u.seed[m] == k]
                    )
                    for k in np.unique(u.seed[m]).tolist()
                },
                "lift_top_25": top_share_lift(s, y, treated, 0.25),
                "lift_bottom_75": _lift(
                    y[np.argsort(-s, kind="stable")[round(len(s) * 0.25) :]],
                    treated[np.argsort(-s, kind="stable")[round(len(s) * 0.25) :]],
                ),
                "curve": [float(v) for v in np.interp(grid, share, gain)],
            }
        out[pair] = res
    return out


def _lift(y: npt.NDArray[np.bool_], treated: npt.NDArray[np.bool_]) -> float:
    if treated.all() or not treated.any():
        return float("nan")
    return float(y[treated].mean() - y[~treated].mean())


def choices(params: Params, u: Units, pred: dict[str, Floats]) -> dict[str, npt.NDArray[np.int64]]:
    n = len(u)
    give = pred["give_up"]
    return {
        "all A": np.zeros(n, np.int64),
        "all B": np.ones(n, np.int64),
        "all C": np.full(n, 2, np.int64),
        "average effects": pol.choose(params, u, pred["stop_average"], pred["give_up_average"]),
        "two-model": pol.choose(params, u, pred["stop_two_model"], give),
        "causal forest": pol.choose(params, u, stop_forest(pred), give),
    }


def policy_results(params: Params, u: Units, pred: dict[str, Floats]) -> dict[str, Any]:
    picks = choices(params, u, pred)
    w = pol.weights(u)
    out: dict[str, Any] = {"policies": {}, "decisions": {}}
    for label, loss60 in (("payment amount", False), ("60-day loss", True)):
        cost = pol.realised_cost(params, u, use_loss60=loss60)
        draws = pol.bootstrap_draws(u, picks, cost, w)
        names = list(picks)
        res = {name: pol.summary(u, picks[name], cost, w) for name in names}
        for name in names:
            res[name]["cost_95"] = pol.interval(draws[:, names.index(name)])
        decisions = {}
        for t in TARGETED:
            for other in names:
                if other == t:
                    continue
                diff = draws[:, names.index(t)] - draws[:, names.index(other)]
                lo, hi = pol.interval(diff)
                seeds = res[t]["cost_per_month_by_seed"]
                lower_every_seed = all(
                    seeds[k] < res[other]["cost_per_month_by_seed"][k] for k in seeds
                )
                decisions[f"{t} vs {other}"] = {
                    "difference": res[t]["cost_per_month"] - res[other]["cost_per_month"],
                    "difference_95": (lo, hi),
                    "lower_on_every_seed": lower_every_seed,
                    "beats": lower_every_seed and hi < 0,
                }
        out["policies"][label] = res
        out["decisions"][label] = decisions
    out["guardrails"] = guardrails(u, picks, w)
    out["who_gets_C"] = who_gets(u, picks, arm=2)
    return out


def guardrails(u: Units, picks: dict[str, npt.NDArray[np.int64]], w: Floats) -> dict[str, Any]:
    base = picks["all A"]
    out: dict[str, Any] = {}
    for name, c in picks.items():
        overall = pol.give_up_rate(u, c, w) - pol.give_up_rate(u, base, w)
        by_age = {
            AGE_BANDS[b]: pol.give_up_rate(u, c, w, u.age_band == b)
            - pol.give_up_rate(u, base, w, u.age_band == b)
            for b in range(len(AGE_BANDS))
        }
        out[name] = {
            "overall": overall,
            "by_age": by_age,
            "flag": overall > OVERALL_FLAG or any(v > BAND_FLAG for v in by_age.values()),
        }
    return out


AMOUNTS = (0, 1_000, 5_000, 25_000, float("inf"))


def who_gets(u: Units, picks: dict[str, npt.NDArray[np.int64]], arm: int) -> dict[str, Any]:
    """Share of warned payments given `arm`, by payment size and by risk band."""
    out: dict[str, Any] = {}
    band = u.x[:, INPUTS.index("band")]
    for name in ("average effects", *TARGETED):
        c = picks[name]
        by_amount = {}
        for lo, hi in itertools.pairwise(AMOUNTS):
            m = (u.amount >= lo) & (u.amount < hi)
            label = f"${lo:,.0f}+" if hi == float("inf") else f"${lo:,.0f}-{hi:,.0f}"
            by_amount[label] = float((c[m] == arm).mean()) if m.any() else float("nan")
        by_band = {int(b): float((c[band == b] == arm).mean()) for b in np.unique(band).astype(int)}
        out[name] = {"by_amount": by_amount, "by_risk_band": by_band}
    return out


def analyse(u: Units, params: Params | None = None) -> tuple[dict[str, Any], dict[str, Floats]]:
    params = params or Params()
    pred = held_out(u)
    results: dict[str, Any] = {
        "seeds": [int(s) for s in np.unique(u.seed)],
        "scam_cases_by_arm": [int((u.scam & (u.arm == a)).sum()) for a in range(3)],
        "genuine_payments_by_arm": [int((~u.scam & (u.arm == a)).sum()) for a in range(3)],
        "months_per_seed": u.months,
        "costs": {
            "scale_up": params.scale_up,
            "case_handling": params.case_handling,
            "warning_genuine": params.warning_genuine,
            "delay_genuine": params.delay_genuine,
            "gives_up": params.gives_up,
        },
        "note_b": B_NOT_SIGNIFICANT,
    }
    results["qini"] = qini_results(u, pred)
    results.update(policy_results(params, u, pred))
    return results, pred


def save_predictions(u: Units, pred: dict[str, Floats], path: Path) -> None:
    """Held-out uplift predictions for the scam cases, for the truth check."""
    path.parent.mkdir(parents=True, exist_ok=True)
    m = u.scam
    scores = uplift_scores(pred)
    np.savez(
        path,
        seed=u.seed[m],
        case=u.case[m],
        two_model_c=scores["C over A"]["two-model"][m],
        two_model_b=scores["B over A"]["two-model"][m],
        forest_c=scores["C over A"]["causal forest"][m],
        forest_b=scores["B over A"]["causal forest"][m],
    )


def main(argv: list[str] | None = None) -> int:
    from models.uplift.report import write_report

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runs", type=Path, nargs="+", default=list(RUNS))
    parser.add_argument("--out", type=Path, default=Path("docs/reviews/phase4_uplift.md"))
    parser.add_argument("--json", type=Path, default=Path("docs/experiments/phase4_uplift.json"))
    parser.add_argument("--chart", type=Path, default=Path("docs/reviews/phase4_qini.svg"))
    parser.add_argument("--predictions", type=Path, default=PREDICTIONS)
    args = parser.parse_args(argv)
    u = concat([load_units(f) for f in args.runs])
    results, pred = analyse(u)
    save_predictions(u, pred, args.predictions)
    args.json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    write_report(results, args.out, args.chart)
    print(f"wrote {args.out}, {args.json}, {args.chart} and {args.predictions}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
