"""The Phase 4 warning experiment's analysis, exactly as the plan says (Phase 4 step 5).

    uv run python -m models.policy.experiment --runs <main run> <replicate> <replicate>

The plan is docs/experiments/phase4_warning_experiment_plan.md (final, 17 Dec 2026). This module
reads only a run's slim output (scamsim/slim_output.py): the bank's decisions and reports, plus
the simulation's records of which payments were scams. It never reads the hidden warning effects
(scamsim/tests/test_truth.py checks); the comparison with them is a separate, later step
(scamsim/experiment_truth.py).

Window: month 1 is warm-up; the experiment months are months 2 to (months - 2); the last two
months are follow-up only. A scam case is in the analysis if its first warned payment during the
experiment months is in the window.

Statistics, all from the plan:
- per-arm stop rates with Wilson 95% intervals;
- B-A and C-A differences with Newcombe 95% intervals, two-sided z-tests, Holm across the two;
- a Mantel-Haenszel risk difference over the 6 strata (band x predicted group) as a check;
- dollars lost in 60 days after the first warning: difference in means, 95% bootstrap interval
  (10,000 resamples, fixed seed);
- subgroups with Benjamini-Hochberg corrections;
- guardrail flags: genuine give-ups more than 1 point above arm A overall, or 2 points in any age
  band (point estimate; the one-sided 97.5% upper bound is shown beside it).
All figures come from the calibrated simulation.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from statistics import NormalDist
from typing import Any

import numpy as np
import numpy.typing as npt
import pyarrow.parquet as pq

from models.policy.power import power_at
from scamsim.bank import FINAL_RAILS, Action
from scamsim.config import add_months
from scamsim.scam_groups import GROUP_OF_TYPE, GROUPS
from scamsim.scams import TYPES

Z95 = NormalDist().inv_cdf(0.975)
DAY = 86_400
WINDOW_DAYS = 60
ARMS = "ABC"
STOPPED = ("stopped: realised it was a scam", "stopped, but talked round: tries again later")
ENDED = "stopped: realised it was a scam"
GENUINE = ("customers", "businesses")
AGE_BANDS = ("18-29", "30-39", "40-49", "50-59", "60-69", "70-79", "80+")
OVERALL_FLAG, BAND_FLAG = 0.01, 0.02
BOOTSTRAP = 10_000


# --- statistics ---------------------------------------------------------------------------------


def wilson(k: float, n: float, z: float = Z95) -> tuple[float, float]:
    """Wilson score interval for k successes out of n."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (centre - half, centre + half)


def newcombe(k1: float, n1: float, k0: float, n0: float, z: float = Z95) -> tuple[float, ...]:
    """Difference p1 - p0 with Newcombe's hybrid score interval (method 10)."""
    p1, p0 = k1 / n1, k0 / n0
    l1, u1 = wilson(k1, n1, z)
    l0, u0 = wilson(k0, n0, z)
    d = p1 - p0
    lo = d - math.sqrt((p1 - l1) ** 2 + (u0 - p0) ** 2)
    hi = d + math.sqrt((u1 - p1) ** 2 + (p0 - l0) ** 2)
    return (d, lo, hi)


def z_test(k1: float, n1: float, k0: float, n0: float) -> float:
    """Two-sided p-value of the pooled two-proportion z-test."""
    p = (k1 + k0) / (n1 + n0)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n0))
    if se == 0:
        return 1.0
    return 2 * (1 - NormalDist().cdf(abs(k1 / n1 - k0 / n0) / se))


def holm(p: list[float]) -> list[float]:
    """Holm-adjusted p-values (family-wise error control)."""
    order = sorted(range(len(p)), key=lambda i: p[i])
    out, running = [0.0] * len(p), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(p) - rank) * p[i]))
        out[i] = running
    return out


def benjamini_hochberg(p: list[float]) -> list[float]:
    """Benjamini-Hochberg adjusted p-values (q-values)."""
    m = len(p)
    order = sorted(range(m), key=lambda i: p[i], reverse=True)
    out, running = [0.0] * m, 1.0
    for rank, i in enumerate(order):
        running = min(running, p[i] * m / (m - rank))
        out[i] = running
    return out


