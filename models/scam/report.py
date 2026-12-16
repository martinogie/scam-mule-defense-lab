"""Train, tune and test the scam model, writing each step's review file (Phase 3 steps 4-7).

    uv run python -m models.scam.report train     # both candidates on months 1-14
    uv run python -m models.scam.report tune      # measure on 15-18, apply the rule, calibrate, freeze
    uv run python -m models.scam.report test      # the one-time test on 19-24 (refuses a second run)
    uv run python -m models.scam.report leakage   # shuffle checks

Inputs: data/features/<run>/ from `features.build`. Models go to data/models/scam/<run>/ (git-ignored);
the freeze record (file hashes) goes to docs/model_cards/scam_freeze.json (committed before the test).
All figures come from the calibrated simulation.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from sklearn.metrics import average_precision_score, roc_auc_score

from features.definitions import MEANING, NAMES
from models.scam.data import TEST, TRAIN, TUNE, training_sample, training_sample_by_month
from models.scam.evaluate import (
    BUDGETS,
    Window,
    alerts,
    auc,
    measure,
    precision_recall,
    score_window,
)
from models.scam.train import (
    LGBM_SETTINGS,
    Boosted,
    Calibrated,
    Logistic,
    linear_inputs,
    load,
    save,
)
from scamsim.population import AGE_BANDS

FEATURES = Path("data/features/full-seed20261129-24m-timing")
MODELS = Path("data/models/scam/full-seed20261129-24m-timing")
FREEZE = Path("docs/model_cards/scam_freeze.json")
REVIEWS = Path("docs/reviews")
PRIMARY = 0.005  # the selection rule's budget
SCAM_KIND = 1


def _pct(x: float) -> str:
    return "n/a" if x != x else f"{x:.1%}"


def table(w: Window, names: list[str]) -> list[str]:
    head = "| model | budget | alerts | value caught: reported | scam (truth) | fraud (truth) | precision: reported | truth | alerts per reported caught | scam cases caught | genuine alerts per case |"
    lines = [head, "|" + "---|" * 11]
    for name in names:
        for b in BUDGETS:
            m = measure(w, name, b)
            lines.append(
                f"| {name} | {b:.1%} | {m['alerts']:,.0f} | {_pct(m['vdr_bank'])} | {_pct(m['vdr_scam'])} | {_pct(m['vdr_fraud'])} | "
                f"{_pct(m['precision_bank'])} | {_pct(m['precision_truth'])} | {m['alerts_per_reported']:.1f} | "
                f"{m['cases_caught']:,.0f} of {m['cases_total']:,.0f} | {m['alerts_per_case']:.1f} |"
            )
    return lines


def friction(w: Window, name: str) -> list[str]:
    groups = [*AGE_BANDS, "business"]
    lines = ["| budget | " + " | ".join(groups) + " |", "|---|" + "---|" * len(groups)]
    for b in BUDGETS:
        m = measure(w, name, b)
        lines.append(
            f"| {b:.1%} | " + " | ".join(f"{m[f'friction_{g}']:.2%}" for g in groups) + " |"
        )
    return lines


def cmd_train(features: Path, models: Path) -> list[str]:
    x, y, wt, total = training_sample(features, TRAIN)
    logistic, boosted = Logistic.fit(x, y, wt), Boosted.fit(x, y, wt)
    hashes = {
        "logistic": save(logistic, models / "logistic.joblib"),
        "lightgbm": save(boosted, models / "lightgbm.joblib"),
    }
    meta = {
        "training_rows_read": total,
        "sample_rows": len(y),
        "reported_in_sample": int(y.sum()),
        "hashes": hashes,
    }
    (models / "train.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return [
        f"Months 1-14: {total:,} mature scored payments; {int(y.sum()):,} reported within 60 days "
        f"({y.sum() / total:.3%}); training sample {len(y):,} rows (every reported payment + 2% of the rest)."
    ]


def pr_auc(w: Window, names: list[str]) -> list[str]:
    m, scam = w.mature, w.kind == SCAM_KIND
    lines = [
        "| model | AUC (reported) | PR-AUC (reported) | AUC (truth scam) | PR-AUC (truth scam) |",
        "|---|---|---|---|---|",
    ]
    for n in names:
        lines.append(
            f"| {n} | {auc(w, n):.4f} | {average_precision_score(w.label[m], w.scores[n][m]):.3f} | "
            f"{auc(w, n, bank=False):.4f} | {average_precision_score(scam, w.scores[n]):.3f} |"
        )
    return lines


def cmd_tune(features: Path, models: Path, freeze: Path) -> tuple[list[str], dict[str, Any]]:
    cands = {
        "logistic regression": load(models / "logistic.joblib"),
        "LightGBM": load(models / "lightgbm.joblib"),
    }
    w = score_window(features, TUNE, cands)
    primary = {n: measure(w, n, PRIMARY) for n in cands}
    a, b = primary["logistic regression"], primary["LightGBM"]
    if abs(a["vdr_bank"] - b["vdr_bank"]) <= 0.01:
        chosen = min(primary, key=lambda n: primary[n]["alerts_per_reported"])
        why = "within 1 point on the primary measure, so the tie-break (fewer alerts per reported payment caught) decided"
    else:
        chosen = max(primary, key=lambda n: primary[n]["vdr_bank"])
        why = "higher bank-visible value detection at the 0.5% budget"
    base = cands[chosen]
    x, y, wt, _ = training_sample(features, TUNE, seed=1)
    calibrated = Calibrated.fit(base, x, y, wt)
    record: dict[str, Any] = {
        "frozen_on": str(date.today()),
        "chosen": chosen,
        "reason": why,
        "primary_measure_tune": {n: primary[n]["vdr_bank"] for n in cands},
        "files": {
            "model": save(base, models / "chosen.joblib"),
            "calibrated": save(calibrated, models / "chosen_calibrated.joblib"),
            "baseline": save(cands["logistic regression"], models / "baseline.joblib"),
        },
        "rule": "docs/model_cards/scam_selection_rule.md",
        "rule_sha256": hashlib.sha256(
            Path("docs/model_cards/scam_selection_rule.md").read_bytes()
        ).hexdigest(),
        "settings": {
            "LightGBM": {k: v for k, v in LGBM_SETTINGS.items() if k != "verbose"},
            "logistic regression": "scikit-learn LogisticRegression on standardised features, one-hot rail, log-scaled counts and times (models/scam/train.py)",
            "calibration": "isotonic regression on a weighted sample of the tune months (seed 1)",
            "training": "months 1-14: every reported payment + 2% of the rest, weighted 50",
        },
        "alert_thresholds": {
            "rule": "an alert is a payment among the top budget share of all scored payments in the window being scored; the budgets are fixed, the score cut-off follows from them",
            "budgets": list(BUDGETS),
            "tune_score_cutoffs_for_reference": {
                n: {
                    f"{bud:.1%}": float(w.scores[n][alerts(w.scores[n], bud)].min())
                    for bud in BUDGETS
                }
                for n in cands
            },
        },
        "data": {
            "features": features.as_posix(),
            "manifest_sha256": hashlib.sha256(
                (features / "manifest.json").read_bytes()
            ).hexdigest(),
            "tuned_on_months": [TUNE.start, TUNE.stop - 1],
            "test_months": [TEST.start, TEST.stop - 1],
        },
    }
    freeze.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    lines = [
        f"Tune months 15-18: {len(w.amount):,} scored payments; {int((w.label & w.mature).sum()):,} reported within 60 days; "
        f"{int((w.kind == 1).sum()):,} scam victims' payments (truth).",
        "",
        *table(w, list(cands)),
        "",
        *pr_auc(w, list(cands)),
        "",
        *precision_recall(w, list(cands), "tune months 15-18"),
        "",
        f"**Chosen by the rule: {chosen}** ({why}: logistic {_pct(a['vdr_bank'])}, LightGBM {_pct(b['vdr_bank'])}).",
        "Calibrated on the tune months (isotonic). Frozen: "
        + ", ".join(f"{k} sha256 {v[:12]}" for k, v in record["files"].items())
        + ".",
    ]
    return lines, record


def reliability(w: Window, probs: npt.NDArray[np.float64]) -> list[str]:
    m = w.mature
    p, y = probs[m], w.label[m]
    edges = [0, 0.001, 0.01, 0.05, 0.2, 1.0001]
    lines = [
        "| predicted probability | payments | mean predicted | share reported |",
        "|---|---|---|---|",
    ]
    for lo, hi in itertools.pairwise(edges):
        k = (p >= lo) & (p < hi)
        if k.any():
            lines.append(
                f"| {lo:g}-{min(hi, 1):g} | {int(k.sum()):,} | {p[k].mean():.4f} | {y[k].mean():.4f} |"
            )
    return lines


def reasons(
    base: Any, x: npt.NDArray[np.float64], top: int = 3
) -> tuple[npt.NDArray[np.float64], list[list[str]]]:
    """Per-row contributions of each feature to the score, and each row's top reasons."""
    if isinstance(base, Boosted):
        import shap

        values = np.asarray(shap.TreeExplainer(base.model).shap_values(x))
        if values.ndim == 3:
            values = values[..., 1] if values.shape[-1] == 2 else values[1]
        contrib = values.reshape(len(x), len(NAMES))
    else:
        pipe = base.model
        z = pipe[0].transform(linear_inputs(x)) * pipe[1].coef_[0]
        names = [n for n in NAMES if n != "rail"]
        contrib = np.zeros((len(x), len(NAMES)))
        for j, n in enumerate(names):
            contrib[:, NAMES.index(n)] = z[:, j]
        contrib[:, NAMES.index("rail")] = z[:, len(names) : len(names) + 6].sum(axis=1)
    out = []
    for row in contrib:
        idx = np.argsort(-row)[:top]
        out.append([MEANING[NAMES[i]] for i in idx if row[i] > 0])
    return contrib, out


