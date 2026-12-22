"""Phase 5: the baselines, LightGBM and GraphSAGE on the tune months, in plain words.

    uv run python -m models.mule.report

Reads docs/experiments/phase5_tune.json (models/mule/evaluate.py), phase5_lightgbm.json
(models/mule/train.py), phase5_graphsage.json (models/mule/graphsage.py, if present) and
phase5_features.json (the feature build's summary), and writes docs/reviews/phase5_tune.md.
Every number is computed; none typed in.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from models.mule.features import FEATURES
from models.mule.review import LOOKALIKES, OTHER

SIMPLER_FIRST = ("rules", "lightgbm", "graphsage")
CLOSE = 0.05


def choose(results: list[dict[str, Any]]) -> tuple[str, str]:
    """Apply the committed selection rule (docs/model_cards/mule_selection_rule.md) to the
    candidates present. Returns (winner, the reason in plain words)."""
    by = {r["name"]: r for r in results if r["name"] in SIMPLER_FIRST}
    if "rules" not in by:
        raise ValueError("the rules baseline is missing")
    floor = by["rules"]["mules_found_per_review_day"]
    ok = [n for n in SIMPLER_FIRST if n in by and by[n]["mules_found_per_review_day"] >= floor]
    best = min(ok, key=lambda n: by[n]["dollars_forwarded_before_freeze"])
    lowest = by[best]["dollars_forwarded_before_freeze"]
    close = [n for n in ok if by[n]["dollars_forwarded_before_freeze"] <= lowest * (1 + CLOSE)]
    winner = close[0]  # SIMPLER_FIRST order
    dropped = [n for n in by if n not in ok]
    why = "fewest dollars forwarded before the freeze among those finding at least as many mules"
    why += " per review day as the rules"
    if winner != best:
        why = f"{best} was lowest, but {winner} is within 5% of it and simpler"
    if dropped:
        why += f" ({', '.join(dropped)} found fewer mules per review day than the rules)"
    return winner, why


def _usd(x: float) -> str:
    return f"${x:,.0f}"


def write(
    tune: dict[str, Any],
    lgbm: dict[str, Any],
    feats: dict[str, Any],
    out: Path,
    sage: dict[str, Any] | None = None,
) -> None:
    results = tune["results"]
    today = next(r for r in results if r["name"] == "today's process")
    winner, why = choose(results)
    lines = [
        "# Phase 5: the baselines, LightGBM and GraphSAGE on the tune months",
        "",
        "*All figures come from the calibrated simulation (synthetic data): seed 20261129, tune"
        " months 15-18. This is the tune period only; the one-time test (months 19-24) has not"
        " been run.*",
        "",
        "## The daily features",
        "",
        f"- {feats['rows']:,} candidate rows (account-days) from day {feats['first_day']} to day"
        f" {feats['last_day']}, built in {feats['seconds'] / 60:.0f} minutes,"
        f" {feats['bytes'] / 1e6:.0f} MB on disk; {len(FEATURES)} features.",
        "- Leakage tests pass: dropping later events, removing mules learned from day d on, and"
        " shuffling time (models/mule/tests/test_features.py).",
        "",
        "## LightGBM training (build months, labels at least 60 days old)",
        "",
        f"- {lgbm['rows_before_sampling']:,} rows, {lgbm['positive_rows']:,} labelled mule"
        f" (the bank learned of the account within 60 days); trained on"
        f" {lgbm['rows_trained_on']:,} after keeping 5% of the rest.",
        "- Features that mattered most (share of the model's total gain): "
        + ", ".join(
            f"{name} {100 * share:.0f}%"
            for name, share in list(lgbm["importance_gain_share"].items())[:8]
        )
        + ".",
        "",
        *_sage_lines(sage),
        "## The review queue on the tune months (10 reviews a day)",
        "",
        "| | Today's process | " + " | ".join(r["name"] for r in results[1:]) + " |",
        "|---|---" + "|---" * (len(results) - 1) + "|",
        "| Dollars forwarded before the freeze | "
        + " | ".join(_usd(r["dollars_forwarded_before_freeze"]) for r in results)
        + " |",
        "| Share of mule dollars stopped | "
        + " | ".join(f"{100 * _stopped(r):.1f}%" for r in results)
        + " |",
        "| Mules found per review day | "
        + " | ".join(f"{r['mules_found_per_review_day']:.2f}" for r in results)
        + " |",
        "| Accounts reviewed | " + " | ".join(f"{r['reviewed']:,}" for r in results) + " |",
        "| Time to detect, median days | "
        + " | ".join(_days(r["detect_days_median"]) for r in results)
        + " |",
        "| Time to detect, 90th percentile | "
        + " | ".join(_days(r["detect_days_p90"]) for r in results)
        + " |",
        "| Mules caught within the period | "
        + " | ".join(f"{r['detected_in_period']} of {r['mules_started']}" for r in results)
        + " |",
        *[
            f"| False alarms: {kind} | "
            + " | ".join(str(r["false_alarms"][kind]) for r in results)
            + " |"
            for kind in (*LOOKALIKES, OTHER)
        ],
        "| Honest accounts wrongly frozen | "
        + " | ".join(str(r["wrongly_frozen"]) for r in results)
        + " |",
        "",
        "With no freezes at all, mules would have forwarded"
        f" {_usd(today['dollars_forwarded_no_freeze'])} in these four months.",
        "",
        "## What the committed rule picks",
        "",
        f"**{winner}**: {why}.",
        "",
        "The choice is then frozen (file hashes recorded, docs/experiments/phase5_frozen.json)"
        " before the one-time test on months 19-24.",
    ]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _sage_lines(sage: dict[str, Any] | None) -> list[str]:
    if sage is None:
        return ["GraphSAGE has not been trained.", ""]
    s = sage["settings"]
    return [
        "## GraphSAGE training (weekly snapshots of the build months)",
        "",
        f"- {sage['snapshots_trained_on']} weekly snapshots, {sage['rows_trained_on']:,} candidate"
        f" rows, {sage['positive_rows']:,} labelled mule; {s['layers']} layers of {s['hidden']},"
        f" {s['epochs']} passes, {sage['train_seconds'] / 60:.0f} minutes on the PC's CPU.",
        "- Loss by pass: " + ", ".join(f"{x:.4f}" for x in sage["loss_by_epoch"]) + ".",
        "- Each link carries: " + ", ".join(sage["edge_inputs"]).replace("_", " ") + ".",
        "",
    ]


def _stopped(r: dict[str, Any]) -> float:
    total = max(float(r["dollars_forwarded_no_freeze"]), 1.0)
    return 1.0 - float(r["dollars_forwarded_before_freeze"]) / total


def _days(x: float | None) -> str:
    return "-" if x is None else f"{x:.1f}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--experiments", type=Path, default=Path("docs/experiments"))
    parser.add_argument("--out", type=Path, default=Path("docs/reviews/phase5_tune.md"))
    args = parser.parse_args(argv)

    def load(name: str) -> dict[str, Any]:
        data: dict[str, Any] = json.loads((args.experiments / name).read_text(encoding="utf-8"))
        return data

    sage = (
        load("phase5_graphsage.json")
        if (args.experiments / "phase5_graphsage.json").exists()
        else None
    )
    write(
        load("phase5_tune.json"),
        load("phase5_lightgbm.json"),
        load("phase5_features.json"),
        args.out,
        sage,
    )
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
