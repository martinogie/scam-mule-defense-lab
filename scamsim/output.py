"""Writing a run to disk (Phase 2 step 7): Parquet, day by day, into monthly folders.

    data/sim/<run>/
      bank/                       what the bank's models (Phases 3-5) may read
        events/month=01/2025-01-01.parquet   every payment, login, new payee, report, notice
        decisions/month=01.parquet           the bank's warnings, holds and blocks
        known_mules.parquet                  accounts the bank learned are mules: when and how
        accounts.parquet                     its own accounts: kind, opened, closed, phone (Phase 5)
      truth/                      only for building and checking the simulation, never for models
        events/month=01/2025-01-01.parquet   which plug-in made each event (joins on event_id)
        scam_cases.parquet, scam_outcomes.parquet, scam_adaptations.parquet,
        mules.parquet, fraud_cases.parquet
        roles.parquet                        honest lookalikes: landlords, sellers, organisers,
                                             partners (Phase 5: false alarms by type)
        decision_sources.parquet             which plug-in made each payment the bank decided on
      manifest.json               settings, row counts, size on disk and the run's fingerprint

Every account, device, address and phone in both trees is the same neutral number
(scamsim.labels.Pseudonyms), so the final check can join truth to the bank's view while the
numbers themselves reveal nothing. The whole run is never held in memory: each day is written and
dropped. The fingerprint is a hash of every table's contents in a fixed order; two runs with the
same settings and seed must give the same fingerprint (scamsim/repeat.py checks).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from scamsim.config import SimConfig
from scamsim.engine import DayResult, Simulation
from scamsim.labels import (
    KnownMules,
    Pseudonyms,
    bank_accounts_table,
    bank_decisions,
    bank_events,
    truth_events,
)
from scamsim.scams import TYPES

Table = dict[str, np.ndarray]


class OutputExistsError(RuntimeError):
    """The output folder already has files in it (a run is never written over another)."""


def default_folder(config: SimConfig, root: Path = Path("data/sim")) -> Path:
    return root / f"{config.name}-seed{config.seed}-{config.months}m"


class Fingerprint:
    """A running hash of table contents: same tables in the same order -> same fingerprint.

    Each table's own hash is kept and the fingerprint is the hash of those, in order (Phase 4
    step 2), so the running state can be saved in a checkpoint; a hash object can't be. Phase 2
    and 3 manifests used one running hash, so their fingerprints are not comparable with new ones.
    """

    def __init__(self) -> None:
        self._parts: list[bytes] = []

    def add(self, name: str, table: Table) -> None:
        h = hashlib.sha256(name.encode())
        for column, values in table.items():
            h.update(column.encode())
            v = np.asarray(values)
            if v.dtype == object:
                h.update("\x1f".join(map(str, v.tolist())).encode())
            else:
                h.update(str(v.dtype).encode())
                h.update(np.ascontiguousarray(v).tobytes())
        self._parts.append(h.digest())

    def hexdigest(self) -> str:
        return hashlib.sha256(b"".join(self._parts)).hexdigest()


class ParquetSink:
    """Writes each simulated day as it comes; the run's truth tables when it ends."""

    def __init__(self, sim: Simulation, folder: Path | None) -> None:
        """`folder=None` computes the fingerprint without writing anything (repeat checks)."""
        if folder is not None and folder.exists() and any(folder.iterdir()):
            raise OutputExistsError(f"{folder} already has files in it; choose a new folder")
        self.sim, self.folder = sim, folder
        self.ids = Pseudonyms(sim.config.seed)
        self.known = KnownMules()
        self.fingerprint = Fingerprint()
        self.rows: dict[str, int] = {}
        self._decisions_done = 0
        self._month = 0
        self.manifest: dict[str, Any] = {}

    def _write(self, name: str, relative: str, table: Table) -> None:
        if self.folder is not None:
            path = self.folder / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            arrow = pa.table({k: pa.array(v) for k, v in table.items()})
            # zstd: about 20% smaller than the default on events, 60% on truth (measured)
            pq.write_table(arrow, path, compression="zstd", compression_level=3)
        self.fingerprint.add(name, table)
        self.rows[name] = self.rows.get(name, 0) + len(next(iter(table.values())))

    def write_day(self, r: DayResult) -> None:
        self._month = r.month
        month = f"month={r.month + 1:02d}"
        self._write(
            "bank/events", f"bank/events/{month}/{r.date}.parquet", bank_events(r, self.ids)
        )
        self._write("truth/events", f"truth/events/{month}/{r.date}.parquet", truth_events(r))
        self.known.write_day(r, self.sim.world)

    def end_month(self, month: int) -> None:
        bank = self.sim.bank
        if bank is None:
            return
        d = bank_decisions(bank.decisions, self.ids)
        new = {k: v[self._decisions_done :] for k, v in d.items()}
        self._decisions_done = len(bank.decisions)
        self._write("bank/decisions", f"bank/decisions/month={month + 1:02d}.parquet", new)

    def forget_after(self, month: int) -> None:
        """Resuming from a checkpoint taken at the end of `month` (0 = the first): remove what
        was written for later months, so the folder holds exactly what the checkpoint knows."""
        if self.folder is None:
            return
        for tree in ("bank/events", "truth/events", "bank/decisions"):
            for path in sorted((self.folder / tree).glob("month=*")):
                number = int(path.name.removesuffix(".parquet").split("=")[1])
                if number > month + 1:
                    if path.is_dir():
                        for f in path.iterdir():
                            f.unlink()
                        path.rmdir()
                    else:
                        path.unlink()

    def close(self) -> None:
        if self.sim.bank is not None and len(self.sim.bank.decisions) > self._decisions_done:
            self.end_month(self._month)  # a run that stops part-way through a month
        self._write("bank/known_mules", "bank/known_mules.parquet", self.known.table(self.ids))
        accounts = bank_accounts_table(self.sim.world, self.ids)
        self._write("bank/accounts", "bank/accounts.parquet", accounts)
        for name, table in truth_tables(self.sim, self.ids).items():
            self._write(f"truth/{name}", f"truth/{name}.parquet", table)
        self.manifest = {
            "config": {k: _plain(v) for k, v in asdict(self.sim.config).items()},
            "rows": dict(sorted(self.rows.items())),
            "bytes": (
                sum(p.stat().st_size for p in self.folder.rglob("*.parquet")) if self.folder else 0
            ),
            "fingerprint": self.fingerprint.hexdigest(),
            "note": "All figures come from the calibrated simulation (synthetic data).",
        }
        if self.folder is not None:
            text = json.dumps(self.manifest, indent=2)
            (self.folder / "manifest.json").write_text(text, encoding="utf-8")


