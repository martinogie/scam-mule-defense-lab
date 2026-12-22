"""Scoring a window of months and measuring the model at alert budgets (Phase 3 steps 6-7).

For a budget of 0.5%, the 0.5% of scored payments with the highest scores in the window are the
alerts. Then, in plain words:

- **value detection rate:** the share of bad dollars among the alerts' dollars caught, i.e. dollars
  of bad payments that were alerted / dollars of all bad payments. Bank-visible "bad" = reported
  within 60 days (mature months only); truth "bad" = a scam victim's payment (or unauthorised fraud,
  shown separately);
- **alerts per real case:** genuine payments alerted for each truth scam case caught (a case is
  caught when at least one of its payments is alerted);
- **precision at budget:** the share of alerts that were bad;
- **friction by age group:** the share of genuine payments alerted, by the customer's age band
  (businesses separately). Age is used here to check fairness, never as a model input.

This module may read the truth folder: it is evaluation only. Training never imports it.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import pyarrow.parquet as pq
from sklearn.metrics import roc_auc_score

from features.build import read_parts
from features.definitions import NAMES
from models.scam.data import Reports, days, run_end_ts
from scamsim.population import AGE_BANDS

BUDGETS = (0.001, 0.005, 0.01)
SCAM, FRAUD = 1, 2


@dataclass
class Window:
    """Every scored payment of a window: scores per model and what is needed to measure them."""

    scores: dict[str, npt.NDArray[np.float32]] = field(default_factory=dict)
    amount: npt.NDArray[np.int64] = field(default_factory=lambda: np.empty(0, np.int64))
    label: npt.NDArray[np.bool_] = field(default_factory=lambda: np.empty(0, bool))
    mature: npt.NDArray[np.bool_] = field(default_factory=lambda: np.empty(0, bool))
    kind: npt.NDArray[np.int8] = field(default_factory=lambda: np.empty(0, np.int8))
    case: npt.NDArray[np.int64] = field(default_factory=lambda: np.empty(0, np.int64))
    age_band: npt.NDArray[np.int8] = field(default_factory=lambda: np.empty(0, np.int8))
    sample_x: npt.NDArray[np.float64] = field(default_factory=lambda: np.empty((0, len(NAMES))))


def score_window(
    folder: Path,
    months: range,
    models: dict[str, Any],
    keep_x: int = 0,
    seed: int = 0,
    extra: Callable[[dict[str, np.ndarray]], np.ndarray] | None = None,
) -> Window:
    """Score every scored payment of `months` with each model (keeps a random sample of rows'
    features, `keep_x` of them, for explanations). `extra`, if given, adds columns after the
    standard features (a challenger with a new input; the frozen model ignores them)."""
    reports, end = Reports.load(folder), run_end_ts(folder)
    truth = {k: v.tolist() for k, v in read_parts(folder / "truth", "scored").items()}
    t_ids = np.array(truth["event_id"], dtype=np.int64)
    order = np.argsort(t_ids)
    t_ids, t_kind, t_case = (
        t_ids[order],
        np.array(truth["kind"])[order],
        np.array(truth["case"])[order],
    )
    acc = pq.read_table(folder / "bank" / "accounts.parquet").to_pydict()
    a_ids = np.array(acc["account"], dtype=np.int64)
    a_order = np.argsort(a_ids)
    a_ids, a_band = a_ids[a_order], np.array(acc["age_band"])[a_order]
    parts: dict[str, list[np.ndarray]] = {
        k: [] for k in ("amount", "label", "mature", "kind", "case", "age_band", "x")
    }
    scores: dict[str, list[np.ndarray]] = {name: [] for name in models}
    rng = np.random.default_rng(seed)
    for t in days(folder, months, reports, end):
        x = np.column_stack([t[n] for n in NAMES])
        if extra is not None:
            x = np.column_stack([x, extra(t)])
        for name, m in models.items():
            scores[name].append(m.score(x).astype(np.float32))
        pos = np.minimum(np.searchsorted(t_ids, t["event_id"]), max(len(t_ids) - 1, 0))
        hit = (t_ids[pos] == t["event_id"]) if len(t_ids) else np.zeros(len(x), bool)
        parts["kind"].append(np.where(hit, t_kind[pos] if len(t_ids) else 0, 0).astype(np.int8))
        parts["case"].append(np.where(hit, t_case[pos] if len(t_ids) else -1, -1).astype(np.int64))
        parts["age_band"].append(a_band[np.searchsorted(a_ids, t["payer"])].astype(np.int8))
        parts["amount"].append(t["amount_cents"])
        parts["label"].append(t["label"])
        parts["mature"].append(t["mature"])
        if keep_x:
            parts["x"].append(x[rng.random(len(x)) < 0.01])
    w = Window(
        scores={k: np.concatenate(v) for k, v in scores.items()},
        amount=np.concatenate(parts["amount"]),
        label=np.concatenate(parts["label"]),
        mature=np.concatenate(parts["mature"]),
        kind=np.concatenate(parts["kind"]),
        case=np.concatenate(parts["case"]),
        age_band=np.concatenate(parts["age_band"]),
    )
    if keep_x:
        sx = np.concatenate(parts["x"])
        w.sample_x = sx[rng.permutation(len(sx))[:keep_x]]
    return w


def alerts(score: npt.NDArray[np.float32], budget: float) -> npt.NDArray[np.bool_]:
    """The top `budget` share of payments by score (ties broken by position, deterministically)."""
    k = math.ceil(budget * len(score))
    flag = np.zeros(len(score), dtype=bool)
    if k:
        flag[np.argsort(-score, kind="stable")[:k]] = True
    return flag


def measure(w: Window, model: str, budget: float) -> dict[str, float]:
    a = alerts(w.scores[model], budget)
    m = w.mature
    bank_bad = w.label & m
    scam, fraud = w.kind == SCAM, w.kind == FRAUD
    genuine = w.kind == 0

    def vdr(bad: npt.NDArray[np.bool_]) -> float:
        total = w.amount[bad].sum()
        return float(w.amount[bad & a].sum() / total) if total else float("nan")

    caught_cases = np.unique(w.case[a & scam])
    caught_cases = caught_cases[caught_cases >= 0]
    out = {
        "alerts": float(a.sum()),
        "vdr_bank": vdr(bank_bad),
        "vdr_scam": vdr(scam),
        "vdr_fraud": vdr(fraud),
        "precision_bank": int((a & bank_bad).sum()) / max(1, int((a & m).sum())),
        "precision_truth": int((a & (scam | fraud)).sum()) / max(1, int(a.sum())),
        "alerts_per_reported": int((a & m).sum()) / max(1, int((a & bank_bad).sum())),
        "cases_caught": float(len(caught_cases)),
        "cases_total": float(len(np.unique(w.case[scam & (w.case >= 0)]))),
        "alerts_per_case": int((a & genuine).sum()) / max(1, len(caught_cases)),
    }
    for b, name in [*enumerate(AGE_BANDS), (-1, "business")]:
        g = genuine & (w.age_band == b)
        out[f"friction_{name}"] = int((a & g).sum()) / max(1, int(g.sum()))
    return out


def auc(w: Window, model: str, bank: bool = True) -> float:
    if bank:
        m = w.mature
        y, s = w.label[m], w.scores[model][m]
    else:
        y, s = (w.kind == SCAM), w.scores[model]
    return float(roc_auc_score(y, s)) if 0 < y.sum() < len(y) else float("nan")


def precision_recall(w: Window, cands: Iterable[str], window: str) -> list[str]:
    """Precision and recall at each budget, for all payments and for personal customers only.

    Alerts are the top share of ALL scored payments (one queue); the personal rows show how those
    alerts fall on payments by people (not businesses). Recall is against the hidden truth (scam
    payments, scam dollars, scam cases) and against the bank's own labels (reported payments)."""
    personal = w.age_band >= 0
    scam, genuine, m = w.kind == SCAM, w.kind == 0, w.mature
    lines = [
        f"**Precision and recall at the committed budgets** ({window}; alerts = top share of all scored payments):",
        "",
        "| model | budget | payments by | alerts | precision (reported) | precision (truth scam or fraud) | recall: reported payments | recall: scam payments | recall: scam dollars | recall: scam cases | genuine alerted per scam case caught |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name in list(cands):
        for budget in BUDGETS:
            a_all = alerts(w.scores[name], budget)
            for who, g in (
                ("everyone", np.ones(len(a_all), bool)),
                ("personal customers", personal),
            ):
                a = a_all & g
                cases_all = np.unique(w.case[scam & g & (w.case >= 0)])
                caught = np.unique(w.case[a & scam & (w.case >= 0)])
                rep = w.label & m & g
                lines.append(
                    f"| {name} | {budget:.1%} | {who} | {int(a.sum()):,} | "
                    f"{(a & rep).sum() / max(1, int((a & m).sum())):.1%} | "
                    f"{(a & (w.kind > 0) & (w.kind < 3)).sum() / max(1, int(a.sum())):.1%} | "
                    f"{(a & rep).sum() / max(1, int(rep.sum())):.0%} | "
                    f"{(a & scam).sum() / max(1, int((scam & g).sum())):.0%} | "
                    f"{w.amount[a & scam].sum() / max(1, int(w.amount[scam & g].sum())):.0%} | "
                    f"{len(caught) / max(1, len(cases_all)):.0%} | "
                    f"{(a & genuine).sum() / max(1, len(caught)):.1f} |"
                )
    return lines
