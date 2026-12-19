"""The cost-based decision policy, compared with the best single threshold (Phase 4 step 6).

    uv run python -m models.policy.cost_policy

For each payment on a rail the bank acts on (wire, P2P, RTP, FedNow), the policy adds up the
expected cost of every action and picks the cheapest:

    expected cost = chance it is a scam x chance the action fails x (loss + case handling)
                  + chance it is genuine x cost of the action to a genuine customer
                  + staff time

- **Chance it is a scam:** the frozen Phase 3 model with its Phase 4 calibration predicts the
  chance a payment is *reported* as a scam. Not every scam is reported, so it is multiplied by
  the approved scale-up (2.0, range 1.5-3x) and capped at 1.
- **Costs and stop chances:** models/policy/costs.py (approved costs, measured warning effects).
- **Two objectives:** the cost to everyone (bank + customer + receiving bank), which the policy
  minimises (Martins, 16 Dec 2026), and the bank's own cost, shown beside it under each refund
  regime (models/refunds/regimes.py).

**Data, so the policies aren't judged on the data used to build them:**
- *Build:* the Phase 3 tune months 15-18 (seed 20261129). The risk bands and the calibration
  were fitted there, and the best single threshold is chosen there.
- *Judge:* a fresh simulated period: a new seed (20261220), 6 months at full size, never used
  for anything else. Every comparison below is on it.

**How a policy is judged:** with the simulation's truth. A scam payment costs (1 - stop chance) x
(its amount + case handling); a genuine payment costs the action's friction; staff time always
counts. The action effects are the measured or assumed averages, so this is an expected cost, not
a re-run of the simulation: criminals adapting to the new policy are not modelled.

All figures come from the calibrated simulation (synthetic data).
"""

from __future__ import annotations

import argparse
import itertools
import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from features.build import read_parts
from features.definitions import NAMES
from models.policy.costs import (
    ACTIONS,
    ALLOW,
    APPROVED_RANGES,
    B_NOT_SIGNIFICANT,
    HOLD,
    LABELS,
    WARN_A,
    Params,
    all_ranges,
    measured,
)
from models.refunds.regimes import REGIMES, SENDING_SHARE_RANGE, Regime
from scamsim.bank import FINAL_RAILS

Floats = npt.NDArray[np.float64]
Ints = npt.NDArray[np.int64]
TUNE_RUN = Path("data/features/full-seed20261129-24m-timing")
FRESH_RUN = Path("data/features/full-seed20261220-6m")
MODEL = Path("data/models/scam/full-seed20261129-24m-timing/phase4_calibrated.joblib")
BANDS = Path("docs/model_cards/scam_phase4_bands.json")
CACHE = Path("data/policy")


# --- the payments ------------------------------------------------------------------------------


@dataclass
class Payments:
    """Payments on the rails the bank acts on: the model's probability, the amount and the truth."""

    p: Floats  # calibrated chance of a scam report within 60 days
    dollars: Floats
    scam: npt.NDArray[np.bool_]  # truth: a scam victim's payment (simulator only)
    months: int

    def __len__(self) -> int:
        return len(self.p)

    def take(self, m: npt.NDArray[np.bool_]) -> Payments:
        return Payments(self.p[m], self.dollars[m], self.scam[m], self.months)


def load_payments(folder: Path, months: range, cache: Path | None = None) -> Payments:
    """Score every final-rail payment of `months` with the frozen model (cached as .npz)."""
    if cache is not None and cache.exists():
        z = np.load(cache)
        return Payments(z["p"], z["dollars"], z["scam"], int(z["months"]))
    import pyarrow.parquet as pq

    from models.scam.recalibrate import load_phase4

    model = load_phase4(MODEL)
    truth = read_parts(folder / "truth", "scored")
    ids = np.asarray(truth["event_id"], dtype=np.int64)
    order = np.argsort(ids)
    ids, kind = ids[order], np.asarray(truth["kind"])[order]
    parts: dict[str, list[np.ndarray]] = {"p": [], "dollars": [], "scam": []}
    for m in months:
        for path in sorted((folder / "bank" / "features" / f"month={m:02d}").glob("*.parquet")):
            t = pq.read_table(path)
            cols = {k: v.to_numpy() for k, v in zip(t.column_names, t.columns, strict=True)}
            keep = np.isin(cols["rail"], FINAL_RAILS)
            if not keep.any():
                continue
            x = np.column_stack([cols[n][keep] for n in NAMES]).astype(np.float64)
            ev = cols["event_id"][keep]
            pos = np.minimum(np.searchsorted(ids, ev), max(len(ids) - 1, 0))
            hit = ids[pos] == ev if len(ids) else np.zeros(len(ev), bool)
            parts["p"].append(np.asarray(model.score(x), np.float64))
            parts["dollars"].append(cols["amount_cents"][keep] / 100)
            parts["scam"].append(hit & (kind[pos] == 1))
    pay = Payments(
        np.concatenate(parts["p"]),
        np.concatenate(parts["dollars"]),
        np.concatenate(parts["scam"]),
        len(months),
    )
    if cache is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez(cache, p=pay.p, dollars=pay.dollars, scam=pay.scam, months=pay.months)
    return pay


