"""The final check: did the warning experiment recover the hidden true effects? (Phase 4 step 5)

    uv run python -m scamsim.experiment_truth --runs <main run> <replicates...>

Run ONLY after models.policy.experiment has written its estimates
(docs/experiments/phase4_estimates.json); it refuses otherwise. It is the one place outside the
agents that reads the hidden warning effects (scamsim/truth), as the plan says.

For every scam case in the analysis (first warned during the experiment months), it computes
the hidden chance that the victim stops under each arm, using the case's true scam type,
coaching, age band and whether the bank's predicted group matched (scamsim.truth.stop_chance).
The true effect of B against A is the average over those same cases of (chance under B - chance
under A); likewise C against A. That is exactly what the randomised comparison estimates. The
experiment "recovers" an effect when the true value lies inside its 95% interval.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from models.policy.experiment import ARMS, STOPPED, Cases, Run, warned_cases
from scamsim.bank import Action
from scamsim.scam_groups import GROUP_OF_TYPE, GROUPS
from scamsim.truth import load_effects

ESTIMATES = Path("docs/experiments/phase4_estimates.json")
RESULTS = Path("docs/reviews/phase4_experiment_results.md")
UPLIFT_PREDICTIONS = Path("data/uplift/predictions.npz")
UPLIFT_RESULTS = Path("docs/reviews/phase4_uplift.md")
UPLIFT_MODELS = (("two-model", "two_model"), ("causal forest", "forest"))


def case_chances(run: Run, cases: Cases) -> np.ndarray:
    """Each case's hidden chance of stopping under arms A, B and C: shape (cases, 3)."""
    effects = load_effects()
    info = {
        int(k): (bool(c), int(b))
        for k, c, b in zip(
            run.cases["case"].tolist(),
            run.cases["coached"].tolist(),
            run.cases["age_band"].tolist(),
            strict=True,
        )
    }
    chance = np.zeros((len(cases.case), 3))
    for i, (k, t, g) in enumerate(
        zip(cases.case.tolist(), cases.true_type.tolist(), cases.group.tolist(), strict=True)
    ):
        coached, band = info[int(k)]
        matched = int(g) == GROUP_OF_TYPE[str(t)]
        for arm in range(3):
            chance[i, arm] = effects.stop_chance(arm, str(t), coached, band, matched)
    return chance


def true_effects(folder: Path) -> dict[str, Any]:
    run = Run.load(folder)
    cases = warned_cases(run)
    chance = case_chances(run, cases)
    mean = chance.mean(axis=0) if len(chance) else np.full(3, np.nan)
    return {
        "run": folder.as_posix(),
        "cases": len(cases.case),
        "true_stop_chance": [float(x) for x in mean],
        "B-A": float(mean[1] - mean[0]),
        "C-A": float(mean[2] - mean[0]),
        "C-B": float(mean[2] - mean[1]),
    }


def check(estimates: list[dict[str, Any]], truths: list[dict[str, Any]]) -> list[str]:
    lines = [
        "",
        "## Hidden truth: did the experiment recover the true effects?",
        "",
        "Added after the estimates above were written (scamsim/experiment_truth.py). The true",
        "effect is the average, over the same warned cases, of the hidden chance of stopping under",
        "one arm minus another (simulator only).",
        "",
        "| Run | Contrast | Experimental estimate (95% interval) | True effect | Recovered |",
        "|---|---|---|---|---|",
    ]
    for est, tru in zip(estimates, truths, strict=True):
        for name in ("B-A", "C-A", "C-B"):
            if name not in est["main"]:
                continue
            d, lo, hi = est["main"][name]
            inside = lo <= tru[name] <= hi
            lines.append(
                f"| {Path(est['run']).name} | {name} | {100 * d:+.1f} ({100 * lo:+.1f} to "
                f"{100 * hi:+.1f}) | {100 * tru[name]:+.1f} | {'yes' if inside else 'NO'} |"
            )
    lines += ["", "True average chance of stopping, by arm (main run's warned cases):", ""]
    main = truths[0]
    lines.append(", ".join(f"{ARMS[a]} {100 * main['true_stop_chance'][a]:.1f}%" for a in range(3)))
    return lines


