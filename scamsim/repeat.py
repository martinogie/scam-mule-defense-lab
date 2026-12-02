"""Repeatability: run the same settings and seed twice and check the output is identical (step 7).

    uv run python -m scamsim.repeat --size dev --months 1
    uv run python -m scamsim.repeat --size full --no-files  # the Phase 2 check: 24 months, twice

Both runs are written in full (Parquet), or with --no-files only hashed, and compared by fingerprint, a hash of every table's
contents in a fixed order (scamsim.output). A different seed must give a different fingerprint.
"""

from __future__ import annotations

import argparse
import shutil
import tempfile
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from scamsim.config import SimConfig, load_config


def written_run(config: SimConfig, folder: Path | None) -> dict[str, object]:
    """Run once and return the manifest; write everything to `folder` unless it is None."""
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from scamsim.engine import Simulation
    from scamsim.output import ParquetSink

    sim = Simulation(config)
    sink = ParquetSink(sim, folder)
    sim.run(sink)
    return dict(sink.manifest)


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    from scamsim.schedule_guard import run_heavy_job

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--size", default="dev")
    parser.add_argument("--months", type=int)
    parser.add_argument("--keep", type=Path, help="keep the first run's output in this folder")
    parser.add_argument(
        "--no-files", action="store_true", help="compare fingerprints without writing (full size)"
    )
    args = parser.parse_args(argv)
    config = load_config(args.size)
    if args.months:
        config = replace(config, months=args.months)
    result = {"ran": False, "same": False}

    def work() -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            runs = []
            for label, cfg in (
                ("first", config),
                ("second", config),
                ("other seed", replace(config, seed=config.seed + 1)),
            ):
                started = time.perf_counter()
                m = written_run(cfg, None if args.no_files else base / label.replace(" ", "_"))
                runs.append(m)
                print(
                    f"{label:>10}: seed {cfg.seed}, {time.perf_counter() - started:.0f} s, {float(str(m['bytes'])) / 1e6:,.1f} MB, fingerprint {str(m['fingerprint'])[:16]}"
                )
            same = (
                runs[0]["fingerprint"] == runs[1]["fingerprint"]
                and runs[0]["rows"] == runs[1]["rows"]
            )
            differs = runs[0]["fingerprint"] != runs[2]["fingerprint"]
            print(
                f"Same seed, same output: {'YES' if same else 'NO'}; another seed differs: {'YES' if differs else 'NO'}"
            )
            print(f"Rows: {runs[0]['rows']}")
            if args.keep and not args.no_files:
                shutil.copytree(base / "first", args.keep)
            result["ran"], result["same"] = True, same and differs

    run_heavy_job(f"repeatability check ({config.name})", work, now)
    return 1 if result["ran"] and not result["same"] else 0  # skipped in a quiet window: 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
