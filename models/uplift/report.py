"""Write the step 7 report (markdown) and the Qini chart (a plain SVG, no chart library)."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

# Same palette as the step 6 tornado chart (validated default slots 1 and 2 on white).
MODEL_COLOURS = {"two-model": "#257de0", "causal forest": "#f47230"}
INK, INK_2, GRID, SURFACE, RANDOM = "#191919", "#666666", "#e5e5e5", "#ffffff", "#8c8c8c"
MODELS = ("two-model", "causal forest")


def _usd(x: float) -> str:
    return f"-${-x:,.0f}" if x < 0 else f"${x:,.0f}"


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def _pts(x: float) -> str:
    return f"{100 * x:+.1f} pts"


def _q(x: float) -> str:
    """A Qini coefficient, as extra stops per 1,000 cases compared."""
    return f"{1000 * x:+.1f}"


def qini_svg(qini: dict[str, Any]) -> str:
    pairs = list(qini)
    width, height = 1120, 470
    panel_w, top, plot_h, left0, gap = 440, 110, 280, 90, 100
    values = [v for p in pairs for m in MODELS for v in qini[p][m]["curve"]]
    lo, hi = float(min(0.0, *values)), float(max(values))
    pad = (hi - lo) * 0.08 or 0.01
    lo, hi = lo - pad, hi + pad
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Inter, Arial, sans-serif" font-size="13">',
        f'<rect width="{width}" height="{height}" fill="{SURFACE}"/>',
        f'<text x="20" y="24" font-size="16" font-weight="600" fill="{INK}">'
        "Qini curves: extra stops from targeting by predicted uplift (held-out seeds)</text>",
        f'<text x="20" y="44" fill="{INK_2}">Scam cases ranked by each model, most uplift first.'
        " Above the dashed line = better than random."
        " Calibrated simulation (synthetic data).</text>",
    ]
    items = [(m, MODEL_COLOURS[m], "line") for m in MODELS] + [("random", RANDOM, "dash")]
    for i, (label, colour, kind) in enumerate(items):
        lx = 20 + i * 150
        dash = ' stroke-dasharray="5 4"' if kind == "dash" else ""
        out.append(
            f'<line x1="{lx}" y1="64" x2="{lx + 22}" y2="64" stroke="{colour}" '
            f'stroke-width="2"{dash}/>'
        )
        out.append(f'<text x="{lx + 28}" y="68" fill="{INK}">{label}</text>')
    for k, pair in enumerate(pairs):
        left = left0 + k * (panel_w + gap)

        def x(share: float, left: int = left) -> float:
            return left + share * panel_w

        def y(v: float) -> float:
            return top + plot_h - (v - lo) / (hi - lo) * plot_h

        res = qini[pair]
        out.append(
            f'<text x="{left}" y="{top - 14}" font-weight="600" fill="{INK}">'
            f"{pair} ({res['cases']:,} cases)</text>"
        )
        step = _step((hi - lo) / 4)
        t = (lo // step + 1) * step
        while t < hi:
            out.append(
                f'<line x1="{left}" y1="{y(t):.1f}" x2="{left + panel_w}" y2="{y(t):.1f}" '
                f'stroke="{GRID}" stroke-width="1"/>'
            )
            out.append(
                f'<text x="{left - 8}" y="{y(t) + 4:.1f}" fill="{INK_2}" text-anchor="end">'
                f"{1000 * t:+.0f}</text>"
            )
            t += step
        for s in (0, 0.25, 0.5, 0.75, 1.0):
            out.append(
                f'<text x="{x(s):.1f}" y="{top + plot_h + 18}" fill="{INK_2}" '
                f'text-anchor="middle">{100 * s:.0f}%</text>'
            )
        out.append(
            f'<line x1="{left}" y1="{y(0):.1f}" x2="{left + panel_w}" y2="{y(0):.1f}" '
            f'stroke="{INK_2}" stroke-width="1"/>'
        )
        end = res[MODELS[0]]["curve"][-1]
        out.append(
            f'<line x1="{x(0):.1f}" y1="{y(0):.1f}" x2="{x(1):.1f}" y2="{y(end):.1f}" '
            f'stroke="{RANDOM}" stroke-width="2" stroke-dasharray="5 4"/>'
        )
        for m in MODELS:
            curve = res[m]["curve"]
            n = len(curve) - 1
            pts = " ".join(f"{x(i / n):.1f},{y(v):.1f}" for i, v in enumerate(curve))
            out.append(
                f'<polyline points="{pts}" fill="none" stroke="{MODEL_COLOURS[m]}" '
                'stroke-width="2" stroke-linejoin="round"/>'
            )
        out.append(
            f'<text x="{left + panel_w / 2:.1f}" y="{top + plot_h + 40}" fill="{INK_2}" '
            'text-anchor="middle">share of cases targeted, highest predicted uplift first</text>'
        )
    out.append(
        f'<text x="20" y="{top + plot_h / 2:.1f}" fill="{INK_2}" text-anchor="middle" '
        f'transform="rotate(-90 20 {top + plot_h / 2:.1f})">extra stops per 1,000 cases</text>'
    )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def _step(raw: float) -> float:
    if raw <= 0:
        return 0.01
    mag = 10.0 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def _beats_line(results: dict[str, Any], label: str, model: str, other: str) -> str:
    d = results["decisions"][label][f"{model} vs {other}"]
    lo, hi = d["difference_95"]
    verdict = "**beats it**" if d["beats"] else "not shown to beat it"
    sign = "+" if d["difference"] >= 0 else ""
    return (
        f"{sign}{_usd(d['difference'])} a month (95% interval {_usd(lo)} to {_usd(hi)}; lower"
        f" on every seed: {'yes' if d['lower_on_every_seed'] else 'no'}), {verdict}"
    )


def headline(results: dict[str, Any]) -> list[str]:
    q = results["qini"]["C over A"]
    pols = results["policies"]["payment amount"]
    lines = [
        "- **Finding the cases where C works best (Qini, C over A, held-out seeds):** two-model "
        f"{_q(q['two-model']['qini'])} (95% interval {_q(q['two-model']['qini_95'][0])} to "
        f"{_q(q['two-model']['qini_95'][1])}), causal forest {_q(q['causal forest']['qini'])} "
        f"({_q(q['causal forest']['qini_95'][0])} to {_q(q['causal forest']['qini_95'][1])}) extra"
        " stops per 1,000 cases, against random targeting (0).",
    ]
    for model in MODELS:
        p = pols[model]
        lines.append(
            f"- **Targeted policy ({model}):** {_usd(p['cost_per_month'])} a month, giving C to "
            f"{_pct(p['share_of_units_by_arm'][2])} of warned payments. Against all B (step 6's "
            f"choice): {_beats_line(results, 'payment amount', model, 'all B')}. Against the same "
            "cost rule with average effects: "
            f"{_beats_line(results, 'payment amount', model, 'average effects')}."
        )
    avg = pols["average effects"]
    beats_b = any(results["decisions"]["payment amount"][f"{m} vs all B"]["beats"] for m in MODELS)
    finds = any(q[m]["qini_95"][0] > 0 for m in MODELS)
    below = [m for m in MODELS if q[m]["qini_95"][1] < 0]
    verdict = [
        "- **In plain words:** "
        + (
            "the uplift models found cases where C works better than average."
            if finds
            else "neither uplift model could tell which scam cases respond better to C; their"
            " rankings were no better than random"
            + (f" ({', '.join(below)} slightly worse, a sign it learned noise)" if below else "")
            + "."
        )
        + (
            " A targeted policy beat giving everyone B."
            if beats_b
            else " No targeted policy beat giving everyone B, so step 6's choice (B for warned"
            " payments, noting B is not significant) stands; C stays an option for the largest"
            " payments only if a bigger sample later shows who responds."
        ),
    ]
    lines.append(
        f"- **The cost rule with average effects** costs {_usd(avg['cost_per_month'])} a month,"
        f" against {_usd(pols['all A']['cost_per_month'])} for all A (today) and"
        f" {_usd(pols['all B']['cost_per_month'])} for all B. It gives C to"
        f" {_pct(avg['share_of_units_by_arm'][2])} of warned payments."
    )
    return verdict + lines


def write_report(results: dict[str, Any], out: Path, chart: Path) -> None:
    chart.write_text(qini_svg(results["qini"]), encoding="utf-8")
    c = results["costs"]
    n_scam, n_gen = results["scam_cases_by_arm"], results["genuine_payments_by_arm"]
    lines = [
        "# Phase 4 step 7: which warning for which payment (uplift)",
        "",
        "*All figures come from the calibrated simulation (synthetic data). The plan, settings and",
        "decision rule were committed before any model was fitted:",
        "[phase4_uplift_plan.md](../experiments/phase4_uplift_plan.md).*",
        "",
        f"> **Note on arm B.** {results['note_b']}",
        "",
        "## Headline",
        "",
        *headline(results),
        "",
        "## What was done",
        "",
        f"- **Data:** the three experiment runs (seeds {', '.join(map(str, results['seeds']))}),",
        f"  experiment months. Scam units: each case's first warned payment ({sum(n_scam):,}"
        f" cases: A {n_scam[0]:,}, B {n_scam[1]:,}, C {n_scam[2]:,}).",
        f"  Genuine units: every warned genuine payment ({sum(n_gen):,}).",
        "- **Inputs:** only what the bank saw when it warned: the 25 live features, the score, the",
        "  risk band, the predicted scam group and the payer's age band.",
        "- **Models:** a two-model baseline (a LightGBM model of stopping for each warning; uplift",
        "  = the difference) and a causal forest (EconML), which estimates the uplift directly.",
        "  A LightGBM model per warning predicts genuine give-ups.",
        "- **Held out by seed:** each model is trained on two seeds and scores the third.",
        "- **Targeted policy:** for each warned payment, the warning with the lowest expected cost",
        f"  to everyone, with step 6's approved costs (scale-up {c['scale_up']:.1f}, case handling"
        f" {_usd(c['case_handling'])}, warning ${c['warning_genuine']:.2f}, delay"
        f" {_usd(c['delay_genuine'])}, give-up {_usd(c['gives_up'])}).",
        "- **Scored on the randomised data:** each policy's cost is estimated from the units whose",
        "  random warning matches the policy's choice, re-weighted by the warning shares in each",
        "  stratum. Intervals resample payers (2,000 times).",
        "",
        "## Qini: does ranking by predicted uplift find the cases where a warning works?",
        "",
        f"![Qini curves]({chart.name})",
        "",
        "Qini coefficient = extra stops per 1,000 cases compared, above random targeting.",
        "",
        "| Comparison | Model | Qini (95% interval) | Qini by held-out seed | Measured lift, top"
        " 25% | Measured lift, other 75% | Measured lift, all |",
        "|---|---|---|---|---|---|---|",
    ]
    for pair, res in results["qini"].items():
        for m in MODELS:
            r = res[m]
            seeds = ", ".join(_q(v) for v in r["qini_by_seed"].values())
            lines.append(
                f"| {pair} | {m} | {_q(r['qini'])} ({_q(r['qini_95'][0])} to "
                f"{_q(r['qini_95'][1])}) | {seeds} | {_pts(r['lift_top_25'])} | "
                f"{_pts(r['lift_bottom_75'])} | {_pts(res['overall_lift'])} |"
            )
    for label in ("payment amount", "60-day loss"):
        pols = results["policies"][label]
        lines += [
            "",
            f"## The policies compared (scam cost = {label})",
            "",
            "| Policy | Cost per month (95% interval) | By held-out seed | Warned payments"
            " given A / B / C | Scam cases given C | Genuine give-up rate |",
            "|---|---|---|---|---|---|",
        ]
        for name, p in pols.items():
            share = " / ".join(_pct(v) for v in p["share_of_units_by_arm"])
            seeds = ", ".join(_usd(v) for v in p["cost_per_month_by_seed"].values())
            lo, hi = p["cost_95"]
            lines.append(
                f"| {name} | {_usd(p['cost_per_month'])} ({_usd(lo)} to {_usd(hi)}) | {seeds} | "
                f"{share} | {_pct(p['share_of_scam_units_by_arm'][2])} | "
                f"{_pct(p['genuine_give_up_rate'])} |"
            )
        lines += [
            "",
            "| Targeted policy | Against | Difference per month (95% interval) | Lower on every"
            " seed | Beats it (plan's rule) |",
            "|---|---|---|---|---|",
        ]
        for key, d in results["decisions"][label].items():
            model, other = key.split(" vs ")
            lo, hi = d["difference_95"]
            lines.append(
                f"| {model} | {other} | {_usd(d['difference'])} ({_usd(lo)} to {_usd(hi)}) | "
                f"{'yes' if d['lower_on_every_seed'] else 'no'} | "
                f"{'**yes**' if d['beats'] else 'no'} |"
            )
    lines += [
        "",
        "## Who gets warning C",
        "",
        "Share of warned payments given C, by payment size:",
        "",
    ]
    who = results["who_gets_C"]
    amounts = list(next(iter(who.values()))["by_amount"])
    lines += ["| Policy | " + " | ".join(amounts) + " |", "|---|" + "---|" * len(amounts)]
    for name, w in who.items():
        lines.append(f"| {name} | " + " | ".join(_pct(w["by_amount"][a]) for a in amounts) + " |")
    lines += [
        "",
        "## Guardrail: genuine customers giving up (against all A)",
        "",
        "Flag rule from stop 1: more than 1 point overall, or 2 points in any age band.",
        "",
        "| Policy | Change overall | Largest change in an age band | Flag |",
        "|---|---|---|---|",
    ]
    for name, g in results["guardrails"].items():
        band, worst = max(g["by_age"].items(), key=lambda kv: kv[1])
        lines.append(
            f"| {name} | {_pts(g['overall'])} | {_pts(worst)} ({band}) | "
            f"{'**FLAG**' if g['flag'] else '-'} |"
        )
    lines += [
        "",
        "## Limitations",
        "",
        "- **Small sample for uplift.** About 1,100 scam cases per warning (3 seeds pooled) is",
        "  enough to measure average effects, but thin for telling cases apart. Wide Qini",
        "  intervals are the expected result, and the plan said so in advance.",
        "- **B's lift over A is not significant** on the main seed (step 5).",
        "- **Scope:** the policy only chooses which warning to show on payments the live bank",
        "  already warned. Holds and blocks are step 6's subject.",
        "- **Scam units are first warned payments only.** Later payments in a case are not",
        "  re-decided; the 60-day loss version counts what followed.",
        "- **Expected costs on randomised data.** Criminals adapting to a targeted policy are not",
        "  modelled.",
        "- The bootstrap keeps the arm-share weights fixed and resamples payers, a standard",
        "  approximation.",
        "",
        "## Changes from the plan",
        "",
        "- None.",
    ]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
