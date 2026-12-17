"""HIDDEN TRUTH for the simulator's agents and the final check, never for analysis code.

`load_effects()` reads warning_effects.yaml: how warned victims, coached victims and genuine
customers really react to the bank's warnings and calls. The Phase 4 experiment must estimate these
from the bank-visible data alone; the final check then compares its estimates with this truth.

Who may import this package: the simulator's agent plug-ins (scamsim/agents/) and the final check.
Who may not: anything in models/ or features/, and the bank's own policy (scamsim/bank.py), which
only sees what a real bank sees. scamsim/tests/test_truth.py enforces this.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from pathlib import Path

import yaml

EFFECTS_FILE = Path(__file__).with_name("warning_effects.yaml")
ARMS = ("generic", "specific", "specific_delay")


@dataclass(frozen=True)
class Effects:
    stop_when_warned: dict[str, dict[str, float]]  # arm -> scam type -> chance of stopping
    coached_types: tuple[str, ...]
    share_of_cases_coached: float
    coaching_multiplier: float
    age_multiplier: tuple[float, ...]
    case_ends_after_stopping: float
    call_uncovers_scam: float
    call_uncovers_scam_if_coached: float
    genuine_gives_up: dict[str, float]  # arm -> chance a warned genuine customer gives up
    genuine_released_after_call: float
    mismatch_factor: float = 1.0  # a specific warning written for the wrong scam group
    wrong_reported_type_rate: float = 0.0  # scam reports naming the wrong type

    def stop_chance(
        self, arm: int, scam_type: str, coached: bool, age_band: int, matched: bool = True
    ) -> float:
        """Chance a warned victim stops. A scam-specific warning (arm 1 or 2) whose message was
        written for another scam group (`matched` False) works like the generic warning, scaled
        by `mismatch_factor`; the delay arm keeps the delay's own benefit on top."""
        p = self.stop_when_warned[ARMS[arm]][scam_type]
        if arm > 0 and not matched:
            generic = self.stop_when_warned[ARMS[0]][scam_type]
            delay = (
                self.stop_when_warned[ARMS[2]][scam_type]
                - self.stop_when_warned[ARMS[1]][scam_type]
                if arm == 2
                else 0.0
            )
            p = generic * self.mismatch_factor + max(0.0, delay)
        if coached:
            p *= self.coaching_multiplier
        if age_band >= 0:
            p *= self.age_multiplier[age_band]
        return min(1.0, p)


@cache
def load_effects(path: Path = EFFECTS_FILE) -> Effects:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    c = raw["coaching"]
    return Effects(
        stop_when_warned={
            arm: {k: float(v) for k, v in raw["stop_when_warned"][arm].items()} for arm in ARMS
        },
        coached_types=tuple(c["coached_types"]),
        share_of_cases_coached=float(c["share_of_cases_coached"]),
        coaching_multiplier=float(c["multiplier"]),
        age_multiplier=tuple(float(x) for x in raw["age_multiplier"]),
        case_ends_after_stopping=float(raw["case_ends_after_stopping"]),
        call_uncovers_scam=float(raw["call_uncovers_scam"]),
        call_uncovers_scam_if_coached=float(raw["call_uncovers_scam_if_coached"]),
        genuine_gives_up={arm: float(raw["genuine_gives_up"][arm]) for arm in ARMS},
        genuine_released_after_call=float(raw["genuine_released_after_call"]),
        mismatch_factor=float(raw["mismatch_factor"]),
        wrong_reported_type_rate=float(raw["wrong_reported_type_rate"]),
    )