# --- diagnostic (Martins, stop 2, 19 Dec 2026): why does arm A sit below its true chance? ----


def warned_rows(folder: Path) -> dict[str, np.ndarray]:
    """Every warned scam payment in the experiment months (each case's first and the later ones),
    with the hidden chance that victim had of stopping at that moment and what happened."""
    run = Run.load(folder)
    o, d, effects = run.outcomes, run.decisions, load_effects()
    scam_rows = np.flatnonzero((run.sources == "scammers") & (d["action"] == Action.WARN))
    group_at = {(int(d["account"][i]), int(d["ts"][i])): int(d["group"][i]) for i in scam_rows}
    c = run.cases
    info = {
        int(k): (str(t), int(v), bool(co), int(b))
        for k, t, v, co, b in zip(
            c["case"].tolist(),
            c["scam_type"].tolist(),
            c["victim"].tolist(),
            c["coached"].tolist(),
            c["age_band"].tolist(),
            strict=True,
        )
    }
    before: dict[int, int] = defaultdict(int)  # warnings this case had before, warm-up included
    in_window: set[int] = set()
    cols: dict[str, list[Any]] = defaultdict(list)
    for j in np.argsort(o["ts"], kind="stable").tolist():
        if o["action"][j] != Action.WARN:
            continue
        k, ts = int(o["case"][j]), int(o["ts"][j])
        n_before = before[k]
        before[k] += 1
        if not run.start_ts <= ts < run.end_ts:
            continue
        t, v, coached, band = info[k]
        arm = int(o["arm"][j])
        matched = group_at.get((v, ts), -1) == GROUP_OF_TYPE[t]
        cols["arm"].append(arm)
        cols["stopped"].append(str(o["outcome"][j]) in STOPPED)
        cols["chance"].append(effects.stop_chance(arm, t, coached, band, matched))
        cols["first"].append(k not in in_window)
        cols["warned_before"].append(n_before > 0)
        cols["coached"].append(coached)
        cols["group"].append(GROUP_OF_TYPE[t])
        in_window.add(k)
    return {k: np.asarray(v) for k, v in cols.items()}


def _gap(rows: dict[str, np.ndarray], m: np.ndarray) -> tuple[int, float, float, float]:
    """Cases, measured stop rate, average hidden chance, and how many standard errors apart."""
    n = int(m.sum())
    if n == 0:
        return (0, float("nan"), float("nan"), float("nan"))
    obs, p = rows["stopped"][m], rows["chance"][m]
    sd = float(np.sqrt(np.sum(p * (1 - p))))
    z = (float(obs.sum()) - float(p.sum())) / sd if sd else float("nan")
    return (n, float(obs.mean()), float(p.mean()), z)