def cmd_test(features: Path, models: Path, freeze: Path, months: range = TEST) -> list[str]:
    record = json.loads(freeze.read_text("utf-8"))
    done = models / "test_done.json"
    if done.exists():
        raise SystemExit("The one-time test has already been run; it is not run again.")
    for key, file in (
        ("model", "chosen.joblib"),
        ("calibrated", "chosen_calibrated.joblib"),
        ("baseline", "baseline.joblib"),
    ):
        if hashlib.sha256((models / file).read_bytes()).hexdigest() != record["files"][key]:
            raise SystemExit(f"{file} does not match the freeze record; the test is refused.")
    chosen, baseline = load(models / "chosen.joblib"), load(models / "baseline.joblib")
    calibrated = load(models / "chosen_calibrated.joblib")
    done.write_text(json.dumps({"started": str(date.today())}), encoding="utf-8")
    names = {f"{record['chosen']} (chosen)": chosen}
    if record["chosen"] != "logistic regression":
        names["logistic regression (baseline)"] = baseline
    w = score_window(features, months, {**names, "calibrated": calibrated}, keep_x=5_000)
    first = next(iter(names))
    probs = w.scores["calibrated"].astype(np.float64)
    contrib, _ = reasons(chosen, w.sample_x)
    importance = np.abs(contrib).mean(axis=0)
    top = np.argsort(-importance)[:10]
    flagged = alerts(w.scores[first], PRIMARY)
    lines = [
        f"Months {months.start}-{months.stop - 1}: {len(w.amount):,} scored payments; bank-visible figures use the {int(w.mature.sum()):,} mature ones "
        f"(months {months.start}-{months.stop - 3}, {int((w.label & w.mature).sum()):,} reported); truth: {int((w.kind == 1).sum()):,} scam victims' payments, "
        f"{int((w.kind == 2).sum()):,} unauthorised-fraud payments.",
        "",
        *table(w, list(names)),
        "",
        "AUC and PR-AUC, for reference (PR-AUC starts at the base rate for a random model):",
        "",
        *pr_auc(w, list(names)),
        "",
        *precision_recall(w, list(names), f"months {months.start}-{months.stop - 1}"),
        "",
        f"**Friction by age group** (share of genuine payments alerted, {first}):",
        "",
        *friction(w, first),
        "",
        "**Calibration on the test months** (mature payments; calibrated on the tune months):",
        "",
        *reliability(w, probs),
        "",
        "**What drives the score overall** (mean absolute contribution, 5,000 random test payments):",
        "",
        *[f"{k + 1}. {MEANING[NAMES[i]]} ({NAMES[i]})" for k, i in enumerate(top)],
        "",
        f"Alerts at the 0.5% budget: {int(flagged.sum()):,}.",
    ]
    done.write_text(json.dumps({"started": str(date.today()), "finished": True}), encoding="utf-8")
    return lines


