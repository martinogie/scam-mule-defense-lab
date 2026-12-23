"""One small written run shared by the mule tests (building it takes a few seconds)."""

from __future__ import annotations

from pathlib import Path

import pytest

import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
from models.mule.tests.small import SMALL
from scamsim.engine import Simulation
from scamsim.output import ParquetSink


@pytest.fixture(scope="session")
def small_run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("mule-run") / "small"
    sim = Simulation(SMALL)
    sim.run(ParquetSink(sim, folder))
    return folder
