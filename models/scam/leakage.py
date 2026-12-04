"""Leakage check: shuffling time must break performance (Phase 3 step 4).

On a dev-size run kept in memory, the features are computed twice: from the real events, and from
the same events with each account's timestamps shuffled among its own events (so "the payee was
added 10 minutes ago" or "third payment this hour" no longer mean anything). The same LightGBM is
trained on the first two thirds of the days and scored on the last third, against the bank-visible
labels (reported within 60 days, from the real times). If the model's power comes from genuine
order in time, the shuffled version must do clearly worse. All data is synthetic.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from sklearn.metrics import roc_auc_score

from features.build import bank_accounts, concat
from features.definitions import NAMES
from features.offline import compute
from models.scam.data import Reports
from models.scam.train import Boosted
from scamsim.config import SimConfig, load_config
from scamsim.events import EventType
from scamsim.labels import Pseudonyms, bank_events

Table = dict[str, np.ndarray]


# Features whose meaning depends on the order of events in time (history and recency).
HISTORY = (
    "payee_new_24h",
    "secs_since_payee_added",
    "first_payment_to_payee",
    "prior_payments_to_payee",
    "escalation",
    "amount_vs_usual",
    "payer_prior_payments",
    "payer_count_1h",
    "payer_count_24h",
    "payer_amount_24h",
    "payer_account_age_days",
    "payee_account_age_days",
    "payee_distinct_payers",
    "payee_payments_7d",
    "payee_reported_before",
    "new_device_login_24h",
)


@dataclass(frozen=True)
class ShuffleResult:
    auc_real: float  # all features
    auc_shuffled: float
    history_real: float  # only the time-order features
    history_shuffled: float
    reported_test: int
    payments_test: int


def shuffle_times(events: Table, seed: int = 0) -> Table:
    """Each account's event times shuffled among its own events, then re-sorted by time."""
    rng = np.random.default_rng(seed)
    ts = events["ts"].copy()
    order = np.argsort(events["account"], kind="stable")
    accounts = events["account"][order]
    starts = np.flatnonzero(np.r_[True, accounts[1:] != accounts[:-1]])
    ends = np.r_[starts[1:], len(order)]
    for a, b in zip(starts.tolist(), ends.tolist(), strict=True):
        rows = order[a:b]
        ts[rows] = ts[rng.permutation(rows)]
    resort = np.argsort(ts, kind="stable")
    out = {k: v[resort] for k, v in events.items()}
    out["ts"] = ts[resort]
    return out


def labels_for(table: Table, events: Table) -> np.ndarray:
    rep = events["event_type"] == EventType.REPORT
    reports = Reports.from_table(
        {
            "payer": events["account"][rep].tolist(),
            "payee": events["counterparty"][rep].tolist(),
            "amount_cents": events["amount_cents"][rep].tolist(),
            "rail": events["rail"][rep].astype(np.int64).tolist(),
            "report_ts": events["ts"][rep].tolist(),
        }
    )
    return reports.reported_within(table)


def check(config: SimConfig | None = None) -> ShuffleResult:
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
    from scamsim.engine import MemorySink, Simulation

    cfg = config or replace(load_config("dev"), months=12)
    sim = Simulation(cfg)
    sink = MemorySink()
    world = sim.run(sink)
    ids = Pseudonyms(cfg.seed)
    events = concat([bank_events(r, ids) for r in sink.days])
    accounts, _ = bank_accounts(world, ids)
    real = compute(events, accounts, cfg.start_date)
    y = labels_for(real, events)  # labels always from the real times
    shuffled = compute(shuffle_times(events), accounts, cfg.start_date)
    y_by_id = dict(zip(real["event_id"].tolist(), y.tolist(), strict=True))
    y_shuffled = np.array([y_by_id[e] for e in shuffled["event_id"].tolist()], dtype=bool)
    real_days = real["ts"] // 86_400
    cut = int(cfg.days * 2 / 3)

    def auc(
        table: Table, labels: np.ndarray, days: np.ndarray, names: tuple[str, ...] = NAMES
    ) -> float:
        x = np.column_stack([table[n] if n in names else np.zeros(len(table["ts"])) for n in NAMES])
        train, test = days < cut, days >= cut
        weights = np.ones(int(train.sum()))
        model = Boosted.fit(x[train], labels[train].astype(np.int64), weights)
        return float(roc_auc_score(labels[test], model.score(x[test])))

    # the shuffled table is in shuffled time order; split it by the REAL day of each payment
    real_day_by_id = dict(zip(real["event_id"].tolist(), real_days.tolist(), strict=True))
    shuffled_days = np.array([real_day_by_id[e] for e in shuffled["event_id"].tolist()])
    return ShuffleResult(
        auc_real=auc(real, y, real_days),
        auc_shuffled=auc(shuffled, y_shuffled, shuffled_days),
        history_real=auc(real, y, real_days, HISTORY),
        history_shuffled=auc(shuffled, y_shuffled, shuffled_days, HISTORY),
        reported_test=int(y[real_days >= cut].sum()),
        payments_test=int((real_days >= cut).sum()),
    )
