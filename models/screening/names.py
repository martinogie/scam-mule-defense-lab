"""Tidying names before they are compared, and the keys the matcher compares them by.

The same name is written in many ways: "DOE, John", "John Doe", "Mr J. Doe", "Иван Петров",
"Ivan Petroff". Screening compares names only after tidying them the same way:

1. Other alphabets become Latin letters (anyascii): "Иван Петров" -> "Ivan Petrov".
2. Capitals, accents and punctuation are removed; hyphens and commas become spaces.
3. Titles ("Mr", "Dr") are dropped; for organisations, legal endings ("LLC", "Ltd") too.
4. The words are compared in any order ("DOE JOHN" = "JOHN DOE").

Three keys per word let different kinds of match find each other:
- the word itself (exact and close-spelling matches);
- a sounds-alike code (metaphone): "MOHAMMED" and "MUHAMMAD" both give "MHMT";
- a consonant skeleton (vowels dropped, doubled letters merged), used only for names written in
  scripts that usually leave short vowels out (Arabic, Hebrew, Persian): "محمد" becomes "mhmd",
  the same skeleton as "MOHAMMED". (For Latin names it would make "PUTIN" equal "POTANIN".)
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

import jellyfish
from anyascii import anyascii

TITLES = frozenset({"MR", "MRS", "MS", "MISS", "DR", "PROF", "SIR"})
# Legal endings that say nothing about which organisation it is.
LEGAL_ENDINGS = frozenset(
    {
        "INC", "INCORPORATED", "LLC", "LLP", "LTD", "LIMITED", "CO", "CORP", "CORPORATION",
        "COMPANY", "PLC", "GMBH", "AG", "SA", "SARL", "SRL", "BV", "NV", "JSC", "PJSC", "OJSC",
        "CJSC", "OAO", "ZAO", "OOO", "AO", "PAO", "FZE", "FZCO", "THE", "OF", "AND",
    }
)  # fmt: skip
_NOT_WORD = re.compile(r"[^A-Z0-9 ]+")
# W and Y count as vowels too: Arabic writes the long vowels u and i with the letters waw and ya,
# which come out as W and Y ("يوسف" -> "ywsf" for YUSUF).
_VOWELS = re.compile(r"[AEIOUWY]")
_REPEATS = re.compile(r"(.)\1+")


def latin(name: str) -> str:
    """Latin capitals and spaces only: "Doe-Smith, José" -> "DOE SMITH JOSE"."""
    text = anyascii(unicodedata.normalize("NFKC", name)).upper()
    text = text.replace("'", "").replace("`", "")  # apostrophes join: O'NEIL -> ONEIL
    return " ".join(_NOT_WORD.sub(" ", text).split())


def words(name: str, organisation: bool = False) -> tuple[str, ...]:
    """The name's meaningful words, in their written order."""
    drop = TITLES | (LEGAL_ENDINGS if organisation else frozenset())
    kept = tuple(w for w in latin(name).split() if w not in drop)
    return kept or tuple(latin(name).split())  # a name made only of "endings" keeps them


def sound(word: str) -> str:
    """Sounds-alike code. Numbers, initials and codes shorter than 2 letters keep the word
    itself, so "DOE" (code "T") can't match the initial "D" or any other one-letter code."""
    if word.isdigit() or len(word) < 2:
        return word
    code = jellyfish.metaphone(word)
    return code if len(code) >= 2 else word


def skeleton(word: str) -> str:
    """Consonants only, repeats merged: "MOHAMMED" -> "MHMD", "ABDALLAH" -> "BDLH". The first
    letter goes too if it is a vowel, because Arabic often writes it as a silent letter that
    becomes nothing in Latin letters ("عبد" -> "bd"). Skeletons shorter than 2 letters keep the
    word itself."""
    if word.isdigit() or not word:
        return word
    bones = _REPEATS.sub(r"\1", _VOWELS.sub("", word))
    return bones if len(bones) >= 2 else word


# Scripts that usually leave short vowels out (Hebrew, Arabic incl. Persian and Urdu, Syriac).
# Cyrillic, Greek and the like keep their vowels in Latin letters, so they don't need skeletons.
_NO_VOWEL_SCRIPTS = (
    (0x0590, 0x074F),
    (0x0750, 0x077F),
    (0x08A0, 0x08FF),
    (0xFB1D, 0xFDFF),
    (0xFE70, 0xFEFF),
)


def no_vowels(raw: str) -> bool:
    """Written (partly) in a script that leaves short vowels out: "محمد" -> "mhmd"."""
    return any(lo <= ord(c) <= hi for c in raw for lo, hi in _NO_VOWEL_SCRIPTS)


@dataclass(frozen=True)
class Name:
    """A name ready for comparing."""

    raw: str
    words: tuple[str, ...]
    sounds: tuple[str, ...]
    skeletons: tuple[str, ...]
    foreign: bool  # written in a script without vowels: only then do skeletons count

    @classmethod
    def of(cls, raw: str, organisation: bool = False) -> Name:
        w = words(raw, organisation)
        return cls(
            raw, w, tuple(sound(x) for x in w), tuple(skeleton(x) for x in w), no_vowels(raw)
        )
