"""Phase 5 step 3: the split, the bank-visible labels and the training sample for mule models.

Same rules as Phase 3 (docs/model_cards/scam_selection_rule.md):
- **Split:** build on months 1-14, tune on months 15-18, test once on months 19-24.
- **Label (bank-visible):** the account appears on the bank's known-mule list within
  `LABEL_DAYS` (60) days after the row's day. The list is late, incomplete and sometimes wrong
  (honest accounts named in mistaken reports), as a real bank's is; that is what models learn from.
- **Maturity:** a row is used for training only once its 60 days have passed by the end of the
  build months, so the last 60 days of month 14 are not trained on.
The simulator's truth is used only to score (models/mule/review.py), never here.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from models.mule.features import DAY, FEATURES
from models.mule.timeline import RunInfo

LABEL_DAYS = 60
BUILD = (1, 14)
TUNE = (15, 18)
TEST = (19, 24)
NEGATIVE_SHARE = 0.05  # training keeps every positive and 5% of the rest, weighted 20
SAMPLE_SEED = 0

Ints = npt.NDArray[np.int64]


@dataclass(frozen=True)
class Split:
    """Day ranges [start, end) of the three periods in one run."""

    build: tuple[int, int]
    tune: tuple[int, int]
    test: tuple[int, int]

    @staticmethod
    def of(run: RunInfo) -> Split:
        month = run.month_of_day(np.arange(run.days))  # 0-based month of each day
        starts = [int(np.searchsorted(month, m)) for m in range(run.months + 1)]

        def days(months: tuple[int, int]) -> tuple[int, int]:
            last = run.months  # a shorter run (tests) cuts the later periods short
            return starts[min(months[0] - 1, last)], starts[min(months[1], last)]

        return Split(days(BUILD), days(TUNE), days(TEST))

    def mature_build_end(self) -> int:
        """Last day (excluded) whose 60-day label is known by the end of the build months."""
        return self.build[1] - LABEL_DAYS


def read_rows(features: Path, days: tuple[int, int]) -> pa.Table:
    """Candidate rows with `days[0] <= day < days[1]` from a features folder."""
    parts = []
    for p in sorted(features.glob("month=*.parquet")):
        t = pq.read_table(p)
        keep = pc.and_(pc.greater_equal(t["day"], days[0]), pc.less(t["day"], days[1]))
        t = t.filter(keep)
        if t.num_rows:
            parts.append(t)
    if not parts:
        raise ValueError(f"no feature rows for days {days} in {features}")
    return pa.concat_tables(parts)


def read_days(features: Path, days: list[int]) -> pa.Table:
    """Candidate rows of the listed days only (less memory than a whole range)."""
    want = pa.array(sorted(days), type=pa.int64())
    parts = []
    for p in sorted(features.glob("month=*.parquet")):
        t = pq.read_table(p, filters=[("day", "in", want.to_pylist())])
        if t.num_rows:
            parts.append(t)
    if not parts:
        raise ValueError(f"no feature rows for the listed days in {features}")
    return pa.concat_tables(parts)


def labels(day: Ints, account: Ints, known_account: Ints, known_ts: Ints) -> Ints:
    """1 if the bank put the account on its known-mule list within 60 days after the row's day."""
    when = dict(zip(known_account.tolist(), known_ts.tolist(), strict=True))
    learned = np.array([when.get(int(a), -1) for a in account.tolist()], dtype=np.int64)
    return ((learned >= day * DAY) & (learned < (day + LABEL_DAYS) * DAY)).astype(np.int64)


def matrix(t: pa.Table) -> npt.NDArray[np.float32]:
    return np.column_stack([t[name].to_numpy() for name in FEATURES]).astype(np.float32)


@dataclass
class Sample:
    x: npt.NDArray[np.float32]
    y: Ints
    weight: npt.NDArray[np.float64]
    rows: int  # rows before sampling
    positives: int


def training_sample(run: Path, features: Path) -> Sample:
    """Every positive row of the mature build days, plus 5% of the others (weight 20)."""
    split = Split.of(RunInfo.load(run))
    return sample_days(run, features, (split.build[0], split.mature_build_end()))


def sample_days(run: Path, features: Path, days: tuple[int, int]) -> Sample:
    """The same sampling over any day range (the caller makes sure its labels are mature)."""
    t = read_rows(features, days)
    known = pq.read_table(run / "bank" / "known_mules.parquet")
    y = labels(
        t["day"].to_numpy(),
        t["account"].to_numpy(),
        known["account"].to_numpy(),
        known["known_ts"].to_numpy(),
    )
    rng = np.random.default_rng(SAMPLE_SEED)
    keep = (y == 1) | (rng.random(len(y)) < NEGATIVE_SHARE)
    weight = np.where(y == 1, 1.0, 1.0 / NEGATIVE_SHARE)[keep]
    return Sample(matrix(t.filter(pa.array(keep))), y[keep], weight, len(y), int(y.sum()))
