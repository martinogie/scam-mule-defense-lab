"""Phase 4 step 2: the bank's live policy, deciding in time order, and checkpoints."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import pyarrow.parquet as pq
import pytest

import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
from features.build import FeatureSink
from features.definitions import NAMES
from scamsim.bank import FINAL_RAILS, Action
from scamsim.config import load_config
from scamsim.engine import DayResult, MemorySink, Simulation, resume
from scamsim.events import EventBatch
from scamsim.live_bank import ArmAssigner, LiveBank, PolicySettings, RiskBand
from scamsim.live_run import Clock, settings_from, summary
from scamsim.live_run import main as live_main
from scamsim.output import ParquetSink
from scamsim.slim_output import SlimSink

ONE_MONTH = replace(load_config("dev"), customers=3_000, businesses=150, months=1)
TWO_MONTHS = replace(ONE_MONTH, months=2)
COL = {name: i for i, name in enumerate(NAMES)}


class Zero:
    """Scores every payment 0: the bank warns and holds nothing."""

    def score(self, x: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
        return np.zeros(len(x))


class NewPayeeRule:
    """A stand-in model: first payments to a new payee score high, big ones very high."""

    def score(self, x: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
        new = x[:, COL["payee_new_24h"]] == 1
        dollars = np.exp(x[:, COL["log_amount"]])
        return np.where(new & (dollars >= 5_000), 0.9, np.where(new & (dollars >= 500), 0.05, 0.0))


SETTINGS = PolicySettings(elevated_from=0.01, high_from=0.04, very_high_from=0.5)


def test_live_features_match_the_offline_features_exactly() -> None:
    """With nothing stopped, the bank's features at decision time are exactly the features built
    afterwards from the written run: same payments, same order, same numbers."""
    no_blocks = replace(SETTINGS, block_reported_payees=False)
    sim = Simulation(ONE_MONTH, bank_factory=LiveBank.factory(Zero(), no_blocks, True))
    sink = FeatureSink(sim, None)
    sim.run(sink)
    bank = sim.bank
    assert isinstance(bank, LiveBank)
    live = {k: np.concatenate([f[k] for f in bank.features]) for k in bank.features[0]}
    offline = {k: np.concatenate([d[k] for d in sink.days]) for k in sink.days[0]}
    assert len(live["ts"]) == len(offline["ts"]) > 10_000
    for name in (*NAMES, "ts", "amount_cents"):
        assert np.array_equal(live[name], offline[name]), name
    assert np.array_equal(sink.ids(live["payer"]), offline["payer"])
    assert len(bank.decisions) == 0


@pytest.fixture(scope="module")
def live_run() -> Simulation:
    settings = replace(SETTINGS, experiment_from_day=10)
    sim = Simulation(ONE_MONTH, bank_factory=LiveBank.factory(NewPayeeRule(), settings))
    sim.run(MemorySink())
    return sim


def _decisions(sim: Simulation) -> dict[str, np.ndarray]:
    assert sim.bank is not None
    d = sim.bank.decisions
    return {k: np.asarray(getattr(d, k)) for k in ("ts", "rail", "action", "arm", "group", "band")}


def test_very_high_risk_is_always_held_and_never_randomised(live_run: Simulation) -> None:
    d = _decisions(live_run)
    held = d["action"] == Action.HOLD
    assert held.sum() > 0
    assert (d["band"][held] == RiskBand.VERY_HIGH).all()
    assert (d["arm"][held] == -1).all()
    warned = d["action"] == Action.WARN
    assert warned.sum() > 0
    assert np.isin(d["band"][warned], [RiskBand.ELEVATED, RiskBand.HIGH]).all()


def test_the_bank_acts_only_on_final_rails_and_records_its_guess(live_run: Simulation) -> None:
    d = _decisions(live_run)
    assert np.isin(d["rail"], FINAL_RAILS).all()
    acted = d["action"] != Action.BLOCK
    assert (d["group"][acted] >= 0).all()


def test_warm_up_warnings_are_generic_then_arms_are_assigned(live_run: Simulation) -> None:
    d = _decisions(live_run)
    warned = d["action"] == Action.WARN
    before = warned & (d["ts"] // 86_400 < 10)
    after = warned & (d["ts"] // 86_400 >= 10)
    assert before.sum() > 0
    assert after.sum() > 0
    assert (d["arm"][before] == 0).all()
    assert set(d["arm"][after].tolist()) == {0, 1, 2}


def test_arms_are_sticky_and_balanced_within_each_stratum(live_run: Simulation) -> None:
    bank = live_run.bank
    assert isinstance(bank, LiveBank)
    d = bank.decisions
    for ts, payer, act, arm in zip(d.ts, d.account, d.action, d.arm, strict=True):
        if act == Action.WARN and ts // 86_400 >= 10:
            assert arm == bank.assigner.arm[payer]
    counts = bank.assigner.counts()
    assert counts
    for per_arm in counts.values():
        assert max(per_arm) - min(per_arm) <= 1


def test_the_arm_assigner_deals_shuffled_blocks_of_three() -> None:
    a = ArmAssigner(seed=7)
    arms = [a.assign(c, 1, 0) for c in range(30)]
    for block in range(10):
        assert sorted(arms[3 * block : 3 * block + 3]) == [0, 1, 2]
    assert a.assign(5, 2, 2) == arms[5]  # sticky, whatever the later stratum
    assert ArmAssigner(seed=7).assign(0, 1, 0) == arms[0]  # same seed, same deal
    deals = {tuple(ArmAssigner(seed=s).assign(c, 1, 0) for c in range(3)) for s in range(20)}
    assert len(deals) > 1


def test_policy_settings_are_checked() -> None:
    with pytest.raises(ValueError, match="rise"):
        PolicySettings(0.5, 0.1, 0.9)
    with pytest.raises(ValueError, match="negative"):
        PolicySettings(0.1, 0.2, 0.3, experiment_from_day=-1)
    bands = SETTINGS.band(np.array([0.0, 0.01, 0.04, 0.5, 1.0]))
    assert bands.tolist() == [0, 1, 2, 3, 3]


def test_the_live_bank_only_decides_whole_steps(live_run: Simulation) -> None:
    assert live_run.bank is not None
    with pytest.raises(RuntimeError, match="whole steps"):
        live_run.bank.decide(EventBatch.empty())


def test_a_live_run_repeats_exactly(live_run: Simulation) -> None:
    again = Simulation(
        ONE_MONTH,
        bank_factory=LiveBank.factory(NewPayeeRule(), replace(SETTINGS, experiment_from_day=10)),
    )
    sink = MemorySink()
    again.run(sink, days=8)
    first = _decisions(live_run)
    second = _decisions(again)
    n = len(second["ts"])
    assert n > 0
    for k in first:
        assert np.array_equal(first[k][:n], second[k]), k


class Crash(RuntimeError):
    pass


CRASH_ON_DAY: set[int] = set()


class CrashingSink(ParquetSink):
    """Stops the run part-way through the second month, like a PC switching off."""

    def write_day(self, r: DayResult) -> None:
        if r.day in CRASH_ON_DAY:
            raise Crash
        super().write_day(r)


def test_a_resumed_run_gives_exactly_the_same_output(tmp_path: Path) -> None:
    def live() -> Simulation:
        return Simulation(TWO_MONTHS, bank_factory=LiveBank.factory(NewPayeeRule(), SETTINGS))

    whole = live()
    whole_sink = ParquetSink(whole, tmp_path / "whole")
    whole.run(whole_sink)

    crashed = live()
    checkpoint = tmp_path / "checkpoint.pkl"
    CRASH_ON_DAY.add(45)
    with pytest.raises(Crash):
        crashed.run(CrashingSink(crashed, tmp_path / "resumed"), checkpoint=checkpoint)
    CRASH_ON_DAY.clear()  # the PC is back on
    assert (tmp_path / "resumed/bank/events/month=02").exists()  # written after the checkpoint
    _, sink, _ = resume(checkpoint)
    assert isinstance(sink, ParquetSink)
    assert sink.manifest["fingerprint"] == whole_sink.manifest["fingerprint"]
    a = json.loads((tmp_path / "whole/manifest.json").read_text(encoding="utf-8"))
    b = json.loads((tmp_path / "resumed/manifest.json").read_text(encoding="utf-8"))
    assert a["rows"] == b["rows"]
    days = sorted(p.name for p in (tmp_path / "resumed/bank/events").rglob("*.parquet"))
    assert days == sorted(p.name for p in (tmp_path / "whole/bank/events").rglob("*.parquet"))


def test_the_stand_in_bank_can_be_checkpointed_too(tmp_path: Path) -> None:
    whole = Simulation(TWO_MONTHS)
    whole_sink = ParquetSink(whole, None)
    whole.run(whole_sink, days=40)
    sim = Simulation(TWO_MONTHS)
    checkpoint = tmp_path / "c.pkl"
    sim.run(ParquetSink(sim, None), days=40, checkpoint=checkpoint)
    _, sink, _ = resume(checkpoint)
    assert isinstance(sink, ParquetSink)
    assert sink.manifest["fingerprint"] == whole_sink.manifest["fingerprint"]


def test_the_runner_reads_the_band_cut_offs_and_summarises(
    live_run: Simulation, tmp_path: Path
) -> None:
    bands = tmp_path / "bands.json"
    cut = {"elevated": 0.01, "high": 0.04, "very high": 0.5}
    bands.write_text(json.dumps({"cutoffs": cut}), encoding="utf-8")
    assert settings_from(bands, 3) == replace(SETTINGS, experiment_from_day=3)
    s = summary(live_run, Clock())
    assert any(k.endswith("/ hold") for k in s["decisions"])
    assert set(s["warned_payments_per_arm"]) == {0, 1, 2}
    assert "scam_cases (truth)" in s


def test_the_runner_runs_checkpoints_and_resumes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import models.scam.recalibrate as recalibrate

    monkeypatch.setattr(recalibrate, "load_phase4", lambda path: NewPayeeRule())
    bands = tmp_path / "bands.json"
    bands.write_text(
        json.dumps({"cutoffs": {"elevated": 0.01, "high": 0.04, "very high": 0.5}}),
        encoding="utf-8",
    )
    config = tmp_path / "tiny.yaml"
    config.write_text(
        "name: tiny\nseed: 3\nstart_date: 2025-01-01\nmonths: 2\ncustomers: 1500\n"
        "businesses: 80\nsteps_per_day: 24\n"
        "plugins: [customers, businesses, outside, scammers, mules, fraudsters]\n",
        encoding="utf-8",
    )
    checkpoint, out = tmp_path / "c.pkl", tmp_path / "run"
    args = ["--size", str(config), "--bands", str(bands), "--on-pc"]
    assert live_main([*args, "--checkpoint", str(checkpoint), "--out", str(out)]) == 0
    assert (out / "manifest.json").exists()
    assert checkpoint.exists()
    summary_file = tmp_path / "s.json"
    assert live_main(["--resume", str(checkpoint), "--summary", str(summary_file), "--on-pc"]) == 0
    assert "decisions" in json.loads(summary_file.read_text(encoding="utf-8"))


def test_the_truth_side_knows_who_made_each_decided_payment() -> None:
    """For step 5: each decision's plug-in (truth only) and each scam outcome's time."""
    sim = Simulation(
        replace(ONE_MONTH, customers=20_000, businesses=1_000),
        bank_factory=LiveBank.factory(NewPayeeRule(), SETTINGS),
    )
    sim.run(MemorySink())
    assert sim.bank is not None
    d = sim.bank.decisions
    assert len(sim.decision_source) == len(d)
    names = [sim.plugin_names[i] for i in sim.decision_source]
    assert {"customers", "scammers"} <= set(names)
    scammers: Any = next(p for p in sim.plugins if p.name == "scammers")
    assert len(scammers.outcome_ts) == len(scammers.outcomes) > 0
    scam_decision_ts = sorted(t for t, n in zip(d.ts, names, strict=True) if n == "scammers")
    assert sorted(scammers.outcome_ts) == scam_decision_ts


def test_the_slim_output_holds_what_the_analysis_needs_and_resumes(tmp_path: Path) -> None:
    def live() -> Simulation:
        return Simulation(
            replace(TWO_MONTHS, customers=20_000, businesses=1_000),
            bank_factory=LiveBank.factory(NewPayeeRule(), SETTINGS),
        )

    whole = live()
    whole_sink = SlimSink(whole, tmp_path / "whole")
    whole.run(whole_sink)
    folder = tmp_path / "whole"
    decisions = pq.read_table(folder / "bank/decisions").to_pydict()
    assert set(NAMES) <= set(decisions)
    assert decisions["decision"] == list(range(len(decisions["decision"])))
    assert not np.isnan(np.asarray(decisions["log_amount"])).any()
    sources = pq.read_table(folder / "truth/decision_sources.parquet").to_pydict()
    assert len(sources["source"]) == len(decisions["decision"])
    for name in ("bank/accounts.parquet", "bank/reports", "truth/scam_payments"):
        assert (folder / name).exists(), name
    assert (folder / "truth/scam_outcomes.parquet").exists()
    assert not any("warning_effects" in p.name for p in folder.rglob("*"))
    events_size = 250e6 * 2 / 10  # a full event write, scaled to this 20,000-customer run
    assert whole_sink.manifest["bytes"] < events_size / 5

    crashed = live()
    checkpoint = tmp_path / "c.pkl"
    CRASH_ON_DAY.add(45)
    with pytest.raises(Crash):
        crashed.run(CrashingSlimSink(crashed, tmp_path / "resumed"), checkpoint=checkpoint)
    CRASH_ON_DAY.clear()
    _, sink, _ = resume(checkpoint)
    assert isinstance(sink, SlimSink)
    assert sink.manifest["fingerprint"] == whole_sink.manifest["fingerprint"]


class CrashingSlimSink(SlimSink):
    def write_day(self, r: DayResult) -> None:
        if r.day in CRASH_ON_DAY:
            raise Crash
        super().write_day(r)
