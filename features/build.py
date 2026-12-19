"""Build the feature tables for a whole run, day by day while it simulates (Phase 3 step 2).

    uv run python -m features.build --size full

The live feature code (features/online.py) reads each day's bank-visible events as the run goes
and writes, per day:

    data/features/<size>-seed<seed>-<months>m/
      bank/features/month=01/2025-01-01.parquet   one row per scored payment: features + row columns
      bank/reports/month=01.parquet                every report a customer made (for the labels)
      bank/accounts.parquet                        the bank's own accounts: opened day, age band
      bank/payees.parquet                          payees set up before the run (payer, payee)
      truth/scored/month=01.parquet                which scored payments really were scams or fraud
      truth/accounts.parquet                       every account's kind and owning plug-in
      manifest.json

Only the truth folder knows what really happened; models read the bank folder. Accounts and
payees are the same neutral numbers as the bank-visible run output (scamsim.labels.Pseudonyms).
Nothing is held for the whole run except the online memory and the small report and truth lists.
"""

from __future__ import annotations

import argparse
import json
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from features.online import Accounts, OnlineFeatures
from scamsim.config import SimConfig
from scamsim.engine import DayResult, Simulation
from scamsim.events import EventType
from scamsim.labels import Pseudonyms, bank_events
from scamsim.population import age_band_of
from scamsim.world import AccountKind, World

Table = dict[str, np.ndarray]
GENUINE, SCAM, FRAUD, MULE_FORWARD = 0, 1, 2, 3
TRUTH_KIND = {"scammers": SCAM, "fraudsters": FRAUD, "mules": MULE_FORWARD}


def default_folder(config: SimConfig, root: Path = Path("data/features")) -> Path:
    return root / f"{config.name}-seed{config.seed}-{config.months}m"


def bank_accounts(world: World, ids: Pseudonyms) -> tuple[Accounts, Table]:
    """The bank's own accounts (customers and businesses): opened day and age band (KYC)."""
    ours = np.concatenate(
        [
            world.accounts.ids(kind=AccountKind.CUSTOMER),
            world.accounts.ids(kind=AccountKind.BUSINESS),
        ]
    )
    opened = world.accounts.opened_day(ours)
    band = np.full(len(ours), -1, dtype=np.int64)
    people: Any = world.table("customers")
    if people is not None:
        rows = np.flatnonzero(np.isin(ours, people.account))
        band[rows] = age_band_of(people.age_on(0)[ours[rows] - people.account[0]])
    neutral = ids(ours)
    table = {"account": neutral, "opened_day": opened.astype(np.int64), "age_band": band}
    payer, payee = preset_payees(world, ids)
    preset = frozenset(zip(payer.tolist(), payee.tolist(), strict=True))
    accounts = Accounts(dict(zip(neutral.tolist(), opened.tolist(), strict=True)), preset)
    return accounts, table


def preset_payees(world: World, ids: Pseudonyms) -> tuple[np.ndarray, np.ndarray]:
    """Payees the bank's customers and businesses had set up before the run (scamsim.payees),
    as neutral numbers: the bank's own payee records."""
    payers, payees = [], []
    for name in ("customers", "businesses"):
        t: Any = world.table(name)
        if t is not None and hasattr(t, "preset_payer"):
            payers.append(t.preset_payer)
            payees.append(t.preset_payee)
    if not payers:
        return np.empty(0, np.int64), np.empty(0, np.int64)
    return ids(np.concatenate(payers)), ids(np.concatenate(payees))


def _write(path: Path, table: Table) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.table({k: pa.array(v) for k, v in table.items()}), path, compression="zstd")


