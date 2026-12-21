"""The targeted warning policy and how any warning policy is scored on randomised data.

A policy picks A, B or C for each warned payment. Its cost is estimated from the units whose
random arm matches the policy's choice, re-weighted by the arm shares within each stratum
(risk band x predicted group), separately for scam and genuine units, for each seed. Because
the arms were randomised, this is an unbiased estimate of what the policy would have cost.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import numpy.typing as npt

from models.policy.costs import Params
from models.uplift.data import Units

Floats = npt.NDArray[np.float64]
Ints = npt.NDArray[np.int64]
ARMS = 3
BOOT_CHUNK = 25


def expected_costs(
    params: Params, score: Floats, amount: Floats, stop: Floats, give_up: Floats
) -> Floats:
    """Expected cost to everyone of each arm, per payment: shape (rows, 3)."""
    q = np.minimum(1.0, params.scale_up * score)[:, None]
    loss = (amount + params.case_handling)[:, None]
    delay = np.array([0.0, 0.0, params.delay_genuine])
    friction = params.warning_genuine + delay + give_up * params.gives_up
    return q * (1 - stop) * loss + (1 - q) * friction


def choose(params: Params, u: Units, stop: Floats, give_up: Floats) -> Ints:
    score = u.x[:, list_index("score")]
    return np.argmin(expected_costs(params, score, u.amount, stop, give_up), axis=1)


def list_index(name: str) -> int:
    from models.uplift.data import INPUTS

    return INPUTS.index(name)


def realised_cost(params: Params, u: Units, use_loss60: bool = False) -> Floats:
    """What each unit cost under the arm it was actually given."""
    stopped = u.y & u.scam
    if use_loss60:
        scam = u.loss60 + np.where(stopped, 0.0, params.case_handling)
    else:
        scam = np.where(stopped, 0.0, u.amount + params.case_handling)
    delay = np.where(u.arm == 2, params.delay_genuine, 0.0)
    gave_up = u.y & ~u.scam
    genuine = params.warning_genuine + delay + np.where(gave_up, params.gives_up, 0.0)
    return np.where(u.scam, scam, genuine)


def weights(u: Units) -> Floats:
    """Inverse arm share within (seed, kind, stratum): units in the cell / units with that arm."""
    key = (u.seed - u.seed.min()) * 10_000_000 + u.scam * 1_000_000 + (u.stratum + 1) * 10
    cell = np.unique(key, return_inverse=True)[1]
    cell_arm = cell * ARMS + u.arm
    n_cell = np.bincount(cell)[cell]
    n_cell_arm = np.bincount(cell_arm)[cell_arm]
    return np.asarray(n_cell / n_cell_arm, np.float64)


def value(
    u: Units, choice: Ints, cost: Floats, w: Floats, m: npt.NDArray[np.bool_] | None = None
) -> float:
    """Estimated cost per month of following `choice` (all units, or the units in m)."""
    hit = (choice == u.arm) * w * cost
    if m is not None:
        hit = hit * m
    seeds = len(np.unique(u.seed))
    return float(hit.sum()) / (u.months * seeds)


def give_up_rate(
    u: Units, choice: Ints, w: Floats, m: npt.NDArray[np.bool_] | None = None
) -> float:
    """Estimated share of genuine warned payments given up under `choice`."""
    keep = (~u.scam) & (choice == u.arm)
    if m is not None:
        keep &= m
    den = float((w * keep).sum())
    return float((w * keep * (u.y & ~u.scam)).sum()) / den if den else float("nan")


def bootstrap_draws(
    u: Units,
    choices: dict[str, Ints],
    cost: Floats,
    w: Floats,
    reps: int = 2_000,
    seed: int = 20261219,
) -> Floats:
    """Bootstrap cost per month of each policy (columns in `choices` order), resampling payers
    with Poisson weights so a customer's payments stay together."""
    pairs = np.column_stack([u.seed, u.payer])
    payer_key = np.unique(pairs, axis=0, return_inverse=True)[1].ravel()
    n_payers = int(payer_key.max()) + 1
    per_payer = np.column_stack(
        [
            np.bincount(payer_key, weights=(c == u.arm) * w * cost, minlength=n_payers)
            for c in choices.values()
        ]
    )
    scale = u.months * len(np.unique(u.seed))
    rng = np.random.default_rng(seed)
    draws = np.empty((reps, len(choices)))
    for lo in range(0, reps, BOOT_CHUNK):
        k = min(BOOT_CHUNK, reps - lo)
        pw = rng.poisson(1.0, size=(k, n_payers)).astype(np.float64)
        draws[lo : lo + k] = pw @ per_payer / scale
    return draws


def interval(diff: Floats) -> tuple[float, float]:
    lo, hi = np.quantile(diff, [0.025, 0.975])
    return float(lo), float(hi)


def summary(u: Units, choice: Ints, cost: Floats, w: Floats) -> dict[str, Any]:
    per_seed = {
        int(s): value(u.take(u.seed == s), choice[u.seed == s], cost[u.seed == s], w[u.seed == s])
        for s in np.unique(u.seed)
    }
    return {
        "cost_per_month": value(u, choice, cost, w),
        "cost_per_month_by_seed": per_seed,
        "share_of_units_by_arm": [float((choice == a).mean()) for a in range(ARMS)],
        "share_of_scam_units_by_arm": [float((choice[u.scam] == a).mean()) for a in range(ARMS)],
        "genuine_give_up_rate": give_up_rate(u, choice, w),
    }
