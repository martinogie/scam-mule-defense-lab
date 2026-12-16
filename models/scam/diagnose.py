"""Why is the scam model's AUC so high? A diagnosis on the training and tuning months only.

    uv run python -m models.scam.diagnose

Martins' questions (5 Dec 2026), answered with months 1-18 only (the test months 19-24 are not read):
1. new-payee signal by payment number within a scam case and by scam type, and which payments of a
   reported case carry the bank-visible label;
2. payee fan-in (earlier distinct payers) for scam payees against genuine new payees, by payee kind;
3. rail mix of scam payments against genuine first payments to a payee of similar size;
4. precision at the committed alert budgets, genuine customers alerted per scam caught, and PR-AUC.

This is truth-side analysis (it reads the truth folder); nothing here feeds the model.
Writes docs/reviews/phase3_diagnosis.md. All figures come from the calibrated simulation.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np
import numpy.typing as npt
from sklearn.metrics import average_precision_score, roc_auc_score

from features.build import read_parts
from features.definitions import NAMES
from models.scam.data import TRAIN, TUNE, Reports, days, run_end_ts, training_sample
from models.scam.evaluate import BUDGETS, Window, alerts, score_window
from models.scam.train import Boosted, load
from scamsim.events import Rail
from scamsim.scams import TYPES
from scamsim.world import AccountKind

FEATURES = Path("data/features/full-seed20261129-24m-correction")
MODELS = Path("data/models/scam/full-seed20261129-24m-correction")
SCAM, FRAUD = 1, 2
BANDS = (
    (0, 50_000, "under $500"),
    (50_000, 200_000, "$500-2,000"),
    (200_000, 1_000_000, "$2,000-10,000"),
    (1_000_000, 1 << 62, "$10,000+"),
)
KEEP = (
    "event_id",
    "ts",
    "payee",
    "amount_cents",
    "rail",
    "payee_new_24h",
    "first_payment_to_payee",
    "payee_distinct_payers",
    "secs_since_payee_added",
)
Table = dict[str, np.ndarray]


def _pct(x: float) -> str:
    return "n/a" if x != x else f"{x:.0%}"


def collect(folder: Path, months: range) -> tuple[Table, Table]:
    """Scam/fraud/labelled rows in full; genuine first payments to a payee (a sample); per day."""
    reports, end = Reports.load(folder), run_end_ts(folder)
    truth = read_parts(folder / "truth", "scored")
    t_ids = truth["event_id"].astype(np.int64)
    order = np.argsort(t_ids)
    t_ids, t_kind, t_case, t_type = (
        t_ids[order],
        truth["kind"][order],
        truth["case"][order],
        truth["scam_type"][order],
    )
    acc = read_parts(folder / "truth", "accounts")
    a_ids = acc["account"].astype(np.int64)
    a_order = np.argsort(a_ids)
    a_ids, a_kind = a_ids[a_order], acc["kind"][a_order]
    bad_parts: dict[str, list[np.ndarray]] = defaultdict(list)
    new_parts: dict[str, list[np.ndarray]] = defaultdict(list)
    rng = np.random.default_rng(0)
    for t in days(folder, months, reports, end):
        pos = np.minimum(np.searchsorted(t_ids, t["event_id"]), len(t_ids) - 1)
        hit = t_ids[pos] == t["event_id"]
        kind = np.where(hit, t_kind[pos], 0)
        case = np.where(hit, t_case[pos], -1)
        stype = np.where(hit, t_type[pos], -1)
        payee_kind = a_kind[np.minimum(np.searchsorted(a_ids, t["payee"]), len(a_ids) - 1)]
        extra = {
            "kind": kind,
            "case": case,
            "scam_type": stype,
            "label": t["label"],
            "mature": t["mature"],
            "payee_kind": payee_kind,
        }
        bad = (kind > 0) | t["label"]
        first_genuine = (
            (kind == 0) & (t["first_payment_to_payee"] == 1) & (rng.random(len(kind)) < 0.25)
        )
        for parts, rows in ((bad_parts, bad), (new_parts, first_genuine)):
            for k in KEEP:
                parts[k].append(t[k][rows])
            for k, v in extra.items():
                parts[k].append(v[rows])
    return (
        {k: np.concatenate(v) for k, v in bad_parts.items()},
        {k: np.concatenate(v) for k, v in new_parts.items()},
    )


def payment_number(case: npt.NDArray[np.int64], ts: npt.NDArray[np.int64]) -> npt.NDArray[np.int64]:
    """1 for a case's first scored payment, 2 for the second, ..."""
    order = np.lexsort((ts, case))
    rank = np.empty(len(case), dtype=np.int64)
    c = case[order]
    start = np.r_[True, c[1:] != c[:-1]]
    idx = np.arange(len(c))
    first = np.maximum.accumulate(np.where(start, idx, 0))
    rank[order] = idx - first + 1
    return rank


