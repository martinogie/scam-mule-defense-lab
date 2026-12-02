"""Calibration across seeds (Phase 2 step 8): every target, judged by the average of full runs.

    uv run python -m scamsim.calibrate --size full --seeds 5
    uv run python -m scamsim.calibrate --size full --seeds 20 --tail-only   # tail-driven targets

Martins' rule (1 Dec 2026): CI checks the calibration SETTINGS exactly on a fixed large sample,
plus a small dev run for structure only (every target is mapped to its CI check in CI_CHECKS, and a
test fails if one is missing). The full run uses 5 seeds; each target is judged by the AVERAGE
across seeds, and the min-max across seeds is reported as a range. Tolerances are never widened.

For each seed it also reports the warning experiment's eligible scam cases per arm (Phase 4
sample size), including the smallest arm.

Writes docs/reviews/phase2_calibration_5seeds.md. Every figure comes from the calibrated simulation.
"""

from __future__ import annotations

import argparse
import time
from collections import Counter
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from scamsim.bank import Action
from scamsim.calibration import Targets, load_targets
from scamsim.config import SimConfig
from scamsim.engine import Simulation
from scamsim.events import Claim
from scamsim.metrics import RailSink, rail_figures
from scamsim.population import AGE_BANDS, BusinessSize, Channel, age_band_of, load_metros
from scamsim.scams import TYPES
from scamsim.scams import figures as scam_figures

DAY = 86_400
OUT_FILE = Path("docs/reviews/phase2_calibration_5seeds.md")
TAIL_OUT_FILE = Path("docs/reviews/phase2_calibration_20seeds_tail.md")
# Tail-driven targets (sums or averages of dollars, decided by a few very large cases). Martins'
# rule of 2 Dec 2026, adopted after the romance miss on 5 seeds: these are judged on the average of
# 20 seeds; every other target on 5 seeds (docs/calibration.md).
_IC3 = ("investment", "bec", "tech_support", "romance", "government_impersonation", "job")
TAIL_DRIVEN: tuple[str, ...] = (
    *(f"ic3_average_loss_{s}" for s in _IC3),
    *(f"ic3_loss_share_{s}" for s in _IC3),
    "ic3_60plus_share_of_losses",
    "ic3_60plus_share_lost_over_100k",
    "ftc_business_to_government_impersonation_ratio",
    "ftc_bank_impersonation_largest_business_share",
    "frps_average_ach",
    "frps_average_check",
)
SEEDS_FOR_TAIL, SEEDS_FOR_REST = 20, 5
NOT_SIMULATED = {"median_reporting_delay_days_other_scam"}  # "other scam" is not a simulated type

# Where CI checks each target's settings (fixed large sample) or structure (small dev run).
CI_CHECKS: dict[str, str] = {
    "ic3_": "scamsim/tests/test_scams.py::test_the_settings_meet_every_scam_target (large sample)",
    "ftc_": "scamsim/tests/test_scams.py::test_the_settings_meet_every_scam_target (large sample)",
    "annual_scam_victim_rate": "scamsim/tests/test_scams.py (large sample)",
    "frps_": "scamsim/tests/test_behaviour.py::test_the_dev_month_matches_every_federal_reserve_rail_target",
    "rtp_": "scamsim/tests/test_behaviour.py::test_the_dev_month_matches_every_federal_reserve_rail_target",
    "census_": "scamsim/tests/test_population.py (dev and full-size population)",
    "customer_young_account_share": "scamsim/tests/test_population.py",
    "digital_primary_share": "scamsim/tests/test_population.py",
    "business_share_under_5_staff": "scamsim/tests/test_population.py",
    "mule_": "scamsim/tests/test_mules.py (settings) and test_calibrate.py (hold times, large sample)",
    "scam_reporting_rate_to_bank": "scamsim/tests/test_calibrate.py (large sample)",
    "median_reporting_delay_days_": "scamsim/tests/test_calibrate.py and test_reactions_labels.py (large sample)",
    "reporting_delay_spread": "scamsim/tests/test_calibrate.py (large sample)",
    "mislabelled_as_unauthorised_rate": "scamsim/tests/test_calibrate.py (large sample)",
    "stolen_card_victims_per_year": "scamsim/tests/test_calibrate.py (settings)",
    "account_takeover_victims_per_year": "scamsim/tests/test_calibrate.py (settings)",
    "wrong_disputes_per_year": "scamsim/tests/test_calibrate.py (settings)",
}


def ci_check_for(target_id: str) -> str | None:
    for prefix, where in CI_CHECKS.items():
        if target_id.startswith(prefix):
            return where
    return None


class DisputeSink:
    """Counts genuine customers' wrong disputes (reports made by the customers plug-in)."""

    def __init__(self) -> None:
        self.disputes = 0

    def write_day(self, r: Any) -> None:
        if "customers" in r.plugins:
            mine = r.source == r.plugins.index("customers")
            self.disputes += int((mine & (r.events.event_type == 3)).sum())

    def end_month(self, month: int) -> None:
        pass

    def close(self) -> None:
        pass