def mantel_haenszel_rd(
    k1: npt.ArrayLike, n1: npt.ArrayLike, k0: npt.ArrayLike, n0: npt.ArrayLike
) -> tuple[float, float, float]:
    """Mantel-Haenszel risk difference over strata, with the Sato variance (95% interval)."""
    a, b = np.asarray(k1, float), np.asarray(n1, float)
    c, d = np.asarray(k0, float), np.asarray(n0, float)
    use = (b > 0) & (d > 0)
    a, b, c, d = a[use], b[use], c[use], d[use]
    t = b + d
    w = b * d / t
    rd = float(np.sum(w * (a / b - c / d)) / np.sum(w))
    p_ = (b * b * c - d * d * a + b * d * (d - b) / 2) / t**2
    q_ = (a * (d - c) + c * (b - a)) / (2 * t)
    var = (rd * np.sum(p_) + np.sum(q_)) / np.sum(w) ** 2
    se = math.sqrt(max(float(var), 0.0))
    return (rd, rd - Z95 * se, rd + Z95 * se)


def bootstrap_diff(
    x1: npt.ArrayLike, x0: npt.ArrayLike, reps: int = BOOTSTRAP, seed: int = 0
) -> tuple[float, float, float]:
    """Difference in means mean(x1) - mean(x0) with a 95% percentile bootstrap interval."""
    a, b = np.asarray(x1, float), np.asarray(x0, float)
    rng = np.random.default_rng(seed)
    da = a[rng.integers(0, len(a), (reps, len(a)))].mean(axis=1)
    db = b[rng.integers(0, len(b), (reps, len(b)))].mean(axis=1)
    lo, hi = np.percentile(da - db, [2.5, 97.5])
    return (float(a.mean() - b.mean()), float(lo), float(hi))


# --- the run's tables ---------------------------------------------------------------------------


def _read(folder: Path, name: str) -> dict[str, np.ndarray]:
    single = folder / f"{name}.parquet"
    path = single if single.exists() else folder / name
    if not path.exists():
        return {}
    return {k: np.asarray(v) for k, v in pq.read_table(path).to_pydict().items()}


@dataclass
class Run:
    folder: Path
    start_ts: int  # first second of the experiment months
    end_ts: int  # first second after them (follow-up starts)
    decisions: dict[str, np.ndarray]
    sources: np.ndarray
    outcomes: dict[str, np.ndarray]
    cases: dict[str, np.ndarray]
    payments: dict[str, np.ndarray]
    reports: dict[str, np.ndarray]
    age_band: dict[int, int]

    @staticmethod
    def load(folder: Path) -> Run:
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        cfg = manifest["config"]
        start = date.fromisoformat(cfg["start_date"])
        months = int(cfg["months"])
        exp_start = (add_months(start, 1) - start).days * DAY
        exp_end = (add_months(start, months - 2) - start).days * DAY
        decisions = _read(folder, "bank/decisions")
        order = np.argsort(decisions["decision"])
        decisions = {k: v[order] for k, v in decisions.items()}
        sources = _read(folder, "truth/decision_sources")
        src = np.asarray(sources["source"])[np.argsort(sources["decision"])]
        accounts = _read(folder, "bank/accounts")
        return Run(
            folder=folder,
            start_ts=exp_start,
            end_ts=exp_end,
            decisions=decisions,
            sources=src,
            outcomes=_read(folder, "truth/scam_outcomes"),
            cases=_read(folder, "truth/scam_cases"),
            payments=_read(folder, "truth/scam_payments"),
            reports=_read(folder, "bank/reports"),
            age_band=dict(
                zip(accounts["account"].tolist(), accounts["age_band"].tolist(), strict=True)
            ),
        )


@dataclass
class Cases:
    """One row per scam case first warned during the experiment months."""

    case: np.ndarray
    arm: np.ndarray
    stopped: np.ndarray
    ended: np.ndarray
    loss: np.ndarray  # dollars lost in the 60 days from the first warning
    group: np.ndarray  # the bank's predicted scam group
    band: np.ndarray  # risk band
    true_type: np.ndarray
    true_group: np.ndarray
    reported_type: np.ndarray  # -1 when the victim filed no scam report
    row: np.ndarray  # index of the first warning in run.decisions (-1 if not found); step 7


