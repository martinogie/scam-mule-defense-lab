"""Calibration targets: load, check, compare, and recompute from the real data.

1. `load_targets()` reads scamsim/calibration_targets.yaml and refuses an incomplete file: every
   target needs a source and a date (Phase 1's "done when"), a valid tolerance that contains the
   value, and, depending on its kind, a derivation (published), a reason and status (assumption)
   or a statement (ranking).
2. `within(target, observed)` says whether a simulated figure is inside a target's tolerance; the
   simulator's calibration tests use it in Phase 2.
3. `recompute(data_dir)` recalculates every published target from the clean data in data/ and
   compares it with the value in the YAML file, so a mistyped number can't hide. The data is
   git-ignored, so this runs on the PC, not in CI:
   uv run python -m scamsim.calibration --check-data
"""

from __future__ import annotations

import argparse
import csv
import functools
import math
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml

TARGETS_FILE = Path(__file__).with_name("calibration_targets.yaml")
# "Young" mule account = opened within this many months before its first scam payment (Martins,
# 30 Nov 2026). The mule_young_account_share target and the Phase 2 stylised-fact test both use it.
YOUNG_ACCOUNT_MONTHS = 12
KINDS = ("published", "assumption", "ranking")
STATUSES = ("proposed", "approved")
_ID = re.compile(r"^[a-z][a-z0-9_]*$")
_MONTH = re.compile(r"^\d{4}-\d{2}$")  # some reports only state a month ("March 2025")


class CalibrationError(ValueError):
    """The targets file is incomplete or inconsistent."""


@dataclass(frozen=True)
class Tolerance:
    low: float
    high: float
    rule: str  # how it was written, e.g. "abs 0.05", "rel 0.3", "range [1, 14]"

    def contains(self, value: float) -> bool:
        return self.low <= value <= self.high


@dataclass(frozen=True)
class Target:
    id: str
    group: str
    kind: str
    description: str
    source: str
    source_date: str
    value: float | None  # None for rankings
    tolerance: Tolerance | None
    unit: str | None
    where: str | None
    derivation: str | None
    reason: str | None
    status: str | None
    statement: str | None


@dataclass(frozen=True)
class Targets:
    version: int
    modelled_ic3_types: dict[str, str]
    targets: tuple[Target, ...]

    def get(self, target_id: str) -> Target:
        for t in self.targets:
            if t.id == target_id:
                return t
        raise KeyError(f"no calibration target {target_id!r}")

    def of_kind(self, kind: str) -> tuple[Target, ...]:
        return tuple(t for t in self.targets if t.kind == kind)


def load_targets(path: Path = TARGETS_FILE) -> Targets:
    """Read and check the targets file. Remembered per file and version, since many parts of the
    simulator ask for targets during a run (the file is parsed once, not every time)."""
    return _load_targets(str(path), path.stat().st_mtime_ns)


@functools.lru_cache(maxsize=32)
def _load_targets(name: str, _version: int) -> Targets:
    path = Path(name)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("targets"), list):
        raise CalibrationError(f"{path.name} must be a mapping with a 'targets' list")
    targets = tuple(_target(raw, i) for i, raw in enumerate(data["targets"]))
    ids = [t.id for t in targets]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise CalibrationError(f"duplicate target ids: {', '.join(duplicates)}")
    modelled = data.get("modelled_ic3_types")
    if not isinstance(modelled, dict) or not modelled:
        raise CalibrationError("modelled_ic3_types must list the IC3 types the scam mix uses")
    version = data.get("version")
    if not isinstance(version, int) or isinstance(version, bool):
        raise CalibrationError("version must be a whole number")
    return Targets(version, {str(k): str(v) for k, v in modelled.items()}, targets)


def _text(raw: dict[str, Any], key: str, where: str, required: bool = True) -> str | None:
    value = raw.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise CalibrationError(f"{where}: missing {key!r}")
        return None
    return " ".join(str(value).split())


def _source_date(raw: dict[str, Any], where: str) -> str:
    value = raw.get("source_date")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str) and _MONTH.fullmatch(value.strip()):
        return value.strip()
    raise CalibrationError(f"{where}: source_date must be a date (YYYY-MM-DD) or a month (YYYY-MM)")


