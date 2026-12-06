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
    out.append("")
    out += by_type_lines(sink)
    return out


def expected(type_id: str) -> tuple[float, float, float, float]:
    """Settings-level rates for one scam type: on call, remote access, pasted, median confirm s."""
    from scamsim.session import SETTINGS as S
    from scamsim.truth import load_effects

    effects = load_effects()
    coached = effects.share_of_cases_coached if type_id in effects.coached_types else 0.0
    on_call = coached * S.on_call_coached + (1 - coached) * S.on_call_scam
    remote = S.remote_tech_support if type_id == "tech_support" else S.remote_scam
    return on_call, remote, S.pasted_scam, S.confirm_scam_s


def by_type_lines(sink: SessionSink) -> list[str]:
    """Each signal by scam type and for genuine payments: expected from the settings, measured."""
    from scamsim.scams import TYPES
    from scamsim.session import SETTINGS as S

    rows = np.concatenate(sink.scam_rows) if sink.scam_rows else np.empty((0, 5), np.int64)
    head = f"  {'payments by':<26} {'n':>9} {'on a call':>16} {'remote app':>16} {'pasted':>16} {'confirm s (median)':>19}"
    out = [
        "  Each cell: expected from the settings / measured in this run.",
        head,
    ]

    def cell(exp: float, got: object) -> str:
        return f"{exp:5.1%} / {float(got):5.1%}"  # type: ignore[arg-type]

    g = {
        k: (np.concatenate(v) if v else np.empty(0)).astype(np.float64)
        for k, v in (
            ("on_call", sink.flags["genuine"]),
            ("remote", sink.remote["genuine"]),
            ("pasted", sink.pasted["genuine"]),
            ("confirm", sink.confirm["genuine"]),
        )
    }
    out.append(
        f"  {'genuine customers':<26} {len(g['on_call']):>9,} {cell(S.on_call_genuine, g['on_call'].mean()):>14} "
        f"{cell(S.remote_genuine, g['remote'].mean()):>14} {cell(S.pasted_genuine, g['pasted'].mean()):>14} "
        f"{S.confirm_genuine_s:>8g} / {np.median(g['confirm']):>6.0f}"
    )
    for i, ty in enumerate(TYPES):
        k = rows[rows[:, 0] == i]
        e = expected(ty.id)
        if len(k) == 0:
            out.append(f"  {ty.id:<26} {0:>9}  (no online payments in this run)")
            continue
        out.append(
            f"  {ty.id:<26} {len(k):>9,} {cell(e[0], k[:, 1].mean()):>14} {cell(e[1], k[:, 2].mean()):>14} "
            f"{cell(e[2], k[:, 3].mean()):>14} {e[3]:>8g} / {np.median(k[:, 4]):>6.0f}"
        )
    if len(g["confirm"]) and len(rows):
        gc, sc = g["confirm"], rows[:, 4].astype(np.float64)
        out += [
            "",
            "  Confirm-screen overlap:",
            f"    scam payments faster than the genuine median ({np.median(gc):.0f} s): {np.mean(sc < np.median(gc)):.0%}",
            f"    genuine payments slower than the scam median ({np.median(sc):.0f} s): {np.mean(gc > np.median(sc)):.0%}",
            f"    scam payments inside the genuine middle 80% ({np.quantile(gc, 0.1):.0f}-{np.quantile(gc, 0.9):.0f} s): "
            f"{np.mean((sc >= np.quantile(gc, 0.1)) & (sc <= np.quantile(gc, 0.9))):.0%}",
        ]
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