def warned_cases(run: Run) -> Cases:
    o = run.outcomes
    d = run.decisions
    victim = dict(zip(run.cases["case"].tolist(), run.cases["victim"].tolist(), strict=True))
    true_type = dict(zip(run.cases["case"].tolist(), run.cases["scam_type"].tolist(), strict=True))
    # The bank's decision for each scam payment: (payer, time) -> (band, group).
    scam_rows = np.flatnonzero((run.sources == "scammers") & (d["action"] == Action.WARN))
    decided = {
        (int(d["account"][i]), int(d["ts"][i])): (int(d["band"][i]), int(d["group"][i]), int(i))
        for i in scam_rows
    }
    first: dict[int, int] = {}
    order = np.argsort(o["ts"], kind="stable")
    for j in order.tolist():
        ts = int(o["ts"][j])
        if o["action"][j] != Action.WARN or not run.start_ts <= ts < run.end_ts:
            continue
        first.setdefault(int(o["case"][j]), j)
    pay_by_victim: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for ts, payer, cents in zip(
        run.payments["ts"].tolist(),
        run.payments["payer"].tolist(),
        run.payments["amount_cents"].tolist(),
        strict=True,
    ):
        pay_by_victim[int(payer)].append((int(ts), int(cents)))
    reported: dict[int, int] = {}
    r = run.reports
    if r:
        scam_reports = r["claim"] == 1
        for payer, rtype in zip(
            r["payer"][scam_reports].tolist(),
            r["reported_type"][scam_reports].tolist(),
            strict=True,
        ):
            reported.setdefault(int(payer), int(rtype))
    rows: dict[str, list[Any]] = defaultdict(list)
    for k, j in sorted(first.items()):
        ts, v = int(o["ts"][j]), int(victim[k])
        band, group, row = decided.get((v, ts), (-1, -1, -1))
        loss = sum(c for t, c in pay_by_victim.get(v, []) if ts <= t < ts + WINDOW_DAYS * DAY)
        rows["case"].append(k)
        rows["arm"].append(int(o["arm"][j]))
        rows["stopped"].append(str(o["outcome"][j]) in STOPPED)
        rows["ended"].append(str(o["outcome"][j]) == ENDED)
        rows["loss"].append(loss / 100)
        rows["group"].append(group)
        rows["band"].append(band)
        rows["true_type"].append(true_type[k])
        rows["true_group"].append(GROUP_OF_TYPE.get(str(true_type[k]), -1))
        rows["reported_type"].append(reported.get(v, -1))
        rows["row"].append(row)
    return Cases(**{k: np.asarray(rows[k]) for k in Cases.__dataclass_fields__})


# --- the analysis -------------------------------------------------------------------------------


def compare(cases: Cases, mask: npt.NDArray[np.bool_] | None = None) -> dict[str, Any]:
    """Stop rates per arm and the B-A, C-A, C-B differences (Newcombe interval, z-test)."""
    m = np.ones(len(cases.arm), bool) if mask is None else mask
    k = [int((cases.stopped & m & (cases.arm == a)).sum()) for a in range(3)]
    n = [int((m & (cases.arm == a)).sum()) for a in range(3)]
    out: dict[str, Any] = {"n": n, "stopped": k}
    out["rate"] = [k[a] / n[a] if n[a] else float("nan") for a in range(3)]
    out["rate_ci"] = [wilson(k[a], n[a]) for a in range(3)]
    for name, (x, y) in (("B-A", (1, 0)), ("C-A", (2, 0)), ("C-B", (2, 1))):
        if n[x] and n[y]:
            out[name] = newcombe(k[x], n[x], k[y], n[y])
            out[f"p {name}"] = z_test(k[x], n[x], k[y], n[y])
    return out


def strata_check(cases: Cases) -> dict[str, tuple[float, float, float]]:
    out = {}
    strata = sorted({(int(b), int(g)) for b, g in zip(cases.band, cases.group, strict=True)})
    for name, x in (("B-A", 1), ("C-A", 2)):
        cols: list[list[int]] = [[], [], [], []]
        for b, g in strata:
            s = (cases.band == b) & (cases.group == g)
            cols[0].append(int((s & (cases.arm == x) & cases.stopped).sum()))
            cols[1].append(int((s & (cases.arm == x)).sum()))
            cols[2].append(int((s & (cases.arm == 0) & cases.stopped).sum()))
            cols[3].append(int((s & (cases.arm == 0)).sum()))
        if sum(cols[1]) and sum(cols[3]):
            out[name] = mantel_haenszel_rd(*cols)
    return out