def _tolerance(raw: Any, value: float, where: str) -> Tolerance:
    if not isinstance(raw, dict) or len(raw) != 1:
        raise CalibrationError(f"{where}: tolerance must be exactly one of abs, rel or range")
    ((rule, spec),) = raw.items()
    if rule in ("abs", "rel"):
        if not isinstance(spec, (int, float)) or isinstance(spec, bool) or spec <= 0:
            raise CalibrationError(f"{where}: tolerance {rule} must be a positive number")
        width = spec if rule == "abs" else abs(value) * spec
        return Tolerance(value - width, value + width, f"{rule} {spec}")
    if rule == "range":
        if (not isinstance(spec, list) or len(spec) != 2
                or not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in spec)
                or spec[0] >= spec[1]):  # fmt: skip
            raise CalibrationError(f"{where}: tolerance range must be [low, high] with low < high")
        return Tolerance(float(spec[0]), float(spec[1]), f"range [{spec[0]}, {spec[1]}]")
    raise CalibrationError(f"{where}: unknown tolerance {rule!r} (use abs, rel or range)")


def _target(raw: Any, index: int) -> Target:
    if not isinstance(raw, dict):
        raise CalibrationError(f"target #{index + 1} must be a mapping")
    target_id = _text(raw, "id", f"target #{index + 1}") or ""
    if not _ID.fullmatch(target_id):
        raise CalibrationError(f"target id {target_id!r} must be lower_snake_case")
    where = f"target {target_id!r}"
    kind = _text(raw, "kind", where)
    if kind not in KINDS:
        raise CalibrationError(f"{where}: kind must be one of {KINDS}, not {kind!r}")

    value: float | None = None
    tolerance: Tolerance | None = None
    if kind != "ranking":
        raw_value = raw.get("value")
        if not isinstance(raw_value, (int, float)) or isinstance(raw_value, bool):
            raise CalibrationError(f"{where}: value must be a number")
        value = float(raw_value)
        tolerance = _tolerance(raw.get("tolerance"), value, where)
        if not tolerance.contains(value):
            raise CalibrationError(f"{where}: value {value} is outside its own tolerance")

    target = Target(
        id=target_id,
        group=_text(raw, "group", where) or "",
        kind=kind,
        description=_text(raw, "description", where) or "",
        source=_text(raw, "source", where) or "",
        source_date=_source_date(raw, where),
        value=value,
        tolerance=tolerance,
        unit=_text(raw, "unit", where, required=kind != "ranking"),
        where=_text(raw, "where", where, required=kind != "assumption"),
        derivation=_text(raw, "derivation", where, required=kind == "published"),
        reason=_text(raw, "reason", where, required=kind == "assumption"),
        status=_text(raw, "status", where, required=kind == "assumption"),
        statement=_text(raw, "statement", where, required=kind == "ranking"),
    )
    if kind == "assumption" and target.status not in STATUSES:
        raise CalibrationError(f"{where}: status must be one of {STATUSES}")
    return target


def share_reported_after(days: float, median: float, spread: float) -> float:
    """Share of reports arriving after `days`, if delays are log-normal with this median and spread.

    Used to check that long cons (romance, investment) send a meaningful share of their labels
    past the 60-day maturity window, as Martins asked (29 Nov 2026).
    """
    z = (math.log(days) - math.log(median)) / spread
    return 0.5 * math.erfc(z / math.sqrt(2))


def is_young_account(age_months: float) -> bool:
    """True if an account counts as young (opened under YOUNG_ACCOUNT_MONTHS ago)."""
    return age_months < YOUNG_ACCOUNT_MONTHS


def within(target: Target, observed: float) -> bool:
    """True if a simulated figure falls inside the target's tolerance."""
    if target.tolerance is None:
        raise CalibrationError(f"target {target.id!r} is a ranking: check it with its own rule")
    return target.tolerance.contains(observed)


# --- Recomputing published targets from the clean data ------------------------------------------


