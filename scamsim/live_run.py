"""Run the simulated bank with its live policy (Phase 4): the timing run now, the experiment later.

    uv run python -m scamsim.live_run --size full --months 1 --checkpoint <file>
    uv run python -m scamsim.live_run --resume <file>

The bank scores every payment with the frozen Phase 3 model and its Phase 4 calibration, sorts it
into a risk band (cut-offs: docs/model_cards/scam_phase4_bands.json) and warns, holds or blocks
(scamsim/live_bank.py). With `--write` every event goes to Parquet like any run
(scamsim/output.py); with `--slim`, only what the experiment analysis needs
(scamsim/slim_output.py).
With `--checkpoint` the whole run is saved at the end of every month, so `--resume` can carry on
after the PC stops, losing at most one simulated month.

At the end it prints how long each month took and what the bank did: decisions by risk band and
action, warned payments per arm, and (from the simulation's hidden truth) how many distinct scam
cases were warned per arm or held. All figures come from the calibrated simulation.
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

from scamsim.bank import Action
from scamsim.engine import DayResult, Simulation, Sink, TeeSink, resume
from scamsim.live_bank import LiveBank, PolicySettings
from scamsim.scam_groups import GROUPS

MODELS = Path("data/models/scam/full-seed20261129-24m-timing")
BANDS = Path("docs/model_cards/scam_phase4_bands.json")
BAND_NAMES = ("low", "elevated", "high", "very high")
ACTION_NAMES = {int(a): a.name.lower() for a in Action}


def settings_from(bands: Path, experiment_from_day: int) -> PolicySettings:
    cut = json.loads(bands.read_text(encoding="utf-8"))["cutoffs"]
    return PolicySettings(
        elevated_from=cut["elevated"],
        high_from=cut["high"],
        very_high_from=cut["very high"],
        experiment_from_day=experiment_from_day,
    )


class Clock:
    """A sink that notes how long each simulated month took."""

    def __init__(self) -> None:
        self.started = time.perf_counter()
        self.minutes: list[float] = []

    def write_day(self, result: DayResult) -> None:
        pass

    def end_month(self, month: int) -> None:
        now = time.perf_counter()
        self.minutes.append((now - self.started) / 60)
        self.started = now
        print(f"{time.strftime('%a %H:%M')} month {month + 1} done in {self.minutes[-1]:.1f} min")

    def close(self) -> None:
        pass


def summary(sim: Simulation, clock: Clock) -> dict[str, Any]:
    bank = sim.bank
    assert isinstance(bank, LiveBank)  # noqa: S101
    d = bank.decisions
    by_band_action = Counter(
        (BAND_NAMES[b] if b >= 0 else "blocklist", ACTION_NAMES[a])
        for b, a in zip(d.band, d.action, strict=True)
    )
    warned = [a for a, act in zip(d.arm, d.action, strict=True) if act == Action.WARN]
    out: dict[str, Any] = {
        "minutes_per_month": [round(m, 1) for m in clock.minutes],
        "decisions": {f"{b} / {a}": n for (b, a), n in sorted(by_band_action.items())},
        "warned_payments_per_arm": dict(sorted(Counter(warned).items())),
        "customers_assigned_per_stratum (band, group): A/B/C": {
            f"{BAND_NAMES[k[0]]}, {GROUPS[k[1]]}": "/".join(map(str, v))
            for k, v in sorted(bank.assigner.counts().items())
        },
    }
    scammers: Any = next((p for p in sim.plugins if p.name == "scammers"), None)
    if scammers is not None:  # hidden truth: which scam cases met which decision
        cases: dict[str, set[int]] = {}
        by_month: dict[int, list[set[int]]] = {}  # warned scam cases per month and arm (counts)
        for (case, act, arm, _), ts in zip(scammers.outcomes, scammers.outcome_ts, strict=True):
            key = f"warned, arm {'ABC'[arm]}" if act == Action.WARN else ACTION_NAMES[act]
            cases.setdefault(key, set()).add(int(case))
            if act == Action.WARN:
                month = sim.config.month_of(int(ts) // 86_400) + 1
                by_month.setdefault(month, [set(), set(), set()])[arm].add(int(case))
        out["scam_cases (truth)"] = {k: len(v) for k, v in sorted(cases.items())}
        out["warned_scam_cases_by_month (truth): A/B/C"] = {
            m: "/".join(str(len(s)) for s in arms) for m, arms in sorted(by_month.items())
        }
    out["note"] = "All figures come from the calibrated simulation."
    return out


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from models.scam.recalibrate import load_phase4
    from scamsim.config import load_config
    from scamsim.output import ParquetSink, default_folder
    from scamsim.schedule_guard import run_heavy_job
    from scamsim.slim_output import SlimSink

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--size", default="dev")
    parser.add_argument("--months", type=int)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--experiment-from-day", type=int, default=0)
    parser.add_argument("--models", type=Path, default=MODELS)
    parser.add_argument("--bands", type=Path, default=BANDS)
    parser.add_argument("--write", action="store_true", help="write every event to Parquet")
    parser.add_argument(
        "--slim", action="store_true", help="write only what the experiment analysis needs"
    )
    parser.add_argument("--out", type=Path, help="output folder (implies --write)")
    parser.add_argument("--checkpoint", type=Path, help="save the run here after every month")
    parser.add_argument("--resume", type=Path, help="carry on from this checkpoint")
    parser.add_argument("--summary", type=Path, help="also write the summary here (JSON)")
    parser.add_argument(
        "--on-pc", action="store_true", help="on Martins' PC: quiet windows don't apply"
    )
    args = parser.parse_args(argv)

    def report(sim: Simulation, clock: Clock) -> None:
        text = json.dumps(summary(sim, clock), indent=2)
        print(text)
        if args.summary:
            args.summary.write_text(text + "\n", encoding="utf-8")

    def work() -> None:
        if args.resume:
            sim, sink, _ = resume(args.resume)
            clock = next((s for s in getattr(sink, "sinks", ()) if isinstance(s, Clock)), Clock())
            report(sim, clock)
            return
        config = load_config(args.size)
        if args.months:
            config = replace(config, months=args.months)
        if args.seed is not None:
            config = replace(config, seed=args.seed)
        scorer = load_phase4(args.models / "phase4_calibrated.joblib")
        policy = settings_from(args.bands, args.experiment_from_day)
        sim = Simulation(config, bank_factory=LiveBank.factory(scorer, policy))
        clock = Clock()
        sinks: list[Sink] = [clock]
        folder = args.out or default_folder(config, Path("data/live"))
        if args.slim:
            sinks.append(SlimSink(sim, folder))
        elif args.write or args.out:
            sinks.append(ParquetSink(sim, folder))
        sim.run(TeeSink(*sinks), checkpoint=args.checkpoint)
        report(sim, clock)

    if args.on_pc:
        work()
        return 0
    return run_heavy_job("live-policy run", work, now)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