# --- costs -------------------------------------------------------------------------------------


def _parts(
    params: Params, regime: Regime, dollars: Floats
) -> tuple[Floats, Floats, Floats, Floats]:
    """Per payment: what a scam that gets through costs the sending bank, the receiving bank and
    the customer (n x 1), and the stop chance per action (1 x 7)."""
    send, recv, cust = regime.split(dollars)
    stop = params.stop()[None, :]
    return (
        (send + params.case_handling)[:, None],
        recv[:, None],
        cust[:, None],
        stop,
    )


def expected_costs(params: Params, regime: Regime, pay: Payments, objective: str) -> Floats:
    """Expected cost of each action for each payment (n x 7), as the bank would estimate it."""
    q = np.minimum(1.0, params.scale_up * pay.p)[:, None]
    send, recv, cust, stop = _parts(params, regime, pay.dollars)
    gc, gb, staff = params.genuine_customer(), params.genuine_bank(), params.staff()
    if objective == "total":
        through, genuine = send + recv + cust, gc + gb
    elif objective == "bank":
        through, genuine = send, gb
    else:
        raise ValueError(objective)
    return np.asarray(q * (1 - stop) * through + (1 - q) * genuine + staff, np.float64)


def realised_costs(params: Params, regime: Regime, pay: Payments) -> dict[str, Floats]:
    """Cost of each action for each payment (n x 7), judged with the truth, split by who pays."""
    send, recv, cust, stop = _parts(params, regime, pay.dollars)
    s = pay.scam[:, None]
    gc, gb, staff = params.genuine_customer(), params.genuine_bank(), params.staff()
    through = 1 - stop
    bank = np.where(s, through * send, gb) + staff
    receiving = np.where(s, through * recv, 0.0) + np.zeros_like(bank)
    customer = np.where(s, through * cust, gc) + np.zeros_like(bank)
    lost = np.where(s, through * pay.dollars[:, None], 0.0) + np.zeros_like(bank)
    return {"bank": bank, "receiving": receiving, "customer": customer, "scam_lost": lost}


# --- policies ----------------------------------------------------------------------------------


def cost_policy(params: Params, regime: Regime, pay: Payments, objective: str) -> Ints:
    """The cheapest action for every payment, by expected cost."""
    return np.asarray(np.argmin(expected_costs(params, regime, pay, objective), axis=1), np.int64)


def todays_policy(pay: Payments, cutoffs: dict[str, float]) -> Ints:
    """The live policy before the experiment: hold the very-high band, generic warning (A) in the
    high and elevated bands, allow the rest."""
    act = np.full(len(pay), ALLOW, np.int64)
    act[pay.p >= cutoffs["elevated"]] = WARN_A
    act[pay.p >= cutoffs["very high"]] = HOLD
    return act


@dataclass(frozen=True)
class Threshold:
    action: int
    cutoff: float  # act on payments whose probability is at least this

    def apply(self, pay: Payments) -> Ints:
        act = np.full(len(pay), ALLOW, np.int64)
        act[pay.p >= self.cutoff] = self.action
        return act


def best_threshold(params: Params, regime: Regime, tune: Payments, objective: str) -> Threshold:
    """The single rule 'take action X on every payment with probability >= t', with X and t
    chosen to minimise the realised cost on the tune months (judged with the truth, which gives
    the rule every advantage)."""
    cost = realised_costs(params, regime, tune)
    keys = ("bank", "receiving", "customer") if objective == "total" else ("bank",)
    c = np.sum([cost[k] for k in keys], axis=0)
    order = np.argsort(-tune.p, kind="stable")
    p_sorted = tune.p[order]
    # Only cut between different probabilities (ties take the same action).
    cut_ok = np.append(p_sorted[1:] < p_sorted[:-1], True)
    best: tuple[float, int, float] = (0.0, ALLOW, float("inf"))
    for a in range(1, len(ACTIONS)):
        gain = np.cumsum((c[:, a] - c[:, ALLOW])[order])
        gain = np.where(cut_ok, gain, np.inf)
        k = int(np.argmin(gain))
        if gain[k] < best[0]:
            best = (float(gain[k]), a, float(p_sorted[k]))
    return Threshold(best[1], best[2])