def example_reasons(features: Path, models: Path, month: int = TEST.start, n: int = 5) -> list[str]:
    """Plain-English reasons for a few high-scoring test payments (after the test)."""
    from models.scam.data import Reports, days, run_end_ts

    chosen = load(models / "chosen.joblib")
    reports, end = Reports.load(features), run_end_ts(features)
    t = next(iter(days(features, range(month, month + 1), reports, end)))
    x = np.column_stack([t[k] for k in NAMES])
    s = chosen.score(x)
    idx = np.argsort(-s)[:n]
    _, why = reasons(chosen, x[idx])
    return [
        f"- score {s[i]:.3f}, ${t['amount_cents'][i] / 100:,.0f}: " + "; ".join(r)
        for i, r in zip(idx, why, strict=True)
    ]


# Label-shuffle pass bar (approved by Martins on 11 Dec 2026, fixed before the run).
SHUFFLES = (3, 4, 5, 6, 7)
SHUFFLED_VS_SHUFFLED = (0.45, 0.55)  # average AUC against shuffled tune labels
SHUFFLED_VS_REAL_MAX = 0.75  # average AUC against real tune labels


def shuffled_tune_labels(w: Window, seed: int) -> npt.NDArray[np.bool_]:
    """The tune window's labels shuffled among its mature payments (same count of positives)."""
    rng = np.random.default_rng(1_000 + seed)
    out = w.label.copy()
    rows = np.flatnonzero(w.mature)
    out[rows] = rng.permutation(out[rows])
    return out


