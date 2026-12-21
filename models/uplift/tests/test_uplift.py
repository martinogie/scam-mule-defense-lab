"""Phase 4 step 7: uplift models, Qini curves and the targeted warning policy."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pytest

import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
from features.definitions import NAMES
from models.policy.costs import Params
from models.uplift import learners
from models.uplift import policy as pol
from models.uplift.data import INPUTS, Units, concat, load_units
from models.uplift.qini import bootstrap_qini, qini_coefficient, qini_curve, top_share_lift
from scamsim.config import load_config
from scamsim.engine import Simulation
from scamsim.live_bank import LiveBank, PolicySettings
from scamsim.slim_output import SlimSink

P = Params()


def fake_units(n: int = 3_000, seeds: tuple[int, ...] = (1, 2, 3), rng_seed: int = 0) -> Units:
    """Scam units where C works much better than A only when input 0 is high; plus genuine
    units whose give-up chance rises under C."""
    rng = np.random.default_rng(rng_seed)
    k = len(INPUTS)
    x = rng.normal(size=(n, k))
    x[:, INPUTS.index("score")] = rng.uniform(0.0, 0.5, n)
    arm = rng.integers(0, 3, n)
    scam = rng.random(n) < 0.5
    high = x[:, 0] > 0
    stop = np.select([arm == 0, arm == 1, arm == 2], [0.1, 0.15, np.where(high, 0.6, 0.1)])
    give = np.select([arm == 0, arm == 1, arm == 2], [0.03, 0.04, 0.08])
    y = np.where(scam, rng.random(n) < stop, rng.random(n) < give)
    return Units(
        seed=np.array(seeds, np.int64)[np.arange(n) % len(seeds)],
        x=x,
        arm=arm.astype(np.int64),
        y=y,
        scam=scam,
        amount=rng.uniform(100, 20_000, n),
        loss60=np.where(scam, rng.uniform(0, 30_000, n), 0.0),
        stratum=rng.integers(0, 4, n).astype(np.int64),
        payer=np.arange(n, dtype=np.int64) // 2,
        age_band=rng.integers(0, 7, n).astype(np.int64),
        case=np.where(scam, np.arange(n), -1).astype(np.int64),
        months=24,
    )


# --- Qini --------------------------------------------------------------------------------------


def test_qini_rewards_a_ranking_that_finds_the_responders() -> None:
    rng = np.random.default_rng(1)
    n = 4_000
    responder = rng.random(n) < 0.3
    treated = rng.random(n) < 0.5
    y = np.where(treated & responder, rng.random(n) < 0.8, rng.random(n) < 0.1)
    good = responder + rng.normal(0, 0.1, n)
    random = rng.random(n)
    assert qini_coefficient(good, y, treated) > 0.03
    assert abs(qini_coefficient(random, y, treated)) < 0.02
    share, gain = qini_curve(good, y, treated)
    assert share[0] == 0
    assert share[-1] == 1
    assert gain[0] == 0
    lo, hi = bootstrap_qini(good, y, treated, reps=200)
    assert 0 < lo < hi
    assert top_share_lift(good, y, treated, 0.25) > 0.5


def test_qini_handles_edge_cases() -> None:
    empty = np.array([], np.float64)
    share, gain = qini_curve(empty, empty.astype(bool), empty.astype(bool))
    assert share.tolist() == [0.0]
    assert gain.tolist() == [0.0]
    all_treated = np.ones(4, bool)
    assert np.isnan(top_share_lift(np.arange(4.0), all_treated, all_treated, 0.5))


# --- the policy and its scoring ----------------------------------------------------------------


def test_expected_costs_follow_the_formula() -> None:
    stop = np.array([[0.1, 0.2, 0.5]])
    give = np.array([[0.03, 0.04, 0.08]])
    e = pol.expected_costs(P, np.array([0.1]), np.array([1_000.0]), stop, give)[0]
    q = min(1.0, P.scale_up * 0.1)
    loss = 1_000 + P.case_handling
    c = q * 0.5 * loss + (1 - q) * (P.warning_genuine + P.delay_genuine + 0.08 * P.gives_up)
    assert e[2] == pytest.approx(c)


def test_the_cost_rule_uses_c_only_where_the_risk_is_worth_it() -> None:
    u = fake_units(n=2)
    u.x[:, INPUTS.index("score")] = [0.4, 0.0001]
    u.amount[:] = [20_000.0, 50.0]
    stop = np.tile([0.1, 0.15, 0.4], (2, 1))
    give = np.tile([0.03, 0.04, 0.08], (2, 1))
    assert pol.choose(P, u, stop, give).tolist() == [2, 0]


def test_realised_costs_and_weights() -> None:
    u = fake_units(n=600)
    cost = pol.realised_cost(P, u)
    scam_not_stopped = u.scam & ~u.y
    assert np.allclose(cost[scam_not_stopped], u.amount[scam_not_stopped] + P.case_handling)
    assert (cost[u.scam & u.y] == 0).all()
    genuine_c_gave_up = ~u.scam & u.y & (u.arm == 2)
    expected = P.warning_genuine + P.delay_genuine + P.gives_up
    assert np.allclose(cost[genuine_c_gave_up], expected)
    loss = pol.realised_cost(P, u, use_loss60=True)
    assert np.allclose(loss[u.scam & u.y], u.loss60[u.scam & u.y])
    w = pol.weights(u)
    assert (w >= 1).all()
    # Every policy that always picks one arm is scored on that arm's units, re-weighted: the
    # three weighted counts each add up to all units.
    for a in range(3):
        assert ((u.arm == a) * w).sum() == pytest.approx(len(u))


def test_bootstrap_intervals_cover_the_estimate() -> None:
    u = fake_units()
    cost = pol.realised_cost(P, u)
    w = pol.weights(u)
    picks = {"all A": np.zeros(len(u), np.int64), "all C": np.full(len(u), 2, np.int64)}
    draws = pol.bootstrap_draws(u, picks, cost, w, reps=300)
    for j, name in enumerate(picks):
        lo, hi = pol.interval(draws[:, j])
        assert lo < pol.value(u, picks[name], cost, w) < hi
    assert pol.give_up_rate(u, picks["all C"], w) > pol.give_up_rate(u, picks["all A"], w)


# --- models and the whole analysis ------------------------------------------------------------


def test_the_models_find_where_c_works(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(learners, "TREES", 60)
    u = fake_units(n=6_000)
    s = u.scam
    two = learners.PerArm(seed=1).fit(u.x[s], u.arm[s], u.y[s])
    p = two.predict(u.x[s])
    high = u.x[s][:, 0] > 0
    assert (p[high, 2] - p[high, 0]).mean() > (p[~high, 2] - p[~high, 0]).mean() + 0.2
    forest = learners.Forest(seed=1).fit(u.x[s], u.arm[s], u.y[s])
    tau = forest.predict(u.x[s])
    assert tau.shape == (int(s.sum()), 2)
    assert tau[high, 1].mean() > tau[~high, 1].mean() + 0.2


def test_the_whole_analysis_and_report(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from models.uplift import uplift
    from models.uplift.report import write_report

    monkeypatch.setattr(learners, "TREES", 60)
    monkeypatch.setattr(pol, "BOOT_CHUNK", 50)
    u = fake_units(n=6_000)
    results, pred = uplift.analyse(u)
    q = results["qini"]["C over A"]
    assert q["two-model"]["qini"] > 0
    assert q["causal forest"]["qini"] > 0
    assert len(q["two-model"]["curve"]) == uplift.CURVE_POINTS
    pols = results["policies"]["payment amount"]
    assert set(pols) == set(uplift.POLICIES)
    # Targeting C where it works beats giving everyone B.
    assert pols["two-model"]["cost_per_month"] < pols["all B"]["cost_per_month"]
    assert set(results["guardrails"]) == set(uplift.POLICIES)
    uplift.save_predictions(u, pred, tmp_path / "p.npz")
    saved = np.load(tmp_path / "p.npz")
    assert len(saved["case"]) == int(u.scam.sum())
    out, chart = tmp_path / "r.md", tmp_path / "q.svg"
    write_report(results, out, chart)
    text = out.read_text(encoding="utf-8")
    assert "calibrated simulation" in text
    assert "not statistically significant" in text
    assert chart.read_text(encoding="utf-8").startswith("<svg")


def test_runs_of_different_lengths_are_refused() -> None:
    a, b = fake_units(n=10), fake_units(n=10)
    b.months = 12
    with pytest.raises(ValueError, match="different lengths"):
        concat([a, b])
    assert len(concat([a, a])) == 20


# --- loading a real (small) run ----------------------------------------------------------------


class NewPayeeRule:
    def score(self, x: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
        new = x[:, NAMES.index("payee_new_24h")] == 1
        dollars = np.exp(x[:, NAMES.index("log_amount")])
        return np.where(new & (dollars >= 500), 0.05, 0.0)


@pytest.fixture(scope="module")
def run_folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    config = replace(load_config("dev"), customers=20_000, businesses=1_000, months=5)
    settings = PolicySettings(0.01, 0.04, 1.0, experiment_from_day=31)
    sim = Simulation(config, bank_factory=LiveBank.factory(NewPayeeRule(), settings))
    folder = tmp_path_factory.mktemp("uplift") / "run"
    sim.run(SlimSink(sim, folder))
    return folder


def test_units_load_from_a_slim_output(run_folder: Path) -> None:
    u = load_units(run_folder)
    assert u.months == 2  # 5 months: 1 warm-up, 2 experiment, 2 follow-up
    assert u.scam.any()
    assert (~u.scam).any()
    assert u.x.shape == (len(u), len(INPUTS))
    assert set(np.unique(u.arm).tolist()) <= {0, 1, 2}
    assert (u.case[u.scam] >= 0).all()
    assert (u.case[~u.scam] == -1).all()
    # The fast age-band lookup agrees with the plain one (the run's accounts table).
    from models.policy.experiment import Run

    ages = Run.load(run_folder).age_band
    assert u.age_band.tolist() == [ages.get(a, -1) for a in u.payer.tolist()]
    assert (u.age_band >= 0).any()
    assert (u.loss60[~u.scam] == 0).all()