def subgroups(cases: Cases, labels: np.ndarray, names: dict[Any, str]) -> list[dict[str, Any]]:
    rows = []
    for key, name in names.items():
        c = compare(cases, labels == key)
        for contrast in ("B-A", "C-A"):
            if contrast in c:
                rows.append({"subgroup": name, "contrast": contrast, **c, "p": c[f"p {contrast}"]})
    q = benjamini_hochberg([r["p"] for r in rows]) if rows else []
    for r, qv in zip(rows, q, strict=True):
        r["q"] = qv
    return rows


def guardrails(run: Run) -> dict[str, Any]:
    d = run.decisions
    rows = np.flatnonzero(
        np.isin(run.sources, GENUINE)
        & (d["action"] == Action.WARN)
        & (d["ts"] >= run.start_ts)
        & (d["ts"] < run.end_ts)
    )
    arm = d["arm"][rows]
    gave_up = ~d["went_ahead"][rows].astype(bool)
    band = np.array([run.age_band.get(int(a), -1) for a in d["account"][rows].tolist()])
    one_sided = NormalDist().inv_cdf(0.975)

    def check(m: npt.NDArray[np.bool_], limit: float) -> dict[str, Any]:
        k = [int((gave_up & m & (arm == a)).sum()) for a in range(3)]
        n = [int((m & (arm == a)).sum()) for a in range(3)]
        res: dict[str, Any] = {"n": n, "gave_up": k}
        res["rate"] = [k[a] / n[a] if n[a] else float("nan") for a in range(3)]
        for name, x in (("B-A", 1), ("C-A", 2)):
            if n[x] and n[0]:
                diff, _, upper = newcombe(k[x], n[x], k[0], n[0], one_sided)
                res[name] = {"diff": diff, "upper_97_5": upper, "flag": diff > limit}
        return res

    out: dict[str, Any] = {"overall": check(np.ones(len(rows), bool), OVERALL_FLAG)}
    out["by_age"] = {AGE_BANDS[b]: check(band == b, BAND_FLAG) for b in range(len(AGE_BANDS))}
    out["delayed_genuine_payments_arm_C"] = int((arm == 2).sum())
    return out


def bank_visible(run: Run) -> dict[str, Any]:
    d = run.decisions
    rows = np.flatnonzero(
        (d["action"] == Action.WARN) & (d["ts"] >= run.start_ts) & (d["ts"] < run.end_ts)
    )
    arm, went = d["arm"][rows], d["went_ahead"][rows].astype(bool)
    out: dict[str, Any] = {
        "warned_payments_not_going_ahead": [
            float((~went[arm == a]).mean()) if (arm == a).any() else float("nan") for a in range(3)
        ]
    }
    first: dict[int, tuple[int, int]] = {}
    for i in rows.tolist():
        first.setdefault(int(d["account"][i]), (int(d["ts"][i]), int(d["arm"][i])))
    reported: dict[int, list[tuple[int, int]]] = defaultdict(list)
    r = run.reports
    if r:
        for payer, ts, cents, claim in zip(
            r["payer"].tolist(),
            r["report_ts"].tolist(),
            r["amount_cents"].tolist(),
            r["claim"].tolist(),
            strict=True,
        ):
            if claim == 1:
                reported[int(payer)].append((int(ts), int(cents)))
    per_arm: list[list[float]] = [[], [], []]
    for customer, (t0, a) in first.items():
        dollars = sum(c for t, c in reported.get(customer, []) if t0 <= t < t0 + WINDOW_DAYS * DAY)
        per_arm[a].append(dollars / 100)
    out["reported_scam_dollars_per_warned_customer"] = [
        float(np.mean(x)) if x else float("nan") for x in per_arm
    ]
    out["warned_customers"] = [len(x) for x in per_arm]
    return out


