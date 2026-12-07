"""The Airflow files parse and follow the project's rules (Airflow itself isn't installed here)."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
DAG = ROOT / "airflow" / "dags" / "scam_mule_dev_weekly.py"


class ComposeLoader(yaml.SafeLoader):
    """Reads Compose's own tags (!override, !reset) as plain values."""


def _sequence(loader: yaml.SafeLoader, node: yaml.Node) -> list[object]:
    return loader.construct_sequence(node)  # type: ignore[arg-type]


ComposeLoader.add_constructor("!override", _sequence)
ComposeLoader.add_constructor("!reset", lambda loader, node: None)


def compose(name: str) -> dict[str, object]:
    text = (ROOT / "airflow" / name).read_text("utf-8")
    return dict(yaml.load(text, ComposeLoader))  # noqa: S506 - SafeLoader plus two plain tags


def test_the_dag_file_parses_and_names_its_tasks() -> None:
    text = DAG.read_text("utf-8")
    ast.parse(text)
    for task in ("calibration_targets", "dev_simulation", "repeatability", "dev_features"):
        assert f'task_id="{task}"' in text
    assert 'schedule="0 5 * * 0"' in text  # Sunday 05:00, outside every quiet window
    assert "catchup=False" in text


def test_the_dev_stack_has_its_own_name_and_a_local_only_port() -> None:
    base: dict[str, Any] = compose("docker-compose.yaml")
    dev: dict[str, Any] = compose("docker-compose.dev.yaml")
    assert dev["name"] == "scam-mule-dev-airflow"
    assert base["name"] == "scam-mule-airflow"
    ports = base["services"]["apiserver"]["ports"] + list(dev["services"]["apiserver"]["ports"])
    assert all(str(p).startswith("127.0.0.1:") for p in ports)
    assert dev["services"]["apiserver"]["ports"] == ["127.0.0.1:8085:8080"]  # Martins, 5 Dec 2026
    env = base["x-airflow-common"]["environment"]
    assert env["AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION"] == "true"
    assert env["AIRFLOW__CORE__DEFAULT_TIMEZONE"] == "America/Chicago"
