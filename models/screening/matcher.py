"""Sanctions screening: find listed names that look like a customer's or payee's name.

How a name is checked (ADR 0009):

1. **Find candidates fast.** Every listed name is indexed by each of its words' three keys
   (the word, its sounds-alike code, its consonant skeleton; see `names.py`). A name to check
   looks up its own keys and gets the listed names that share at least one; very common keys
   (like "MOHAMMED" or "AL") only count when the name has nothing rarer to go on.
2. **Score each candidate four ways,** each from 0 to 1, words in any order:
   - **exact:** the same words;
   - **close spelling:** each word against its best partner by Jaro-Winkler similarity (high
     when the letters mostly agree, especially at the start), so typos still score high; a lone
     initial against a word starting with it counts 0.9;
   - **sounds alike:** as close spelling, but a word pair with the same sounds-alike code gets
     its score raised halfway to 1 (the code is evidence, not proof);
   - **other alphabet:** the share of words with the same consonant skeleton.
   A missing word (a dropped middle name) costs a little, not everything.
3. **The best of the four is the score,** and the hit records which way matched, so an analyst
   sees why a name was flagged. The threshold that turns a score into an alert is chosen in
   step 3 on half of the listed names and tested once on the other half.
4. **A second check clears hits that can't be the same party** (`clear`), as banks do with
   other identifying details: a listed person whose every known birth year is more than
   `BIRTH_YEAR_GAP` years from the customer's, or a listed organisation registered only outside
   the US when the customer is a US business. Hits without those details are never cleared.
   This relies on the customer's details being accurate, as all such checks do.

All results are about simulated names (Faker): no real private person is ever screened.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Protocol

from rapidfuzz.distance import JaroWinkler

from models.screening.names import Name

EXACT, SPELLING, SOUND, ALPHABET = "exact", "close spelling", "sounds alike", "other alphabet"
METHODS = (EXACT, SPELLING, SOUND, ALPHABET)
PERSON, ORGANISATION, ANY = "person", "organisation", "any"
# A key shared by more listed names than this is too common to find candidates on its own.
COMMON_KEY = 2_000
# Each missing word (the longer name has more) costs this share of the score: a little for a
# dropped middle name, much more when one name is a single word ("JOHN" inside "JOHN DOE").
MISSING_WORD_COST = 0.08
MISSING_WORD_COST_ONE_WORD = 0.25
MAX_CANDIDATES = 400
# The second check: birth years further apart than this can't be the same person. Two years
# allows for lists giving "circa" years and for a birthday around the turn of the year.
BIRTH_YEAR_GAP = 2


@dataclass(frozen=True)
class Listed:
    """One listed name (an entry's main name or one of its aliases)."""

    entry_id: str
    source: str
    kind: str  # "person" or "organisation"
    name: Name
    birth_years: tuple[int, ...] = ()
    countries: tuple[str, ...] = ()


@dataclass(frozen=True)
class Hit:
    entry_id: str
    source: str
    listed_name: str
    score: float
    method: str  # which way matched best
    scores: dict[str, float]
    birth_years: tuple[int, ...] = ()
    countries: tuple[str, ...] = ()


def clear(hit: Hit, birth_year: int | None = None, country: str | None = None) -> str | None:
    """Why a name hit can't be the listed party, or None if it can't be cleared."""
    if (
        birth_year is not None
        and hit.birth_years
        and all(abs(birth_year - y) > BIRTH_YEAR_GAP for y in hit.birth_years)
    ):
        years = ", ".join(str(y) for y in hit.birth_years)
        return f"born {birth_year}; listed person born {years}"
    if country is not None and hit.countries and country not in hit.countries:
        return f"registered in {country}; listed organisation only in {', '.join(hit.countries)}"
    return None


# A lone initial ("J") against a word starting with it ("JOHN"): likely the same, not certain.
INITIAL_SCORE = 0.9
# The same two-letter skeleton ("WOODS" and "DAESH" in Hebrew letters both give "DS"): weak.
SHORT_SKELETON_SCORE = 0.9


def _spelling(a: str, b: str) -> float:
    if (len(a) == 1 or len(b) == 1) and a[0] == b[0]:
        return max(INITIAL_SCORE, JaroWinkler.similarity(a, b))
    return JaroWinkler.similarity(a, b)


def _aligned(short: int, long_: int, score: Callable[[int, int], float]) -> float:
    """Average over the shorter name's words of their partners in the longer name, minus the
    cost of the longer name's extra words. Partners are one-to-one, best pairs first, so
    "WILSON WILSON" can't use the single "WILSON" of "BOB WILSON" twice."""
    if not short:
        return 0.0
    pairs = sorted(((score(i, j), i, j) for i in range(short) for j in range(long_)), reverse=True)
    used_i: set[int] = set()
    used_j: set[int] = set()
    total = 0.0
    for s, i, j in pairs:
        if i in used_i or j in used_j:
            continue
        used_i.add(i)
        used_j.add(j)
        total += s
    best = total / short
    cost = MISSING_WORD_COST if short >= 2 else MISSING_WORD_COST_ONE_WORD
    return max(0.0, best - cost * (long_ - short))


def compare(query: Name, listed: Name) -> dict[str, float]:
    """The four scores (0-1) of one pair of names.

    - close spelling: Jaro-Winkler per word (initials count as 0.9);
    - sounds alike: a word pair with the same sounds-alike code gets its spelling score raised
      halfway to 1, so "MOHAMMED"/"MUHAMMAD" (0.85 -> 0.93) score high but "YVONNE"/"FIONA",
      which share a code but little else, don't (0.6 -> 0.8): the code is evidence, not proof;
    - other alphabet: the share of words with the same consonant skeleton, only when one name is
      written in a script without vowels ("PUTIN" is not "POTANIN").
    """
    a, b = (query, listed) if len(query.words) <= len(listed.words) else (listed, query)
    n, m = len(a.words), len(b.words)

    def spell(i: int, j: int) -> float:
        return _spelling(a.words[i], b.words[j])

    def sound(i: int, j: int) -> float:
        s = spell(i, j)
        return 0.5 + 0.5 * s if a.sounds[i] == b.sounds[j] and len(a.sounds[i]) >= 2 else s

    def bones(i: int, j: int) -> float:
        # a two-letter skeleton ("DS") is shared by chance too often to be a full match
        same = a.skeletons[i] == b.skeletons[j]
        return 0.0 if not same else 1.0 if len(a.skeletons[i]) >= 3 else SHORT_SKELETON_SCORE

    return {
        EXACT: float(sorted(query.words) == sorted(listed.words)),
        SPELLING: _aligned(n, m, spell),
        SOUND: _aligned(n, m, sound),
        ALPHABET: _aligned(n, m, bones) if query.foreign or listed.foreign else 0.0,
    }


def _best(scores: dict[str, float]) -> tuple[float, str]:
    # ties go to the plainest explanation (METHODS order: exact first)
    top = max(scores.values())
    return top, next(m for m in METHODS if scores[m] == top)


def _keys(name: Name, skeletons: bool) -> set[str]:
    keys = {f"w:{w}" for w in name.words} | {f"s:{s}" for s in name.sounds}
    return keys | {f"k:{k}" for k in name.skeletons} if skeletons else keys


class Screener:
    """An index of listed names, and the check of one name against it."""

    def __init__(self, listed: Iterable[Listed]) -> None:
        self.listed = list(listed)
        self.index: dict[str, list[int]] = defaultdict(list)
        for i, entry in enumerate(self.listed):
            for key in _keys(entry.name, skeletons=entry.name.foreign):
                self.index[key].append(i)

    def candidates(self, name: Name, kind: str = ANY) -> list[int]:
        keys = sorted(_keys(name, skeletons=True), key=lambda k: len(self.index.get(k, ())))
        rare = [k for k in keys if 0 < len(self.index.get(k, ())) <= COMMON_KEY]
        use = rare or [k for k in keys if k in self.index][:1]  # only common keys: the rarest
        shared: Counter[int] = Counter()
        for key in use:
            shared.update(self.index[key])
        picked = [i for i, _ in shared.most_common(MAX_CANDIDATES)]
        return [i for i in picked if kind == ANY or self.listed[i].kind == kind]

    def check(self, raw: str, kind: str = ANY, threshold: float = 0.0) -> list[Hit]:
        """Listed names scoring at least `threshold`, best first; one hit per listed entry."""
        query = Name.of(raw, organisation=kind == ORGANISATION)
        best: dict[str, Hit] = {}
        for i in self.candidates(query, kind):
            entry = self.listed[i]
            scores = compare(query, entry.name)
            score, method = _best(scores)
            if score >= threshold and (
                entry.entry_id not in best or score > best[entry.entry_id].score
            ):
                best[entry.entry_id] = Hit(
                    entry.entry_id,
                    entry.source,
                    entry.name.raw,
                    round(score, 4),
                    method,
                    scores,
                    entry.birth_years,
                    entry.countries,
                )
        return sorted(best.values(), key=lambda h: (-h.score, h.entry_id))

    def screen(
        self,
        raw: str,
        kind: str = ANY,
        threshold: float = 0.0,
        birth_year: int | None = None,
        country: str | None = None,
    ) -> tuple[list[Hit], list[tuple[Hit, str]]]:
        """Name hits at or above `threshold`, split into alerts (for an analyst) and hits the
        second check cleared, each with its reason."""
        alerts: list[Hit] = []
        cleared: list[tuple[Hit, str]] = []
        for hit in self.check(raw, kind, threshold):
            reason = clear(hit, birth_year, country if kind != PERSON else None)
            if reason is None:
                alerts.append(hit)
            else:
                cleared.append((hit, reason))
        return alerts, cleared


class Row(Protocol):
    """What a listed-name row must carry (`intel.sanctions.ListedName` does). Read-only, so
    frozen dataclasses fit."""

    @property
    def entry_id(self) -> str: ...
    @property
    def source(self) -> str: ...
    @property
    def kind(self) -> str: ...
    @property
    def name(self) -> str: ...
    @property
    def birth_date(self) -> str: ...
    @property
    def countries(self) -> str: ...


def _years(text: str) -> tuple[int, ...]:
    """'1960-01-01;1961' -> (1960, 1961)."""
    years = {int(p.strip()[:4]) for p in text.split(";") if p.strip()[:4].isdigit()}
    return tuple(sorted(years))


def from_rows(rows: Iterable[Row]) -> Screener:
    """A screener from listed-name rows."""
    return Screener(
        Listed(
            r.entry_id,
            r.source,
            r.kind,
            Name.of(r.name, organisation=r.kind == ORGANISATION),
            _years(r.birth_date),
            tuple(c for c in r.countries.split(";") if c),
        )
        for r in rows
    )
