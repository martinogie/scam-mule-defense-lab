"""Run settings for the simulator: how big, how long, which seed, which agent plug-ins.

Two sizes ship with the project (ADR 0007), chosen by name:

- `dev`: about 10,000 customers for 2 months. Quick, for development and CI.
- `full`: about 210,000 customers and businesses for 24 months. The real run.

Both live in scamsim/configs/ as YAML files. Any other YAML file with the same keys works too,
and `dataclasses.replace(config, months=1)` changes one setting in code (used by the timing test).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import yaml

CONFIG_DIR = Path(__file__).with_name("configs")
SIZES = ("dev", "full")
KEYS = (
    "name",
    "seed",
    "start_date",
    "months",
    "customers",
    "businesses",
    "plugins",
    "steps_per_day",
)
SECONDS_PER_DAY = 86_400


class ConfigError(ValueError):
    """The run settings are incomplete or don't make sense."""


def add_months(start: date, months: int) -> date:
    """The 1st of the month `months` after `start` (which is itself a 1st)."""
    index = start.month - 1 + months
    return date(start.year + index // 12, index % 12 + 1, 1)


@dataclass(frozen=True)
class SimConfig:
    name: str
    seed: int
    start_date: date
    months: int
    customers: int
    businesses: int
    plugins: tuple[str, ...] = field(default_factory=tuple)
    # Intra-day steps for the rare agents (ADR 0007): 24 = hourly. What one plug-in does in a step
    # is visible to the others at the next step, so a mule can forward money hours after it lands.
    steps_per_day: int = 24

    def __post_init__(self) -> None:
        problems = []
        if not isinstance(self.seed, int) or self.seed < 0:
            problems.append("seed must be a whole number, 0 or more")
        if self.start_date.day != 1:
            problems.append("start_date must be the 1st of a month (output is split by month)")
        if not 1 <= self.months <= 120:
            problems.append("months must be between 1 and 120")
        if self.customers < 0 or self.businesses < 0:
            problems.append("customers and businesses can't be negative")
        if len(set(self.plugins)) != len(self.plugins):
            problems.append("a plug-in is listed twice")
        if not 1 <= self.steps_per_day <= 1440 or SECONDS_PER_DAY % self.steps_per_day:
            problems.append("steps_per_day must divide a day into whole seconds, 1 to 1440")
        if problems:
            raise ConfigError(f"config {self.name!r}: " + "; ".join(problems))

    @property
    def end_date(self) -> date:
        """The first day after the run (excluded)."""
        return add_months(self.start_date, self.months)

    @property
    def days(self) -> int:
        return (self.end_date - self.start_date).days

    @property
    def step_seconds(self) -> int:
        return SECONDS_PER_DAY // self.steps_per_day

    def date_of(self, day: int) -> date:
        return self.start_date + timedelta(days=day)

    def month_of(self, day: int) -> int:
        """0 for the first simulated month, 1 for the second, and so on."""
        d = self.date_of(day)
        return (d.year - self.start_date.year) * 12 + d.month - self.start_date.month

    def is_last_day_of_month(self, day: int) -> bool:
        return self.date_of(day + 1).day == 1


def load_config(size_or_path: str | Path) -> SimConfig:
    """Load `dev`, `full`, or a YAML file with the same keys."""
    path = CONFIG_DIR / f"{size_or_path}.yaml" if size_or_path in SIZES else Path(size_or_path)
    raw: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ConfigError(f"{path.name} must be a YAML mapping")
    missing = [k for k in KEYS if k not in raw]
    unknown = sorted(set(raw) - set(KEYS))
    if missing or unknown:
        raise ConfigError(f"{path.name}: missing {missing}, unknown {unknown}")
    start = raw["start_date"]
    if isinstance(start, str):
        start = date.fromisoformat(start)
    return SimConfig(
        name=str(raw["name"]),
        seed=raw["seed"],
        start_date=start,
        months=int(raw["months"]),
        customers=int(raw["customers"]),
        businesses=int(raw["businesses"]),
        plugins=tuple(str(p) for p in raw["plugins"] or ()),
        steps_per_day=int(raw["steps_per_day"]),
    )