def diagnostic(folders: list[Path]) -> list[str]:
    per_seed = [warned_rows(f) for f in folders]
    pooled = {k: np.concatenate([r[k] for r in per_seed]) for k in per_seed[0]}

    def line(label: str, rows: dict[str, np.ndarray], m: np.ndarray) -> str:
        n, obs, exp, z = _gap(rows, m)
        return (
            f"| {label} | {n} | {100 * obs:.1f}% | {100 * exp:.1f}% | "
            f"{100 * (obs - exp):+.1f} | {z:+.1f} |"
        )

    head = [
        "| Rows | Payments | Measured stop rate | Average hidden chance | Gap, pts | Gap in SEs |",
        "|---|---|---|---|---|---|",
    ]
    lines = [
        "",
        "## Diagnostic: why arm A's measured stop rate sits below its true chance",
        "",
        "Asked for at review stop 2 (Martins, 19 Dec 2026). Diagnostic only: the estimates above",
        "are unchanged. Simulator only. 'Gap in SEs' is (stopped - sum of chances) divided by the",
        "spread expected from chance alone, so about 95% of gaps lie between -2 and +2.",
        "",
        "**1. Each arm, all three seeds together: each case's first warned payment, and every",
        "warned payment**",
        "",
        *head,
    ]
    for a in range(3):
        arm = pooled["arm"] == a
        lines.append(line(f"{ARMS[a]}, first warned payment", pooled, arm & pooled["first"]))
        lines.append(line(f"{ARMS[a]}, every warned payment", pooled, arm))
    lines += ["", "**2. Arm A by seed (first warned payment)**", "", *head]
    for f, r in zip(folders, per_seed, strict=True):
        lines.append(line(f.name, r, (r["arm"] == 0) & r["first"]))
    lines += ["", "**3. Arm A, all seeds, first warned payment, split by kind of case**", "", *head]
    a0 = (pooled["arm"] == 0) & pooled["first"]
    for label, m in (
        ("coached by the scammer", pooled["coached"]),
        ("not coached", ~pooled["coached"]),
        *((f"true group: {g}", pooled["group"] == i) for i, g in enumerate(GROUPS)),
        ("warned before (warm-up month)", pooled["warned_before"]),
        ("never warned before", ~pooled["warned_before"]),
    ):
        lines.append(line(label, pooled, a0 & m))
    lines += [
        "",
        "**4. Mix of first warned payments vs every warned payment, arm A (all seeds)**",
        "",
        "| Share | First warned payment | Every warned payment |",
        "|---|---|---|",
    ]
    every = pooled["arm"] == 0
    for label, col in (("coached", pooled["coached"]), ("warned before", pooled["warned_before"])):
        lines.append(f"| {label} | {100 * col[a0].mean():.1f}% | {100 * col[every].mean():.1f}% |")
    for i, g in enumerate(GROUPS):
        col = pooled["group"] == i
        lines.append(
            f"| true group {g} | {100 * col[a0].mean():.1f}% | {100 * col[every].mean():.1f}% |"
        )
    lines += [
        "",
        "**5. How much each arm's own gap moves the lifts (first warned payment, per seed)**",
        "",
        "Estimate minus truth = (B or C's gap) minus (A's gap).",
        "",
        "| Seed | Gap A | Gap B | Gap C | B-A moved by | C-A moved by |",
        "|---|---|---|---|---|---|",
    ]
    for f, r in zip(folders, per_seed, strict=True):
        per_arm = [_gap(r, (r["arm"] == a) & r["first"]) for a in range(3)]
        gaps = [100 * (x[1] - x[2]) for x in per_arm]
        lines.append(
            f"| {f.name} | {gaps[0]:+.1f} | {gaps[1]:+.1f} | {gaps[2]:+.1f} | "
            f"{gaps[1] - gaps[0]:+.1f} | {gaps[2] - gaps[0]:+.1f} |"
        )
    return lines


def _ranks(x: np.ndarray) -> np.ndarray:
    r = np.empty(len(x))
    r[np.argsort(x, kind="stable")] = np.arange(len(x))
    return r