class CleanData:
    """Lazy access to the clean CSV files the published targets come from."""

    def __init__(self, data_dir: Path) -> None:
        self.clean = data_dir / "clean"
        self._cache: dict[str, list[dict[str, str]]] = {}

    def rows(self, relative: str) -> list[dict[str, str]]:
        if relative not in self._cache:
            with (self.clean / relative).open(encoding="utf-8", newline="") as handle:
                self._cache[relative] = list(csv.DictReader(handle))
        return self._cache[relative]

    def ic3(self, crime_type: str, measure: str, group: str = "all", year: str = "2025") -> float:
        for r in self.rows("ic3/ic3_crime_types.csv"):
            if (r["crime_type"], r["measure"], r["group"], r["year"]) == (
                crime_type,
                measure,
                group,
                year,
            ):
                return float(r["value"])
        raise KeyError(f"IC3 {crime_type} {measure} {group} {year} not in the clean data")

    def ic3_headline(self, figure: str) -> float:
        row = next(r for r in self.rows("ic3/ic3_headlines.csv") if r["figure"] == figure)
        return float(row["value"]) * (1e9 if row["unit"] == "usd_billions" else 1)

    def ftc_top10(self, category: str, column: str) -> float:
        row = next(
            r
            for r in self.rows("ftc/ftc_top_fraud_categories_2024.csv")
            if r["category"] == category
        )
        return float(row[column])

    def ftc_release(self, figure: str) -> float:
        row = next(r for r in self.rows("ftc/ftc_release_2025.csv") if r["figure"] == figure)
        return float(row["value"]) * {"usd_billions": 1e9, "usd_millions": 1e6}.get(row["unit"], 1)

    def frps(self, payment_type: str, column: str, year: str = "2024") -> float:
        rows = self.rows("fed/noncash_payments.csv")
        return float(
            next(r[column] for r in rows if (r["payment_type"], r["year"]) == (payment_type, year))
        )

    def rtp(self, column: str, year: str = "2025") -> float:
        return float(next(r[column] for r in self.rows("fed/rtp_totals.csv") if r["year"] == year))

    def census_top10_metro_share(self) -> float:
        metros = sorted(
            (
                int(r["population"])
                for r in self.rows("census/metro_areas.csv")
                if r["kind"] == "metro"
            ),
            reverse=True,
        )
        return sum(metros[:10]) / int(self.rows("census/us_population.csv")[0]["population"])

    def census_share(self, age_band: str) -> float:
        rows = self.rows("census/adult_population_by_age.csv")
        return float(next(r["share_of_adults"] for r in rows if r["age_band"] == age_band))


Recipe = Callable[[CleanData], float]

_SLUGS = {
    "investment": "Investment", "bec": "BEC", "tech_support": "Tech/Customer Support",
    "romance": "Confidence/Romance", "government_impersonation": "Government Impersonation",
    "job": "Employment",
}  # fmt: skip
_MODELLED = tuple(_SLUGS.values())


def _ic3_share(crime_type: str, measure: str) -> Recipe:
    return lambda d: d.ic3(crime_type, measure) / sum(d.ic3(c, measure) for c in _MODELLED)


def _ic3_average(crime_type: str) -> Recipe:
    return lambda d: d.ic3(crime_type, "losses_usd") / d.ic3(crime_type, "complaints")


def _ratio(top: Recipe, bottom: Recipe) -> Recipe:
    return lambda d: top(d) / bottom(d)


def _frps_share(payment_type: str, column: str) -> Recipe:
    """A payment type's share of all noncash payments (by number or by value)."""
    return lambda d: d.frps(payment_type, column) / d.frps("Total", column)


def _headline_share(top: str, bottom: str) -> Recipe:
    return lambda d: d.ic3_headline(top) / d.ic3_headline(bottom)


def _census(age_band: str) -> Recipe:
    return lambda d: d.census_share(age_band)


def _ftc(category: str, column: str, scale: float = 1.0) -> Recipe:
    return lambda d: d.ftc_top10(category, column) * scale