def section_new_payee(b: Table) -> list[str]:
    s = b["kind"] == SCAM
    n = payment_number(b["case"][s], b["ts"][s])
    new = b["payee_new_24h"][s] == 1
    lab = b["label"][s] & b["mature"][s]
    mat = b["mature"][s]
    lines = [
        "**By payment number within a scam case** (scam victims' scored payments, months 1-18):",
        "",
        "| payment number | payments | payee added in last 24 h | first payment to that payee | labelled (reported within 60 days, of mature) |",
        "|---|---|---|---|---|",
    ]
    for lo, hi, name in ((1, 1, "1st"), (2, 2, "2nd"), (3, 3, "3rd"), (4, 999, "4th or later")):
        k = (n >= lo) & (n <= hi)
        if k.any():
            fp = b["first_payment_to_payee"][s][k] == 1
            lines.append(
                f"| {name} | {int(k.sum()):,} | {_pct(new[k].mean())} | {_pct(fp.mean())} | {_pct(lab[k].sum() / max(1, mat[k].sum()))} |"
            )
    lines += [
        "",
        "**By scam type:**",
        "",
        "| scam type | payments | per case | payee added in last 24 h | labelled (of mature) |",
        "|---|---|---|---|---|",
    ]
    st = b["scam_type"][s]
    cases = b["case"][s]
    for i, ty in enumerate(TYPES):
        k = st == i
        if k.any():
            lines.append(
                f"| {ty.id} | {int(k.sum()):,} | {k.sum() / max(1, len(np.unique(cases[k]))):.1f} | {_pct(new[k].mean())} | "
                f"{_pct(lab[k].sum() / max(1, mat[k].sum()))} |"
            )
    # labelled rows: what they are
    lab_all = b["label"] & b["mature"]
    kinds = {
        SCAM: "scam victims",
        FRAUD: "unauthorised fraud (account takeover)",
        3: "mule forwards",
        0: "genuine (no truth flag)",
    }
    lines += [
        "",
        "**What the bank-visible labels are** (mature labelled payments, months 1-18):",
        "",
        "| truth | labelled payments | payee added in last 24 h |",
        "|---|---|---|",
    ]
    for code, name in kinds.items():
        m = lab_all & (b["kind"] == code)
        if m.any():
            lines.append(
                f"| {name} | {int(m.sum()):,} ({m.sum() / lab_all.sum():.0%}) | {_pct((b['payee_new_24h'][m] == 1).mean())} |"
            )
    # coverage within reported cases
    rep_cases = np.unique(cases[lab])
    in_rep = np.isin(cases, rep_cases) & mat
    lines += [
        "",
        f"Within the {len(rep_cases):,} scam cases with at least one labelled payment, {lab[in_rep].mean():.0%} of their mature scored payments are labelled "
        f"(a report names every payment made before it; payments after the report, or reported after 60 days, are not).",
    ]
    return lines


KIND_NAME = {
    int(AccountKind.PERSON_ELSEWHERE): "person at another bank (friends, family, sellers)",
    int(AccountKind.CUSTOMER): "another customer here (friends, landlords, sellers)",
    int(AccountKind.BUSINESS): "small business here",
    int(AccountKind.SUPPLIER): "business elsewhere (title companies, dealers, suppliers)",
    int(AccountKind.BILLER): "biller",
    int(AccountKind.EXTERNAL): "other account elsewhere",
    int(AccountKind.EMPLOYER): "employer",
    int(AccountKind.GOVERNMENT): "government",
    int(AccountKind.MERCHANT): "shop",
}


def _fan(v: np.ndarray) -> str:
    return f"{np.median(v):.0f} | {np.mean(v == 0):.0%} | {np.mean(v <= 2):.0%} | {np.mean(v >= 10):.0%}"


def section_fan_in(b: Table, g: Table) -> list[str]:
    s = b["kind"] == SCAM
    lines = [
        "**Earlier distinct payers of the payee** (`payee_distinct_payers`; payments into the payee from anyone, before this one):",
        "",
        "| payments to | payments | median | none | 2 or fewer | 10 or more |",
        "|---|---|---|---|---|---|",
        f"| scam payees (all scam victims' payments) | {int(s.sum()):,} | {_fan(b['payee_distinct_payers'][s])} |",
    ]
    fs = s & (b["first_payment_to_payee"] == 1)
    lines.append(
        f"| scam payees, victim's first payment to them | {int(fs.sum()):,} | {_fan(b['payee_distinct_payers'][fs])} |"
    )
    lines.append(
        f"| genuine first payments to a payee (25% sample), all | {len(g['kind']):,} | {_fan(g['payee_distinct_payers'])} |"
    )
    for k, name in KIND_NAME.items():
        m = g["payee_kind"] == k
        if m.sum() >= 50:
            lines.append(
                f"| genuine first payments: {name} | {int(m.sum()):,} | {_fan(g['payee_distinct_payers'][m])} |"
            )
    return lines