def uplift_check(folders: list[Path], predictions: Path) -> list[str]:
    """Compare the held-out uplift predictions (step 7) with each case's hidden true uplift."""
    pred = np.load(predictions)
    true: dict[tuple[int, int], np.ndarray] = {}
    for f in folders:
        seed = int(json.loads((f / "manifest.json").read_text(encoding="utf-8"))["config"]["seed"])
        run = Run.load(f)
        cases = warned_cases(run)
        for k, c in zip(cases.case.tolist(), case_chances(run, cases), strict=True):
            true[(seed, int(k))] = c
    keys = list(zip(pred["seed"].tolist(), pred["case"].tolist(), strict=True))
    missing = [k for k in keys if k not in true]
    if missing:
        raise ValueError(f"{len(missing)} predicted cases not found in the runs")
    chance = np.array([true[k] for k in keys])
    lines = [
        "",
        "## Hidden truth: did the uplift models find the right cases?",
        "",
        "*Added by scamsim/experiment_truth.py --uplift after the results above were written.",
        "The hidden truth gives each case's true chance of stopping under each warning; the",
        "true uplift is the difference. The predictions are the held-out ones (each from models",
        "that never saw the case's seed).*",
        "",
        "| Comparison | Model | Correlation with true uplift | Rank correlation | True uplift,"
        " top 25% by model | True uplift, all cases | True uplift, best possible 25% |",
        "|---|---|---|---|---|---|---|",
    ]
    for pair, arm, suffix in (("C over A", 2, "c"), ("B over A", 1, "b")):
        t = chance[:, arm] - chance[:, 0]
        k = max(1, round(len(t) * 0.25))
        best = float(np.sort(t)[::-1][:k].mean())
        for label, key in UPLIFT_MODELS:
            p = pred[f"{key}_{suffix}"]
            corr = float(np.corrcoef(p, t)[0, 1]) if p.std() > 0 else float("nan")
            rank = float(np.corrcoef(_ranks(p), _ranks(t))[0, 1]) if p.std() > 0 else float("nan")
            top = float(t[np.argsort(-p, kind="stable")[:k]].mean())
            lines.append(
                f"| {pair} | {label} | {corr:.2f} | {rank:.2f} | {100 * top:+.1f} pts | "
                f"{100 * t.mean():+.1f} pts | {100 * best:+.1f} pts |"
            )
    spread = chance[:, 2] - chance[:, 0]
    lines += [
        "",
        "The true C-over-A uplift varies from case to case: the middle half of cases lie between",
        f"{100 * np.quantile(spread, 0.25):+.1f} and {100 * np.quantile(spread, 0.75):+.1f} points"
        f" (all {len(spread):,} cases, 3 seeds). A model that ranks well puts more of the true",
        "uplift in its top 25% than the average over all cases.",
    ]
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runs", type=Path, nargs="+", required=True, help="main run first")
    parser.add_argument("--estimates", type=Path, default=ESTIMATES)
    parser.add_argument("--results", type=Path, default=RESULTS)
    parser.add_argument(
        "--diagnostic", action="store_true", help="add the arm A gap diagnostic (stop 2)"
    )
    parser.add_argument("--uplift", action="store_true", help="check the step 7 uplift predictions")
    parser.add_argument("--predictions", type=Path, default=UPLIFT_PREDICTIONS)
    parser.add_argument("--uplift-results", type=Path, default=UPLIFT_RESULTS)
    args = parser.parse_args(argv)
    if args.uplift:
        if not args.predictions.exists() or not args.uplift_results.exists():
            print("The uplift results must be written first (models.uplift.uplift).")
            return 1
        text = args.uplift_results.read_text(encoding="utf-8").rstrip("\n")
        if "## Hidden truth" in text:
            print("The truth section is already there; it is added once.")
            return 1
        lines = uplift_check(args.runs, args.predictions)
        args.uplift_results.write_text(text + "\n" + "\n".join(lines) + "\n", "utf-8")
        print(f"added the uplift truth check to {args.uplift_results}")
        return 0
    if not args.estimates.exists() or not args.results.exists():
        print("The experiment's estimates must be written first (models.policy.experiment).")
        return 1
    estimates = json.loads(args.estimates.read_text(encoding="utf-8"))
    if [Path(e["run"]).name for e in estimates] != [f.name for f in args.runs]:
        print("The runs must match the estimates, in the same order.")
        return 1
    text = args.results.read_text(encoding="utf-8").rstrip("\n")
    if args.diagnostic:
        if "## Hidden truth" not in text or "## Diagnostic" in text:
            print("The diagnostic goes after the truth section, once.")
            return 1
        args.results.write_text(text + "\n" + "\n".join(diagnostic(args.runs)) + "\n", "utf-8")
        print(f"added the diagnostic to {args.results}")
        return 0
    truths = [true_effects(f) for f in args.runs]
    if "## Hidden truth" in text:
        print("The truth section is already there; it is added once.")
        return 1
    args.results.write_text(text + "\n" + "\n".join(check(estimates, truths)) + "\n", "utf-8")
    print(f"added the truth comparison to {args.results}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
