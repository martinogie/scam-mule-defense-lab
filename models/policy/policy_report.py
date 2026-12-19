"""Write the step 6 report (markdown) and the tornado chart (a plain SVG, no chart library)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from models.policy.costs import ACTIONS, B_NOT_SIGNIFICANT, LABELS, MEASURED, REASONS

# Validated default palette (dataviz skill): categorical slots 1 and 2 on a white surface.
LOW_COLOUR, HIGH_COLOUR = "#257de0", "#f47230"
INK, INK_2, GRID, SURFACE = "#191919", "#666666", "#e5e5e5", "#ffffff"
POLICIES = (
    "cost policy (total)",
    "best threshold (total)",
    "today's policy",
    "cost policy (bank)",
    "best threshold (bank)",
)


def _usd(x: float) -> str:
    return f"${x:,.0f}"


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def _value(name: str, v: float) -> str:
    if name.startswith(("stop_", "give_up_")) or name.endswith("_prevented"):
        return _pct(v)
    if name == "scale_up":
        return f"{v:.1f}x"
    if name == "hold_minutes":
        return f"{v:.0f} min"
    return f"${v:,.2f}" if v < 10 else _usd(v)


def tornado_svg(rows: list[dict[str, Any]], base: float) -> str:
    """Horizontal bars from the base cost to the cost at each end of an assumption's range."""
    rows = sorted(rows, key=lambda r: -abs(r["at_high"]["policy"] - r["at_low"]["policy"]))
    values = [base] + [r[e]["policy"] for r in rows for e in ("at_low", "at_high")]
    lo, hi = float(min(values)), float(max(values))
    pad = (hi - lo) * 0.05 or 1.0
    lo, hi = lo - pad, hi + pad
    left, right, top, row_h, bar_h = 480, 40, 100, 28, 8
    width = 1120
    plot_w = width - left - right
    height = top + row_h * len(rows) + 60

    def x(v: float) -> float:
        return left + (v - lo) / (hi - lo) * plot_w

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Inter, Arial, sans-serif" font-size="13">',
        f'<rect width="{width}" height="{height}" fill="{SURFACE}"/>',
        f'<text x="20" y="24" font-size="16" font-weight="600" fill="{INK}">'
        "Cost to everyone per month, cost policy, fresh simulated period</text>",
        f'<text x="20" y="44" fill="{INK_2}">Each assumption moved to the low and high end of its '
        "range, policy re-optimised. Calibrated simulation (synthetic data).</text>",
    ]
    # Legend (2 series), top right.
    for i, (label, colour) in enumerate((("low end", LOW_COLOUR), ("high end", HIGH_COLOUR))):
        lx = 20 + i * 110
        out.append(f'<rect x="{lx}" y="58" width="12" height="12" rx="2" fill="{colour}"/>')
        out.append(f'<text x="{lx + 18}" y="68" fill="{INK}">{label}</text>')
    # Ticks.
    step = _nice_step((hi - lo) / 5)
    t = (lo // step + 1) * step
    while t < hi:
        out.append(
            f'<line x1="{x(t):.1f}" y1="{top - 6}" x2="{x(t):.1f}" '
            f'y2="{top + row_h * len(rows)}" stroke="{GRID}" stroke-width="1"/>'
        )
        out.append(
            f'<text x="{x(t):.1f}" y="{top + row_h * len(rows) + 18}" fill="{INK_2}" '
            f'text-anchor="middle">{_short_usd(t)}</text>'
        )
        t += step
    for i, r in enumerate(rows):
        y = top + i * row_h + row_h / 2 - bar_h - 1  # low end above, high end below
        rng = f"{_value(r['assumption'], r['low'])} to {_value(r['assumption'], r['high'])}"
        out.append(
            f'<text x="{left - 10}" y="{y + bar_h + 5:.1f}" fill="{INK}" text-anchor="end">'
            f'{_esc(r["label"])} <tspan fill="{INK_2}">({_esc(rng)})</tspan></text>'
        )
        for k, (end, colour) in enumerate((("at_low", LOW_COLOUR), ("at_high", HIGH_COLOUR))):
            v = r[end]["policy"]
            a, b = sorted((x(base), x(v)))
            if b - a < 1:
                continue
            out.append(
                f'<rect x="{a:.1f}" y="{y + k * (bar_h + 2):.1f}" width="{b - a:.1f}" '
                f'height="{bar_h}" rx="2" '
                f'fill="{colour}" stroke="{SURFACE}" stroke-width="1"/>'
            )
    out.append(
        f'<line x1="{x(base):.1f}" y1="{top - 10}" x2="{x(base):.1f}" '
        f'y2="{top + row_h * len(rows)}" stroke="{INK}" stroke-width="1.5"/>'
    )
    out.append(
        f'<text x="{x(base):.1f}" y="{top - 16}" fill="{INK}" text-anchor="middle">'
        f"base: {_short_usd(base)}</text>"
    )
    out.append(
        f'<text x="{left + plot_w / 2:.1f}" y="{height - 10}" fill="{INK_2}" '
        'text-anchor="middle">cost to everyone per month '
        "(bank + customers + receiving banks)</text>"
    )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def _nice_step(raw: float) -> float:
    if raw <= 0:
        return 1.0
    mag = float(10 ** len(str(int(raw)))) / 10
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def _short_usd(v: float) -> str:
    if abs(v) >= 1e6:
        return f"${v / 1e6:.2f}m"
    if abs(v) >= 1e3:
        return f"${v / 1e3:.0f}k"
    return f"${v:.0f}"


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _policy_row(name: str, r: dict[str, Any]) -> str:
    acts = r["actions_per_month"]
    rule = r.get("rule")
    label = name
    if rule:
        label += f" ({rule['action']} if p >= {rule['cutoff']:.5f})"
    return (
        f"| {label} | {_usd(r['total'])} | {_usd(r['bank'])} | {_usd(r['customer'])} | "
        f"{_usd(r['receiving'])} | {_usd(r['scam_lost'])} | "
        f"{_pct(r['share_of_scam_dollars_stopped'])} | "
        + " / ".join(f"{acts[a]:,.0f}" for a in ACTIONS[1:])
        + f" | {r['genuine_interrupted_per_month']:,.0f} |"
    )


def _headline(results: dict[str, Any]) -> list[str]:
    us = next(iter(results["regimes"].values()))
    pol, thr, today = us["cost policy (total)"], us["best threshold (total)"], us["today's policy"]
    up = results["block_upper_end"]
    up_pol, up_thr = up["cost policy (total)"], up["best threshold (total)"]
    block = results["params"]["stop_block"]
    beats = all(
        r[e]["policy"] <= r[e]["threshold"]
        for r in results["tornado"]
        for e in ("at_low", "at_high")
    )
    acts = pol["actions_per_month"]
    return [
        f"- **With a block preventing {_pct(block)} of a blocked case's loss and an uncovered",
        f"  hold {_pct(results['params']['hold_share_prevented'])} (the approved starting values),"
        f" the cost policy costs everyone {_usd(pol['total'])} a month** on the",
        f"  fresh period, against {_usd(thr['total'])} for the best single threshold and",
        f"  {_usd(today['total'])} for today's policy. It is "
        f"{_pct(1 - pol['total'] / thr['total'])} cheaper than the best threshold and stops",
        f"  {_pct(pol['share_of_scam_dollars_stopped'])} of scam dollars, with "
        f"{acts['hold and call']:,.0f} holds and {acts['block']:,.0f} blocks a month.",
        "- It is cheaper than the best threshold at "
        + ("both ends of every approved range" if beats else "most, not all, ends of the ranges")
        + " (tornado chart below).",
        "- **Upper end of the block range (a block prevents 100%, the earlier value; holds at",
        "  their starting value):** the",
        f"  policy costs {_usd(up_pol['total'])} against {_usd(up_thr['total'])} for the best"
        " threshold. The",
        "  big gap there comes from blocking large risky payments, and it shrinks as blocks get",
        "  less effective.",
        f"- It uses warning C on {acts['warn C']:,.0f} payments a month: at these costs C's",
        "  extra give-ups and delay outweigh its extra stops. Where it warns, it prefers",
        "  warning B, whose lift over A is not significant; the stress test with B no better",
        "  than A shows how much rests on that.",
        "- **A bank looking only at its own cost** under today's US practice would put "
        f"{us['cost policy (bank)']['actions_per_month']['confirm payee']:,.0f} payments a month",
        "  through confirm-payee: to the bank that check looks free, because its cost falls on",
        "  customers.",
    ]


def write_report(results: dict[str, Any], out: Path, chart: Path) -> None:
    p, ranges = results["params"], results["ranges"]
    regimes = results["regimes"]
    first = next(iter(regimes.values()))
    base = first["cost policy (total)"]["total"]
    svg_path = chart.with_suffix(".svg")
    svg_path.write_text(tornado_svg(results["tornado"], base), encoding="utf-8")
    head = (
        "| Policy | Cost to everyone | Bank's own cost | Customers | Receiving banks | "
        "Scam $ lost | Scam $ stopped | Warn A / B / C / confirm / hold / block | "
        "Genuine payments interrupted |"
    )
    sep = "|---|---|---|---|---|---|---|---|---|"
    lines = [
        "# Phase 4 step 6: the cost-based policy",
        "",
        "*All figures come from the calibrated simulation (synthetic data). Costs are Martins'",
        "approved assumptions (16 Dec 2026); the warning effects are the experiment's measured",
        "values. Money is per month, on payments over the rails the bank acts on (wire, P2P,",
        "RTP, FedNow).*",
        "",
        f"> **Note on arm B.** {B_NOT_SIGNIFICANT} B's measured stop rate is used below as the",
        "> best estimate, and its full range is in the tornado chart.",
        "",
        "## Headline",
        "",
        *_headline(results),
        "",
        "## How it works",
        "",
        "- For every payment the policy adds up the expected cost of each action (allow, warning",
        "  A, B or C, confirm payee, hold and call, block) and picks the cheapest.",
        "- **The chance it is a scam:** the frozen Phase 3 model's calibrated chance of a scam",
        f"  report, times {p['scale_up']:.1f} (not every scam is reported), capped at 1.",
        "- **What it minimises:** the cost to everyone: the bank, its customers and the",
        "  receiving banks (Martins, 16 Dec 2026). The bank's own cost is shown beside it, and a",
        "  second version of the policy that minimises only the bank's cost shows where the two",
        "  point to different actions.",
        "- **Arm C's friction is a cost** (review stop 2): every genuine customer who gives up",
        f"  costs {_usd(p['gives_up'])}, so C (genuine give-ups {_pct(p['give_up_c'])} against",
        f"  {_pct(p['give_up_a'])} for A) is used only where the risk is worth it. The guardrail",
        "  flag on C from the experiment still stands.",
        "- **Not judged on the data used to build it.** The best single threshold is chosen on",
        "  the Phase 3 tune months (15-18). Every policy is then judged on a **fresh simulated",
        "  period**: a new seed (20261220), 6 months at full size, used for nothing else, with",
        f"  {results['fresh_payments_per_month']:,.0f} payments a month on those rails, of which",
        f"  {results['fresh_scam_payments_per_month']:,.0f} are scams (truth).",
        "- **Judged with the truth:** a scam payment costs (1 - the action's stop chance) x (its",
        "  amount + case handling); a genuine payment costs the action's friction; staff time",
        "  always counts. This is an expected cost with average action effects, not a new run of",
        "  the simulation.",
        "",
        "## The assumptions",
        "",
        "| Assumption | Value used | Range (tornado) | Source |",
        "|---|---|---|---|",
    ]
    for name, (lo, hi) in ranges.items():
        src = (
            "measured (experiment, main seed; range = wider of 95% interval and 3 seeds)"
            if name in MEASURED
            else "approved assumption (16 Dec 2026)"
        )
        if name == "stop_b":
            src += "; lift over A not significant"
        if name in REASONS:
            src = f"approved assumption ({REASONS[name]})"
        lines.append(
            f"| {LABELS[name]} | {_value(name, p[name])} | {_value(name, lo)} to "
            f"{_value(name, hi)} | {src} |"
        )
    lines += ["", "## The result on the fresh period", ""]
    for regime, r in regimes.items():
        lines += [f"### Refund regime: {regime}", "", head, sep]
        lines += [_policy_row(name, r[name]) for name in POLICIES]
        d = r["disagreement"]
        lines += [
            "",
            f"**Where the bank's own cost and the cost to everyone disagree ({regime}):** "
            f"{d['payments_per_month']:,.0f} payments a month get a different action, of which "
            f"{d['scam_payments_per_month']:,.0f} are scams carrying "
            f"{_usd(d['scam_dollars_per_month'])} a month.",
            "",
            "| Cost to everyone says | Bank's own cost says | Payments per month |",
            "|---|---|---|",
        ]
        for cell, n in list(d["everyone -> bank"].items())[:8]:
            a, b = cell.split(" -> ")
            lines.append(f"| {a} | {b} | {n:,.0f} |")
        lines.append("")
    lines += [
        "**Reading the regimes.** The cost to everyone is the same under every regime: a refund",
        "moves a loss from the customer to a bank, it doesn't make it smaller. So the policy that",
        "minimises it makes the same decisions in all three. The regimes change the *bank's own*",
        "cost, and so what a bank looking only at its own cost would do.",
        "",
        "## How the policy acts, by payment size (cost to everyone)",
        "",
        "| Amount | " + " | ".join(ACTIONS) + " |",
        "|---|" + "---|" * len(ACTIONS),
    ]
    for band, acts in results["policy_by_amount"].items():
        lines.append(f"| {band} | " + " | ".join(f"{acts[a]:,.0f}" for a in ACTIONS) + " |")
    lines += [
        "",
        "## Tornado chart: which assumption matters most",
        "",
        f"![Tornado chart]({svg_path.name})",
        "",
        "Each assumption is moved to each end of its range with the others at their values; the",
        "policy is re-optimised and the best threshold re-chosen on the tune months each time.",
        "",
        "| Assumption | Range | Policy, low end | Policy, high end | Best threshold, low end | "
        "Best threshold, high end | Policy cheaper at both ends? |",
        "|---|---|---|---|---|---|---|",
    ]
    rows = sorted(
        results["tornado"], key=lambda r: -abs(r["at_high"]["policy"] - r["at_low"]["policy"])
    )
    for r in rows:
        lo, hi = r["at_low"], r["at_high"]
        wins = lo["policy"] <= lo["threshold"] and hi["policy"] <= hi["threshold"]
        lines.append(
            f"| {r['label']} | {_value(r['assumption'], r['low'])} to "
            f"{_value(r['assumption'], r['high'])} | {_usd(lo['policy'])} | {_usd(hi['policy'])} | "
            f"{_usd(lo['threshold'])} | {_usd(hi['threshold'])} | {'yes' if wins else 'NO'} |"
        )
    up = results["block_upper_end"]
    lines += [
        "",
        "## Upper end of the block range: a block prevents 100% of the loss",
        "",
        "This was the value before 19 Dec 2026 and is now the top of the approved range (25-100%).",
        "It is shown in full because it is the most favourable case for blocking.",
        "",
        head,
        sep,
        _policy_row("cost policy (total)", up["cost policy (total)"]),
        _policy_row("best threshold (total)", up["best threshold (total)"]),
        "",
        "## Stress test (outside the approved ranges)",
        "",
        "Not an approved value. The policy prefers warning B, whose lift over A is not",
        "significant; this shows what the result leans on if B works no better than A.",
        "",
        "| Test | Policy: cost to everyone | Policy: scam $ stopped | Policy: blocks / holds a"
        " month | Best threshold: cost to everyone | Best threshold rule |",
        "|---|---|---|---|---|---|",
    ]
    for t in results["stress_tests"]:
        pol, thr, rule = t["policy"], t["threshold"], t["rule"]
        acts = pol["actions_per_month"]
        lines.append(
            f"| {t['test']} | {_usd(pol['total'])} | {_pct(pol['share_of_scam_dollars_stopped'])}"
            f" | {acts['block']:,.0f} / {acts['hold and call']:,.0f} | {_usd(thr['total'])} | "
            f"{rule['action']} if p >= {rule['cutoff']:.5f} |"
        )
    ratio = results["true_scams_per_predicted_report"]
    lines += ["", "**The bank's share of a scam loss (bank-only policy, bank's own cost):**", ""]
    lines += ["| Regime | Bank's share | Bank's own cost | Cost to everyone | Scam $ stopped |"]
    lines += ["|---|---|---|---|---|"]
    for regime, by_share in results["bank_share_sensitivity"].items():
        for share, r in by_share.items():
            lines.append(
                f"| {regime} | {_pct(float(share))} | {_usd(r['bank'])} | {_usd(r['total'])} | "
                f"{_pct(r['share_of_scam_dollars_stopped'])} |"
            )
    lines += [
        "",
        "## Limitations",
        "",
        "- **Expected costs, not a re-run.** Action effects are averages; criminals adapting to",
        "  the new policy, and victims who are stopped and try again, are not modelled here.",
        "- **The measured warning effects come from the experiment's warned payments** (the",
        "  elevated and high bands, each case's first warned payment). Using them on payments",
        "  outside those bands assumes the effect carries over.",
        "- **B's lift over A is not significant** on the main seed; the experiment's diagnostic",
        "  also suggests the main seed's lifts are more likely a little high than low.",
        "- **Hold and confirm-payee effects are assumptions**, not measured: holds were never",
        "  randomised.",
        "- **No staff limit:** the policy may hold more payments than a fraud team could call.",
        "  Holds per month are shown above.",
        "- Unauthorised fraud and mule forwards count as non-scam payments here (warnings don't",
        "  act on them).",
        "- **The scale-up of 2.0 looks low in the simulation, which suggests about 3.** Counting",
        f"  with the truth, there are {ratio['tune months 15-18']:.1f} true scam payments per",
        f"  predicted reported one on the tune months and {ratio['fresh period']:.1f} on the fresh",
        "  period. (Reports also include unauthorised fraud, so this is a rough comparison.)",
        "  A real bank couldn't see this. The approved 2.0 is kept (Martins, 19 Dec 2026); the",
        "  tornado",
        f'  bar "{LABELS["scale_up"]}" shows the cost at 3.0.',
        "- **In the simulator a successful hold ends the case for good** (the scammer never",
        "  tries again). The cost table does not rely on that: it counts only the approved share",
        "  of an uncovered hold's loss as prevented (85%, range 60-100%).",
        "- **Today's policy** here leaves out the live bank's blocking of reported payees.",
        "",
        "## Decisions applied (review stop 2, 19 Dec 2026)",
        "",
        "- Arm C kept as an option, with every extra genuine give-up counted as a cost; the",
        "  guardrail flag stays in the experiment report. Step 7's uplift model should target C.",
        "- Main-seed estimates as starting values; tornado ranges are the wider of each 95%",
        "  interval and the 3-seed range.",
        "- B vs A is not significant on the main seed: noted wherever B's effect is used.",
        "",
        "## Decisions applied (step 6 review, 19 Dec 2026)",
        "",
        "- The share of a blocked case's loss that a block prevents is an approved assumption:",
        "  starting value 50%, range 25-100%. It replaces the earlier 100% and the separate block",
        "  stress tests; 100% is reported above as the upper end of the range.",
        "- Likewise for holds: the share of an uncovered hold's loss that is prevented is an",
        "  approved assumption, starting value 85%, range 60-100%. A hold's chance of stopping a",
        "  scam is the call's stop rate (70%) times this share.",
        "- The scale-up stays at the approved 2.0.",
    ]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