RECIPES: dict[str, Recipe] = {
    **{f"ic3_loss_share_{slug}": _ic3_share(name, "losses_usd") for slug, name in _SLUGS.items()},
    **{f"ic3_count_share_{slug}": _ic3_share(name, "complaints") for slug, name in _SLUGS.items()},
    **{f"ic3_average_loss_{slug}": _ic3_average(name) for slug, name in _SLUGS.items()},
    "ftc_median_loss_investment": _ftc("Investment Related", "median_loss_usd"),
    "ftc_median_loss_imposter": _ftc("Imposter Scams", "median_loss_usd"),
    "ftc_median_loss_online_shopping": _ftc(
        "Online Shopping and Negative Reviews", "median_loss_usd"
    ),
    "ftc_median_loss_job": _ftc("Business and Job Opportunities", "median_loss_usd"),
    "ftc_share_reporting_loss_imposter": _ftc("Imposter Scams", "pct_reporting_loss", 0.01),
    "ftc_share_reporting_loss_investment": _ftc("Investment Related", "pct_reporting_loss", 0.01),
    "ic3_60plus_share_of_losses": _headline_share("losses_60plus", "losses_total"),
    "ic3_60plus_share_of_complaints": _headline_share("complaints_60plus", "complaints_total"),
    "ic3_60plus_share_lost_over_100k": _headline_share(
        "complainants_60plus_lost_over_100k", "complaints_60plus"
    ),
    "ftc_business_to_government_impersonation_ratio": _ratio(
        lambda d: d.ftc_release("business_impersonation_losses_2025"),
        lambda d: d.ftc_release("government_impersonation_losses_2025"),
    ),
    **{
        f"frps_{measure}_share_{slug}": _frps_share(name, column)
        for slug, name in (
            ("cards", "Cards"),
            ("ach", "Automated clearinghouse (ACH)"),
            ("checks", "Checks"),
        )
        for measure, column in (("count", "number_billions"), ("value", "value_trillions_usd"))
    },
    "frps_average_credit_card": lambda d: d.frps("Credit cards", "average_usd"),
    "frps_average_debit_card": lambda d: d.frps("Debit cards", "average_usd"),
    "frps_average_ach": lambda d: d.frps("Automated clearinghouse (ACH)", "average_usd"),
    "frps_average_check": lambda d: d.frps("Checks", "average_usd"),
    "rtp_average_payment": lambda d: d.rtp("value_usd") / d.rtp("settled_payments"),
    **{
        f"census_adult_share_{band.replace('-', '_').replace('+', 'plus')}": _census(band)
        for band in ("18-29", "30-39", "40-49", "50-59", "60-69", "70-79", "80+")
    },
    "census_share_top10_metros": lambda d: d.census_top10_metro_share(),
}


@dataclass(frozen=True)
class Check:
    id: str
    in_file: float
    recomputed: float
    matches: bool


def recompute(data_dir: Path, targets: Targets | None = None) -> list[Check]:
    """Recalculate every published target from the clean data and compare with the file."""
    targets = targets or load_targets()
    data = CleanData(data_dir)
    checks = []
    for t in targets.of_kind("published"):
        if t.id not in RECIPES:
            raise CalibrationError(f"no recipe to recompute published target {t.id!r}")
        assert t.value is not None  # noqa: S101 - published targets always have a value (loader)
        fresh = RECIPES[t.id](data)
        # The file rounds to 4 significant places or whole dollars; allow that much difference.
        matches = abs(fresh - t.value) <= max(
            0.0006, abs(t.value) * 0.0006, 0.51 if t.unit == "usd" else 0
        )
        checks.append(Check(t.id, t.value, fresh, matches))
    return checks


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the calibration targets.")
    parser.add_argument(
        "--check-data", action="store_true", help="recompute published targets from data/"
    )
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args(argv)
    targets = load_targets()
    kinds = {k: len(targets.of_kind(k)) for k in KINDS}
    proposed = [t.id for t in targets.of_kind("assumption") if t.status == "proposed"]
    print(
        f"{len(targets.targets)} targets OK ({kinds}); "
        f"assumptions awaiting approval: {len(proposed)}"
    )
    if not args.check_data:
        return 0
    checks = recompute(args.data_dir, targets)
    for c in checks:
        print(
            f"{'OK      ' if c.matches else 'MISMATCH'} {c.id}: "
            f"file {c.in_file:g}, data {c.recomputed:.6g}"
        )
    bad = [c.id for c in checks if not c.matches]
    print(f"{len(checks) - len(bad)} of {len(checks)} published targets match the clean data.")
    return 1 if bad else 0


if __name__ == "__main__":  # pragma: no cover - thin command-line wrapper
    sys.exit(main())
