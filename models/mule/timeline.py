"""Phase 5 step 1: when and how the bank learns about mules, and what is on the table.

    uv run python -m models.mule.timeline --run data/sim/full-seed20261129-24m

Reads one full run's output. The bank-visible side is the known-mule list (bank/known_mules:
when and how the bank learned each account) and its own account records (bank/accounts). The
simulator's truth (truth/mules, truth/roles, truth/events) is used here only to describe the
labels: how late, how incomplete, how wrong. The mule models never read it (scoring only).

Writes docs/reviews/phase5_step1_data.md. All figures come from the calibrated simulation.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import pyarrow.parquet as pq

from scamsim.config import add_months
from scamsim.events import EventType
from scamsim.mules import KIND_NAMES

DAY = 86_400
Ints = npt.NDArray[np.int64]
Floats = npt.NDArray[np.float64]


def _table(path: Path) -> dict[str, np.ndarray]:
    return {k: np.asarray(v) for k, v in pq.read_table(path).to_pydict().items()}


@dataclass
class RunInfo:
    folder: Path
    seed: int
    months: int
    start: date
    days: int
    fingerprint: str
    bytes: int

    @staticmethod
    def load(folder: Path) -> RunInfo:
        m = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        cfg = m["config"]
        start = date.fromisoformat(cfg["start_date"])
        months = int(cfg["months"])
        days = (add_months(start, months) - start).days
        return RunInfo(folder, int(cfg["seed"]), months, start, days, m["fingerprint"], m["bytes"])

    def month_of_day(self, day: Ints) -> Ints:
        """0-based simulated month of each day number."""
        edges = np.array([(add_months(self.start, k) - self.start).days for k in range(1, 400)])
        return np.searchsorted(edges, day, side="right").astype(np.int64)


def day_files(folder: Path, tree: str) -> list[Path]:
    return sorted((folder / tree / "events").rglob("*.parquet"))


def mule_forwards(folder: Path, mules: Ints) -> tuple[Ints, Ints, Ints]:
    """Every payment a mule account made as a mule (the truth says the mule plug-in made it):
    (account, ts, cents). Read day by day; the bank and truth files line up row by row."""
    keep = np.unique(mules)
    acc, ts, cents = [], [], []
    for bank_file, truth_file in zip(
        day_files(folder, "bank"), day_files(folder, "truth"), strict=True
    ):
        b = pq.read_table(
            bank_file, columns=["event_id", "ts", "event_type", "account", "amount_cents"]
        )
        t = pq.read_table(truth_file, columns=["event_id", "source"])
        if b.num_rows != t.num_rows:
            raise ValueError(f"{bank_file.name}: bank and truth files differ in length")
        account = b["account"].to_numpy()
        m = np.isin(account, keep) & (b["event_type"].to_numpy() == EventType.PAYMENT)
        if not m.any():
            continue
        source = t["source"].to_numpy(zero_copy_only=False)
        m &= source == "mules"
        acc.append(account[m])
        ts.append(b["ts"].to_numpy()[m])
        cents.append(b["amount_cents"].to_numpy()[m])
    if not acc:
        empty = np.empty(0, np.int64)
        return empty, empty, empty
    return (
        np.concatenate(acc).astype(np.int64),
        np.concatenate(ts).astype(np.int64),
        np.concatenate(cents).astype(np.int64),
    )


def analyse(folder: Path) -> dict[str, Any]:
    run = RunInfo.load(folder)
    mules = _table(folder / "truth" / "mules.parquet")
    known = _table(folder / "bank" / "known_mules.parquet")
    accounts = _table(folder / "bank" / "accounts.parquet")
    roles = _table(folder / "truth" / "roles.parquet")
    end_ts = run.days * DAY

    acc = mules["account"].astype(np.int64)
    first = mules["first_scam_money_ts"].astype(np.int64)
    active = first >= 0
    known_ts = dict(zip(known["account"].tolist(), known["known_ts"].tolist(), strict=True))
    how = dict(zip(known["account"].tolist(), known["how"].tolist(), strict=True))
    learned_ts = np.array([known_ts.get(int(a), -1) for a in acc], dtype=np.int64)
    learned = (learned_ts >= 0) & (learned_ts < end_ts)

    f_acc, f_ts, f_cents = mule_forwards(folder, acc)
    forwarded = np.zeros(len(acc))
    before_learned = np.zeros(len(acc))
    row = {int(a): i for i, a in enumerate(acc.tolist())}
    for a, t, c in zip(f_acc.tolist(), f_ts.tolist(), f_cents.tolist(), strict=True):
        i = row[int(a)]
        forwarded[i] += c / 100
        if not learned[i] or t < learned_ts[i]:
            before_learned[i] += c / 100

    delay = (learned_ts - first)[active & learned] / DAY
    mule_set = set(acc.tolist())
    honest_named = [a for a in known["account"].tolist() if a not in mule_set]
    role_of: dict[int, list[str]] = {}
    for a, r in zip(roles["account"].tolist(), roles["role"].tolist(), strict=True):
        role_of.setdefault(int(a), []).append(str(r))
    month_first = run.month_of_day(first[active] // DAY)
    month_learned = run.month_of_day(learned_ts[learned] // DAY)
    by_month = {
        "first_scam_money": np.bincount(month_first, minlength=run.months)[: run.months].tolist(),
        "learned": np.bincount(month_learned, minlength=run.months)[: run.months].tolist(),
    }
    kinds = mules["kind"].astype(np.int64)
    return {
        "run": folder.as_posix(),
        "seed": run.seed,
        "months": run.months,
        "fingerprint": run.fingerprint,
        "bytes": run.bytes,
        "accounts": {
            "total": len(accounts["account"]),
            "by_kind": dict(Counter(accounts["kind"].tolist())),
            "phone_missing_share": float((accounts["phone"] < 0).mean()),
            "opened_during_run": int((accounts["opened_day"] > 0).sum()),
        },
        "mules": {
            "total": len(acc),
            "with_scam_money": int(active.sum()),
            "by_kind": {KIND_NAMES[k]: int((kinds == k).sum()) for k in range(len(KIND_NAMES))},
            "dollars_forwarded": float(forwarded.sum()),
        },
        "known_list": {
            "total": len(known["account"]),
            "how": dict(Counter(known["how"].tolist())),
            "true_mules_learned_in_run": int((active & learned).sum()),
            "true_mules_not_learned_in_run": int((active & ~learned).sum()),
            "honest_accounts_named": len(honest_named),
            "honest_named_roles": dict(
                Counter(r for a in honest_named for r in role_of.get(int(a), ["no lookalike role"]))
            ),
            "how_true_mules_learned": dict(
                Counter(str(how[int(a)]) for a in acc[active & learned].tolist())
            ),
        },
        "delay_days": {
            "median": float(np.median(delay)) if len(delay) else float("nan"),
            "p75": float(np.quantile(delay, 0.75)) if len(delay) else float("nan"),
            "p90": float(np.quantile(delay, 0.9)) if len(delay) else float("nan"),
            "learned_before_first_scam_money": int((delay < 0).sum()),
        },
        "dollars": {
            "forwarded_by_mules": float(forwarded.sum()),
            "forwarded_before_the_bank_learned": float(before_learned.sum()),
        },
        "by_month": by_month,
        "roles": dict(Counter(roles["role"].tolist())),
        "mules_with_a_lookalike_role": int(sum(1 for a in acc.tolist() if int(a) in role_of)),
    }


def age_band_giveaway(slim_run: Path) -> dict[str, float] | None:
    """On a Phase 4 run (whose account table has an age band): the share of accounts with no
    age band, for mules' own new accounts against all other accounts."""
    accounts_file = slim_run / "bank" / "accounts.parquet"
    mules_file = slim_run / "truth" / "mules.parquet"
    if not accounts_file.exists() or not mules_file.exists():
        return None
    a = _table(accounts_file)
    m = _table(mules_file)
    if "age_band" not in a:
        return None
    new = m["account"][m["kind"] == 0]
    is_new = np.isin(a["account"], new)
    missing = a["age_band"] < 0
    return {
        "new_mule_accounts": float(missing[is_new].mean()) if is_new.any() else float("nan"),
        "other_accounts": float(missing[~is_new].mean()),
        "new_mule_count": int(is_new.sum()),
    }


