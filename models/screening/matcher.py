"""Sanctions screening: find listed names that look like a customer's or payee's name.

How a name is checked (ADR 0009):

1. **Find candidates fast.** Every listed name is indexed by each of its words' three keys
   (the word, its sounds-alike code, its consonant skeleton; see `names.py`). A name to check
   looks up its own keys and gets the listed names that share at least one; very common keys
   (like "MOHAMMED" or "AL") only count when the name has nothing rarer to go on.
2. **Score each candidate four ways,** each from 0 to 1, words in any order:
   - **exact:** the same words;
   - **close spelling:** each word against its best partner by Jaro-Winkler similarity (high
     when the letters mostly agree, especially at the start), so typos still score high;
   - **sounds alike:** the share of words with the same sounds-alike code;
   - **other alphabet:** the share of words with the same consonant skeleton.
   A missing word (a dropped middle name) costs a little, not everything.
3. **The best of the four is the score,** and the hit records which way matched, so an analyst
   sees why a name was flagged. The threshold that turns a score into an alert is chosen in
   step 3 on half of the listed names and tested once on the other half.

All results are about simulated names (Faker): no real private person is ever screened.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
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


@dataclass(frozen=True)
class Listed:
    """One listed name (an entry's main name or one of its aliases)."""

    entry_id: str
    source: str
    kind: str  # "person" or "organisation"
    name: Name


@dataclass(frozen=True)
class Hit:
    entry_id: str
    source: str
    listed_name: str
    score: float
    method: str  # which way matched best
    scores: dict[str, float]


def _aligned(a: Sequence[str], b: Sequence[str], same: bool) -> float:
    """Average over the shorter name's words of the best partner in the longer name, minus the
    cost of the longer name's extra words. `same=True` counts only equal keys (1 or 0)."""
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    if not short:
        return 0.0
    if same:
        pool = Counter(long_)
        found = 0
        for w in short:
            if pool[w] > 0:
                pool[w] -= 1
                found += 1
        best = found / len(short)
    else:
        best = sum(max(JaroWinkler.similarity(w, x) for x in long_) for w in short) / len(short)
    cost = MISSING_WORD_COST if len(short) >= 2 else MISSING_WORD_COST_ONE_WORD
    return max(0.0, best - cost * (len(long_) - len(short)))


def compare(query: Name, listed: Name) -> dict[str, float]:
    """The four scores (0-1) of one pair of names."""
    exact = float(sorted(query.words) == sorted(listed.words))
    return {
        EXACT: exact,
        SPELLING: _aligned(query.words, listed.words, same=False),
        SOUND: _aligned(query.sounds, listed.sounds, same=True),
        # skeletons are only for names written in another alphabet ("PUTIN" is not "POTANIN")
        ALPHABET: _aligned(query.skeletons, listed.skeletons, same=True)
        if query.foreign or listed.foreign
        else 0.0,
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
                    entry.entry_id, entry.source, entry.name.raw, round(score, 4), method, scores
                )
        return sorted(best.values(), key=lambda h: (-h.score, h.entry_id))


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


def from_rows(rows: Iterable[Row]) -> Screener:
    """A screener from listed-name rows."""
    return Screener(
        Listed(r.entry_id, r.source, r.kind, Name.of(r.name, organisation=r.kind == ORGANISATION))
        for r in rows
    )
