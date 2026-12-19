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
from pathlib import Path
from typing import Any

import numpy as np

from models.policy.experiment import ARMS, Run, warned_cases
from scamsim.scam_groups import GROUP_OF_TYPE
from scamsim.truth import load_effects

ESTIMATES = Path("docs/experiments/phase4_estimates.json")
RESULTS = Path("docs/reviews/phase4_experiment_results.md")


def true_effects(folder: Path) -> dict[str, Any]:
    run = Run.load(folder)
    cases = warned_cases(run)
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runs", type=Path, nargs="+", required=True, help="main run first")
    parser.add_argument("--estimates", type=Path, default=ESTIMATES)
    parser.add_argument("--results", type=Path, default=RESULTS)
    args = parser.parse_args(argv)
    if not args.estimates.exists() or not args.results.exists():
        print("The experiment's estimates must be written first (models.policy.experiment).")
        return 1
    estimates = json.loads(args.estimates.read_text(encoding="utf-8"))
    if [Path(e["run"]).name for e in estimates] != [f.name for f in args.runs]:
        print("The runs must match the estimates, in the same order.")
        return 1
    truths = [true_effects(f) for f in args.runs]
    text = args.results.read_text(encoding="utf-8").rstrip("\n")
    if "## Hidden truth" in text:
        print("The truth section is already there; it is added once.")
        return 1
    args.results.write_text(text + "\n" + "\n".join(check(estimates, truths)) + "\n", "utf-8")
    print(f"added the truth comparison to {args.results}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
