"""The Phase 4 experiment's slim output: only what the analysis needs (Phase 4 step 4).

Martins' decision at review stop 1 (17 Dec 2026): the experiment run saves decisions with each
decided payment's features, the reports and the truth tables, staying under 1 GB, instead of
every event (about 250 MB a month). The run writes:

    data/live/<size>-seed<seed>-<months>m/
      bank/                         what the bank saw
        accounts.parquet                    its own accounts: opened day, age band (KYC)
        decisions/month=MM.parquet          every warning, hold and block: who, how much, arm,
                                            predicted group, band, score, whether it went ahead,
                                            plus the payment's features at decision time
        reports/month=MM.parquet            every report a customer filed (incl. the type named)
      truth/                        the simulation's hidden records, for checking only
        scam_payments/month=MM.parquet      every scam payment that went ahead (who, how much)
        scam_cases, scam_outcomes, scam_adaptations, mules, fraud_cases, decision_sources
      manifest.json                 settings, row counts, size and the run's fingerprint

Accounts and payees are the same neutral numbers in both trees (scamsim.labels.Pseudonyms), so
truth joins to the bank's view. `truth/decision_sources` row k belongs to the decision whose
`decision` column is k. The hidden warning effects are never written. Like ParquetSink, the sink
can be checkpointed, and `forget_after` removes what was written after a checkpoint.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from features.definitions import NAMES
from scamsim.engine import DayResult, Simulation
from scamsim.events import EventType
from scamsim.labels import Pseudonyms, bank_decisions
from scamsim.output import Fingerprint, OutputExistsError, _plain, truth_tables

Table = dict[str, np.ndarray]
MONTHLY = ("bank/decisions", "bank/reports", "truth/scam_payments")


def _concat(tables: list[Table]) -> Table:
    tables = [t for t in tables if t and len(next(iter(t.values())))]
    if not tables:
        return {}
    return {k: np.concatenate([t[k] for t in tables]) for k in tables[0]}


class SlimSink:
    def __init__(self, sim: Simulation, folder: Path) -> None:
        if folder.exists() and any(folder.iterdir()):
            raise OutputExistsError(f"{folder} already has files in it; choose a new folder")
        self.sim, self.folder = sim, folder
        self.ids = Pseudonyms(sim.config.seed)
        self.fingerprint = Fingerprint()
        self.rows: dict[str, int] = {}
        self._started = False
        self._decisions_done = 0
        self._month = 0
        self._reports: list[Table] = []
        self._scam_payments: list[Table] = []
        self.manifest: dict[str, Any] = {}

    def _write(self, name: str, relative: str, table: Table) -> None:
        if not table:
            return
        path = self.folder / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        arrow = pa.table({k: pa.array(v) for k, v in table.items()})
        pq.write_table(arrow, path, compression="zstd", compression_level=3)
        self.fingerprint.add(name, table)
        self.rows[name] = self.rows.get(name, 0) + len(next(iter(table.values())))

    def write_day(self, r: DayResult) -> None:
        if not self._started:
            from features.build import bank_accounts  # local: features.build imports the engine

            _, accounts = bank_accounts(self.sim.world, self.ids)
            self._write("bank/accounts", "bank/accounts.parquet", accounts)
            self._started = True
        self._month = r.month
        e = r.events
        rep = np.flatnonzero(e.event_type == EventType.REPORT)
        self._reports.append(
            {
                "report_ts": e.ts[rep],
                "payer": self.ids(e.account_id[rep]),
                "payee": self.ids(e.counterparty_id[rep]),
                "amount_cents": e.amount_cents[rep],
                "rail": e.rail[rep].astype(np.int64),
                "claim": e.claim[rep].astype(np.int64),
                "reported_type": e.reported_type[rep].astype(np.int64),
            }
        )
        if "scammers" in r.plugins:
            scam = r.plugins.index("scammers")
            pay = np.flatnonzero((e.event_type == EventType.PAYMENT) & (r.source == scam))
            self._scam_payments.append(
                {
                    "ts": e.ts[pay],
                    "payer": self.ids(e.account_id[pay]),
                    "payee": self.ids(e.counterparty_id[pay]),
                    "amount_cents": e.amount_cents[pay],
                    "rail": e.rail[pay].astype(np.int64),
                }
            )

    def _decisions(self) -> Table:
        bank: Any = self.sim.bank
        if bank is None or len(bank.decisions) <= self._decisions_done:
            return {}
        d = bank_decisions(bank.decisions, self.ids)
        lo, hi = self._decisions_done, len(bank.decisions)
        out = {"decision": np.arange(lo, hi, dtype=np.int64)}
        out.update({k: v[lo:hi] for k, v in d.items()})
        feats = getattr(bank, "decision_features", None)
        if feats:
            x = np.concatenate(feats)[lo:hi]
            out.update({name: x[:, i] for i, name in enumerate(NAMES)})
        self._decisions_done = hi
        return out

    def end_month(self, month: int) -> None:
        name = f"month={month + 1:02d}.parquet"
        self._write("bank/decisions", f"bank/decisions/{name}", self._decisions())
        self._write("bank/reports", f"bank/reports/{name}", _concat(self._reports))
        self._write(
            "truth/scam_payments", f"truth/scam_payments/{name}", _concat(self._scam_payments)
        )
        self._reports, self._scam_payments = [], []

    def forget_after(self, month: int) -> None:
        """Resuming from a checkpoint taken at the end of `month` (0 = the first)."""
        for tree in MONTHLY:
            for path in sorted((self.folder / tree).glob("month=*.parquet")):
                if int(path.stem.split("=")[1]) > month + 1:
                    path.unlink()

    def close(self) -> None:
        if (
            self._reports
            or self._scam_payments
            or self._decisions_done < len(getattr(self.sim.bank, "decisions", ()))
        ):
            self.end_month(self._month)  # a run that stops part-way through a month
        for name, table in truth_tables(self.sim, self.ids).items():
            self._write(f"truth/{name}", f"truth/{name}.parquet", table)
        self.manifest = {
            "config": {k: _plain(v) for k, v in asdict(self.sim.config).items()},
            "output": "slim (Phase 4 experiment): decisions with features, reports, truth tables",
            "rows": dict(sorted(self.rows.items())),
            "bytes": sum(p.stat().st_size for p in self.folder.rglob("*.parquet")),
            "fingerprint": self.fingerprint.hexdigest(),
            "note": "All figures come from the calibrated simulation (synthetic data).",
        }
        text = json.dumps(self.manifest, indent=2)
        (self.folder / "manifest.json").write_text(text, encoding="utf-8")
