"""Labels, label maturity and the time split for the scam model (Phase 3 step 3).

**Label (bank-visible, what the model learns from):** a scored payment is "reported" if its own
customer reports that payment to the bank (same payee, amount and rail) within 60 days of making
it, as a scam or as unauthorised fraud. Unreported scams stay unlabelled, as at a real bank.

**Label maturity:** a payment is only used once its 60 days have passed. In training that holds
for every month. In the test window the last two months (23-24) have no full 60 days left in a
24-month run, so bank-visible test figures use months 19-22; truth figures use all of 19-24.

**Split (out of time):** train on months 1-14, tune on 15-18, test once on 19-24.

**Truth (evaluation only, never a model input):** from the run's truth folder: which scored payments
were scam victims' payments (with their case), unauthorised fraud, or mule forwards.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import pyarrow.parquet as pq

from features.build import read_parts
from features.definitions import NAMES

DAY = 86_400
MATURITY_DAYS = 60
TRAIN, TUNE, TEST = range(1, 15), range(15, 19), range(19, 25)
SHIFT = np.int64(1 << 30)
Table = dict[str, np.ndarray]


@dataclass(frozen=True)
class Reports:
    """Customers' reports, ready to match against payments."""

    keys: npt.NDArray[np.int64]  # sorted: group x 2^30 + report time
    groups: dict[tuple[int, int, int, int], int]  # (payer, payee, cents, rail) -> group

    @staticmethod
    def load(folder: Path) -> Reports:
        return Reports.from_table(
            {k: v.tolist() for k, v in read_parts(folder / "bank", "reports").items()}
        )

    @staticmethod
    def from_table(r: dict[str, Any]) -> Reports:
        groups: dict[tuple[int, int, int, int], int] = {}
        keys = []
        for p, q, c, rail, ts in zip(
            r["payer"], r["payee"], r["amount_cents"], r["rail"], r["report_ts"], strict=True
        ):
            g = groups.setdefault((p, q, c, rail), len(groups))
            keys.append(g * SHIFT + ts)
        return Reports(np.sort(np.array(keys, dtype=np.int64)), groups)

    def reported_within(self, table: Table, days: int = MATURITY_DAYS) -> npt.NDArray[np.bool_]:
        """True where the payment was reported within `days` after it was made."""
        n = len(table["ts"])
        if n == 0 or len(self.keys) == 0:
            return np.zeros(n, dtype=bool)
        rail = table["rail"].astype(np.int64)
        g = np.array(
            [
                self.groups.get((int(a), int(b), int(c), int(r)), -1)
                for a, b, c, r in zip(
                    table["payer"], table["payee"], table["amount_cents"], rail, strict=True
                )
            ],
            dtype=np.int64,
        )
        ts = table["ts"]
        pos = np.searchsorted(self.keys, np.maximum(g, 0) * SHIFT + ts, side="right")
        ok = (g >= 0) & (pos < len(self.keys))
        nxt = self.keys[np.minimum(pos, len(self.keys) - 1)]
        within = ok & (nxt // SHIFT == g) & ((nxt % SHIFT) - ts <= days * DAY)
        return np.asarray(within, dtype=bool)


@dataclass(frozen=True)
class Truth:
    kind: dict[int, int]  # event id -> 1 scam victim, 2 unauthorised fraud, 3 mule forward
    case: dict[int, int]  # event id -> scam case (scam victims only)

    @staticmethod
    def load(folder: Path) -> Truth:
        t = {k: v.tolist() for k, v in read_parts(folder / "truth", "scored").items()}
        kind = dict(zip(t["event_id"], t["kind"], strict=True))
        case = {e: c for e, c, k in zip(t["event_id"], t["case"], t["kind"], strict=True) if k == 1}
        return Truth(kind, case)


def month_files(folder: Path, months: range) -> list[Path]:
    out = []
    for m in months:
        out += sorted((folder / "bank" / "features" / f"month={m:02d}").glob("*.parquet"))
    return out


def run_end_ts(folder: Path) -> int:
    """The end of the last simulated day (seconds), from the last feature file's date."""
    import json

    months = json.loads((folder / "manifest.json").read_text("utf-8"))["config"]["months"]
    last = sorted((folder / "bank" / "features" / f"month={months:02d}").glob("*.parquet"))[-1]
    ts = pq.read_table(last, columns=["ts"])["ts"].to_numpy()
    return int((ts.max() // DAY + 1) * DAY)


def days(folder: Path, months: range, reports: Reports, end_ts: int) -> Iterator[Table]:
    """Each day's scored payments with `label` (reported within 60 days) and `mature`."""
    for path in month_files(folder, months):
        table = pq.read_table(path)
        t = {k: v.to_numpy() for k, v in zip(table.column_names, table.columns, strict=True)}
        t["label"] = reports.reported_within(t)
        t["mature"] = t["ts"] + MATURITY_DAYS * DAY <= end_ts
        t["month"] = np.full(len(t["ts"]), int(path.parent.name.split("=")[1]), dtype=np.int64)
        yield t


def training_sample(
    folder: Path, months: range, negative_share: float = 0.02, seed: int = 0
) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.int64], npt.NDArray[np.float64], int]:
    """Every reported (mature) payment plus a random share of the rest, with weights that undo
    the sampling. Returns features, labels, weights and how many rows were read."""
    x, y, w, total, _ = training_sample_by_month(folder, months, negative_share, seed)
    return x, y, w, total


def training_sample_by_month(
    folder: Path,
    months: range,
    negative_share: float = 0.02,
    seed: int = 0,
    shuffle_seed: int | None = None,
) -> tuple[
    npt.NDArray[np.float64],
    npt.NDArray[np.int64],
    npt.NDArray[np.float64],
    int,
    npt.NDArray[np.int64],
]:
    """training_sample, plus each row's calendar month. With `shuffle_seed` (the label-shuffle
    leakage check), each day's labels are shuffled among its mature payments BEFORE the sampling,
    so the sample is drawn exactly as in real training, just from meaningless labels."""
    reports = Reports.load(folder)
    end = run_end_ts(folder)
    rng = np.random.default_rng(seed)
    shuffler = None if shuffle_seed is None else np.random.default_rng(shuffle_seed)
    xs, ys, ws, ms, total = [], [], [], [], 0
    for t in days(folder, months, reports, end):
        m = t["mature"]
        total += int(m.sum())
        label = t["label"]
        if shuffler is not None:
            label = label.copy()
            rows = np.flatnonzero(m)
            label[rows] = shuffler.permutation(label[rows])
        keep = m & (label | (rng.random(len(m)) < negative_share))
        xs.append(np.column_stack([t[n][keep] for n in NAMES]))
        ys.append(label[keep].astype(np.int64))
        ws.append(np.where(label[keep], 1.0, 1.0 / negative_share))
        ms.append(t["month"][keep])
    return np.concatenate(xs), np.concatenate(ys), np.concatenate(ws), total, np.concatenate(ms)