def shuffle_verdict(vs_shuffled: list[float], vs_real: list[float]) -> tuple[bool, str]:
    a, b = float(np.mean(vs_shuffled)), float(np.mean(vs_real))
    lo, hi = SHUFFLED_VS_SHUFFLED
    ok = lo <= a <= hi and b < SHUFFLED_VS_REAL_MAX
    text = (
        f"against shuffled tune labels: average AUC {a:.3f} (shuffles: "
        f"{', '.join(f'{v:.3f}' for v in vs_shuffled)}; bar {lo}-{hi}); against real tune labels: "
        f"average AUC {b:.3f} (shuffles: {', '.join(f'{v:.3f}' for v in vs_real)}; bar below "
        f"{SHUFFLED_VS_REAL_MAX}). **{'PASS' if ok else 'FAIL'}**"
    )
    return ok, text


def cmd_leakage(features: Path, models: Path = MODELS) -> list[str]:
    """Shuffling the labels must leave nothing to learn (pass bar: SHUFFLED_VS_SHUFFLED and
    SHUFFLED_VS_REAL_MAX, over the shuffles in SHUFFLES)."""
    # Labels are shuffled among each day's mature payments BEFORE the 2% sampling (Martins, 8 Dec
    # 2026), so the sample is built exactly as in real training. Shuffling only inside the sample
    # (every reported payment + 2% of the rest) left the real scams mostly labelled "not scam" and
    # taught the model to score them low (AUC 0.31, not ~0.5).
    if (models / "lightgbm.joblib").exists():
        real = load(models / "lightgbm.joblib")
    else:
        x, y, wt, _, _ = training_sample_by_month(features, TRAIN)
        real = Boosted.fit(x, y, wt)
    shuffled = {}
    for seed in SHUFFLES:
        xs, ys, ws, _, _ = training_sample_by_month(features, TRAIN, shuffle_seed=seed)
        shuffled[f"shuffle {seed}"] = Boosted.fit(xs, ys, ws)
    w = score_window(features, range(15, 16), {"real": real, **shuffled})
    vs_real = [auc(w, name) for name in shuffled]
    vs_shuffled = []
    for seed, name in zip(SHUFFLES, shuffled, strict=True):
        m = w.mature
        y_tune = shuffled_tune_labels(w, seed)[m]
        vs_shuffled.append(float(roc_auc_score(y_tune, w.scores[name][m])))
    _, verdict = shuffle_verdict(vs_shuffled, vs_real)
    from models.scam.leakage import HISTORY, check

    t = check()
    return [
        "**Pass bar for the label-shuffle check** (approved by Martins on 11 Dec 2026 and written here "
        "before the check was run): labels are shuffled among each day's mature payments before the 2% "
        "sampling, a LightGBM is trained on that sample, and the tune month (month 15) is scored, over "
        f"{len(SHUFFLES)} shuffles:",
        f"- shuffled model against **shuffled** tune labels: average AUC between **{SHUFFLED_VS_SHUFFLED[0]} "
        f"and {SHUFFLED_VS_SHUFFLED[1]}**;",
        f"- shuffled model against **real** tune labels: average AUC **below {SHUFFLED_VS_REAL_MAX}**.",
        "",
        f"1. **Labels shuffled** (full size; the real model scores AUC {auc(w, 'real'):.3f} on the same "
        f"month): {verdict}",
        "2. **Time shuffled** (dev size, 12 months; each account's event times shuffled among its own events, "
        "features rebuilt offline, the same LightGBM trained on days 1-243 and scored on the rest against labels "
        f"from the real times): AUC {t.auc_shuffled:.3f} shuffled against {t.auc_real:.3f} in real order "
        f"({t.reported_test:,} reported among {t.payments_test:,} test payments). With only the {len(HISTORY)} features "
        f"that depend on the order of events: AUC {t.history_shuffled:.3f} shuffled against {t.history_real:.3f} in real "
        "order. The time-order features lose their power when time is shuffled, as they should; the full model keeps "
        "much of its power because the session signals, amount and rail don't depend on time order.",
        "3. **No future data:** features for the first 10 days are identical whether or not later days exist "
        "(features/tests/test_features.py::test_features_use_no_future).",
        "4. **Live and offline match:** every feature agrees to within 1e-6 between the live and offline code "
        "(features/tests/test_features.py::test_live_and_offline_features_match).",
        "5. **No truth in training:** models/scam/train.py and data.py never read the truth folder, and nothing in "
        "features/ or models/ imports scamsim.truth (models/scam/tests/test_leakage.py, scamsim/tests/test_truth.py).",
        "6. **Label maturity:** a payment is used only once 60 days have passed, and labelled only by a report within "
        "those 60 days (models/scam/tests/test_data.py).",
    ]


