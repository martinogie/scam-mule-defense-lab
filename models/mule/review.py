"""Phase 5 step 3: the daily review queue, the two baselines, and how a mule model is scored.

How the review queue works (the same for every model, so they compare fairly):
- Each day the model scores that day's candidate accounts (models/mule/features.py). The team
  reviews the `per_day` (10) highest scores among accounts it has not already frozen, nor cleared
  in the last 30 days. Ties go to the lower account id, so a run repeats exactly.
- A review of a real mule confirms it 90% of the time; the account is frozen at noon that day. An
  honest account is wrongly frozen 2% of the time; otherwise it is cleared (a false alarm).
  These three numbers are approved assumptions in scamsim/calibration_targets.yaml.
- Whether a review "confirms" is drawn from a fixed hash of (account, day), so every model meets
  the same luck: a model can't win by being reviewed on a lucky day.
- Today's process keeps running alongside: an account is also frozen the moment the bank learns
  it is a mule from a report or another bank's notice (bank/known_mules).

Scoring (the simulator's truth is used here, and only here, to mark who really is a mule):
- **Dollars forwarded before the freeze** (the primary measure): money mules sent on during the
  period, before their account was frozen. Money they would have sent after it counts as stopped.
- **Mules found per review day:** real mules confirmed by the review team, per day.
- **Time to detect:** from a mule's first scam money in to its freeze.
- **False alarms by lookalike type:** honest accounts reviewed, by what made them look odd.

The two baselines: **today's process** (no review queue, freeze only when the bank learns) and the
**rules** below.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import pyarrow.parquet as pq

from models.mule.features import DAY, HOUR
from scamsim.calibration import load_targets

Ints = npt.NDArray[np.int64]
Floats = npt.NDArray[np.float64]

REVIEW_HOUR = 12  # a confirmed account is frozen at noon on its review day
RECHECK_DAYS = 30  # a cleared account can come back into the queue after 30 days
NEVER = np.iinfo(np.int64).max
LOOKALIKES = ("landlord", "online seller", "event organiser", "partner sharing a device or phone")
OTHER = "other"


@dataclass(frozen=True)
class ReviewSettings:
    per_day: int
    confirms_mule: float
    wrongly_freezes: float
    seed: int = 20261222

    @staticmethod
    def approved() -> ReviewSettings:
        t = load_targets()

        def value(target_id: str) -> float:
            v = t.get(target_id).value
            if v is None:  # pragma: no cover - the targets file always has these
                raise ValueError(target_id)
            return v

        return ReviewSettings(
            per_day=int(value("review_accounts_per_day")),
            confirms_mule=value("review_confirms_true_mule_rate"),
            wrongly_freezes=value("review_wrong_freeze_rate"),
        )


# ---- the rules baseline ------------------------------------------------------------------------
RULES = {
    "young": "account opened less than 90 days ago",
    "fan_in": "5 or more first-time senders in the last 7 days",
    "fast": "most of the money in sent on within 24 hours",
    "shared": "a device or phone shared with a known mule",
}


def rule_points(f: dict[str, np.ndarray]) -> Ints:
    """How many of the four rules each row meets (0-4)."""
    met = (
        (f["age_days"] < 90).astype(np.int64)
        + (f["new_senders_7"] >= 5)
        + (f["fwd_24h_share_7"] > 0.5)
        + ((f["km_device_30"] > 0) | (f["km_phone"] > 0))
    )
    return np.asarray(met, dtype=np.int64)


def rules_score(f: dict[str, np.ndarray]) -> Floats:
    """Rows meeting more rules first; among equals, more first-time senders first."""
    return np.asarray(rule_points(f) * 1_000.0 + np.minimum(f["new_senders_7"], 999), np.float64)


# ---- the truth used for scoring --------------------------------------------------------------
@dataclass
class Truth:
    mule_account: Ints
    active_from: Ints  # day it starts muling
    first_money_ts: Ints  # -1 = never received scam money
    forward_account: Ints
    forward_ts: Ints
    forward_cents: Ints
    role: dict[int, str] = field(default_factory=dict)

    @staticmethod
    def load(run: Path, forwards: Path) -> Truth:
        m = pq.read_table(run / "truth" / "mules.parquet").to_pydict()
        f = pq.read_table(forwards).to_pydict()
        r = pq.read_table(run / "truth" / "roles.parquet").to_pydict()
        return Truth(
            np.asarray(m["account"], np.int64),
            np.asarray(m["active_from"], np.int64),
            np.asarray(m["first_scam_money_ts"], np.int64),
            np.asarray(f["account"], np.int64),
            np.asarray(f["ts"], np.int64),
            np.asarray(f["cents"], np.int64),
            lookalike_of(r["account"], r["role"]),
        )


def lookalike_of(accounts: list[Any], roles: list[Any]) -> dict[int, str]:
    """One lookalike type per account, in the order of LOOKALIKES (partners banking here without
    sharing a device or phone count as "other")."""
    plain = {"partner sharing a device": LOOKALIKES[3], "partner sharing a phone": LOOKALIKES[3]}
    out: dict[int, str] = {}
    for a, role in zip(accounts, roles, strict=True):
        kind = plain.get(str(role), str(role))
        if kind not in LOOKALIKES:
            continue
        old = out.get(int(a))
        if old is None or LOOKALIKES.index(kind) < LOOKALIKES.index(old):
            out[int(a)] = kind
    return out


def _uniform(account: Ints, day: Ints, seed: int) -> Floats:
    """A fixed random number in [0, 1) for each (account, day): the same for every model."""
    x = account.astype(np.uint64) ^ (day.astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15))
    x ^= np.uint64(seed)
    with np.errstate(over="ignore"):
        x = (x ^ (x >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        x = (x ^ (x >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
        x = x ^ (x >> np.uint64(31))
    return np.asarray((x >> np.uint64(11)).astype(np.float64) / float(1 << 53), np.float64)


# ---- the queue ---------------------------------------------------------------------------------
@dataclass
class Result:
    name: str
    days: tuple[int, int]
    review_days: int
    reviewed: int
    mules_found: int
    wrongly_frozen: int
    false_alarms: dict[str, int]
    dollars_forwarded: float  # with no freezes at all, for reference
    dollars_before_freeze: float
    detect_days: Floats  # for mules first paid scam money in the period and frozen in it
    mules_started: int  # mules first paid scam money in the period

    @property
    def found_per_day(self) -> float:
        return self.mules_found / max(self.review_days, 1)

    def summary(self) -> dict[str, Any]:
        d = self.detect_days
        return {
            "name": self.name,
            "days": list(self.days),
            "reviewed": self.reviewed,
            "mules_found": self.mules_found,
            "mules_found_per_review_day": round(self.found_per_day, 3),
            "wrongly_frozen": self.wrongly_frozen,
            "false_alarms": self.false_alarms,
            "dollars_forwarded_no_freeze": round(self.dollars_forwarded),
            "dollars_forwarded_before_freeze": round(self.dollars_before_freeze),
            "mules_started": self.mules_started,
            "detected_in_period": len(d),
            "detect_days_median": float(np.median(d)) if len(d) else None,
            "detect_days_p90": float(np.quantile(d, 0.9)) if len(d) else None,
        }


def simulate(
    name: str,
    days: tuple[int, int],
    row_day: Ints,
    row_account: Ints,
    score: Floats,
    known_account: Ints,
    known_ts: Ints,
    truth: Truth,
    settings: ReviewSettings,
    picks: list[tuple[int, int, str]] | None = None,
) -> Result:
    """Run the review queue over `days` = [start, end) and score it. `score` may be empty with
    `settings.per_day == 0` (today's process). If `picks` is given, each review is appended to it
    as (day, account, "frozen" or "cleared"): the fraud-ops queue (Phase 7) is filled from it."""
    start, end = days
    is_mule_from = dict(zip(truth.mule_account.tolist(), truth.active_from.tolist(), strict=True))
    freeze: dict[int, int] = {
        int(a): int(t) for a, t in zip(known_account.tolist(), known_ts.tolist(), strict=True)
    }
    cleared: dict[int, int] = {}  # account -> day cleared
    reviewed = found = wrong = 0
    alarms: Counter[str] = Counter()
    order = np.lexsort((row_account, -score, row_day))
    row_day, row_account = row_day[order], row_account[order]
    bounds = np.searchsorted(row_day, np.arange(start, end + 1))
    for i, d in enumerate(range(start, end)):
        if settings.per_day <= 0:
            break
        picked: list[int] = []
        for a in row_account[bounds[i] : bounds[i + 1]].tolist():
            if freeze.get(a, NEVER) <= d * DAY + REVIEW_HOUR * HOUR:
                continue
            if a in cleared and d - cleared[a] < RECHECK_DAYS:
                continue
            picked.append(a)
            if len(picked) == settings.per_day:
                break
        if not picked:
            continue
        acc = np.asarray(picked, dtype=np.int64)
        u = _uniform(acc, np.full(len(acc), d, dtype=np.int64), settings.seed)
        for a, draw in zip(picked, u.tolist(), strict=True):
            reviewed += 1
            mule = a in is_mule_from and is_mule_from[a] <= d
            if mule and draw < settings.confirms_mule:
                found += 1
                freeze[a] = min(freeze.get(a, NEVER), d * DAY + REVIEW_HOUR * HOUR)
            elif not mule and draw < settings.wrongly_freezes:
                wrong += 1
                freeze[a] = min(freeze.get(a, NEVER), d * DAY + REVIEW_HOUR * HOUR)
            else:
                cleared[a] = d
                if not mule:
                    alarms[truth.role.get(a, OTHER)] += 1
            if picks is not None:
                picks.append((d, a, "cleared" if cleared.get(a) == d else "frozen"))
    # Dollars forwarded in the period, and before each account's freeze.
    t0, t1 = start * DAY, end * DAY
    inside = (truth.forward_ts >= t0) & (truth.forward_ts < t1)
    fa, ft, fc = (
        truth.forward_account[inside],
        truth.forward_ts[inside],
        truth.forward_cents[inside],
    )
    frozen_at = np.array([freeze.get(a, NEVER) for a in fa.tolist()], dtype=np.int64)
    before = ft < frozen_at
    # Time to detect, for mules first paid scam money in the period.
    started = (truth.first_money_ts >= t0) & (truth.first_money_ts < t1)
    first = truth.first_money_ts[started]
    when = np.array([freeze.get(a, NEVER) for a in truth.mule_account[started].tolist()])
    caught = when < t1
    return Result(
        name=name,
        days=days,
        review_days=end - start,
        reviewed=reviewed,
        mules_found=found,
        wrongly_frozen=wrong,
        false_alarms={k: alarms.get(k, 0) for k in (*LOOKALIKES, OTHER)},
        dollars_forwarded=float(fc.sum()) / 100,
        dollars_before_freeze=float(fc[before].sum()) / 100,
        detect_days=np.maximum(when[caught] - first[caught], 0) / DAY,
        mules_started=int(started.sum()),
    )
