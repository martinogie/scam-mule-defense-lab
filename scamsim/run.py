"""Command line: run the simulated bank at a chosen size and print monthly totals and timings.

    uv run python -m scamsim.run --size dev
    uv run python -m scamsim.run --size full --months 1   # the timing test before a full run

A simulation run is heavy work, so it checks the quiet windows first and politely skips inside
one (scamsim.schedule_guard). It also checks the payment rails against the Federal Reserve
targets. With --write it also writes the whole run to Parquet (scamsim.output), by default to
data/sim/<size>-seed<seed>-<months>m/, and reports the size on disk.
"""

from __future__ import annotations

import argparse
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import scamsim.agents  # noqa: F401 - importing it registers the built-in plug-ins
from scamsim.config import SIZES, load_config
from scamsim.engine import Simulation, Sink, SummarySink, TeeSink
from scamsim.metrics import RailSink, rail_checks
from scamsim.output import ParquetSink, default_folder
from scamsim.schedule_guard import run_heavy_job


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--size", default="dev", help=f"one of {SIZES}, or a config file path")
    parser.add_argument("--months", type=int, help="run only this many months")
    parser.add_argument("--seed", type=int, help="override the config's seed")
    parser.add_argument("--write", action="store_true", help="write the run to Parquet")
    parser.add_argument("--out", type=Path, help="output folder (implies --write)")
    args = parser.parse_args(argv)
    config = load_config(args.size)
    if args.months is not None:
        config = replace(config, months=args.months)
    if args.seed is not None:
        config = replace(config, seed=args.seed)

    def work() -> None:
        sink, rails = SummarySink(), RailSink()
        sim = Simulation(config)
        sinks: list[Sink] = [sink, rails]
        folder = args.out or (default_folder(config) if args.write else None)
        if folder is not None:
            sinks.append(ParquetSink(sim, folder))
        started = time.perf_counter()
        world = sim.run(TeeSink(*sinks))
        seconds = time.perf_counter() - started
        print(
            f"{config.name}: {config.months} month(s), {config.days} days, seed {config.seed}, "
            f"plug-ins {list(config.plugins) or 'none yet'}, {len(world.accounts):,} accounts"
        )
        for month, t in sorted(sink.months.items()):
            print(
                f"  month {month}: {t.events:,} events, {t.payments:,} payments, "
                f"${t.payment_cents / 100:,.2f}"
            )
        print(f"  {seconds:.2f} s in all, {seconds / config.months:.2f} s per month")
        if folder is not None:
            size = sum(p.stat().st_size for p in folder.rglob("*.parquet"))
            print(
                f"  written to {folder.as_posix()}: {size / 1e6:,.1f} MB"
                f" ({size / 1e6 / config.months:,.1f} MB per month)"
            )
        if rails.count.sum():
            print("Payment rails against the Federal Reserve targets:")
            for c in rail_checks(rails):
                mark = "OK  " if c.ok else "OUT "
                print(f"  {mark}{c.name[:60]:<60} {c.observed:10.3f}  target {c.target:g}")

    return run_heavy_job(f"scamsim run ({config.name})", work, now)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