# --- evaluation --------------------------------------------------------------------------------


def evaluate(params: Params, regime: Regime, pay: Payments, act: Ints) -> dict[str, Any]:
    """Realised costs per month of a policy's actions, split by who pays."""
    cost = realised_costs(params, regime, pay)
    rows = np.arange(len(pay))
    per: dict[str, Any] = {k: float(v[rows, act].sum()) / pay.months for k, v in cost.items()}
    per["total"] = per["bank"] + per["receiving"] + per["customer"]
    scam_dollars = float(pay.dollars[pay.scam].sum()) / pay.months
    per["scam_dollars"] = scam_dollars
    per["share_of_scam_dollars_stopped"] = 1 - per["scam_lost"] / scam_dollars
    per["actions_per_month"] = {
        ACTIONS[a]: float((act == a).sum()) / pay.months for a in range(len(ACTIONS))
    }
    per["genuine_interrupted_per_month"] = float(((act != ALLOW) & ~pay.scam).sum()) / pay.months
    return per


def disagreement(params: Params, regime: Regime, pay: Payments) -> dict[str, Any]:
    """Where the bank's own cost and the cost to everyone point to different actions."""
    total = cost_policy(params, regime, pay, "total")
    bank = cost_policy(params, regime, pay, "bank")
    diff = total != bank
    cells: dict[str, float] = {}
    for a, b in sorted(set(zip(total[diff].tolist(), bank[diff].tolist(), strict=True))):
        m = diff & (total == a) & (bank == b)
        cells[f"{ACTIONS[a]} -> {ACTIONS[b]}"] = float(m.sum()) / pay.months
    return {
        "payments_per_month": float(diff.sum()) / pay.months,
        "scam_payments_per_month": float((diff & pay.scam).sum()) / pay.months,
        "scam_dollars_per_month": float(pay.dollars[diff & pay.scam].sum()) / pay.months,
        "everyone -> bank": dict(sorted(cells.items(), key=lambda kv: -kv[1])),
    }


def tornado(
    base: Params, ranges: dict[str, tuple[float, float]], tune: Payments, fresh: Payments
) -> list[dict[str, Any]]:
    """For each assumption at the low and high end of its range: the total cost per month of the
    re-optimised cost policy and of the re-tuned best threshold, on the fresh period."""
    regime = REGIMES[0]  # the total cost does not depend on who pays
    out = []
    for name, (lo, hi) in ranges.items():
        row: dict[str, Any] = {"assumption": name, "label": LABELS[name], "low": lo, "high": hi}
        for end, value in (("at_low", lo), ("at_high", hi)):
            p = replace(base, **{name: value})
            policy = evaluate(p, regime, fresh, cost_policy(p, regime, fresh, "total"))["total"]
            rule = best_threshold(p, regime, tune, "total")
            threshold = evaluate(p, regime, fresh, rule.apply(fresh))["total"]
            row[end] = {"policy": policy, "threshold": threshold}
        out.append(row)
    return out


def analyse(tune: Payments, fresh: Payments) -> dict[str, Any]:
    params, measured_ranges = measured()
    cutoffs = json.loads(BANDS.read_text(encoding="utf-8"))["cutoffs"]
    out: dict[str, Any] = {
        "params": asdict(params),
        "ranges": all_ranges(measured_ranges),
        "fresh_payments_per_month": len(fresh) / fresh.months,
        "fresh_scam_payments_per_month": float(fresh.scam.sum()) / fresh.months,
        "regimes": {},
    }
    today = todays_policy(fresh, cutoffs)
    for regime in REGIMES:
        r: dict[str, Any] = {}
        for objective in ("total", "bank"):
            rule = best_threshold(params, regime, tune, objective)
            r[f"cost policy ({objective})"] = evaluate(
                params, regime, fresh, cost_policy(params, regime, fresh, objective)
            )
            r[f"best threshold ({objective})"] = {
                **evaluate(params, regime, fresh, rule.apply(fresh)),
                "rule": {"action": ACTIONS[rule.action], "cutoff": rule.cutoff},
            }
        r["today's policy"] = evaluate(params, regime, fresh, today)
        r["disagreement"] = disagreement(params, regime, fresh)
        out["regimes"][regime.name] = r
    sensitivity: dict[str, dict[str, Any]] = {}
    for regime in REGIMES:
        if regime.name not in SENDING_SHARE_RANGE:
            continue
        sensitivity[regime.name] = {}
        for share in SENDING_SHARE_RANGE[regime.name]:
            shifted = replace(regime, sending_share=share)
            act = cost_policy(params, shifted, fresh, "bank")
            sensitivity[regime.name][str(share)] = evaluate(params, shifted, fresh, act)
    out["bank_share_sensitivity"] = sensitivity
    out["tornado"] = tornado(params, out["ranges"], tune, fresh)
    out["stress_tests"] = stress_tests(params, tune, fresh)
    out["block_upper_end"] = block_upper_end(params, tune, fresh)
    out["true_scams_per_predicted_report"] = {
        "tune months 15-18": float(tune.scam.sum() / tune.p.sum()),
        "fresh period": float(fresh.scam.sum() / fresh.p.sum()),
    }
    out["policy_by_amount"] = by_amount(params, fresh)
    return out


