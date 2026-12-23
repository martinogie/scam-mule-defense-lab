"""Phase 5 step 8: the results report (STOP 3), in plain words, from the saved figures only.

    uv run python -m models.mule.results
    uv run python -m models.mule.results --measure-payee-banks data/sim/full-seed20261129-24m

Reads docs/experiments/phase5_*.json and writes docs/reviews/phase5_results.md. Every number is
computed from those files; none typed in. `--measure-payee-banks` first writes
phase5_payee_banks.json from a full run (needs its truth events, so only the main seed).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.parquet as pq

from models.mule.review import LOOKALIKES, OTHER
from models.scam.evaluate import BUDGETS

SEEDS = (20261129, 20261130, 20261131)
TODAY = "today's process"
NAMES = {"lightgbm": "LightGBM", "graphsage": "GraphSAGE", "rules": "the rules"}


LIMITS = [
    "- Simulated bank: the mules, their networks and the honest lookalikes are built from"
    " public"
    " figures and approved assumptions, not real accounts. Real mule rings adapt to"
    " detection; these"
    " do not yet (Phase 8).",
    "- The review team's accuracy (90% of real mules confirmed, 2% of honest accounts wrongly"
    " frozen)"
    " and size (10 a day) are approved assumptions, not measurements.",
    "- Labels are the bank's own known-mule list: late, incomplete and sometimes wrong."
    " Models learn"
    " what the bank eventually finds, which is not the same as every mule.",
    "- The 90-day warm-up means no account is scored in the first three months of a run.",
    "- Three seeds give a range, not a confidence interval.",
    "- Each model was trained once with settings fixed in advance (no search). A tuned"
    " GraphSAGE might do better; it was not tried, so the comparison is of these two settings.",
    "- False alarms fall on different honest groups: the model's more on online sellers, the"
    " rules' more on event organisers (table below). Any live use needs a check of who is"
    " reviewed, and fair treatment of honest look-alike customers.",
]


def _usd(x: float) -> str:
    return f"${x:,.0f}"


def _span(values: list[float], fmt: str = "{:,.0f}", money: bool = False) -> str:
    lo, hi = min(values), max(values)

    def f(v: float) -> str:
        return _usd(v) if money else fmt.format(v)

    return f(lo) if lo == hi else f"{f(lo)} to {f(hi)}"


def _by_name(test: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {r["name"]: r for r in test["results"]}


def _stopped(r: dict[str, Any]) -> float:
    total = max(float(r["dollars_forwarded_no_freeze"]), 1.0)
    return 1.0 - float(r["dollars_forwarded_before_freeze"]) / total


def test_table(tests: list[dict[str, Any]], chosen: str) -> list[str]:
    names = ["today's process", "rules"] + ([chosen] if chosen != "rules" else [])
    head = "| | " + " | ".join(f"seed {t['seed']}" for t in tests) + " | Range |"
    lines = [head, "|---" * (len(tests) + 2) + "|"]

    def row(label: str, name: str, get: Any, fmt: Any) -> str:
        vals = [get(_by_name(t)[name]) for t in tests]
        return f"| {label} | " + " | ".join(fmt(v) for v in vals) + f" | {fmt_range(vals, fmt)} |"

    def fmt_range(vals: list[Any], fmt: Any) -> str:
        ok = [v for v in vals if v is not None]
        if not ok:
            return "-"
        lo, hi = min(ok), max(ok)
        return fmt(lo) if lo == hi else f"{fmt(lo)} to {fmt(hi)}"

    def days(v: float | None) -> str:
        return "-" if v is None else f"{v:.1f}"

    for name in names:
        label = NAMES.get(name, name)
        lines += [
            row(
                f"{label}: dollars forwarded before freeze",
                name,
                lambda r: r["dollars_forwarded_before_freeze"],
                _usd,
            ),
            row(
                f"{label}: share of mule dollars stopped",
                name,
                lambda r: 100 * _stopped(r),
                lambda v: f"{v:.1f}%",
            ),
        ]
        if name != "today's process":
            lines += [
                row(
                    f"{label}: mules found per review day",
                    name,
                    lambda r: r["mules_found_per_review_day"],
                    lambda v: f"{v:.2f}",
                ),
                row(
                    f"{label}: honest accounts wrongly frozen",
                    name,
                    lambda r: r["wrongly_frozen"],
                    str,
                ),
            ]
        lines += [
            row(
                f"{label}: time to detect, median days",
                name,
                lambda r: r["detect_days_median"],
                days,
            ),
            row(
                f"{label}: time to detect, 90th percentile",
                name,
                lambda r: r["detect_days_p90"],
                days,
            ),
        ]
    lines.append(
        row(
            "With no freezes at all (for scale)",
            "today's process",
            lambda r: r["dollars_forwarded_no_freeze"],
            _usd,
        )
    )
    return lines


def false_alarm_table(tests: list[dict[str, Any]], chosen: str) -> list[str]:
    names = ["rules"] + ([chosen] if chosen != "rules" else [])
    lines = [
        "| False alarms (honest accounts reviewed), summed over the three seeds | "
        + " | ".join(NAMES.get(n, n) for n in names)
        + " |",
        "|---" * (len(names) + 1) + "|",
    ]
    for kind in (*LOOKALIKES, OTHER):
        vals = [sum(_by_name(t)[n]["false_alarms"][kind] for t in tests) for n in names]
        lines.append(f"| {kind} | " + " | ".join(f"{v:,}" for v in vals) + " |")
    return lines


def payee_lines(p: dict[str, Any] | None) -> list[str]:
    if not p or "tune" not in p:
        return ["Not run."]
    champ, chall = "frozen Phase 3 model", "with payee mule risk"
    out = [
        f"- Trained on the same {p['train']['rows']:,} rows as the frozen Phase 3 model;"
        f" {p['train']['rows_with_payee_risk']:,} of them had a payee mule score.",
        f"- Mule scores from {len(p['refit']['refits'])} monthly refits (each trained only on"
        " labels"
        " known before its month); a payment uses the payee's score from the day before or"
        " earlier.",
        "",
    ]

    def block(title: str, w: dict[str, Any]) -> list[str]:
        rows = [
            f"**{title}** ({w['scored_payments']:,} scored payments)",
            "",
            "| | " + " | ".join(f"{100 * b:g}% budget" for b in BUDGETS) + " | AUC (bank) |",
            "|---" * (len(BUDGETS) + 2) + "|",
        ]
        for name in (champ, chall):
            m = w[name]
            rows.append(
                f"| {name}: value detection (bank-visible) | "
                + " | ".join(f"{100 * m[f'budget_{b:g}']['vdr_bank']:.1f}%" for b in BUDGETS)
                + f" | {m['auc_bank']:.4f} |"
            )
            rows.append(
                f"| {name}: value detection (truth, scams) | "
                + " | ".join(f"{100 * m[f'budget_{b:g}']['vdr_scam']:.1f}%" for b in BUDGETS)
                + " | |"
            )
        return [*rows, ""]

    out += block("Tune months 15-18, seed 20261129", p["tune"])
    if "fresh" in p:
        out += block("Fresh seed 20261220, all 6 months (run once)", p["fresh"]["all_6_months"])
        out += block(
            "Fresh seed 20261220, months 4-6 (when payee scores exist)",
            p["fresh"]["months_4_6_with_scores"],
        )
    return out


def _one(x: float | None) -> str:
    return "?" if x is None else f"{x:.1f}"


def measure_payee_banks(run: Path) -> dict[str, Any]:
    """Where victims' scam dollars go: to accounts at this bank (which have a mule score) or to
    accounts elsewhere (which never can). Uses the run's truth to find the scam payments."""
    scam_ids = (
        ds.dataset(run / "truth" / "events", format="parquet", partitioning="hive")
        .to_table(columns=["event_id"], filter=ds.field("source") == "scammers")
        .column("event_id")
    )
    pay = ds.dataset(run / "bank" / "events", format="parquet", partitioning="hive").to_table(
        columns=["event_type", "counterparty", "amount_cents", "month"],
        filter=(ds.field("event_id").isin(scam_ids)) & (ds.field("event_type") == 0),
    )
    ours = pq.read_table(run / "bank" / "accounts.parquet", columns=["account"])["account"]
    own = pc.is_in(pay["counterparty"], value_set=ours).to_numpy(zero_copy_only=False)
    usd = pay["amount_cents"].to_numpy() / 100
    month = pay["month"].to_numpy()
    out: dict[str, Any] = {"run": run.name}
    for name, sel in (
        ("all_months", month > 0),
        ("tune_15_18", (month >= 15) & (month <= 18)),
        ("test_19_24", month >= 19),
    ):
        total = float(usd[sel].sum())
        out[name] = {
            "scam_payments": int(sel.sum()),
            "scam_dollars": round(total, 2),
            "share_dollars_to_this_bank": float(usd[sel & own].sum() / total) if total else 0.0,
        }
    return out