@dataclass
class SeedResult:
    seed: int
    seconds: float
    figures: dict[str, float]
    ranking_ok: bool
    eligible_cases: dict[int, int]  # arm -> distinct warned scam cases
    eligible_payments: dict[int, int]


def run_seed(config: SimConfig) -> SeedResult:
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from scamsim.engine import TeeSink

    started = time.perf_counter()
    sim = Simulation(config)
    rails, disputes = RailSink(), DisputeSink()
    sim.run(TeeSink(rails, disputes))
    f, ranking_ok = figures_of(sim, rails, disputes)
    sc: Any = next(p for p in sim.plugins if p.name == "scammers")
    warned = [(k, a) for k, act, a, _ in sc.outcomes if act == Action.WARN]
    first: dict[int, int] = {}
    for k, a in warned:
        first.setdefault(k, a)
    return SeedResult(
        config.seed,
        time.perf_counter() - started,
        f,
        ranking_ok,
        dict(Counter(first.values())),
        dict(Counter(a for _, a in warned)),
    )


def figures_of(
    sim: Simulation, rails: RailSink, disputes: DisputeSink
) -> tuple[dict[str, float], bool]:
    """The run's value for every simulated target, by target id."""
    cfg, world = sim.config, sim.world
    years = cfg.days / 365.25
    by_name: dict[str, Any] = {p.name: p for p in sim.plugins}
    people: Any = world.table("customers")
    firms: Any = world.table("businesses")
    open0 = people.open_on(0)
    customer_years = float(open0.sum()) * years
    out: dict[str, float] = {}
    # Scams (planned cases of this run) and rails.
    sc = by_name["scammers"]
    sf = scam_figures(sc.plan.cases, retail_customer_years=customer_years)
    out.update(sf)
    ranking_ok = sf["bank_share_of_business_impersonation"] > sf["largest_other_brand_share"]
    out.update(rail_figures(rails))
    # Population.
    bands = age_band_of(people.age_on(0)[open0])
    for i, b in enumerate(AGE_BANDS):
        slug = b.replace("-", "_").replace("+", "plus")
        out[f"census_adult_share_{slug}"] = float(np.mean(bands == i))
    metros = load_metros()
    top10 = np.argsort(-metros.population)[:10]
    out["census_share_top10_metros"] = float(np.isin(people.metro[open0], top10).mean())
    last = cfg.days - 1
    open_last = people.open_on(last)
    out["customer_young_account_share"] = float(
        np.mean((last - people.opened_day[open_last]) < 365)
    )
    out["digital_primary_share"] = float(np.mean(people.channel[open0] == Channel.DIGITAL))
    out["business_share_under_5_staff"] = float(np.mean(firms.size == BusinessSize.MICRO))
    # Mules.
    mules = by_name["mules"]
    out.update(mules.figures((cfg.customers + cfg.businesses + len(mules.new_accounts)) * years))
    # Labels: over the scam cases where money moved.
    paid = np.array(sorted(sc.paid), dtype=np.int64)
    if len(paid):
        out["scam_reporting_rate_to_bank"] = float(np.mean(sc.will_report[paid]))
        delay = sc.report_delay / DAY
        for i, t in enumerate(TYPES):
            k = paid[sc.plan.cases.type[paid] == i]
            out[f"median_reporting_delay_days_{t.id}"] = (
                float(np.median(delay[k])) if len(k) else float("nan")
            )
        logs = np.log(delay[paid])
        types = sc.plan.cases.type[paid]
        centred = logs - np.array([np.median(logs[types == t]) for t in types])
        out["reporting_delay_spread"] = float(np.std(centred))
        reported = paid[sc.will_report[paid]]
        out["mislabelled_as_unauthorised_rate"] = float(
            np.mean(sc.claim[reported] == Claim.UNAUTHORISED)
        )
    fr = by_name["fraudsters"]
    out["median_reporting_delay_days_unauthorised_fraud"] = float(
        np.median(fr.report_delay[fr.will_report] / DAY)
    )
    digital_years = float((open0 & (people.channel == Channel.DIGITAL)).sum()) * years
    out["stolen_card_victims_per_year"] = float((fr.kind == 0).sum()) / customer_years
    out["account_takeover_victims_per_year"] = float((fr.kind == 1).sum()) / max(1.0, digital_years)
    out["wrong_disputes_per_year"] = disputes.disputes / customer_years
    return out, ranking_ok


