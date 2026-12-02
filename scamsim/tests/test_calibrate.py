"""Step 8: every calibration target has a CI check; the settings meet the label, fraud and mule
targets on large samples; the multi-seed runner writes its report and respects quiet windows."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

from scamsim.agents.fraudsters import SETTINGS as FRAUD
from scamsim.agents.fraudsters import report_delay_median_days
from scamsim.agents.scammers import report_delays, target
from scamsim.behaviour import SETTINGS as BEHAVIOUR
from scamsim.calibrate import (
    CI_CHECKS,
    NOT_SIMULATED,
    SEEDS_FOR_REST,
    SEEDS_FOR_TAIL,
    TAIL_DRIVEN,
    ci_check_for,
    main,
)
from scamsim.calibration import load_targets, within
from scamsim.mules import hold_seconds
from scamsim.randomness import stream
from scamsim.scams import TYPES
from scamsim.schedule_guard import CHICAGO

TARGETS = load_targets()
TUESDAY_MORNING = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
WEDNESDAY_MORNING = datetime(2026, 12, 2, 9, 0, tzinfo=CHICAGO)
N = 400_000


def test_every_target_has_a_ci_check() -> None:
    missing = [
        t.id
        for t in TARGETS.targets
        if t.kind != "ranking" and t.id not in NOT_SIMULATED and ci_check_for(t.id) is None
    ]
    assert missing == []
    tests = {where.split("::")[0].split(" ")[0] for where in CI_CHECKS.values()}
    for path in tests:
        assert Path(path).exists(), path


def test_the_reporting_settings_meet_their_targets_on_a_large_sample() -> None:
    rng = stream(3, "labels")
    rate = TARGETS.get("scam_reporting_rate_to_bank")
    assert within(rate, float(np.mean(rng.random(N) < target(rate.id))))
    mis = TARGETS.get("mislabelled_as_unauthorised_rate")
    assert within(mis, float(np.mean(rng.random(N) < target(mis.id))))
    types = rng.integers(0, len(TYPES), size=N)
    logs = np.log(report_delays(types, rng) / 86_400)
    centred = logs - np.array([np.median(logs[types == t]) for t in range(len(TYPES))])[types]
    assert within(TARGETS.get("reporting_delay_spread"), float(np.std(centred)))


def test_unauthorised_fraud_reports_follow_the_approved_delay() -> None:
    rng = stream(4, "fraud-delay")
    median = report_delay_median_days()
    delays = median * np.exp(rng.standard_normal(N))
    assert within(
        TARGETS.get("median_reporting_delay_days_unauthorised_fraud"), float(np.median(delays))
    )


def test_fraud_and_dispute_settings_are_the_approved_assumptions() -> None:
    pairs = {
        "stolen_card_victims_per_year": FRAUD.card_victims_per_year,
        "account_takeover_victims_per_year": FRAUD.takeover_victims_per_year,
        "wrong_disputes_per_year": BEHAVIOUR.wrong_disputes_per_year,
    }
    for target_id, setting in pairs.items():
        t = TARGETS.get(target_id)
        assert setting == t.value
        assert t.status == "approved"
        assert within(t, setting)


def test_mule_hold_times_meet_their_target_on_a_large_sample() -> None:
    holds = hold_seconds(stream(5, "holds"), N) / 3600
    assert within(TARGETS.get("mule_median_forwarding_hours"), float(np.median(holds)))


def test_the_seed_runner_writes_its_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "cal.md"
    args = ["--size", "dev", "--months", "1", "--seeds", "2", "--out", str(out)]
    assert main(args, now=TUESDAY_MORNING) == 0
    text = out.read_text("utf-8")
    assert "Result:" in text
    assert "| seed | arm A | arm B | arm C | smallest arm |" in text
    for seed in ("20261129", "20261130"):  # one row per seed in the experiment table
        assert f"| {seed} |" in text
    for t in TARGETS.targets:
        assert f"| {t.id} |" in text
    assert "Wrote" in capsys.readouterr().out


def test_the_seed_runner_stops_in_a_quiet_window(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "cal.md"
    args = ["--size", "dev", "--months", "1", "--seeds", "2", "--out", str(out)]
    assert main(args, now=WEDNESDAY_MORNING) == 0
    assert not out.exists()
    assert "quiet" in capsys.readouterr().out.lower()


def test_the_tail_driven_list_names_real_targets_and_matches_the_docs() -> None:
    ids = {t.id for t in TARGETS.targets}
    assert set(TAIL_DRIVEN) <= ids
    assert len(TAIL_DRIVEN) == len(set(TAIL_DRIVEN)) == 18
    assert (SEEDS_FOR_TAIL, SEEDS_FOR_REST) == (20, 5)
    docs = Path("docs/calibration.md").read_text("utf-8")
    assert "20 seeds" in docs
    assert "2 December 2026" in docs


def test_the_tail_only_check_reports_only_tail_targets(tmp_path: Path) -> None:
    out = tmp_path / "tail.md"
    args = ["--size", "dev", "--months", "1", "--seeds", "2", "--tail-only", "--out", str(out)]
    assert main(args, now=TUESDAY_MORNING) == 0
    text = out.read_text("utf-8")
    assert "tail-driven targets on 20 seeds" in text
    assert "| ic3_loss_share_romance |" in text
    assert "| frps_average_ach |" in text
    assert "| census_adult_share_18_29 |" not in text


def test_on_pc_runs_even_in_a_quiet_window(tmp_path: Path) -> None:
    """The windows protect the shared VM and Databricks; Martins allowed PC runs (2 Dec 2026)."""
    out = tmp_path / "pc.md"
    args = ["--size", "dev", "--months", "1", "--seeds", "1", "--on-pc", "--out", str(out)]
    assert main(args, now=WEDNESDAY_MORNING) == 0
    assert out.exists()
