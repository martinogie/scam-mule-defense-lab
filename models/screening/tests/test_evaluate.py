"""The altered-name test's building blocks, on invented listed names."""

from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from intel.sanctions import ListedName
from models.screening import evaluate as ev
from models.screening.matcher import ORGANISATION, PERSON


def listed(entry: str, kind: str, name: str, name_type: str = "primary") -> ListedName:
    born = "1960" if kind == PERSON else ""
    return ListedName(entry, "ofac", kind, name, name_type, "", born, "")


# Entry ids picked so both halves have people, organisations and an other-alphabet entry.
def rows() -> list[ListedName]:
    out: list[ListedName] = []
    for i in range(40):
        out.append(listed(f"p{i}", PERSON, f"QUORVAN{i:02d}, Zebediah Morrow"))
        out.append(listed(f"o{i}", ORGANISATION, f"Phalanx Kestrel Trading {i:02d}"))
        out.append(listed(f"a{i}", PERSON, f"Yusuf Haddad{i:02d}"))
        out.append(listed(f"a{i}", PERSON, f"يوسف حداد{i:02d}", "alias"))
    return out


def test_halves_are_fixed_and_balanced() -> None:
    ids = [f"ofac:{i}" for i in range(2000)]
    assert [ev.half_of(i) for i in ids] == [ev.half_of(i) for i in ids]
    tune = sum(ev.half_of(i) == ev.TUNE for i in ids)
    assert 900 < tune < 1100


def test_names_written_as_a_customer_would() -> None:
    assert ev.as_written("DOE, John Michael") == ["John", "Michael", "DOE"]
    assert ev.as_written("Acme Trading Co") == ["Acme", "Trading", "Co"]


def test_alterations_change_the_name_in_the_stated_way() -> None:
    rng = random.Random(1)  # noqa: S311 - test data, not security
    person = ev.alterations(["Stephen", "Michael", "DOE"], PERSON, rng)
    assert person[ev.AS_LISTED] == ["Stephen", "Michael", "DOE"]
    assert person[ev.REORDERED] == ["DOE", "Stephen", "Michael"]
    assert person[ev.DROPPED] == ["Stephen", "DOE"]
    assert person[ev.INITIAL] == ["S", "Michael", "DOE"]
    assert person[ev.RESPELLED] == ["Stefen", "Michael", "DOE"]
    assert person[ev.TYPO] != person[ev.AS_LISTED]
    org = ev.alterations(["Acme", "Trading"], ORGANISATION, rng)
    assert org[ev.ENDING][:2] == ["Acme", "Trading"]
    assert org[ev.ENDING][2] in ev.ENDINGS
    assert ev.DROPPED not in org
    assert ev._respell(["Bxz", "Wrt"]) is None


@pytest.mark.parametrize("seed", range(20))
def test_a_typo_changes_one_place(seed: int) -> None:
    word = "KESTREL"
    typo = ev._typo(word, random.Random(seed))  # noqa: S311 - not security
    assert typo != word
    assert typo[0] == "K"
    assert abs(len(typo) - len(word)) <= 1


def test_choose_follows_the_rule() -> None:
    points: list[dict[str, object]] = [
        {"threshold": 0.85, "false_alarms_per_1000": 5.0},
        {"threshold": 0.90, "false_alarms_per_1000": 2.0},
        {"threshold": 0.95, "false_alarms_per_1000": 0.5},
    ]
    assert ev.choose(points) == 0.90
    assert ev.choose(points, budget=0.1) == ev.THRESHOLDS[-1]


def tiny_population(seed: int) -> list[ev.Customer]:
    return [
        ev.Customer("Mary Johnson", PERSON, 1980, None),
        ev.Customer("Zebediah Morrow", PERSON, 1990, None),  # namesake, cleared by birth year
        ev.Customer("Zebediah Morrow", PERSON, 1961, None),  # namesake, same age: an alert
        ev.Customer("Garcia LLC", ORGANISATION, None, "us"),
    ]


def test_evaluate_end_to_end(tmp_path: Path) -> None:
    lines: list[str] = []
    result = ev.evaluate(ev.TUNE, rows(), population=tiny_population, log=lines.append)
    assert len(lines) == 3
    at = result["at_threshold"]
    assert isinstance(at, dict)
    by = at["caught_by_alteration"]
    assert by[ev.AS_LISTED] == 1.0
    assert by[ev.ALPHABET] == 1.0  # Latin name found through the Arabic-only index
    assert result["made_up_customers"] == 4
    assert len(result["curve"]) == len(ev.THRESHOLDS)  # type: ignore[arg-type]
    fixed = ev.evaluate(ev.TEST, rows(), 0.9, population=tiny_population, log=lines.append)
    assert fixed["threshold"] == 0.9
    assert fixed["threshold_was"] == "fixed in advance"
    json.dumps(result)  # the result can be saved as it is
    top = next(p for p in result["curve"] if p["threshold"] == 0.9)  # type: ignore[attr-defined]
    # "Zebediah Morrow" scores 0.92 against "QUORVANnn, Zebediah Morrow" (one word missing):
    # 2 name hits; the one born 1990 is cleared, the one born 1961 is not
    assert top["name_hits_per_1000_before_second_check"] == 500.0
    assert top["false_alarms_per_1000"] == 250.0


def test_the_test_half_needs_a_threshold() -> None:
    with pytest.raises(SystemExit):
        ev.main(["--half", "test"])