def section_rail(b: Table, g: Table) -> list[str]:
    s = b["kind"] == SCAM
    rails = (Rail.ACH, Rail.WIRE, Rail.CHECK, Rail.P2P, Rail.RTP, Rail.FEDNOW)
    lines = [
        "**Rail mix by size: scam payments against genuine first payments to a payee** (share of payments in each row):",
        "",
        "| size | who | payments | " + " | ".join(r.name for r in rails) + " |",
        "|---|---|---|" + "---|" * len(rails),
    ]
    for lo, hi, name in BANDS:
        for who, t, m in (("scam", b, s), ("genuine new payee", g, np.ones(len(g["kind"]), bool))):
            k = m & (t["amount_cents"] >= lo) & (t["amount_cents"] < hi)
            if k.sum():
                shares = [np.mean(t["rail"][k] == r) for r in rails]
                lines.append(
                    f"| {name} | {who} | {int(k.sum()):,} | "
                    + " | ".join(f"{x:.0%}" for x in shares)
                    + " |"
                )
    return lines


def section_precision(folder: Path, models: Path) -> list[str]:
    cands = {
        "logistic regression": load(models / "logistic.joblib"),
        "LightGBM": load(models / "lightgbm.joblib"),
    }
    w = score_window(folder, TUNE, cands)
    m = w.mature
    lines = [
        f"Tune months 15-18 ({len(w.amount):,} scored payments; {int((w.label & m).sum()):,} reported within 60 days among the mature ones; "
        f"{int((w.kind == SCAM).sum()):,} scam victims' payments in {len(np.unique(w.case[w.kind == SCAM])):,} cases). Not a model choice: nothing is frozen.",
        "",
        "| model | budget | alerts | precision (reported) | precision (truth scam or fraud) | genuine alerted per reported payment caught | genuine alerted per scam case caught | scam cases caught |",
        "|---|---|---|---|---|---|---|---|",
    ]
    genuine = w.kind == 0
    for name in cands:
        for budget in BUDGETS:
            a = alerts(w.scores[name], budget)
            rep = a & w.label & m
            caught = np.unique(w.case[a & (w.kind == SCAM)])
            caught = caught[caught >= 0]
            lines.append(
                f"| {name} | {budget:.1%} | {int(a.sum()):,} | {int(rep.sum()) / max(1, int((a & m).sum())):.1%} | "
                f"{int((a & (w.kind > 0) & (w.kind < 3)).sum()) / max(1, int(a.sum())):.1%} | "
                f"{int((a & genuine & m).sum()) / max(1, int(rep.sum())):.1f} | {int((a & genuine).sum()) / max(1, len(caught)):.1f} | "
                f"{len(caught):,} of {len(np.unique(w.case[(w.kind == SCAM) & (w.case >= 0)])):,} |"
            )
    lines += [
        "",
        "| model | AUC (reported) | PR-AUC (reported) | AUC (truth scam) | PR-AUC (truth scam) | base rate (reported) | base rate (truth scam) |",
        "|---|---|---|---|---|---|---|",
    ]
    for name in cands:
        y_b, s_b = w.label[m], w.scores[name][m]
        y_t, s_t = w.kind == SCAM, w.scores[name]
        lines.append(
            f"| {name} | {roc_auc_score(y_b, s_b):.4f} | {average_precision_score(y_b, s_b):.3f} | {roc_auc_score(y_t, s_t):.4f} | "
            f"{average_precision_score(y_t, s_t):.3f} | {y_b.mean():.4%} | {y_t.mean():.4%} |"
        )
    lines += [
        "",
        "PR-AUC means the average precision across all alert levels; it starts at the base rate for a random model, unlike AUC which starts at 0.5.",
        "",
        *precision_recall(w, cands),
    ]
    return lines