def naive(run: Run, cases: Cases) -> dict[str, Any]:
    """What a bank without an experiment might claim (not randomised, so biased)."""
    d = run.decisions
    victim = dict(zip(run.cases["case"].tolist(), run.cases["victim"].tolist(), strict=True))
    decided_victims = {
        int(a)
        for a, s in zip(d["account"].tolist(), run.sources.tolist(), strict=True)
        if s == "scammers"
    }
    unwarned_loss: list[float] = []
    by_victim: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for ts, payer, cents, rail in zip(
        run.payments["ts"].tolist(),
        run.payments["payer"].tolist(),
        run.payments["amount_cents"].tolist(),
        run.payments["rail"].tolist(),
        strict=True,
    ):
        if rail in FINAL_RAILS:  # the plan: unwarned scam payments the bank could have warned
            by_victim[int(payer)].append((int(ts), int(cents)))
    for v in victim.values():
        if int(v) in decided_victims:
            continue
        pays = sorted(p for p in by_victim.get(int(v), []) if run.start_ts <= p[0] < run.end_ts)
        if pays:
            t0 = pays[0][0]
            unwarned_loss.append(sum(c for t, c in pays if t < t0 + WINDOW_DAYS * DAY) / 100)
    warned_a = cases.loss[cases.arm == 0]
    return {
        "loss_per_case_warned_arm_A": float(warned_a.mean()) if len(warned_a) else float("nan"),
        "loss_per_case_never_warned": float(np.mean(unwarned_loss)) if unwarned_loss else 0.0,
        "cases_never_warned": len(unwarned_loss),
        "naive_dollars_prevented_by_generic_warning": (
            (float(np.mean(unwarned_loss)) - float(warned_a.mean()))
            if unwarned_loss and len(warned_a)
            else float("nan")
        ),
    }


def analyse(folder: Path) -> dict[str, Any]:
    run = Run.load(folder)
    cases = warned_cases(run)
    main = compare(cases)
    have = [n for n in ("B-A", "C-A") if f"p {n}" in main]
    main["holm"] = dict(zip(have, holm([main[f"p {n}"] for n in have]), strict=True))
    ended = compare(Cases(**{**cases.__dict__, "stopped": cases.ended}))
    loss = {
        name: bootstrap_diff(cases.loss[cases.arm == x], cases.loss[cases.arm == y], seed=x)
        for name, (x, y) in (("B-A", (1, 0)), ("C-A", (2, 0)), ("C-B", (2, 1)))
        if (cases.arm == x).any() and (cases.arm == y).any()
    }
    return {
        "run": folder.as_posix(),
        "cases": len(cases.case),
        "cases_without_band": int((cases.band == -1).sum()),  # should be 0 (join check)
        "main": main,
        "strata_check": strata_check(cases),
        "case_ended": ended,
        "mean_loss_per_case": [
            float(cases.loss[cases.arm == a].mean()) if (cases.arm == a).any() else float("nan")
            for a in range(3)
        ],
        "loss_difference": loss,
        "by_predicted_group": subgroups(cases, cases.group, dict(enumerate(GROUPS))),
        "by_true_type (simulator only)": subgroups(
            cases, cases.true_type, {t: str(t) for t in sorted(set(cases.true_type.tolist()))}
        ),
        "by_reported_type (descriptive)": {
            int(t): [int(((cases.reported_type == t) & (cases.arm == a)).sum()) for a in range(3)]
            for t in sorted(set(cases.reported_type.tolist()))
        },
        "guardrails": guardrails(run),
        "bank_visible": bank_visible(run),
        "naive": naive(run, cases),
    }


# --- the write-up -------------------------------------------------------------------------------


def _pct(x: float) -> str:
    return "n/a" if x != x else f"{100 * x:.1f}%"


def _pts(x: float) -> str:
    return "n/a" if x != x else f"{100 * x:+.1f}"


def _pts2(x: float) -> str:
    return "n/a" if x != x else f"{100 * x:+.2f}"


def _type_name(code: int) -> str:
    return "no scam report filed" if code < 0 else TYPES[code].id


def _ci(t: tuple[float, ...]) -> str:
    return f"{_pts(t[0])} ({_pts(t[1])} to {_pts(t[2])})"


