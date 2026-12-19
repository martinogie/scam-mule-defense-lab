"""Phase 4 step 6: the cost-based policy, checked on small hand-made payments."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from models.policy import cost_policy as cp
from models.policy.costs import (
    ALLOW,
    BLOCK,
    CONFIRM,
    HOLD,
    WARN_A,
    WARN_B,
    WARN_C,
    Params,
    all_ranges,
    measured,
)
from models.refunds.regimes import UK_SPLIT, US_TODAY, VOLUNTARY

P = Params()


def pay(p: list[float], dollars: list[float], scam: list[bool], months: int = 1) -> cp.Payments:
    return cp.Payments(np.array(p), np.array(dollars), np.array(scam), months)


def test_a_payment_with_no_risk_is_allowed() -> None:
    act = cp.cost_policy(P, US_TODAY, pay([0.0], [500.0], [False]), "total")
    assert act.tolist() == [ALLOW]


def test_a_near_certain_large_scam_is_stopped_hard() -> None:
    act = cp.cost_policy(P, US_TODAY, pay([0.9], [50_000.0], [True]), "total")
    assert act[0] in (HOLD, BLOCK)


def test_expected_cost_matches_the_formula_by_hand() -> None:
    p = replace(P, scale_up=2.0)
    e = cp.expected_costs(p, US_TODAY, pay([0.01], [1_000.0], [False]), "total")[0]
    q = 0.02
    warn_c = q * (1 - p.stop_c) * (1_000 + p.case_handling) + (1 - q) * (
        p.warning_genuine + p.delay_genuine + p.give_up_c * p.gives_up
    )
    assert e[WARN_C] == pytest.approx(warn_c)
    assert e[ALLOW] == pytest.approx(q * (1_000 + p.case_handling))
    hold_stop = p.stop_hold * p.hold_share_prevented
    hold = q * (1 - hold_stop) * 1_120 + (1 - q) * p.held_genuine + p.hold_minutes / 60 * 45
    assert e[HOLD] == pytest.approx(hold)


def test_the_bank_alone_cares_less_when_it_refunds_little() -> None:
    # A $3,000 payment with a 0.2% chance of a report (0.4% of a scam). Everyone: a warning
    # beats allowing it ($11.3 vs $12.5). A bank paying 5% picks confirm-payee: its friction
    # falls on the customer, so to the bank it looks free ($0.92 vs $1.08 to allow).
    x = pay([0.002], [3_000.0], [False])
    assert cp.cost_policy(P, US_TODAY, x, "total")[0] in (WARN_A, WARN_B, WARN_C)
    assert cp.cost_policy(P, US_TODAY, x, "bank")[0] == CONFIRM
    assert cp.cost_policy(P, UK_SPLIT, x, "total")[0] == cp.cost_policy(P, US_TODAY, x, "total")[0]
    d = cp.disagreement(P, US_TODAY, x)
    assert d["payments_per_month"] == 1


def test_realised_costs_use_the_truth() -> None:
    x = pay([0.5, 0.5], [1_000.0, 1_000.0], [True, False])
    c = cp.realised_costs(P, VOLUNTARY, x)
    assert c["scam_lost"][0, ALLOW] == 1_000.0
    # A block prevents only the approved share of the loss (50%; the scammer often comes back).
    assert c["scam_lost"][0, BLOCK] == pytest.approx(1_000.0 * (1 - P.stop_block))
    assert c["bank"][0, ALLOW] == pytest.approx(500 + P.case_handling)
    assert c["customer"][0, ALLOW] == pytest.approx(500)
    assert c["customer"][1, WARN_C] == pytest.approx(P.warning_genuine + P.delay_genuine)
    assert c["bank"][1, WARN_C] == pytest.approx(P.give_up_c * P.gives_up)
    assert c["scam_lost"][1].sum() == 0


def test_evaluate_adds_up() -> None:
    x = pay([0.5, 0.1, 0.0], [1_000.0, 2_000.0, 50.0], [True, False, False], months=2)
    r = cp.evaluate(P, UK_SPLIT, x, np.array([WARN_A, HOLD, ALLOW]))
    assert r["total"] == pytest.approx(r["bank"] + r["receiving"] + r["customer"])
    assert r["scam_dollars"] == 500.0  # per month
    assert r["share_of_scam_dollars_stopped"] == pytest.approx(P.stop_a)
    assert r["actions_per_month"]["hold and call"] == 0.5
    assert r["genuine_interrupted_per_month"] == 0.5


def test_the_best_threshold_separates_risky_payments() -> None:
    rng = np.random.default_rng(0)
    n = 2_000
    scam = rng.random(n) < 0.05
    p = np.where(scam, rng.uniform(0.2, 0.9, n), rng.uniform(0.0, 0.01, n))
    tune = pay(p.tolist(), [5_000.0] * n, scam.tolist())
    rule = cp.best_threshold(P, US_TODAY, tune, "total")
    assert rule.action != ALLOW
    assert 0.01 <= rule.cutoff <= 0.25  # at the lowest scam's probability
    acted = rule.apply(tune) != ALLOW
    assert acted[scam].mean() > 0.95
    assert acted[~scam].mean() < 0.01


def test_with_no_scams_the_best_threshold_allows_everything() -> None:
    tune = pay([0.1, 0.2], [100.0, 100.0], [False, False])
    rule = cp.best_threshold(P, US_TODAY, tune, "total")
    assert rule.action == ALLOW
    assert (rule.apply(tune) == ALLOW).all()


def test_todays_policy_follows_the_bands() -> None:
    cut = {"very high": 0.005, "high": 0.001, "elevated": 0.0004}
    act = cp.todays_policy(pay([0.01, 0.002, 0.0005, 0.0001], [1.0] * 4, [False] * 4), cut)
    assert act.tolist() == [HOLD, WARN_A, WARN_A, ALLOW]


def test_the_measured_effects_come_from_the_experiment() -> None:
    params, ranges = measured()
    assert params.stop_a == pytest.approx(48 / 362)
    assert params.stop_b == pytest.approx(56 / 319)
    for name in ("stop_a", "stop_b", "stop_c", "give_up_a", "give_up_b", "give_up_c"):
        lo, hi = ranges[name]
        assert lo <= getattr(params, name) <= hi
    assert ranges["stop_b"][0] == pytest.approx(0.1377, abs=1e-4)  # the 95% interval is wider
    assert set(all_ranges(ranges)) == {
        k for k in Params.__dataclass_fields__ if k in all_ranges(ranges)
    }
    assert len(all_ranges(ranges)) == 20  # 18 + the block and hold shares (19 Dec 2026)


def test_the_whole_analysis_writes_a_report_and_a_chart(tmp_path: Path) -> None:
    rng = np.random.default_rng(1)

    def fake(n: int, months: int) -> cp.Payments:
        # Calibrated like the real model: the true scam chance is scale_up x p.
        p = rng.beta(0.3, 60, n)
        scam = rng.random(n) < np.minimum(1, 2.0 * p)
        return cp.Payments(p, rng.lognormal(6, 1.5, n), scam, months)

    tune, fresh = fake(4_000, 4), fake(6_000, 6)
    results = cp.analyse(tune, fresh)
    assert set(results["regimes"]) == {"US today", "voluntary refund", "UK-style 50/50"}
    us = results["regimes"]["US today"]
    # With calibrated probabilities the cost policy beats the best single threshold.
    assert us["cost policy (total)"]["total"] <= us["best threshold (total)"]["total"]
    totals = {r: v["cost policy (total)"]["total"] for r, v in results["regimes"].items()}
    assert len({round(t, 6) for t in totals.values()}) == 1  # who pays doesn't change the total
    assert len(results["tornado"]) == 20  # the block and hold shares are now in the tornado
    assert results["block_upper_end"]["stop_block"] == 1.0
    assert [t["test"] for t in results["stress_tests"]] == [
        "approved values",
        "warning B works no better than A",
    ]
    out, chart = tmp_path / "r.md", tmp_path / "t.svg"
    from models.policy.policy_report import write_report

    write_report(results, out, chart)
    text = out.read_text(encoding="utf-8")
    assert "not statistically significant" in text
    assert "fresh simulated" in text
    assert "Upper end of the block range" in text
    svg = chart.read_text(encoding="utf-8")
    assert svg.startswith("<svg")
    assert "low end" in svg
    assert "high end" in svg


def test_scored_payments_are_cached(tmp_path: Path) -> None:
    cache = tmp_path / "c.npz"
    x = pay([0.1, 0.2], [10.0, 20.0], [True, False], months=3)
    np.savez(cache, p=x.p, dollars=x.dollars, scam=x.scam, months=x.months)
    y = cp.load_payments(tmp_path / "nowhere", range(1, 4), cache)
    assert y.months == 3
    assert y.dollars.tolist() == [10.0, 20.0]
    assert len(y.take(y.scam)) == 1