def _usd(x: float) -> str:
    return f"${x:,.0f}"


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def write_report(r: dict[str, Any], giveaway: dict[str, float] | None, out: Path) -> None:
    k, m, d = r["known_list"], r["mules"], r["delay_days"]
    money = r["dollars"]
    share = money["forwarded_before_the_bank_learned"] / max(money["forwarded_by_mules"], 1)
    lines = [
        "# Phase 5 step 1: the data, and when the bank learns about mules",
        "",
        "*All figures come from the calibrated simulation (synthetic data): one full-size run,"
        f" seed {r['seed']}, {r['months']} months (the Phase 3 seed and split).*",
        "",
        "## The run",
        "",
        f"- Output: `{r['run']}`, {r['bytes'] / 1e9:.1f} GB, fingerprint "
        f"`{r['fingerprint'][:16]}`.",
        "- New in the output (step 1): the bank's **account records** (`bank/accounts`: customer",
        "  or business, day opened, day closed, registered phone) and the truth-only **roles**",
        "  table (`truth/roles`: landlords, online sellers, event organisers, partners). They add",
        "  files only: the same small run gives the same events on `main` and on this branch.",
        f"- The bank has {r['accounts']['total']:,} accounts ("
        + ", ".join(f"{n:,} {kind}" for kind, n in r["accounts"]["by_kind"].items())
        + f"); {r['accounts']['opened_during_run']:,} were opened during the run.",
        "",
        "## Mules (truth)",
        "",
        f"- {m['total']:,} mule accounts, {m['with_scam_money']:,} of which received scam money."
        " By kind: " + ", ".join(f"{kind} {n:,}" for kind, n in m["by_kind"].items()) + ".",
        f"- They forwarded {_usd(money['forwarded_by_mules'])} in all.",
        f"- {r['mules_with_a_lookalike_role']:,} mules also have an honest lookalike role (a",
        "  recruited customer can also be a landlord or a seller).",
        "",
        "## The bank's known-mule list (the training labels)",
        "",
        f"- {k['total']:,} accounts on the list by the end of the run: "
        + ", ".join(f"{n:,} from {how}" for how, n in k["how"].items())
        + ".",
        f"- **Late:** of the mules that received scam money, {k['true_mules_learned_in_run']:,}"
        f" were learned within the run, a median of {d['median']:.0f} days after their first"
        f" scam money (75% within {d['p75']:.0f} days, 90% within {d['p90']:.0f}).",
        f"- **Incomplete:** {k['true_mules_not_learned_in_run']:,} were never learned within the"
        " run.",
        f"- **Sometimes wrong:** {k['honest_accounts_named']:,} honest accounts are on the list"
        " (named in a mistaken report). They stay in the training labels as noise, as a real"
        " bank's would. By lookalike role: "
        + ", ".join(f"{role} {n}" for role, n in k["honest_named_roles"].items())
        + ".",
        f"- **Today's process** (freeze only once the bank learns): mules forwarded"
        f" {_usd(money['forwarded_before_the_bank_learned'])} before the bank knew, out of"
        f" {_usd(money['forwarded_by_mules'])} ({_pct(share)}).",
        "",
        "| Month | " + " | ".join(str(i + 1) for i in range(r["months"])) + " |",
        "|---|" + "---|" * r["months"],
        "| Mules first receiving scam money | "
        + " | ".join(str(x) for x in r["by_month"]["first_scam_money"])
        + " |",
        "| Mules learned by the bank | "
        + " | ".join(str(x) for x in r["by_month"]["learned"])
        + " |",
        "",
        "## Honest lookalikes (truth, for false-alarm counts)",
        "",
        "| Role | Accounts |",
        "|---|---|",
        *[f"| {role} | {n:,} |" for role, n in r["roles"].items()],
        "",
        "## A giveaway found and removed: the age band",
        "",
    ]
    if giveaway is not None:
        lines += [
            f"On the Phase 4 experiment run, **{_pct(giveaway['new_mule_accounts'])}** of the"
            f" {giveaway['new_mule_count']:,} accounts mules opened themselves have no age band, "
            f"against {_pct(giveaway['other_accounts'])} of all other accounts (mostly",
            "businesses, which have no age).",
        ]
    lines += [
        "The simulator keeps ages only for its ordinary customers, so the accounts mules open",
        'have none. A real bank checks every customer\'s ID, so "no age on file" would never',
        "point to a mule. A model given the age band would learn this shortcut instead of real",
        "behaviour. **Phase 5 does not use the age band:** the new account table leaves it out,",
        "and a test checks that the bank's account records hold nothing missing only for mules.",
        "(Phase 4 used the age band only for the warned *payer*, never for mules.)",
        "",
        "## Approved assumptions added (Martins, 22 Dec 2026)",
        "",
        "In `scamsim/calibration_targets.yaml` as approved assumptions (not simulated figures):",
        "10 accounts reviewed a day (5-25); a review confirms 90% of true mules (75-100%); 2% of",
        "honest accounts reviewed are wrongly frozen (0-5%).",
        "",
        "## Leakage safeguard added to the plan (Martins, 22 Dec 2026)",
        "",
        "Every feature that uses known mules uses only the bank's known-mule list as of the end of",
        "the previous day: never the truth, never mules learned later. A test removes all",
        "mule learn-events after day d and checks that day d's features don't change (step 2).",
    ]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=Path, default=Path("data/sim/full-seed20261129-24m"))
    parser.add_argument("--slim-run", type=Path, default=Path("data/live/full-seed20261217-27m"))
    parser.add_argument("--out", type=Path, default=Path("docs/reviews/phase5_step1_data.md"))
    parser.add_argument("--json", type=Path, default=Path("docs/experiments/phase5_step1.json"))
    args = parser.parse_args(argv)
    r = analyse(args.run)
    giveaway = age_band_giveaway(args.slim_run)
    args.json.write_text(
        json.dumps({**r, "age_band_giveaway": giveaway}, indent=2) + "\n", encoding="utf-8"
    )
    write_report(r, giveaway, args.out)
    print(f"wrote {args.out} and {args.json}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
