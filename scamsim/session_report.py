"""The Phase 3 step 1 review: session signals against their proposed assumptions, and how much
each one alone tells scam payments from genuine ones.

    uv run python -m scamsim.session_report --size dev --months 9

All figures come from the calibrated simulation. "Lift" is how many times more often a signal shows
on scam payments than on genuine ones; no signal is proof on its own, because genuine customers show
every one of them sometimes.
"""

from __future__ import annotations

import argparse
from dataclasses import replace
from datetime import datetime

import numpy as np

from scamsim.calibrate import SessionSink
from scamsim.calibration import load_targets


def lines_for(sink: SessionSink) -> list[str]:
    t = load_targets()
    f = sink.figures()
    out = [f"  {'assumption':<42} {'proposed':>9} {'range':>15} {'measured':>9}"]
    for target_id, value in f.items():
        tgt = t.get(target_id)
        assert tgt.value is not None  # noqa: S101
        assert tgt.tolerance is not None  # noqa: S101
        rng = f"{tgt.tolerance.low:g}-{tgt.tolerance.high:g}"
        out.append(f"  {target_id:<42} {tgt.value:>9g} {rng:>15} {value:>9.3f}")

    def share(parts: list[np.ndarray]) -> float:
        return float(np.concatenate(parts).mean()) if parts else float("nan")

    n_g = sum(len(x) for x in sink.flags["genuine"])
    n_s = sum(len(x) for x in sink.flags["scam_all"])
    out.append("")
    out.append(f"  Online payments measured: genuine {n_g:,}, scam {n_s:,}")
    out.append(f"  {'signal':<34} {'genuine':>8} {'scam':>8} {'lift':>6}")
    for name, store in (
        ("on a phone call", sink.flags),
        ("remote-access app running", sink.remote),
        ("payee details pasted", sink.pasted),
    ):
        g, s = share(store["genuine"]), share(store["scam_all"])
        out.append(f"  {name:<34} {g:8.1%} {s:8.1%} {s / g if g else float('nan'):6.1f}")
    cg = np.concatenate(sink.confirm["genuine"]) if sink.confirm["genuine"] else np.empty(0)
    cs = np.concatenate(sink.confirm["scam_all"]) if sink.confirm["scam_all"] else np.empty(0)
    if len(cg) and len(cs):
        g, s = float(np.mean(cg > 60)), float(np.mean(cs > 60))
        out.append(f"  {'over 60 s on the confirm screen':<34} {g:8.1%} {s:8.1%} {s / g:6.1f}")
    return out


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    """Print the session-signal review."""
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from scamsim.config import load_config
    from scamsim.engine import Simulation
    from scamsim.schedule_guard import run_heavy_job

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--size", default="dev")
    parser.add_argument("--months", type=int, default=9)
    args = parser.parse_args(argv)
    config = replace(load_config(args.size), months=args.months)

    def work() -> None:
        sim = Simulation(config)
        sink = SessionSink(sim)
        sim.run(sink)
        print(f"Session signals in '{config.name}' (seed {config.seed}, {config.months} months)")
        print("\n".join(lines_for(sink)))

    return run_heavy_job(f"session review ({config.name})", work, now)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
