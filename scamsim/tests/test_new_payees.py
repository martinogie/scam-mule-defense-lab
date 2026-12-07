"""Phase 2 correction (7 Dec 2026): genuine new payees, scam rails by size, uneven escalation."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np

from scamsim.behaviour import NEW_PAYEE_PURPOSES, NEW_PAYEE_RAILS, new_payee_rails
from scamsim.calibrate import NewPayeeSink
from scamsim.config import load_config
from scamsim.engine import Simulation
from scamsim.events import Rail
from scamsim.population import PEOPLE_ELSEWHERE_PER_CUSTOMER, outside_counts
from scamsim.scam_plan import size_fit, uneven_amounts
from scamsim.world import AccountKind

FAST = [Rail.WIRE, Rail.P2P, Rail.RTP, Rail.FEDNOW]


def test_people_elsewhere_are_mostly_each_customers_own() -> None:
    assert outside_counts(210_000, 10_000)[AccountKind.PERSON_ELSEWHERE] == (
        210_000 * PEOPLE_ELSEWHERE_PER_CUSTOMER
    )
    assert PEOPLE_ELSEWHERE_PER_CUSTOMER >= 2


def test_new_payee_settings_aim_at_the_approved_fast_share() -> None:
    """Settings check (large sample): personal first payments of $2,000+ by wire or instant land
    near the approved 30% (15-50%), and small ones go mostly by P2P."""
    rng = np.random.default_rng(0)
    share = np.array([p[1] for p in NEW_PAYEE_PURPOSES])
    purpose = rng.choice(len(share), size=400_000, p=share / share.sum())
    median = np.array([p[3] for p in NEW_PAYEE_PURPOSES])[purpose]
    spread = np.array([p[4] for p in NEW_PAYEE_PURPOSES])[purpose]
    cents = median * rng.lognormal(0, spread)
    rail = new_payee_rails(cents, rng)
    big = cents >= 200_000
    fast = np.isin(rail, FAST)
    assert 0.20 <= fast[big].mean() <= 0.40
    assert (rail[cents < 50_000] == Rail.P2P).mean() > 0.7
    assert (rail[cents < 50_000] == Rail.WIRE).mean() == 0  # nobody wires $50 to a friend
    for _, shares in NEW_PAYEE_RAILS:
        assert len(shares) == 6


def test_scam_wires_are_for_larger_sums() -> None:
    assert size_fit(Rail.WIRE, 30_000) < 0.1
    assert size_fit(Rail.WIRE, 500_000) == 1.0
    assert size_fit(Rail.P2P, 1_000_000) < size_fit(Rail.P2P, 10_000)
    assert size_fit(Rail.RTP, 123) == 1.0


def test_escalation_keeps_the_total_and_is_not_neat() -> None:
    rng = np.random.default_rng(1)
    up = repeat = drop = 0
    for _ in range(2_000):
        total = int(rng.integers(50_000, 50_000_000))
        amounts = uneven_amounts(total, 8, 1.7, True, rng)
        assert sum(amounts) == total
        assert len(amounts) == 8
        assert amounts[0] <= 50_000  # the test payment
        rest = np.array(amounts[1:])
        d = np.diff(rest)
        up += int((d > 0).sum())
        repeat += int((d == 0).sum())
        drop += int((d < 0).sum())
    n = up + repeat + drop
    assert up / n > 0.5  # still escalating on the whole
    assert 0.1 < repeat / n < 0.35
    assert 0.1 < drop / n < 0.4
    assert uneven_amounts(5_000, 1, 1.5, True, rng) == [5_000]
    assert sum(uneven_amounts(300, 3, 1.0, False, rng)) == 300  # tiny totals still add up


def test_no_payment_is_ever_zero() -> None:
    """Regression (20-seed run, seed 20261137): long, steep cases once gave a $0 test payment."""
    rng = np.random.default_rng(5)
    for _ in range(50_000):
        total = int(np.exp(rng.uniform(np.log(1_000), np.log(5e7))))  # losses start at $10
        n = int(rng.integers(1, 25))
        growth, test = float(rng.uniform(1.0, 2.5)), bool(rng.random() < 0.5)
        amounts = uneven_amounts(total, n, growth, test, rng)
        assert min(amounts) > 0
        assert sum(amounts) == total
        assert len(amounts) == n


def test_the_new_payee_figures_from_a_dev_run() -> None:
    """Structure only (a short dev run, not the approved values): both figures are measured."""
    import scamsim.agents  # noqa: F401 - registers the built-in plug-ins

    config = replace(load_config("dev"), months=1)
    sim = Simulation(config)
    sink = NewPayeeSink(sim, warm_up=10)
    sim.run(sink)
    f = sink.figures()
    assert sink.elsewhere > 50
    assert 0.0 < f["genuine_first_payee_elsewhere_low_fan_in_share"] <= 1.0
    assert sink.big > 0
    assert 0.0 <= f["genuine_first_payment_2k_fast_share"] <= 1.0
    assert len(sink.pairs) == len(np.unique(sink.pairs))


def test_the_correction_checks_report(tmp_path: Path) -> None:
    """Structure only: a small run gives every section of the correction-checks review."""
    from scamsim.correction_checks import main

    out = tmp_path / "checks.md"
    assert main(["--size", "dev", "--months", "3", "--out", str(out), "--on-pc"]) == 0
    text = out.read_text("utf-8")
    for heading in ("Victims vs non-victims", "Escalation within a case", "Scam rails by size"):
        assert heading in text
    assert "| payments (all) |" in text
