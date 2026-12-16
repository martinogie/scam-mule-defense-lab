"""Is the new-payee timing realistic? A check on the training and tuning months only.

    uv run python -m models.scam.payee_timing --features <folder>

Martins' question (8 Dec 2026), after the diagnosis showed new-payee timing carries most of the
model's signal. Months 1-18 only (the test months 19-24 are not read):
1. share of genuine payments (all, and $1,000+) to a payee added in the last 24 hours, against
   scam payments;
2. the "payee added -> first payment" gap for genuine against scam first payments, incl. how often
   genuine customers add a payee days before paying (a landlord, then rent) and how often a scam's
   payee was added more than 24 hours before the first payment.

Truth-side analysis (reads the truth folder); nothing here feeds the model.
Writes docs/reviews/phase3_payee_timing.md. All figures come from the calibrated simulation.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np
import numpy.typing as npt

from features.build import read_parts
from models.scam.data import TRAIN, TUNE, Reports, days, run_end_ts
from scamsim.events import Rail
from scamsim.scams import TYPES
from scamsim.world import AccountKind

FEATURES = Path("data/features/full-seed20261129-24m-correction")
OUT = Path("docs/reviews/phase3_payee_timing.md")
SCAM = 1
BIG = 100_000  # $1,000 in cents
MIN, HOUR, DAY = 60, 3_600, 86_400
# Gap bins for "payee added -> this payment" (secs_since_payee_added is capped at 30 days).
GAPS = (
    (-np.inf, 0, "payee never added (paid directly)"),
    (0, 15 * MIN, "under 15 minutes"),
    (15 * MIN, HOUR, "15 minutes - 1 hour"),
    (HOUR, DAY, "1 - 24 hours"),
    (DAY, 7 * DAY, "1 - 7 days"),
    (7 * DAY, np.inf, "7 days or more"),
)
PAYEE_GROUPS = {
    "person at another bank": (AccountKind.PERSON_ELSEWHERE,),
    "another customer here": (AccountKind.CUSTOMER,),
    "small business here": (AccountKind.BUSINESS,),
    "business elsewhere": (AccountKind.SUPPLIER, AccountKind.EXTERNAL),
    "biller": (AccountKind.BILLER,),
}


def gap_bin(secs: npt.NDArray[np.float64]) -> npt.NDArray[np.int64]:
    """Index into GAPS for each gap in seconds (-1 = the payee was never added)."""
    out = np.full(len(secs), len(GAPS) - 1, dtype=np.int64)
    for i in range(len(GAPS) - 1, -1, -1):
        lo, hi, _ = GAPS[i]
        out[(secs >= lo) & (secs < hi)] = i
    out[secs < 0] = 0
    return out


class Counts:
    """Running counts per (group name) -> totals, so no rows are kept in memory."""

    def __init__(self) -> None:
        self.n: dict[str, int] = defaultdict(int)
        self.new24: dict[str, int] = defaultdict(int)
        self.gaps: dict[str, npt.NDArray[np.int64]] = defaultdict(
            lambda: np.zeros(len(GAPS), dtype=np.int64)
        )

    def add(self, name: str, rows: npt.NDArray[np.bool_], t: dict[str, np.ndarray]) -> None:
        if not rows.any():
            return
        self.n[name] += int(rows.sum())
        self.new24[name] += int(t["payee_new_24h"][rows].sum())
        self.gaps[name] += np.bincount(
            gap_bin(t["secs_since_payee_added"][rows]), minlength=len(GAPS)
        )


def collect(folder: Path, months: range) -> tuple[Counts, Counts]:
    """(all scored payments, first payments to a payee), split genuine/scam and by group."""
    reports, end = Reports.load(folder), run_end_ts(folder)
    truth = read_parts(folder / "truth", "scored")
    t_ids = truth["event_id"].astype(np.int64)
    order = np.argsort(t_ids)
    t_ids, t_kind, t_type = t_ids[order], truth["kind"][order], truth["scam_type"][order]
    acc = read_parts(folder / "truth", "accounts")
    a_ids = acc["account"].astype(np.int64)
    a_order = np.argsort(a_ids)
    a_ids, a_kind = a_ids[a_order], acc["kind"][a_order]
    bank = read_parts(folder / "bank", "accounts")  # age band: -1 for businesses
    b_ids = bank["account"].astype(np.int64)
    b_order = np.argsort(b_ids)
    b_ids, b_band = b_ids[b_order], bank["age_band"][b_order]

    def look(ids: np.ndarray, values: np.ndarray) -> np.ndarray:
        return values[np.minimum(np.searchsorted(a_ids, ids), len(a_ids) - 1)]

    every, first = Counts(), Counts()
    for t in days(folder, months, reports, end):
        pos = np.minimum(np.searchsorted(t_ids, t["event_id"]), len(t_ids) - 1)
        hit = t_ids[pos] == t["event_id"]
        kind = np.where(hit, t_kind[pos], 0)
        stype = np.where(hit, t_type[pos], -1)
        personal = b_band[np.minimum(np.searchsorted(b_ids, t["payer"]), len(b_ids) - 1)] >= 0
        payee_kind = look(t["payee"], a_kind)
        big = t["amount_cents"] >= BIG
        genuine, scam = (kind == 0) & personal, kind == SCAM
        is_first = t["first_payment_to_payee"] == 1
        for name, rows in (
            ("genuine (personal customers)", genuine),
            ("genuine (personal customers), $1,000+", genuine & big),
            ("scam victims", scam),
            ("scam victims, $1,000+", scam & big),
        ):
            every.add(name, rows, t)
            first.add(name, rows & is_first, t)
        for label, kinds in PAYEE_GROUPS.items():
            g = genuine & is_first & np.isin(payee_kind, kinds)
            first.add(f"genuine: {label}", g, t)
            first.add(f"genuine: {label}, $1,000+", g & big, t)
        for i, st in enumerate(TYPES):
            first.add(f"scam: {st.id}", scam & is_first & (stype == i), t)
        for r in Rail:
            if r in (Rail.CARD, Rail.CREDIT_CARD):
                continue
            first.add(f"rail: genuine, {r.name}", genuine & is_first & (t["rail"] == r), t)
            first.add(f"rail: scam, {r.name}", scam & is_first & (t["rail"] == r), t)
    return every, first


def _pct(a: int, b: int) -> str:
    return "n/a" if b == 0 else f"{a / b:.0%}"


def table_new24(c: Counts) -> list[str]:
    out = ["| payments | count | payee added in the last 24 h |", "|---|---|---|"]
    for name in c.n:
        out.append(f"| {name} | {c.n[name]:,} | {_pct(c.new24[name], c.n[name])} |")
    return out


def table_gaps(c: Counts, names: list[str]) -> list[str]:
    head = " | ".join(g[2] for g in GAPS)
    out = [f"| first payments | count | {head} | added more than 24 h before |"]
    out.append("|---|---|" + "---|" * len(GAPS) + "---|")
    for name in names:
        if c.n.get(name, 0) == 0:
            continue
        g, n = c.gaps[name], c.n[name]
        cells = " | ".join(_pct(int(v), n) for v in g)
        over = int(g[4] + g[5])
        out.append(f"| {name} | {n:,} | {cells} | {_pct(over, n)} |")
    return out


def report(every: Counts, first: Counts, folder: Path) -> str:
    main_rows = [n for n in first.n if not n.startswith(("genuine:", "scam:", "rail:"))]
    rail_rows = [n for n in first.n if n.startswith("rail:")]
    payee_rows = [n for n in first.n if n.startswith("genuine:")]
    type_rows = [n for n in first.n if n.startswith("scam:")]
    lines = [
        "# Phase 3: is the new-payee timing realistic? (training and tuning months only)",
        "",
        f"`uv run python -m models.scam.payee_timing --features {folder.as_posix()}`. Months 1-18 "
        "only; the test months 19-24 were not read. All figures come from the **calibrated "
        "simulation** (full size, seed 20261129). Truth-side analysis; nothing here feeds the "
        "model. "
        "Genuine = personal customers' payments that are not scams, fraud or mule forwards.",
        "",
        "## 1. Payments to a payee added in the last 24 hours (all scored payments)",
        "",
        *table_new24(every),
        "",
        "## 2. Payee added -> first payment to that payee",
        "",
        "Gap from the latest time the customer added the payee to the payment (capped at 30 days). "
        '"Never added" = paid without adding the payee first (e.g. a check, or a payee set up '
        "before the run started).",
        "",
        *table_gaps(first, main_rows),
        "",
        "**Genuine first payments by payee** (personal customers):",
        "",
        *table_gaps(first, payee_rows),
        "",
        "**Scam first payments by scam type:**",
        "",
        *table_gaps(first, type_rows),
        "",
        "**First payments by rail** (genuine = personal customers):",
        "",
        *table_gaps(first, rail_rows),
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--features", type=Path, default=FEATURES)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--months", type=int, default=TUNE.stop - 1, help="last month read (max 18)")
    args = ap.parse_args(argv)
    last = min(args.months, TUNE.stop - 1)  # never the test months
    every, first = collect(args.features, range(TRAIN.start, last + 1))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(report(every, first, args.features), encoding="utf-8")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