def recommendation(p: dict[str, Any] | None, banks: dict[str, Any] | None = None) -> list[str]:
    """The decision on the challenger, with the primary measure (bank-visible value detection at
    0.5%) behind it."""
    if not p or "tune" not in p:
        return []

    def gain(w: dict[str, Any]) -> float:
        b = "budget_0.005"
        return float(
            w["with payee mule risk"][b]["vdr_bank"] - w["frozen Phase 3 model"][b]["vdr_bank"]
        )

    gains = [gain(p["tune"])]
    if "fresh" in p:
        gains.append(gain(p["fresh"]["all_6_months"]))
    pts = ", ".join(f"{100 * g:+.1f}" for g in gains)
    share = p["train"]["rows_with_payee_risk"] / max(p["train"]["rows"], 1)
    elsewhere = ""
    if banks:
        a = banks["all_months"]["share_dollars_to_this_bank"]
        t = banks["test_19_24"]["share_dollars_to_this_bank"]
        elsewhere = (
            f" On seed 20261129 only {a:.1%} of victims' scam dollars went to accounts at this bank"
            f" ({t:.1%} in months 19-24)."
        )
    return [
        f"Change in bank-visible value detection at the 0.5% budget (percentage points; tune"
        f" months, then fresh seed): {pts}.",
        "",
        "**Decision (Martins, 22 December 2026): tested and rejected.** The payee's mule score is"
        " not added to the scam model; the frozen Phase 3 model stays. Why: it did worse on the"
        f" fresh seed 20261220 ({100 * gains[-1]:+.1f} points at the 0.5% budget), and most scam"
        " money goes to accounts at other banks, where the score does not exist."
        f"{elsewhere} Only {share:.0%} of the training rows had a payee mule score at all.",
    ]


