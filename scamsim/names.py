"""Fake names for simulated people and businesses (hard rule 6: no real personal data).

Names are random combinations from Faker's lists of common US first names, last names and company
endings, weighted by how common each name is. They describe nobody: a simulated "Mary Smith" is a
random pairing, not a record of any real person. They matter later for sanctions screening
(Phase 7), which is only ever run against these synthetic names.

The draws use the simulator's own seeded random stream, not Faker's internal one, so names repeat
exactly from the seed like everything else. Only the indexes into the lists are stored (two small
numbers per person), and `PersonNames.full(i)` builds the text when someone needs to read it.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from faker.providers.company.en_US import Provider as _Company
from faker.providers.person.en_US import Provider as _Person

IntArray = npt.NDArray[np.int32]

FIRST_NAMES: tuple[str, ...] = (*_Person.first_names_female, *_Person.first_names_male)
LAST_NAMES: tuple[str, ...] = tuple(_Person.last_names)
# US company endings only; Faker's list also has the British "PLC" and "Ltd".
SUFFIXES: tuple[str, ...] = tuple(s for s in _Company.company_suffixes if s not in ("PLC", "Ltd"))


def _weights(values: list[float]) -> npt.NDArray[np.float64]:
    w = np.asarray(values, dtype=np.float64)
    return w / w.sum()


# Half the people get a name from the female list and half from the male list.
_FIRST_P = np.concatenate(
    [
        0.5 * _weights(list(_Person.first_names_female.values())),
        0.5 * _weights(list(_Person.first_names_male.values())),
    ]
)
_LAST_P = _weights(list(_Person.last_names.values()))


@dataclass(frozen=True, eq=False)
class PersonNames:
    first: IntArray
    last: IntArray

    def full(self, i: int) -> str:
        return f"{FIRST_NAMES[self.first[i]]} {LAST_NAMES[self.last[i]]}"


@dataclass(frozen=True, eq=False)
class BusinessNames:
    """'<Last> <ending>' or '<Last> & <Last>', e.g. 'Garcia LLC', 'Nguyen & Patel'."""

    first: IntArray
    second: IntArray  # -1 when the name has one surname
    suffix: IntArray  # -1 when the name has two surnames

    def full(self, i: int) -> str:
        if self.second[i] >= 0:
            return f"{LAST_NAMES[self.first[i]]} & {LAST_NAMES[self.second[i]]}"
        return f"{LAST_NAMES[self.first[i]]} {SUFFIXES[self.suffix[i]]}"


def draw_people(n: int, rng: np.random.Generator) -> PersonNames:
    return PersonNames(
        first=rng.choice(len(FIRST_NAMES), size=n, p=_FIRST_P).astype(np.int32),
        last=rng.choice(len(LAST_NAMES), size=n, p=_LAST_P).astype(np.int32),
    )


def draw_businesses(n: int, rng: np.random.Generator) -> BusinessNames:
    first = rng.choice(len(LAST_NAMES), size=n, p=_LAST_P).astype(np.int32)
    partners = rng.random(n) < 0.25  # a quarter are "X & Y"
    second = np.where(partners, rng.choice(len(LAST_NAMES), size=n, p=_LAST_P), -1)
    suffix = np.where(partners, -1, rng.integers(0, len(SUFFIXES), size=n))
    return BusinessNames(first, second.astype(np.int32), suffix.astype(np.int32))
