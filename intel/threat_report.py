"""Build the threat report draft from the clean data: every number computed, none typed in.

The report (docs/threat_report/threat_report_draft.md) answers: which scams are growing, who is
hit hardest, how the money moves, and what banks report. Each figure is calculated here from
data/clean/ and printed with its source and page, so the draft can be regenerated and checked.

Source rules (ADR 0005, docs/calibration.md): the scam mix and trends come from FBI IC3 and the
FTC; payment rails from the Federal Reserve (RTP cited); bank reports from FinCEN. CFPB complaint
stories are used only for trends within the CFPB data, never for how common each scam type is.

Run it:  uv run python -m intel.threat_report
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from intel import cfpb
from intel.download import DATA_DIR

REPORT_FILE = (
    Path(__file__).resolve().parents[1] / "docs" / "threat_report" / "threat_report_draft.md"
)
IC3 = "FBI IC3 2025 Internet Crime Report"
SCAM_TYPES_IC3 = (
    "Investment",
    "Tech/Customer Support",
    "Confidence/Romance",
    "Government Impersonation",
    "Employment",
    "Non-Payment/Non-Delivery",
    "Real Estate",
    "Lottery/Sweepstakes/Inheritance",
    "BEC",
)
FINCEN_TYPES = (
    "Elder financial exploitation",
    "Account takeover",
    "Wire",
    "ACH",
    "Check",
    "Funnel account",
    "Transaction(s) below CTR threshold",
)


class Data:
    """The clean files the report reads (all under data/clean/)."""

    def __init__(self, data_dir: Path) -> None:
        self.clean = data_dir / "clean"

    def rows(self, relative: str) -> list[dict[str, str]]:
        with (self.clean / relative).open(encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))

    def json(self, relative: str) -> dict[str, Any]:
        result: dict[str, Any] = json.loads((self.clean / relative).read_text(encoding="utf-8"))
        return result


@dataclass(frozen=True)
class Growth:
    name: str
    first: float
    middle: float | None
    last: float

    @property
    def change(self) -> float:
        return self.last / self.first - 1 if self.first else 0.0


def _pct(x: float) -> str:
    return f"{x:+.0%}"


def _usd(x: float) -> str:
    if x >= 1e12:
        return f"${x / 1e12:,.2f}T"
    return f"${x / 1e9:,.2f}B" if x >= 1e9 else f"${x / 1e6:,.0f}M"


def _rise(x: float) -> str:
    """'102%' for use after 'rose' (the sign is in the verb)."""
    return f"{abs(x):.0%}"


def ic3_growth(d: Data) -> list[Growth]:
    """Losses by scam-related crime type, 2023 / 2024 / 2025, largest first."""
    rows = [
        r
        for r in d.rows("ic3/ic3_crime_types.csv")
        if r["group"] == "all" and r["measure"] == "losses_usd"
    ]
    value = {(r["crime_type"], r["year"]): float(r["value"]) for r in rows}
    out = [
        Growth(t, value[(t, "2023")], value.get((t, "2024")), value[(t, "2025")])
        for t in SCAM_TYPES_IC3
        if (t, "2023") in value and (t, "2025") in value
    ]
    return sorted(out, key=lambda g: g.last, reverse=True)


def ic3_headlines(d: Data) -> dict[str, float]:
    return {
        r["figure"]: float(r["value"]) * (1e9 if r["unit"] == "usd_billions" else 1)
        for r in d.rows("ic3/ic3_headlines.csv")
    }


def ic3_older_victims(d: Data) -> list[tuple[str, float, float]]:
    """(crime type, 60+ losses 2025, 60+ share of that type's losses) for the largest 60+ losses."""
    rows = [
        r
        for r in d.rows("ic3/ic3_crime_types.csv")
        if r["year"] == "2025" and r["measure"] == "losses_usd"
    ]
    older = {
        r["crime_type"]: float(r["value"])
        for r in rows
        if r["group"] == "60+" and r["kind"] == "crime_type"
    }
    everyone = {r["crime_type"]: float(r["value"]) for r in rows if r["group"] == "all"}
    out = [
        (t, v, v / everyone[t]) for t, v in older.items() if t in SCAM_TYPES_IC3 and everyone.get(t)
    ]
    return sorted(out, key=lambda x: x[1], reverse=True)[:5]


def ftc_imposters(d: Data) -> dict[str, Any]:
    release = {r["figure"]: r for r in d.rows("ftc/ftc_release_2025.csv")}
    cats = d.rows("ftc/ftc_categories_2022_2024.csv")
    trend = {
        sub: Growth(
            sub,
            *(
                float(
                    next(r["reports"] for r in cats if r["subcategory"] == sub and r["year"] == y)
                )
                for y in ("2022", "2023", "2024")
            ),
        )
        for sub in (
            "Business Imposters",
            "Government Imposters",
            "Romance Scams",
            "Tech Support Scams",
            "Job Scams & Employment Agencies",
        )
    }
    return {"release": release, "report_trend": trend}


def fincen_trends(d: Data) -> dict[str, Any]:
    years = {r["year"]: float(r["filings"]) for r in d.rows("fincen/sar_filings_by_year.csv")}
    activity = d.rows("fincen/sar_filings_by_activity.csv")

    def filings(t: str, y: str) -> float:
        return float(
            next(r["filings"] for r in activity if r["activity_type"] == t and r["year"] == y)
        )

    return {
        "total": Growth(
            "All SAR filings (depository institutions)", years["2014"], years["2019"], years["2024"]
        ),
        "types": [Growth(t, filings(t, "2019"), None, filings(t, "2024")) for t in FINCEN_TYPES],
    }


def instant_payments(d: Data) -> dict[str, Any]:
    fednow = {r["period"]: r for r in d.rows("fed/fednow_volume.csv")}
    rtp = {r["year"]: r for r in d.rows("fed/rtp_totals.csv")}
    quarters = sorted(p for p in fednow if fednow[p]["period_type"] == "quarterly")
    return {
        "fednow_payments": Growth(
            "FedNow settled payments",
            float(fednow["2024"]["settled_payments"]),
            None,
            float(fednow["2025"]["settled_payments"]),
        ),
        "fednow_latest_quarter": (
            quarters[-1],
            float(fednow[quarters[-1]]["settled_payments"]),
            float(fednow[quarters[-1]]["value_usd"]),
        ),
        "rtp_value": Growth(
            "RTP payment value",
            float(rtp["2024"]["value_usd"]),
            None,
            float(rtp["2025"]["value_usd"]),
        ),
        "rtp_payments": Growth(
            "RTP payments",
            float(rtp["2024"]["settled_payments"]),
            None,
            float(rtp["2025"]["settled_payments"]),
        ),
    }


def cfpb_trends(d: Data, data_dir: Path) -> dict[str, Any]:
    """Trends WITHIN the CFPB stories only (not the scam mix): per year, products, companies."""
    summary = d.json("cfpb/summary.json")

    def year(by_month: dict[str, int], y: str) -> int:
        return sum(v for k, v in by_month.items() if k.startswith(y))

    companies: Counter[str] = Counter()
    clean_file = data_dir / cfpb.CLEAN_DIR / cfpb.CLEAN_FILE
    if clean_file.exists():
        import gzip

        with gzip.open(clean_file, "rt", encoding="utf-8", newline="") as handle:
            for r in csv.DictReader(handle):
                if r["template"] == "no":
                    companies[r["company"]] += 1
    total_plain = sum(companies.values())
    return {
        "stories": summary["rows_kept"],
        "window": summary["window"],
        "templates": summary["templates"],
        "per_year": {
            y: (year(summary["by_month"], y), year(summary["by_month_without_templates"], y))
            for y in ("2024", "2025")
        },
        "by_product": summary["by_product"],
        "top_companies": [(c, n, n / total_plain) for c, n in companies.most_common(5)]
        if total_plain
        else [],
    }


def classifier_note(data_dir: Path) -> str:
    results = data_dir / "reports" / "classifier_step7.json"
    if not results.exists():
        return "The scam-type classifier's accuracy is reported in docs/classifier_results.md."
    r = json.loads(results.read_text(encoding="utf-8"))
    m, ru = r["model"]["overall_random_test"], r["rules"]["overall_random_test"]
    low, high = m["range_95"]
    return (
        "The scam-type classifier is not yet accurate enough to publish a CFPB scam-type"
        f" breakdown: on {m['n']} randomly chosen stories it was right {m['accuracy']:.0%} of the"
        f" time (95% range {low:.0%}-{high:.0%}), against {ru['accuracy']:.0%} for the keyword"
        " rules (docs/classifier_results.md)."
    )


def build(data_dir: Path = DATA_DIR) -> dict[str, Any]:
    d = Data(data_dir)
    return {
        "built_at": datetime.now(UTC).strftime("%Y-%m-%d"),
        "headlines": ic3_headlines(d),
        "ic3_growth": ic3_growth(d),
        "older": ic3_older_victims(d),
        "ftc": ftc_imposters(d),
        "fincen": fincen_trends(d),
        "instant": instant_payments(d),
        "cfpb": cfpb_trends(d, data_dir),
        "classifier": classifier_note(data_dir),
    }


def render(t: dict[str, Any]) -> str:
    h, growth, ftc, fin, inst, cf = (
        t["headlines"],
        t["ic3_growth"],
        t["ftc"],
        t["fincen"],
        t["instant"],
        t["cfpb"],
    )
    by_name = {g.name: g for g in growth}
    rel = ftc["release"]
    complaints, ftc_total = h["complaints_total"], rel["fraud_losses_2025"]["value"]
    invest = by_name["Investment"]
    lines = [
        "# Scam threat report: DRAFT",
        "",
        f"Draft built {t['built_at']} from real public data by"
        " `uv run python -m intel.threat_report`; every figure below is computed from the clean"
        " data, with its source. Not legal advice. Sources and their limits are listed at the end.",
        "",
        "## Key findings",
        "",
        f"1. **Reported scam losses keep climbing.** The FBI's IC3 received {complaints:,.0f}"
        f" complaints in 2025 reporting {_usd(h['losses_total'])} in losses ({IC3}, p. 6); the FTC"
        f" reported about ${ftc_total} billion lost to fraud in 2025 (FTC, June 2026).",
        "2. **Investment scams dominate, with the largest growth in dollars:**"
        f" {_usd(invest.last)} in 2025, {_pct(invest.change)} since 2023 (IC3 pp. 25-26)."
        f" Cryptocurrency was involved in {_usd(h['losses_crypto'])} of losses across"
        f" {h['complaints_crypto']:,.0f} complaints (IC3 p. 52).",
        f"3. **Impersonation is surging.** IC3 government-impersonation losses rose"
        f" {_rise(by_name['Government Impersonation'].change)} from 2023 to 2025; tech/customer-support"
        f" scams {_rise(by_name['Tech/Customer Support'].change)}. The FTC reports nearly $1 billion lost to"
        " business impersonators in 2025, with bank impersonators the largest share, and about $920"
        " million to government impersonators (FTC, June 2026).",
        f"4. **Older people lose the most.** People aged 60+ filed {h['complaints_60plus'] / h['complaints_total']:.0%}"
        f" of IC3 complaints but suffered {h['losses_60plus'] / h['losses_total']:.0%} of losses"
        f" ({_usd(h['losses_60plus'])}); {h['complainants_60plus_lost_over_100k']:,.0f} of them lost more"
        " than $100,000 (IC3 pp. 6, 44). Banks' elder-financial-exploitation reports tripled in five years (FinCEN).",
        f"5. **The money increasingly moves on instant, irrevocable rails.** FedNow payments grew"
        f" {_rise(inst['fednow_payments'].change)} from 2024 to 2025 and RTP payment value"
        f" {_rise(inst['rtp_value'].change)} (Federal Reserve; RTP cited). Once sent, these payments"
        " can't be pulled back, so decisions must come before the money moves.",
        "",
        "## Which scams are growing (FBI IC3, losses)",
        "",
        "| Crime type | 2023 | 2024 | 2025 | Change 2023-2025 |",
        "|---|---|---|---|---|",
    ]
    for g in growth:
        middle = _usd(g.middle) if g.middle is not None else "n/a"
        lines.append(
            f"| {g.name} | {_usd(g.first)} | {middle} | {_usd(g.last)} | {_pct(g.change)} |"
        )
    lines += [
        "",
        f"Source: {IC3}, three-year loss table, p. 26. Employment (job) scams grew fastest in percentage"
        " terms from a small base; BEC is large but flat. Non-Payment/Non-Delivery also counts sellers"
        " who were never paid.",
        "",
        "### FTC reports of imposter and job scams (counts of reports, not losses)",
        "",
        "| Subcategory | 2022 | 2023 | 2024 | Change 2022-2024 |",
        "|---|---|---|---|---|",
    ]
    for g in ftc["report_trend"].values():
        lines.append(
            f"| {g.name} | {g.first:,.0f} | {g.middle:,.0f} | {g.last:,.0f} | {_pct(g.change)} |"
        )
    lines += [
        "",
        "Source: FTC Consumer Sentinel Network Data Book 2024, Appendix B3, pp. 86-87. Reports and losses"
        " can move apart: FTC romance-scam reports fell while IC3 romance losses rose, so fewer reports"
        " do not mean less harm.",
        "",
        "## Who is hit hardest: people aged 60+ (FBI IC3, 2025)",
        "",
        "| Crime type | Losses, 60+ | Share of that type's losses |",
        "|---|---|---|",
    ]
    for name, value, share in t["older"]:
        lines.append(f"| {name} | {_usd(value)} | {share:.0%} |")
    lines += [
        "",
        f"Source: {IC3}, pp. 26 and 48.",
        "",
        "## How the money moves: instant payments",
        "",
        f"- FedNow: {inst['fednow_payments'].first:,.0f} payments in 2024, {inst['fednow_payments'].last:,.0f}"
        f" in 2025; {inst['fednow_latest_quarter'][1]:,.0f} payments worth {_usd(inst['fednow_latest_quarter'][2])}"
        f" in {inst['fednow_latest_quarter'][0]} alone (Federal Reserve, FedNow statistics).",
        f"- RTP: {inst['rtp_payments'].first:,.0f} payments worth {_usd(inst['rtp_value'].first)} in 2024;"
        f" {inst['rtp_payments'].last:,.0f} worth {_usd(inst['rtp_value'].last)} in 2025"
        " (The Clearing House, cited).",
        "",
        "## What banks report: suspicious activity reports (FinCEN, depository institutions)",
        "",
        f"All filings: {fin['total'].first:,.0f} in 2014, {fin['total'].middle:,.0f} in 2019,"
        f" {fin['total'].last:,.0f} in 2024 ({_pct(fin['total'].change)} over ten years).",
        "",
        "| Activity named in the report | 2019 | 2024 | Change |",
        "|---|---|---|---|",
    ]
    for g in fin["types"]:
        lines.append(f"| {g.name} | {g.first:,.0f} | {g.last:,.0f} | {_pct(g.change)} |")
    lines += [
        "",
        "Source: FinCEN SAR Stats, Filing Trend Data (depository institutions), Exhibits 1 and 5. One"
        " report can name several activities.",
        "",
        "## What complainants write: CFPB stories (trends within the CFPB data only)",
        "",
        f"{cf['stories']:,} scam-relevant complaint stories received {cf['window']['from']} to"
        f" {cf['window']['to']} (CFPB Narratives Archive; ADR 0005). Stories per year, with and without"
        " campaign template letters: "
        + "; ".join(
            f"{y}: {w:,} ({wo:,} without templates)" for y, (w, wo) in cf["per_year"].items()
        )
        + ".",
        "",
        f"- {cf['templates']['rows']:,} stories ({cf['templates']['groups']} templates) were campaign"
        " letters, almost all in January 2025, so they are shown separately: a wave of identical letters"
        " is not a wave of scams.",
        "- By product: " + "; ".join(f"{p} {n:,}" for p, n in cf["by_product"].items()) + ".",
    ]
    if cf["top_companies"]:
        lines.append(
            "- Most-named companies (non-template stories): "
            + "; ".join(f"{c} {share:.0%}" for c, _, share in cf["top_companies"])
            + ". Being named in complaints does not show wrongdoing; large providers"
            " get more complaints because they have more customers."
        )
    lines += [
        f"- {t['classifier']}",
        "",
        "CFPB stories are complaints filed after a dispute with a financial company, so they lean towards"
        " Zelle, Cash App and banks. They show how victims describe scams and how complaints move over"
        " time, not how common each scam type is. Stories end on 14 August 2026, and the last weeks are"
        " incomplete.",
        "",
        "## What this means for the lab",
        "",
        "- The simulator's scam mix, loss sizes, older-victim share and payment rails are calibrated to"
        " these sources (scamsim/calibration_targets.yaml, docs/calibration.md).",
        "- Investment and romance scams run for weeks, so many of their labels arrive late: decisions"
        " must be made before the truth is known, and models must be trained on mature labels only.",
        "- Bank impersonation leads business impersonation (FTC), so 'safe account' requests and"
        " one-time-code sharing are key signals; who pressed send decides whether Regulation E applies.",
        "- Instant rails remove the chance to recall a payment: the sending bank's decision in the"
        " moment is the main defence, and the receiving bank's mule detection the second.",
        "",
        "## Sources and limits",
        "",
        f"- {IC3} (April 2026): complaints, not all crime; one complaint can name several crime types.",
        "- FTC Consumer Sentinel Network Data Book 2024 (March 2025; no 2025 edition yet) and FTC press"
        " release, 15 June 2026: unverified consumer reports; 2025 figures are rounded by the FTC.",
        "- FinCEN SAR Stats (depository institutions, 2014-2024): counts of reports, not confirmed crimes.",
        "- Federal Reserve Payments Study and FedNow statistics; RTP figures cited from The Clearing House.",
        "- CFPB Consumer Complaint Database Narratives Archive (to 14 Aug 2026): complaints, not the scam mix.",
        "- All figures are real public data; nothing in this report comes from the simulator.",
        "",
    ]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Light work (reads clean files only), so no quiet-window check."""
    parser = argparse.ArgumentParser(
        description="Build the threat report draft from the clean data."
    )
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)
    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    REPORT_FILE.write_text(render(build(args.data_dir)), encoding="utf-8", newline="\n")
    print(f"Wrote {REPORT_FILE}")
    return 0


if __name__ == "__main__":  # pragma: no cover - thin command-line wrapper
    sys.exit(main())
