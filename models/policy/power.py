"""Power calculation for the Phase 4 warning experiment (Phase 4 step 3).

    uv run python -m models.policy.power --cases-per-arm-per-month 17

The question: how many warned scam cases per arm are needed to detect a better warning?

- **The test:** a two-sided comparison of two proportions (the share of warned scam victims who
  stop), using the usual normal approximation with the pooled variance under "no difference".
- **Two main comparisons:** arm B against arm A, and arm C against arm A. Holm's method keeps the
  overall false-alarm rate at 5%; for planning, each comparison is sized at 2.5% (the stricter of
  Holm's two levels), so the plan is safe whichever comparison comes first.
- **The planning effect:** 18% stop under the generic warning and 28% under a better one. This is
  the blueprint's planning assumption, not the simulator's hidden settings, which the analysis
  never reads.

Only the standard library is used (statistics.NormalDist).
"""

from __future__ import annotations

import argparse
import math
from statistics import NormalDist

Z = NormalDist()


def n_per_arm(p1: float, p2: float, alpha: float = 0.05, power: float = 0.80) -> int:
    """Cases per arm to tell p1 from p2 (two-sided test at `alpha`, with `power`)."""
    if not (0 < p1 < 1 and 0 < p2 < 1) or p1 == p2:
        raise ValueError("need two different proportions between 0 and 1")
    za, zb = Z.inv_cdf(1 - alpha / 2), Z.inv_cdf(power)
    pbar = (p1 + p2) / 2
    top = za * math.sqrt(2 * pbar * (1 - pbar)) + zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))
    return math.ceil((top / (p2 - p1)) ** 2)


def power_at(n: int, p1: float, p2: float, alpha: float = 0.05) -> float:
    """The chance of detecting p1 -> p2 with n cases per arm (two-sided, normal approximation)."""
    za = Z.inv_cdf(1 - alpha / 2)
    pbar = (p1 + p2) / 2
    null_sd = math.sqrt(2 * pbar * (1 - pbar) / n)
    alt_sd = math.sqrt((p1 * (1 - p1) + p2 * (1 - p2)) / n)
    return Z.cdf((abs(p2 - p1) - za * null_sd) / alt_sd)


def smallest_detectable(n: int, p1: float, alpha: float = 0.05, power: float = 0.80) -> float:
    """The smallest p2 above p1 that n cases per arm detect with `power` (by halving)."""
    lo, hi = p1, 0.999
    if power_at(n, p1, hi, alpha) < power:
        return float("nan")
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if power_at(n, p1, mid, alpha) < power else (lo, mid)
    return hi


def months_needed(n: int, cases_per_arm_per_month: float, margin: float = 0.15) -> int:
    """Experiment months to collect n cases per arm, with a safety margin for a slow month."""
    if cases_per_arm_per_month <= 0:
        raise ValueError("cases per month must be positive")
    return math.ceil(n * (1 + margin) / cases_per_arm_per_month)


def table(cases_per_arm_per_month: float, p1: float = 0.18, p2: float = 0.28) -> list[str]:
    rows = [
        "| Plan | Level per comparison | Power | Cases per arm | Experiment months |",
        "|---|---|---|---|---|",
    ]
    for label, alpha in (("Holm, 2 main comparisons (planned)", 0.025), ("one comparison", 0.05)):
        for power in (0.80, 0.90):
            n = n_per_arm(p1, p2, alpha, power)
            months = months_needed(n, cases_per_arm_per_month)
            rows.append(f"| {label} | {alpha:.1%} | {power:.0%} | {n} | {months} |")
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cases-per-arm-per-month", type=float, required=True)
    parser.add_argument("--p1", type=float, default=0.18)
    parser.add_argument("--p2", type=float, default=0.28)
    args = parser.parse_args(argv)
    print("\n".join(table(args.cases_per_arm_per_month, args.p1, args.p2)))
    n = n_per_arm(args.p1, args.p2, 0.025, 0.80)
    print(
        f"\nWith {n} cases per arm, the smallest detectable rise from {args.p1:.0%} is to "
        f"{smallest_detectable(n, args.p1, 0.025):.1%} (80% power, 2.5% level)."
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
