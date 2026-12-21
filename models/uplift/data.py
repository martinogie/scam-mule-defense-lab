"""The units the uplift models learn from (Phase 4 step 7, docs/experiments/phase4_uplift_plan.md).

Two kinds of unit, both from the experiment months of an experiment run:

- **scam units:** each scam case's first warned payment (the step 5 unit); outcome = the victim
  stopped;
- **genuine units:** every warned payment by a genuine customer or business; outcome = the
  customer gave up.

The model inputs are only what the bank saw when it warned the payment: the live features, the
score, the risk band, the predicted scam group and the payer's age band. Which units are scams
comes from the simulation's records (as in step 5); that is the outcome's label, never an input.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, fields
from pathlib import Path

import numpy as np
import numpy.typing as npt

from features.definitions import NAMES
from models.policy.experiment import GENUINE, Run, warned_cases
from scamsim.bank import Action

INPUTS = (*NAMES, "score", "band", "group", "age_band")
Floats = npt.NDArray[np.float64]
Ints = npt.NDArray[np.int64]
Bools = npt.NDArray[np.bool_]


@dataclass
class Units:
    seed: Ints
    x: Floats  # one row per unit, INPUTS order
    arm: Ints  # 0 = A, 1 = B, 2 = C (randomised)
    y: Bools  # scam units: the victim stopped; genuine units: the customer gave up
    scam: Bools  # which kind of unit
    amount: Floats  # dollars of the warned payment
    loss60: Floats  # scam units: dollars lost in the 60 days from the warning (else 0)
    stratum: Ints  # risk band x predicted group (the randomisation strata)
    payer: Ints  # the paying account
    age_band: Ints
    case: Ints  # scam case id (-1 for genuine units)
    months: int  # experiment months per seed

    def __len__(self) -> int:
        return len(self.arm)

    def take(self, m: npt.NDArray[np.bool_] | Ints) -> Units:
        values = {f.name: getattr(self, f.name) for f in fields(self)}
        return Units(**{k: (v if k == "months" else v[m]) for k, v in values.items()})


def concat(parts: list[Units]) -> Units:
    if len({p.months for p in parts}) != 1:
        raise ValueError("runs of different lengths")
    names = [f.name for f in fields(Units) if f.name != "months"]
    joined = {k: np.concatenate([getattr(p, k) for p in parts]) for k in names}
    return Units(**joined, months=parts[0].months)


def load_units(folder: Path) -> Units:
    """The scam and genuine units of one experiment run."""
    run = Run.load(folder)
    seed = int(json.loads((folder / "manifest.json").read_text(encoding="utf-8"))["config"]["seed"])
    d = run.decisions
    months = round((run.end_ts - run.start_ts) / (86_400 * 30.4375))
    acc = run.age_band
    keys = np.fromiter(acc.keys(), np.int64, len(acc))
    vals = np.fromiter(acc.values(), np.int64, len(acc))
    order = np.argsort(keys)
    keys, vals = keys[order], vals[order]

    def age(accounts: Ints) -> Ints:
        i = np.clip(np.searchsorted(keys, accounts), 0, len(keys) - 1)
        return np.where(keys[i] == accounts, vals[i], -1)

    cases = warned_cases(run)
    if (cases.row < 0).any():
        raise ValueError(f"{(cases.row < 0).sum()} scam cases without a bank decision")
    genuine = np.flatnonzero(
        np.isin(run.sources, GENUINE)
        & (d["action"] == Action.WARN)
        & (d["ts"] >= run.start_ts)
        & (d["ts"] < run.end_ts)
    )
    rows = np.concatenate([cases.row.astype(np.int64), genuine])
    n_scam = len(cases.row)
    payer = d["account"][rows].astype(np.int64)
    ages = age(payer)
    cols = [d[name][rows].astype(np.float64) for name in INPUTS if name != "age_band"]
    x = np.column_stack([*cols, ages.astype(np.float64)])
    scam = np.arange(len(rows)) < n_scam
    y = np.concatenate([cases.stopped.astype(bool), ~d["went_ahead"][genuine].astype(bool)])
    band, group = d["band"][rows].astype(np.int64), d["group"][rows].astype(np.int64)
    return Units(
        seed=np.full(len(rows), seed, np.int64),
        x=x,
        arm=d["arm"][rows].astype(np.int64),
        y=y,
        scam=scam,
        amount=d["amount_cents"][rows] / 100.0,
        loss60=np.concatenate([cases.loss.astype(np.float64), np.zeros(len(genuine))]),
        stratum=band * 10 + group + 1,
        payer=payer,
        age_band=ages,
        case=np.concatenate([cases.case.astype(np.int64), np.full(len(genuine), -1)]),
        months=months,
    )
