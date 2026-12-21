"""Phase 4 step 5: the final check against the hidden truth runs only after the estimates."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pytest

import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
from features.definitions import NAMES
from models.policy.experiment import main as analyse_main
from scamsim.config import load_config
from scamsim.engine import Simulation
from scamsim.experiment_truth import main as truth_main
from scamsim.experiment_truth import true_effects, warned_rows
from scamsim.live_bank import LiveBank, PolicySettings
from scamsim.slim_output import SlimSink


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
    folder = tmp_path_factory.mktemp("truth") / "run"
    sim.run(SlimSink(sim, folder))
    return folder


def test_true_effects_are_averages_over_the_same_cases(run_folder: Path) -> None:
    t = true_effects(run_folder)
    assert t["cases"] > 0
    assert all(0 <= p <= 1 for p in t["true_stop_chance"])
    assert t["B-A"] == pytest.approx(t["true_stop_chance"][1] - t["true_stop_chance"][0])


def test_the_truth_check_refuses_to_run_before_the_estimates(
    run_folder: Path, tmp_path: Path
) -> None:
    est, res = tmp_path / "e.json", tmp_path / "r.md"
    args = ["--runs", str(run_folder), "--estimates", str(est), "--results", str(res)]
    assert truth_main(args) == 1  # nothing written yet
    assert (
        analyse_main(["--runs", str(run_folder), "--out", str(res), "--estimates", str(est)]) == 0
    )
    assert truth_main(args) == 0
    text = res.read_text(encoding="utf-8")
    assert "## Hidden truth" in text
    assert "Recovered" in text
    assert truth_main(args) == 1  # added once only
    assert truth_main([*args, "--diagnostic"]) == 0
    assert "## Diagnostic" in res.read_text(encoding="utf-8")
    assert truth_main([*args, "--diagnostic"]) == 1  # added once only
    wrong = ["--runs", str(tmp_path), "--estimates", str(est), "--results", str(res)]
    assert truth_main(wrong) == 1


def test_the_diagnostic_uses_the_same_first_warnings_as_the_analysis(run_folder: Path) -> None:
    rows = warned_rows(run_folder)
    t = true_effects(run_folder)
    assert int(rows["first"].sum()) == t["cases"]  # one first warned payment per case
    assert len(rows["arm"]) >= t["cases"]  # plus any later warnings
    assert ((rows["chance"] >= 0) & (rows["chance"] <= 1)).all()


def test_the_uplift_truth_check_scores_perfect_predictions_as_perfect(
    run_folder: Path, tmp_path: Path
) -> None:
    import json

    from models.policy.experiment import Run, warned_cases
    from scamsim.experiment_truth import case_chances, uplift_check

    run = Run.load(run_folder)
    cases = warned_cases(run)
    chance = case_chances(run, cases)
    seed = json.loads((run_folder / "manifest.json").read_text(encoding="utf-8"))["config"]["seed"]
    n = len(cases.case)
    rng = np.random.default_rng(0)
    pred = tmp_path / "p.npz"
    np.savez(
        pred,
        seed=np.full(n, seed),
        case=cases.case,
        two_model_c=rng.random(n),
        two_model_b=rng.random(n),
        forest_c=chance[:, 2] - chance[:, 0],
        forest_b=chance[:, 1] - chance[:, 0],
    )
    lines = uplift_check([run_folder], pred)
    rows = [line for line in lines if line.startswith("| C over A | causal forest")]
    cells = [c.strip() for c in rows[0].split("|")]
    assert cells[4] == "1.00"  # rank correlation
    assert cells[5] == cells[7]  # top 25% by the model = the best possible 25%

    results = tmp_path / "u.md"
    args = ["--runs", str(run_folder), "--uplift", "--predictions", str(pred)]
    assert truth_main([*args, "--uplift-results", str(results)]) == 1  # not written yet
    results.write_text("# Uplift\n", encoding="utf-8")
    assert truth_main([*args, "--uplift-results", str(results)]) == 0
    assert "## Hidden truth" in results.read_text(encoding="utf-8")
    assert truth_main([*args, "--uplift-results", str(results)]) == 1  # added once only
