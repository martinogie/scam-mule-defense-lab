"""Phase 4 step 5: the experiment analysis (statistics checked against published examples)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pytest

import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
from features.definitions import NAMES
from models.policy.experiment import (
    analyse,
    benjamini_hochberg,
    bootstrap_diff,
    holm,
    main,
    mantel_haenszel_rd,
    newcombe,
    wilson,
    write_up,
    z_test,
)
from scamsim.config import load_config
from scamsim.engine import Simulation
from scamsim.live_bank import LiveBank, PolicySettings
from scamsim.slim_output import SlimSink


def test_wilson_matches_the_published_example() -> None:
    # Newcombe (1998), Statistics in Medicine 17: 81/263 -> 0.2553 to 0.3662
    lo, hi = wilson(81, 263)
    assert lo == pytest.approx(0.2553, abs=1e-4)
    assert hi == pytest.approx(0.3662, abs=1e-4)
    assert all(x != x for x in wilson(0, 0))


def test_newcombe_matches_the_published_example() -> None:
    # Newcombe (1998), method 10, example (a): 56/70 vs 48/80 -> 0.2000 (0.0524 to 0.3339)
    d, lo, hi = newcombe(56, 70, 48, 80)
    assert d == pytest.approx(0.2000, abs=1e-4)
    assert lo == pytest.approx(0.0524, abs=1e-4)
    assert hi == pytest.approx(0.3339, abs=1e-4)


def test_z_test_and_corrections() -> None:
    assert z_test(50, 100, 50, 100) == pytest.approx(1.0)
    assert z_test(60, 100, 40, 100) == pytest.approx(0.0047, abs=1e-3)
    assert z_test(0, 10, 0, 10) == 1.0
    assert holm([0.01, 0.04]) == pytest.approx([0.02, 0.04])
    assert holm([0.04, 0.01]) == pytest.approx([0.04, 0.02])
    assert benjamini_hochberg([0.01, 0.02, 0.03, 0.5]) == pytest.approx([0.04, 0.04, 0.04, 0.5])


def test_mantel_haenszel_equals_the_plain_difference_in_one_stratum() -> None:
    rd, lo, hi = mantel_haenszel_rd([56], [70], [48], [80])
    assert rd == pytest.approx(0.2)
    assert lo < rd < hi
    # two identical strata give the same difference, with a narrower interval
    rd2, lo2, hi2 = mantel_haenszel_rd([56, 56], [70, 70], [48, 48], [80, 80])
    assert rd2 == pytest.approx(rd)
    assert hi2 - lo2 < hi - lo


def test_bootstrap_interval_covers_the_difference() -> None:
    rng = np.random.default_rng(1)
    d, lo, hi = bootstrap_diff(rng.normal(1, 1, 400), rng.normal(0, 1, 400), reps=2_000)
    assert lo < d < hi
    assert lo > 0.6
    assert hi < 1.4


class NewPayeeRule:
    def score(self, x: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
        new = x[:, NAMES.index("payee_new_24h")] == 1
        dollars = np.exp(x[:, NAMES.index("log_amount")])
        return np.where(new & (dollars >= 5_000), 0.9, np.where(new & (dollars >= 500), 0.05, 0.0))


@pytest.fixture(scope="module")
def run_folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    config = replace(load_config("dev"), customers=20_000, businesses=1_000, months=5)
    # No holds here (very high = 1.0), so the small run has enough warned scam cases.
    settings = PolicySettings(0.01, 0.04, 1.0, experiment_from_day=31)
    sim = Simulation(config, bank_factory=LiveBank.factory(NewPayeeRule(), settings))
    folder = tmp_path_factory.mktemp("exp") / "run"
    sim.run(SlimSink(sim, folder))
    return folder


def test_the_analysis_runs_on_a_slim_output(run_folder: Path) -> None:
    r = analyse(run_folder)
    assert r["cases"] > 0
    assert sum(r["main"]["n"]) == r["cases"]
    assert set(r["main"]["holm"]) == {"B-A", "C-A"}
    g = r["guardrails"]
    assert sum(g["overall"]["n"]) > 1_000
    assert set(g["by_age"]) >= {"18-29", "80+"}
    assert all(0 <= x <= 1 for x in r["bank_visible"]["warned_payments_not_going_ahead"])
    text = "\n".join(write_up([r, r]))
    assert "calibrated simulation" in text
    assert "simulator only" in text
    assert "descriptive only" in text
    assert "warning_effects" not in text


def test_the_command_line_writes_results_and_estimates(run_folder: Path, tmp_path: Path) -> None:
    out, est = tmp_path / "r.md", tmp_path / "e.json"
    assert main(["--runs", str(run_folder), "--out", str(out), "--estimates", str(est)]) == 0
    assert out.read_text(encoding="utf-8").startswith("# Phase 4 warning experiment")
    assert est.exists()