def precision_recall(w: Window, cands: dict[str, object]) -> list[str]:
    """Precision and recall at each budget, for all payments and for personal customers only.

    Alerts are the top share of ALL scored payments (one queue); the personal rows show how those
    alerts fall on payments by people (not businesses). Recall is against the hidden truth (scam
    payments, scam dollars, scam cases) and against the bank's own labels (reported payments)."""
    personal = w.age_band >= 0
    scam, genuine, m = w.kind == SCAM, w.kind == 0, w.mature
    lines = [
        "**Precision and recall at the committed budgets** (tune months; alerts = top share of all scored payments):",
        "",
        "| model | budget | payments by | alerts | precision (reported) | precision (truth scam or fraud) | recall: reported payments | recall: scam payments | recall: scam dollars | recall: scam cases | genuine alerted per scam case caught |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name in cands:
        for budget in BUDGETS:
            a_all = alerts(w.scores[name], budget)
            for who, g in (
                ("everyone", np.ones(len(a_all), bool)),
                ("personal customers", personal),
            ):
                a = a_all & g
                cases_all = np.unique(w.case[scam & g & (w.case >= 0)])
                caught = np.unique(w.case[a & scam & (w.case >= 0)])
                rep = w.label & m & g
                lines.append(
                    f"| {name} | {budget:.1%} | {who} | {int(a.sum()):,} | "
                    f"{(a & rep).sum() / max(1, int((a & m).sum())):.1%} | "
                    f"{(a & (w.kind > 0) & (w.kind < 3)).sum() / max(1, int(a.sum())):.1%} | "
                    f"{(a & rep).sum() / max(1, int(rep.sum())):.0%} | "
                    f"{(a & scam).sum() / max(1, int((scam & g).sum())):.0%} | "
                    f"{w.amount[a & scam].sum() / max(1, int(w.amount[scam & g].sum())):.0%} | "
                    f"{len(caught) / max(1, len(cases_all)):.0%} | "
                    f"{(a & genuine).sum() / max(1, len(caught)):.1f} |"
                )
    return lines


DROPS: dict[str, list[str]] = {
    "all features": [],
    "no payee fan-in": ["payee_distinct_payers", "payee_payments_7d"],
    "no payer history count": ["payer_prior_payments"],
    "no rail": ["rail"],
    "no new-payee timing": ["payee_new_24h", "secs_since_payee_added", "first_payment_to_payee"],
    "no session signals": ["on_call", "remote_access", "confirm_s", "pasted"],
    "no fan-in and no rail": ["payee_distinct_payers", "payee_payments_7d", "rail"],
}


class _Masked:
    """A model trained with some features blanked out (set to 0), scored the same way."""

    def __init__(self, model: Boosted, cols: list[int]) -> None:
        self.model, self.cols, self.name = model, cols, "masked"

    def score(self, x: np.ndarray) -> np.ndarray:
        x = x.copy()
        x[:, self.cols] = 0
        return self.model.score(x)


def section_ablation(folder: Path) -> list[str]:
    """Retrain LightGBM (same settings) without each group of features; score the tune months."""
    x, y, wt, _ = training_sample(folder, TRAIN)
    models = {}
    for name, drop in DROPS.items():
        cols = [NAMES.index(c) for c in drop]
        xx = x.copy()
        xx[:, cols] = 0
        models[name] = _Masked(Boosted.fit(xx, y, wt), cols)
    w = score_window(folder, TUNE, models)
    scam = w.kind == SCAM
    total = len(np.unique(w.case[scam & (w.case >= 0)]))
    lines = [
        "| features | PR-AUC (truth scam) | precision (truth) at 0.1% | scam cases caught at 0.1% | genuine alerted per case caught at 0.5% |",
        "|---|---|---|---|---|",
    ]
    for name in DROPS:
        s = w.scores[name]
        a1, a5 = alerts(s, 0.001), alerts(s, 0.005)
        c1 = np.unique(w.case[a1 & scam])
        c5 = np.unique(w.case[a5 & scam])
        c1, c5 = c1[c1 >= 0], c5[c5 >= 0]
        bad = (w.kind[a1] == SCAM) | (w.kind[a1] == FRAUD)
        lines.append(
            f"| {name} | {average_precision_score(scam, s):.3f} | {bad.mean():.1%} | {len(c1)} of {total} | "
            f"{int((a5 & (w.kind == 0)).sum()) / max(1, len(c5)):.1f} |"
        )
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--features", type=Path, default=FEATURES)
    parser.add_argument("--models", type=Path, default=MODELS)
    parser.add_argument("--out", type=Path, default=Path("docs/reviews/phase3_diagnosis.md"))
    parser.add_argument(
        "--ablation", action="store_true", help="also retrain without feature groups"
    )
    args = parser.parse_args(argv)
    b, g = collect(args.features, range(1, 19))
    lines = [
        "# Phase 3: why is the AUC so high? (training and tuning months only)",
        "",
        "Months 1-18 only; the test months 19-24 were not read. All figures come from the **calibrated simulation**",
        "(full size, seed 20261129). This is truth-side analysis; nothing here feeds the model.",
        "",
        "## 1. The new-payee signal",
        "",
        *section_new_payee(b),
        "",
        "## 2. Payee fan-in",
        "",
        *section_fan_in(b, g),
        "",
        "## 3. Rail mix",
        "",
        *section_rail(b, g),
        "",
        "## 4. Precision at the committed budgets, and PR-AUC",
        "",
        *section_precision(args.features, args.models),
    ]
    if args.ablation:
        lines += [
            "",
            "## 5. Which features carry the signal (LightGBM retrained without each group)",
            "",
            *section_ablation(args.features),
        ]
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