def _plain(value: Any) -> Any:
    if isinstance(value, tuple | list):
        return [_plain(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, int | float | str | bool) or value is None:
        return value
    return str(value)


def truth_tables(sim: Simulation, ids: Pseudonyms) -> dict[str, Table]:
    """The simulator's own records of what really happened (scam cases, mules, fraud)."""
    by_name = {p.name: p for p in sim.plugins}
    out: dict[str, Table] = {}
    sc = by_name.get("scammers")
    if sc is not None:
        c = sc.plan.cases  # type: ignore[attr-defined]
        n = len(c.type)
        out["scam_cases"] = {
            "case": np.arange(n, dtype=np.int64),
            "scam_type": np.array([TYPES[int(t)].id for t in c.type], dtype=object),
            "victim": ids(c.victim),
            "age_band": np.asarray(c.band, dtype=np.int64),
            "contact_day": np.asarray(c.contact_day, dtype=np.int64),
            "gang": np.asarray(c.gang, dtype=np.int64),
            "planned_loss_cents": np.asarray(c.loss_cents, dtype=np.int64),
            "coached": np.asarray(sc.coached, dtype=bool),  # type: ignore[attr-defined]
            "will_report": np.asarray(sc.will_report, dtype=bool),  # type: ignore[attr-defined]
            "report_delay_s": np.asarray(sc.report_delay, dtype=np.int64),  # type: ignore[attr-defined]
            "claim": np.asarray(sc.claim, dtype=np.int64),  # type: ignore[attr-defined]
            "reported_type": np.asarray(sc.reported_type, dtype=np.int64),  # type: ignore[attr-defined]
        }
        o = sc.outcomes  # type: ignore[attr-defined]
        out["scam_outcomes"] = {
            "case": np.array([x[0] for x in o], dtype=np.int64),
            "action": np.array([x[1] for x in o], dtype=np.int64),
            "arm": np.array([x[2] for x in o], dtype=np.int64),
            "outcome": np.array([x[3] for x in o], dtype=object),
            "ts": np.array(getattr(sc, "outcome_ts", []), dtype=np.int64),  # attempt time
        }
        a = sc.adaptations  # type: ignore[attr-defined]
        out["scam_adaptations"] = {
            "case": np.array([x[0] for x in a], dtype=np.int64),
            "ts": np.array([x[1] for x in a], dtype=np.int64),
            "old_payee": ids([x[2] for x in a]),
            "new_payee": ids([x[3] for x in a]),
            "parts": np.array([x[4] for x in a], dtype=np.int64),
            "rail": np.array([x[5] for x in a], dtype=np.int64),
        }
    mules = by_name.get("mules")
    if mules is not None:
        r = mules.roster  # type: ignore[attr-defined]
        first_in = mules.first_in  # type: ignore[attr-defined]
        out["mules"] = {
            "account": ids(r.account),
            "kind": np.asarray(r.kind, dtype=np.int64),
            "opened_day": np.asarray(r.opened_day, dtype=np.int64),
            "active_from": np.asarray(r.active_from, dtype=np.int64),
            "active_to": np.asarray(r.active_to, dtype=np.int64),
            "network": np.asarray(r.network, dtype=np.int64),
            "first_scam_money_ts": np.array(
                [first_in.get(int(x), -1) for x in r.account], dtype=np.int64
            ),
        }
    fr = by_name.get("fraudsters")
    if fr is not None:
        out["fraud_cases"] = {
            "case": np.arange(len(fr.kind), dtype=np.int64),  # type: ignore[attr-defined]
            "kind": np.asarray(fr.kind, dtype=np.int64),  # type: ignore[attr-defined]
            "victim": ids(fr.victim),  # type: ignore[attr-defined]
            "start_day": np.asarray(fr.start_day, dtype=np.int64),  # type: ignore[attr-defined]
            "will_report": np.asarray(fr.will_report, dtype=bool),  # type: ignore[attr-defined]
        }
    roles = lookalike_roles(sim, ids)
    if roles is not None:
        out["roles"] = roles
    if sim.decision_source:  # row k = the bank's decision k (bank/decisions, in file order)
        out["decision_sources"] = {
            "decision": np.arange(len(sim.decision_source), dtype=np.int64),
            "source": np.array([sim.plugin_names[i] for i in sim.decision_source], dtype=object),
        }
    return out


ROLES = (
    "landlord",
    "online seller",
    "event organiser",
    "partner banking here",
    "partner sharing a device",
    "partner sharing a phone",
)


def lookalike_roles(sim: Simulation, ids: Pseudonyms) -> Table | None:
    """Honest customers whose payments can look like a mule's (Phase 5 false alarms by type).
    One row per (account, role); an account can have several roles."""
    plugin = next((p for p in sim.plugins if p.name == "customers"), None)
    t: Any = sim.world.table("customers")
    behaviour: Any = getattr(plugin, "behaviour", None)
    if t is None or behaviour is None:
        return None
    rows: dict[str, np.ndarray] = {
        "landlord": np.unique(behaviour.rent_payee),
        "online seller": np.flatnonzero(behaviour.seller),
    }
    accounts = [t.account[rows["landlord"]], t.account[rows["online seller"]]]
    roles = [np.full(len(a), ROLES[i]) for i, a in enumerate(accounts)]
    organisers = np.array(sorted(behaviour.organisers), dtype=np.int64)
    accounts.append(organisers)
    roles.append(np.full(len(organisers), ROLES[2]))
    identity = getattr(t, "identity", None)
    if identity is not None:
        r = np.flatnonzero(identity.partner >= 0)
        p = identity.partner[r]
        device = (identity.device_b[r] >= 0) & (identity.device_b[r] == identity.device_a[p])
        device |= (identity.device_b[p] >= 0) & (identity.device_b[p] == identity.device_a[r])
        phone = identity.phone[r] == identity.phone[p]
        for role, keep in zip(ROLES[3:], (np.ones(len(r), bool), device, phone), strict=True):
            accounts.append(t.account[r[keep]])
            roles.append(np.full(int(keep.sum()), role))
    return {
        "account": ids(np.concatenate(accounts)),
        "role": np.concatenate(roles).astype(object),
    }


def read_events(folder: Path, tree: str = "bank") -> pa.Table:
    """All of a run's events from one tree, in time order (small runs and tests)."""
    files = sorted((folder / tree / "events").rglob("*.parquet"))
    return pa.concat_tables([pq.read_table(f) for f in files])