def write_up(results: list[dict[str, Any]]) -> list[str]:
    main = results[0]
    m = main["main"]
    lines = [
        "# Phase 4 warning experiment: results",
        "",
        "All figures come from the **calibrated simulation** (synthetic data). The analysis",
        "follows docs/experiments/phase4_warning_experiment_plan.md exactly and was run once.",
        f"Main run: `{main['run']}`; replicates: "
        + ", ".join(f"`{r['run']}`" for r in results[1:])
        + ".",
        "",
        "## Main outcome: victims who stopped the first warned payment",
        "",
        f"{main['cases']} scam cases were first warned in the experiment months "
        f"({main['cases_without_band']} without a matched bank decision).",
        f"The plan needed 336 per arm; the smallest arm has {min(m['n'])}.",
        "At these sizes the planned test (18% -> 28%, Holm, 2.5% per comparison) has "
        + ", ".join(
            f"{_pct(power_at(min(m['n'][0], m['n'][a]), 0.18, 0.28, alpha=0.025))} power for {n}"
            for a, n in ((1, "B-A"), (2, "C-A"))
        )
        + " (planned: 80%).",
        "",
        "| Arm | Cases | Stopped | Stop rate (95% interval) |",
        "|---|---|---|---|",
    ]
    for a in range(3):
        lo, hi = m["rate_ci"][a]
        lines.append(
            f"| {ARMS[a]} | {m['n'][a]} | {m['stopped'][a]} | "
            f"{_pct(m['rate'][a])} ({_pct(lo)} to {_pct(hi)}) |"
        )
    lines += [
        "",
        "| Comparison | Difference, points (95% interval) | p | Holm p | Strata check (MH) |",
        "|---|---|---|---|---|",
    ]
    for name in ("B-A", "C-A"):
        if name not in m:
            lines.append(f"| {name} | n/a (an arm has no cases) | | | |")
            continue
        strata = main["strata_check"].get(name)
        lines.append(
            f"| {name} | {_ci(m[name])} | {m[f'p {name}']:.4f} | {m['holm'][name]:.4f} | "
            f"{_ci(strata) if strata else 'n/a'} |"
        )
    if "C-B" in m:
        lines.append(f"| C-B (secondary) | {_ci(m['C-B'])} | {m['p C-B']:.4f} | | |")
    if len(results) > 1:
        lines += ["", "**Across the three seeds (range, not pooled):**", ""]
        for name in ("B-A", "C-A", "C-B"):
            vals = [r["main"][name][0] for r in results if name in r["main"]]
            if vals:
                lines.append(f"- {name}: {_pts(min(vals))} to {_pts(max(vals))} points")
        rates = [[r["main"]["rate"][a] for r in results] for a in range(3)]
        for a in range(3):
            lines.append(
                f"- Arm {ARMS[a]} stop rate: {_pct(min(rates[a]))} to {_pct(max(rates[a]))}"
            )
    lines += [
        "",
        "## Secondary outcomes",
        "",
        "**Dollars lost in the 60 days after the first warning, per case:**",
        "",
    ]
    lines += [
        "| Arm | Mean loss per case |",
        "|---|---|",
        *(f"| {ARMS[a]} | ${main['mean_loss_per_case'][a]:,.0f} |" for a in range(3)),
        "",
        "| Comparison | Difference in mean loss (95% bootstrap interval) |",
        "|---|---|",
    ]
    for name, (d, lo, hi) in main["loss_difference"].items():
        lines.append(f"| {name} | ${d:,.0f} (${lo:,.0f} to ${hi:,.0f}) |")
    e = main["case_ended"]
    lines += [
        "",
        "**Case ended at the first warning:** "
        + ", ".join(f"{ARMS[a]} {_pct(e['rate'][a])}" for a in range(3))
        + "; "
        + ", ".join(f"{n} {_ci(e[n])}" for n in ("B-A", "C-A") if n in e)
        + " points.",
        "",
        "## Subgroups (Benjamini-Hochberg q-values)",
        "",
    ]
    for title, key in (
        ("By predicted scam group (main subgroup analysis, bank-visible)", "by_predicted_group"),
        (
            "By true scam type (simulator only: a real bank could not do this)",
            "by_true_type (simulator only)",
        ),
    ):
        lines += [
            f"**{title}**",
            "",
            "| Subgroup | Contrast | Cases A/B/C | Difference, points | q |",
            "|---|---|---|---|---|",
        ]
        for r in main[key]:
            lines.append(
                f"| {r['subgroup']} | {r['contrast']} | {'/'.join(map(str, r['n']))} | "
                f"{_ci(r[r['contrast']])} | {r['q']:.3f} |"
            )
        lines.append("")
    lines += [
        "**By the type the victim later reported (descriptive only; no tests).** Victims who stop",
        "and lose nothing never file a report, so this table leaves out many of the warnings that",
        "worked.",
        "",
        "| Reported type | Cases A/B/C |",
        "|---|---|",
        *(
            f"| {_type_name(t)} | {'/'.join(map(str, v))} |"
            for t, v in main["by_reported_type (descriptive)"].items()
        ),
        "",
        "## Guardrails: genuine customers who gave up after a warning",
        "",
        "Flags (plan, 17 Dec 2026): more than 1 point above arm A overall, or more than 2 points",
        "in any age band (measured difference; the one-sided 97.5% upper bound beside it).",
        "",
        "| Group | Warned A/B/C | Gave up A/B/C | B-A, pts (upper) | C-A, pts (upper) | Flag |",
        "|---|---|---|---|---|---|",
    ]
    g = main["guardrails"]
    for label, res in [("overall", g["overall"]), *g["by_age"].items()]:
        flags = [n for n in ("B-A", "C-A") if res.get(n, {}).get("flag")]
        cells = [
            f"{_pts2(res[n]['diff'])} ({_pts2(res[n]['upper_97_5'])})" if n in res else "n/a"
            for n in ("B-A", "C-A")
        ]
        lines.append(
            f"| {label} | {'/'.join(map(str, res['n']))} | "
            f"{' / '.join(_pct(x) for x in res['rate'])} | {cells[0]} | {cells[1]} | "
            f"{'FLAG ' + ', '.join(flags) if flags else 'none'} |"
        )
    bv, nv = main["bank_visible"], main["naive"]
    lines += [
        "",
        f"Arm C delayed {g['delayed_genuine_payments_arm_C']:,} genuine payments by 30 minutes.",
        "Complaints and calls are not simulated, so they are not measured (stated limitation).",
        "",
        "## What the bank itself could see",
        "",
        "- Warned payments that did not go ahead (genuine and scam mixed): "
        + ", ".join(
            f"{ARMS[a]} {_pct(x)}" for a, x in enumerate(bv["warned_payments_not_going_ahead"])
        ),
        "- Reported scam dollars within 60 days per warned customer: "
        + ", ".join(
            f"{ARMS[a]} ${x:,.2f}"
            for a, x in enumerate(bv["reported_scam_dollars_per_warned_customer"])
        ),
        "",
        "## The naive estimate (not randomised, so biased)",
        "",
        "Loss per case for arm A's warned cases against scam cases on the same rails (wire, P2P,",
        "RTP, FedNow) in the same months that the bank never warned, held or blocked.",
        "",
        f"- Loss per case, warned with arm A: ${nv['loss_per_case_warned_arm_A']:,.0f}",
        f"- Loss per case, never warned ({nv['cases_never_warned']} cases): "
        f"${nv['loss_per_case_never_warned']:,.0f}",
        "- Naive 'dollars prevented by the generic warning': "
        f"${nv['naive_dollars_prevented_by_generic_warning']:,.0f} per case",
        "",
        "The comparison with the hidden true effects is a separate section, added after these",
        "estimates were written (scamsim/experiment_truth.py).",
    ]
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runs", type=Path, nargs="+", required=True, help="main run first")
    parser.add_argument(
        "--out", type=Path, default=Path("docs/reviews/phase4_experiment_results.md")
    )
    parser.add_argument(
        "--estimates", type=Path, default=Path("docs/experiments/phase4_estimates.json")
    )
    args = parser.parse_args(argv)
    results = [analyse(f) for f in args.runs]
    args.out.write_text("\n".join(write_up(results)) + "\n", encoding="utf-8")
    args.estimates.write_text(json.dumps(results, indent=2, default=str) + "\n", encoding="utf-8")
    print(f"wrote {args.out} and {args.estimates}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
