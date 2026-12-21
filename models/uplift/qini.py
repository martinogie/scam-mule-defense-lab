"""Qini curves: does ranking by predicted uplift find the cases where a warning works best?

Rank the cases by predicted uplift of one arm (treated) over another (control), most first.
At each point down the list the curve is

    extra stops = stops among treated so far - stops among control so far x (treated / control)

as a share of all the cases in the comparison. Random ranking gives a straight line from 0 to
the overall extra stops; a useful model bows above it. The Qini coefficient is the average
height of the curve above that line (0 = no better than random).
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt

Floats = npt.NDArray[np.float64]
Bools = npt.NDArray[np.bool_]


def qini_curve(score: Floats, y: Bools, treated: Bools) -> tuple[Floats, Floats]:
    """(share of cases targeted, extra stops as a share of all cases), both from 0 to 1."""
    n = len(score)
    if n == 0:
        return np.zeros(1), np.zeros(1)
    order = np.argsort(-score, kind="stable")
    t = treated[order].astype(np.float64)
    c = 1 - t
    yy = y[order].astype(np.float64)
    yt, yc = np.cumsum(yy * t), np.cumsum(yy * c)
    nt, nc = np.cumsum(t), np.cumsum(c)
    ratio = np.divide(nt, nc, out=np.zeros(n), where=nc > 0)
    gain = (yt - yc * ratio) / n
    return np.concatenate([[0.0], np.arange(1, n + 1) / n]), np.concatenate([[0.0], gain])


def qini_coefficient(score: Floats, y: Bools, treated: Bools) -> float:
    share, gain = qini_curve(score, y, treated)
    return float(np.mean(gain - share * gain[-1]))


def bootstrap_qini(
    score: Floats, y: Bools, treated: Bools, reps: int = 2_000, seed: int = 20261219
) -> tuple[float, float]:
    """95% interval of the Qini coefficient, resampling cases."""
    rng = np.random.default_rng(seed)
    n = len(score)
    values = np.empty(reps)
    for r in range(reps):
        i = rng.integers(0, n, n)
        values[r] = qini_coefficient(score[i], y[i], treated[i])
    lo, hi = np.quantile(values, [0.025, 0.975])
    return float(lo), float(hi)


def top_share_lift(score: Floats, y: Bools, treated: Bools, share: float) -> float:
    """Measured lift (treated stop rate - control stop rate) among the top `share` by score."""
    k = max(1, round(len(score) * share))
    top = np.argsort(-score, kind="stable")[:k]
    t, yy = treated[top], y[top]
    if t.all() or not t.any():
        return float("nan")
    return float(yy[t].mean() - yy[~t].mean())