class FeatureSink:
    """A simulation sink that computes and writes the features of every scored payment."""

    def __init__(self, sim: Simulation, folder: Path | None) -> None:
        if folder is not None and folder.exists() and any(folder.iterdir()):
            raise FileExistsError(f"{folder} already has files in it; choose a new folder")
        self.sim, self.folder = sim, folder
        self.ids = Pseudonyms(sim.config.seed)
        self.online: OnlineFeatures | None = None
        self.accounts_table: Table = {}
        self.reports: list[Table] = []
        self.truth: list[Table] = []
        self.rows = 0
        self.days: list[Table] = []  # kept only when folder is None (tests and small runs)

    def write_day(self, r: DayResult) -> None:
        if self.online is None:
            accounts, self.accounts_table = bank_accounts(self.sim.world, self.ids)
            self.online = OnlineFeatures(accounts, self.sim.config.start_date)
            if self.folder is not None:
                _write(self.folder / "bank/accounts.parquet", self.accounts_table)
                payer, payee = preset_payees(self.sim.world, self.ids)
                _write(self.folder / "bank/payees.parquet", {"payer": payer, "payee": payee})
                _write(
                    self.folder / "truth/accounts.parquet", truth_accounts(self.sim.world, self.ids)
                )
        events = bank_events(r, self.ids)
        table = self.online.day(events)
        self.rows += len(table["event_id"])
        rep = events["event_type"] == EventType.REPORT
        self.reports.append(
            {
                "payer": events["account"][rep],
                "payee": events["counterparty"][rep],
                "amount_cents": events["amount_cents"][rep],
                "rail": events["rail"][rep].astype(np.int64),
                "report_ts": events["ts"][rep],
                "claim": events["claim"][rep].astype(np.int64),
            }
        )
        self.truth.append(self._truth(r, table["event_id"]))
        if self.folder is None:
            self.days.append(table)
        else:
            _write(self.folder / f"bank/features/month={r.month + 1:02d}/{r.date}.parquet", table)

    def _truth(self, r: DayResult, scored_ids: np.ndarray) -> Table:
        """Scored payments made by the scam, fraud or mule plug-ins (the hidden truth)."""
        index = np.searchsorted(r.event_id, scored_ids)
        source = np.array(r.plugins)[r.source[index]]
        kind = np.array([TRUTH_KIND.get(s, GENUINE) for s in source.tolist()], dtype=np.int64)
        bad = kind != GENUINE
        case = np.full(len(scored_ids), -1, dtype=np.int64)
        scam_type = np.full(len(scored_ids), -1, dtype=np.int64)
        sc = next((p for p in self.sim.plugins if p.name == "scammers"), None)
        scam_rows = np.flatnonzero(kind == SCAM)
        if sc is not None and len(scam_rows):
            plan: Any = sc.plan  # type: ignore[attr-defined]
            victim_case = {int(v): k for k, v in enumerate(plan.cases.victim.tolist())}
            payers = r.events.account_id[index[scam_rows]]
            case[scam_rows] = [victim_case.get(int(p), -1) for p in payers.tolist()]
            known = case[scam_rows] >= 0
            scam_type[scam_rows[known]] = plan.cases.type[case[scam_rows[known]]]
            kind[scam_rows[~known]] = MULE_FORWARD  # a scam-plug-in payment not by a victim
        return {
            "event_id": scored_ids[bad],
            "kind": kind[bad],
            "case": case[bad],
            "scam_type": scam_type[bad],
        }

    def end_month(self, month: int) -> None:
        """Write the month's reports and truth, so an interrupted run keeps every finished month."""
        if self.folder is None:
            return
        name = f"month={month + 1:02d}.parquet"
        if self.reports:
            _write(self.folder / "bank/reports" / name, concat(self.reports))
        if self.truth:
            _write(self.folder / "truth/scored" / name, concat(self.truth))
        self.reports, self.truth = [], []

    def close(self) -> None:
        if self.folder is None:
            return
        if self.reports or self.truth:  # a run that stops part-way through a month
            last = max(
                int(p.parent.name.split("=")[1])
                for p in (self.folder / "bank/features").rglob("*.parquet")
            )
            self.end_month(last - 1)
        manifest = {
            "config": {
                "name": self.sim.config.name,
                "seed": self.sim.config.seed,
                "months": self.sim.config.months,
            },
            "scored_payments": self.rows,
            "note": "All figures come from the calibrated simulation (synthetic data).",
        }
        (self.folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def truth_accounts(world: World, ids: Pseudonyms) -> Table:
    """Every account's kind (customer, merchant, person elsewhere, ...) and its owning plug-in.
    Truth side: the bank knows its own accounts, not who stands behind accounts elsewhere."""
    all_ids = world.accounts.ids()
    return {
        "account": ids(all_ids),
        "kind": world.accounts.kind(all_ids).astype(np.int64),
        "owner": np.array(world.accounts.owner(all_ids), dtype=object),
    }


def read_parts(folder: Path, name: str) -> Table:
    """A table written whole (name.parquet) or month by month (name/month=MM.parquet)."""
    single = folder / f"{name}.parquet"
    files = [single] if single.exists() else sorted((folder / name).glob("*.parquet"))
    tables = [pq.read_table(f).to_pydict() for f in files]
    return (
        {k: np.concatenate([np.asarray(t[k]) for t in tables]) for k in tables[0]} if tables else {}
    )


def concat(tables: list[Table]) -> Table:
    tables = [t for t in tables if t]
    if not tables:
        return {}
    return {k: np.concatenate([t[k] for t in tables]) for k in tables[0]}


def main(argv: list[str] | None = None, now: datetime | None = None) -> int:
    """Simulate a run and write its feature tables."""
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from scamsim.config import load_config
    from scamsim.schedule_guard import run_heavy_job

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--size", default="dev")
    parser.add_argument("--months", type=int)
    parser.add_argument("--seed", type=int, help="override the config's seed (a fresh period)")
    parser.add_argument("--out", type=Path)
    parser.add_argument(
        "--on-pc", action="store_true", help="on Martins' PC: quiet windows don't apply"
    )
    args = parser.parse_args(argv)
    config = load_config(args.size)
    if args.months:
        config = replace(config, months=args.months)
    if args.seed is not None:
        config = replace(config, seed=args.seed)
    folder = args.out or default_folder(config)

    def work() -> None:
        started = time.perf_counter()
        sim = Simulation(config)
        sink = FeatureSink(sim, folder)
        sim.run(sink)
        size = sum(p.stat().st_size for p in folder.rglob("*.parquet"))
        print(
            f"{sink.rows:,} scored payments written to {folder.as_posix()} "
            f"({size / 1e6:,.0f} MB) in {(time.perf_counter() - started) / 60:.1f} min"
        )

    if args.on_pc:
        work()
        return 0
    return run_heavy_job(f"feature build ({config.name})", work, now)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