STRESS_TESTS: tuple[tuple[str, dict[str, Any]], ...] = (
    ("approved values", {}),
    ("warning B works no better than A", {"stop_b": None}),
)


def block_upper_end(base: Params, tune: Payments, fresh: Payments) -> dict[str, Any]:
    """The headline comparison at the upper end of the block range: a block prevents 100% of the
    blocked case's loss (the value before 19 Dec 2026)."""
    p = replace(base, stop_block=APPROVED_RANGES["stop_block"][1])
    regime = REGIMES[0]
    rule = best_threshold(p, regime, tune, "total")
    return {
        "stop_block": p.stop_block,
        "cost policy (total)": evaluate(p, regime, fresh, cost_policy(p, regime, fresh, "total")),
        "best threshold (total)": {
            **evaluate(p, regime, fresh, rule.apply(fresh)),
            "rule": {"action": ACTIONS[rule.action], "cutoff": rule.cutoff},
        },
    }


def stress_tests(base: Params, tune: Payments, fresh: Payments) -> list[dict[str, Any]]:
    """Cases outside the approved ranges, to show what the result leans on (not approved)."""
    regime = REGIMES[0]
    out = []
    for label, change in STRESS_TESTS:
        values = {k: (base.stop_a if v is None else v) for k, v in change.items()}
        p = replace(base, **values)
        policy = evaluate(p, regime, fresh, cost_policy(p, regime, fresh, "total"))
        rule = best_threshold(p, regime, tune, "total")
        threshold = evaluate(p, regime, fresh, rule.apply(fresh))
        out.append(
            {
                "test": label,
                "policy": policy,
                "threshold": threshold,
                "rule": {"action": ACTIONS[rule.action], "cutoff": rule.cutoff},
            }
        )
    return out


AMOUNT_BANDS = (0, 100, 1_000, 5_000, 25_000, float("inf"))


def by_amount(params: Params, pay: Payments) -> dict[str, dict[str, float]]:
    """How the cost policy (cost to everyone) acts by payment size, per month."""
    act = cost_policy(params, REGIMES[0], pay, "total")
    out = {}
    for lo, hi in itertools.pairwise(AMOUNT_BANDS):
        m = (pay.dollars >= lo) & (pay.dollars < hi)
        label = f"${lo:,.0f}+" if hi == float("inf") else f"${lo:,.0f}-{hi:,.0f}"
        out[label] = {
            ACTIONS[a]: float((m & (act == a)).sum()) / pay.months for a in range(len(ACTIONS))
        }
    return out


def main(argv: list[str] | None = None) -> int:
    from models.policy.policy_report import write_report

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tune", type=Path, default=TUNE_RUN)
    parser.add_argument("--fresh", type=Path, default=FRESH_RUN)
    parser.add_argument("--out", type=Path, default=Path("docs/reviews/phase4_cost_policy.md"))
    parser.add_argument("--json", type=Path, default=Path("docs/experiments/phase4_policy.json"))
    parser.add_argument("--chart", type=Path, default=Path("docs/reviews/phase4_tornado.svg"))
    args = parser.parse_args(argv)
    tune = load_payments(args.tune, range(15, 19), CACHE / "tune_15_18.npz")
    fresh = load_payments(args.fresh, range(1, 7), CACHE / f"fresh_{args.fresh.name}.npz")
    results = analyse(tune, fresh)
    args.json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    write_report(results, args.out, args.chart)
    print(f"wrote {args.out}, {args.json} and {args.chart}")
    print(B_NOT_SIGNIFICANT)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