def write(folder: Path, out: Path) -> None:
    def load(name: str) -> dict[str, Any] | None:
        p = folder / name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    frozen = load("phase5_frozen.json") or {}
    chosen = frozen.get("chosen", "rules")
    tests = [t for t in (load(f"phase5_test_{s}.json") for s in SEEDS) if t is not None]
    banks = load("phase5_payee_banks.json")
    step1 = load("phase5_step1.json") or {}
    lines = [
        "# Phase 5 results: finding money mules (STOP 3)",
        "",
        "*All figures come from the **calibrated simulation** (synthetic data), not a real bank."
        " Full size,"
        " 24 months; the main seed is 20261129, with two fresh replicate seeds (20261130,"
        " 20261131) for the"
        " one-time test, reported as ranges. Dated 22 December 2026.*",
        "",
        "## In one paragraph",
        "",
    ]
    if tests:
        b = [_by_name(t) for t in tests]
        lines.append(
            f"The committed rule chose **{NAMES.get(chosen, chosen)}** on the tune months"
            f" ({frozen.get('why', '')})."
            " On the one-time test (months 19-24, three seeds), mules forwarded"
            f" {_span([x[chosen]['dollars_forwarded_before_freeze'] for x in b], money=True)}"
            " before"
            f" their accounts were frozen, against"
            f" {_span([x['rules']['dollars_forwarded_before_freeze'] for x in b], money=True)}"
            " with the"
            " rules and"
            f" {_span([x[TODAY]['dollars_forwarded_before_freeze'] for x in b], money=True)}"
            " with today's process alone (freeze only when a report or another bank's notice"
            " arrives)."
            f" The cost: {NAMES.get(chosen, chosen)} wrongly froze"
            f" {_span([x[chosen]['wrongly_frozen'] for x in b])} honest accounts over the six"
            f" months (the rules: {_span([x['rules']['wrongly_frozen'] for x in b])})."
        )
    else:
        lines.append("The one-time test has not been run yet.")
    lines += [
        "",
        "## Limits (read these first)",
        "",
        *LIMITS,
        "",
        "## What was built (steps 1-7)",
        "",
        "1. **Data and label timeline** (docs/reviews/phase5_step1_data.md): the bank learns about"
        " mules late and not always: median"
        f" {_one(step1.get('delay_days', {}).get('median'))} days after the first scam money;"
        f" {step1.get('known_list', {}).get('true_mules_not_learned_in_run', '?')} mules never"
        " learned during the run.",
        "2. **Daily features with no look into the future** (models/mule/features.py): 33"
        " features per"
        " candidate account per day, from the bank's records before that day only; known mules"
        " count only"
        " from the day after the bank learned. Leakage tests: dropping later events, removing later"
        " mule learn-events, shuffling time.",
        "3. **Labels, split, review queue, baselines and the selection rule**, committed before"
        " training"
        " (docs/model_cards/mule_selection_rule.md).",
        "4. **LightGBM** with Phase 3's fixed settings.",
        "5. **GraphSAGE** on weekly 30-day snapshots, link age as an input (torch, CPU only).",
        "6. **Selection on months 15-18, freeze, one-time test on months 19-24** for three seeds.",
        "7. **Payee mule risk fed to the Phase 3 scam model** as a challenger (monthly refits,"
        " previous"
        " day's score).",
        "",
        "## The one-time test (months 19-24), 10 reviews a day",
        "",
    ]
    lines += test_table(tests, chosen) if tests else ["Not run."]
    lines += ["", *(false_alarm_table(tests, chosen) if tests else []), ""]
    lines += ["## Tune months (15-18, seed 20261129): how the choice was made", ""]
    for name, r in (frozen.get("tune") or {}).items():
        lines.append(
            f"- {NAMES.get(name, name)}: {_usd(r['dollars_forwarded_before_freeze'])} forwarded"
            " before"
            f" freeze, {r['mules_found_per_review_day']:.2f} mules per review day."
        )
    lines += [
        "",
        f"Rule SHA-256 at the freeze: `{frozen.get('selection_rule_sha256', '-')}`.",
        "",
        "## Step 7: the payee's mule risk as an input to the scam model",
        "",
        *payee_lines(load("phase5_payee_risk.json")),
        *recommendation(load("phase5_payee_risk.json"), banks),
        "",
        "## What Martins needs to decide",
        "",
        "1. Sign off Phase 5 (or ask for changes). The step 7 challenger is already decided:"
        " tested and rejected (above).",
    ]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--experiments", type=Path, default=Path("docs/experiments"))
    parser.add_argument("--out", type=Path, default=Path("docs/reviews/phase5_results.md"))
    parser.add_argument("--measure-payee-banks", type=Path, metavar="RUN")
    args = parser.parse_args(argv)
    if args.measure_payee_banks:
        found = measure_payee_banks(args.measure_payee_banks)
        target = args.experiments / "phase5_payee_banks.json"
        target.write_text(json.dumps(found, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {target}")
    write(args.experiments, args.out)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