def report(
    config: SimConfig, results: list[SeedResult], targets: Targets, tail_only: bool = False
) -> list[str]:
    seeds = [r.seed for r in results]
    flags = " --tail-only" if tail_only else ""
    title = "tail-driven targets on 20 seeds" if tail_only else "calibration across seeds"
    lines = [
        f"# Phase 2 step 8: {title}",
        "",
        f"`uv run python -m scamsim.calibrate --size {config.name} --seeds {len(results)}{flags}`: "
        f"{config.months} months, {config.customers:,} customers, seeds {seeds}.",
        "All figures come from the **calibrated simulation**. Each target is judged by the **average**",
        "across seeds (Martins' rule, 1 Dec 2026; tail-driven targets on 20 seeds, rule of 2 Dec 2026);",
        "the min-max across seeds is shown as a range.",
        "Tolerances are the approved ones, never widened. Run time per seed: "
        + ", ".join(f"{r.seconds / 60:.1f} min" for r in results)
        + ".",
        "",
        "| target | kind | target value | tolerance | average | min - max | judged |",
        "|---|---|---|---|---|---|---|",
    ]
    ok = out_ = 0
    for t in targets.targets:
        if tail_only and t.id not in TAIL_DRIVEN:
            continue
        if t.kind == "ranking":
            passed = sum(r.ranking_ok for r in results)
            judged = "OK" if passed == len(results) else f"OUT ({passed}/{len(results)} seeds)"
            ok += judged == "OK"
            out_ += judged != "OK"
            lines.append(f"| {t.id} | ranking | bank first | | | | {judged} |")
            continue
        if t.id in NOT_SIMULATED:
            lines.append(f"| {t.id} | {t.kind} | {t.value:g} | | | | not simulated |")
            continue
        vals = np.array([r.figures.get(t.id, float("nan")) for r in results], dtype=float)
        assert t.value is not None  # noqa: S101
        assert t.tolerance is not None  # noqa: S101
        seen = vals[np.isfinite(vals)]  # a tiny run may have nothing to measure for a target
        mean = float(seen.mean()) if len(seen) else float("nan")
        low, high = (float(seen.min()), float(seen.max())) if len(seen) else (mean, mean)
        good = t.tolerance.low <= mean <= t.tolerance.high
        ok += good
        out_ += not good
        lines.append(
            f"| {t.id} | {t.kind} | {t.value:g} | {t.tolerance.low:g} - {t.tolerance.high:g} | "
            f"{mean:.4g} | {low:.4g} - {high:.4g} | {'OK' if good else 'OUT'} |"
        )
    lines[3:3] = [
        f"**Result: {ok} of {ok + out_} simulated targets within tolerance on the average.**",
        "",
    ]
    lines += [
        "",
        "## Warning experiment: eligible scam cases per arm (Phase 4 sample size)",
        "",
        "Stand-in policy: warn on a first payment of $1,000-$9,999 to a new payee on a final rail.",
        "Arms here come from the stand-in hash; Phase 4 assigns them evenly within strata (decided).",
        "Need: about 275 scam cases per arm.",
        "",
        "| seed | arm A | arm B | arm C | smallest arm | total cases | warned payments |",
        "|---|---|---|---|---|---|---|",
    ]
    smallest = []
    for r in results:
        arms = [r.eligible_cases.get(a, 0) for a in (0, 1, 2)]
        smallest.append(min(arms))
        lines.append(
            f"| {r.seed} | {arms[0]:,} | {arms[1]:,} | {arms[2]:,} | {min(arms):,} | {sum(arms):,} | "
            f"{sum(r.eligible_payments.values()):,} |"
        )
    lines += [
        "",
        f"Smallest arm across seeds: {min(smallest):,} - {max(smallest):,} cases (need about 275).",
    ]
    return lines


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    """Run several seeds and write the calibration report."""
    from scamsim.config import load_config
    from scamsim.schedule_guard import QuietWindowError, ensure_not_quiet

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--size", default="dev")
    parser.add_argument("--months", type=int)
    parser.add_argument("--seeds", type=int, default=5)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--tail-only", action="store_true", help="judge only tail-driven targets")
    parser.add_argument(
        "--on-pc",
        action="store_true",
        help="running on Martins' PC (never the VM or Databricks): quiet windows do not apply",
    )
    args = parser.parse_args(argv)
    out = args.out or (TAIL_OUT_FILE if args.tail_only else OUT_FILE)
    config = load_config(args.size)
    if args.months:
        config = replace(config, months=args.months)
    results: list[SeedResult] = []
    for i in range(args.seeds):
        try:  # checked before every seed, so a long job stops when a quiet window begins
            if not args.on_pc:  # the windows protect the shared VM and Databricks, not the PC
                ensure_not_quiet(f"calibration run ({config.name}, seed {config.seed + i})", now)
        except QuietWindowError as skipped:
            print(skipped)
            break
        r = run_seed(replace(config, seed=config.seed + i))
        print(f"seed {r.seed}: {r.seconds / 60:.1f} min; eligible cases per arm {r.eligible_cases}")
        results.append(r)
    if not results:
        return 0
    lines = report(config, results, load_targets(), tail_only=args.tail_only)
    if len(results) < args.seeds:
        lines.insert(
            2, f"**Partial: {len(results)} of {args.seeds} seeds (a quiet window began).**\n"
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(lines[3])
    print(f"Wrote {out.as_posix()}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
