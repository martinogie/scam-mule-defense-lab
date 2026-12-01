"""Animation files: nodes from the real population, a labelled demo day, the simulated format."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

from scamsim.agents.population import BusinessesPlugin, CustomersPlugin, OutsidePlugin
from scamsim.config import load_config
from scamsim.engine import MemorySink, Simulation
from scamsim.randomness import stream
from scamsim.schedule_guard import CHICAGO
from scamsim.tests.toy_plugins import ToyForwardingMule, ToyScammer
from scamsim.viz import MULE_FORWARD, SCAM, build_nodes, day_events, demo_day, export, main

SMALL = replace(load_config("dev"), customers=1_500, businesses=60)


@pytest.fixture(scope="module")
def bank():  # type: ignore[no-untyped-def]
    customers, businesses = CustomersPlugin(), BusinessesPlugin()
    world = Simulation(SMALL, [customers, businesses, OutsidePlugin()]).run(MemorySink(), days=0)
    nodes = build_nodes(world, customers.table, businesses.table)
    return world, customers.table, businesses.table, nodes


def test_nodes_cover_every_open_customer_business_and_outside_role(bank) -> None:  # type: ignore[no-untyped-def]
    _, customers, businesses, nodes = bank
    groups = [r["g"] for r in nodes.records]
    assert groups.count("customer") == int(customers.open_on(0).sum())
    assert groups.count("business") == len(businesses)
    assert {"biller", "merchant", "employer", "supplier", "person_elsewhere"} <= set(groups)
    first = nodes.records[0]
    assert first["id"] == "C-000001"
    assert set(first) == {"g", "id", "name", "age", "band", "acct_days", "digital", "usual", "m"}
    assert len(nodes.index) == len(nodes.records)


def test_demo_day_is_shaped_like_a_day_and_has_scams_and_mules(bank) -> None:  # type: ignore[no-untyped-def]
    world, customers, businesses, nodes = bank
    events = demo_day(nodes, customers, businesses, world, stream(1, "demo"), scams=6)
    assert events == sorted(events, key=lambda e: (e[0], e[1], e[2]))
    seconds = np.array([e[0] for e in events])
    assert seconds.min() >= 0
    assert seconds.max() < 86_400
    flags = [e[5] for e in events]
    assert flags.count(SCAM) == flags.count(MULE_FORWARD) == 6
    # Each scam payment lands in a mule account that forwards it later the same day.
    for scam in (e for e in events if e[5] == SCAM):
        forwards = [
            f for f in events if f[5] == MULE_FORWARD and f[1] == scam[2] and f[0] > scam[0]
        ]
        assert forwards
    afternoon = np.mean((seconds >= 9 * 3600) & (seconds < 18 * 3600))
    assert afternoon > 0.6  # most payments happen in the daytime


def test_export_marks_the_source(tmp_path: Path, bank) -> None:  # type: ignore[no-untyped-def]
    world, customers, businesses, nodes = bank
    events = demo_day(nodes, customers, businesses, world, stream(1, "demo"))
    meta = export(tmp_path, nodes, events, source="demo", config_name="dev", seed=1)
    assert meta["events_source"] == "demo"
    assert json.loads((tmp_path / "meta.json").read_text(encoding="utf-8"))["events"] == len(events)
    assert len(json.loads((tmp_path / "nodes.json").read_text(encoding="utf-8"))) == len(
        nodes.records
    )
    with pytest.raises(ValueError, match="demo' or 'simulated"):
        export(tmp_path, nodes, events, source="guess", config_name="dev", seed=1)


def test_a_simulated_day_converts_to_the_same_format() -> None:
    sink = MemorySink()
    scammer, mule = ToyScammer(), ToyForwardingMule()
    world = Simulation(SMALL, [scammer, mule]).run(sink, days=1)
    records = [{"g": "customer", "id": str(a)} for a in world.accounts.ids()]
    from scamsim.viz import Nodes

    nodes = Nodes(records, {int(a): i for i, a in enumerate(world.accounts.ids())})
    events = day_events(sink.days[0], nodes)
    assert [e[0] for e in events] == [10 * 3600 + 15 * 60, 13 * 3600 + 15 * 60]
    assert all(len(e) == 6 for e in events)


def test_command_line_writes_a_simulated_day_or_a_demo(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tuesday = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)
    assert main(["--size", "dev", "--day", "2", "--out", str(tmp_path / "sim")], now=tuesday) == 0
    assert "simulated payments (Friday 3 January 2025)" in capsys.readouterr().out
    meta = json.loads((tmp_path / "sim" / "meta.json").read_text(encoding="utf-8"))
    assert meta["events_source"] == "simulated"
    assert "scams and mules join" in meta["note"]
    metros = json.loads((tmp_path / "sim" / "metros.json").read_text(encoding="utf-8"))
    assert len(metros) == 925
    assert metros[0][0].startswith("New York")
    assert main(["--size", "dev", "--demo", "--out", str(tmp_path / "demo")], now=tuesday) == 0
    assert "demo payments" in capsys.readouterr().out