def write(path: Path, title: str, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = [
        f"# {title}",
        "",
        "All figures come from the **calibrated simulation** (full size, seed 20261129, 24 months).",
        "",
        *lines,
    ]
    path.write_text("\n".join(body) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=["train", "tune", "test", "leakage"])
    parser.add_argument("--features", type=Path, default=FEATURES)
    parser.add_argument("--models", type=Path, default=MODELS)
    parser.add_argument("--freeze", type=Path, default=FREEZE)
    parser.add_argument("--reviews", type=Path, default=REVIEWS)
    args = parser.parse_args(argv)
    args.models.mkdir(parents=True, exist_ok=True)
    if args.step == "train":
        lines = cmd_train(args.features, args.models)
        write(
            args.reviews / "phase3_training.md",
            "Phase 3 step 5: training the two candidates",
            lines,
        )
    elif args.step == "tune":
        lines, _ = cmd_tune(args.features, args.models, args.freeze)
        write(
            args.reviews / "phase3_tuning.md",
            "Phase 3 step 6: tuning months and the frozen choice",
            lines,
        )
    elif args.step == "test":
        lines = cmd_test(args.features, args.models, args.freeze)
        lines += [
            "",
            "**Example reasons** (highest-scoring payments of month 19):",
            "",
            *example_reasons(args.features, args.models),
        ]
        write(
            args.reviews / "phase3_test_results.md",
            "Phase 3 step 7: the one-time test (months 19-24)",
            lines,
        )
    else:
        lines = cmd_leakage(args.features, args.models)
        write(args.reviews / "phase3_leakage_checks.md", "Phase 3 step 4: leakage checks", lines)
    print("\n".join(lines))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
