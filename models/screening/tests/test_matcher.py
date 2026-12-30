"""Name tidying and the screening matcher. Invented listed names only."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from models.screening import matcher, names
from models.screening.matcher import ALPHABET, EXACT, SOUND, SPELLING, Screener, from_rows


@dataclass(frozen=True)
class Row:
    entry_id: str
    source: str
    kind: str
    name: str
    birth_date: str = ""
    countries: str = ""


LISTED = [
    Row("ofac:1", "ofac", "person", "DOE, Johnathan Michael", "1960;1961-05-02"),
    Row("ofac:2", "ofac", "organisation", "EXAMPLE TRADING CO., LTD.", "", "cuba;ir"),
    Row("os:3", "opensanctions", "person", "Иван Петров"),
    Row("os:4", "opensanctions", "person", "محمد عبد الله"),
    Row("os:5", "opensanctions", "person", "Johnathan"),
    Row("os:6", "opensanctions", "person", "Potanin Vladimir"),
]


@pytest.fixture(scope="module")
def screener() -> Screener:
    return from_rows(LISTED)


def test_names_are_tidied_the_same_way() -> None:
    assert names.latin("Doe-Smith, José O'Neil") == "DOE SMITH JOSE ONEIL"
    assert names.words("Mr J. Doe") == ("J", "DOE")
    assert names.words("Example Trading Co., Ltd.", organisation=True) == ("EXAMPLE", "TRADING")
    assert names.words("The Company Ltd", organisation=True) == ("THE", "COMPANY", "LTD")
    assert names.sound("MOHAMMED") == names.sound("MUHAMMAD")
    assert names.sound("D") == "D"
    assert names.sound("1970") == "1970"
    assert names.skeleton("MOHAMMED") == names.skeleton("MHMD") == "MHMD"
    assert names.skeleton("ABDALLAH") == "BDLH"
    assert names.skeleton("YUSUF") == names.skeleton("YWSF") == "SF"
    assert names.skeleton("DOE") == "DOE"  # too short to have a skeleton
    assert names.no_vowels("محمد")
    assert not names.no_vowels("Иван")


def test_exact_match_in_any_order_with_titles_and_endings(screener: Screener) -> None:
    hit = screener.check("Mr Johnathan Michael Doe", "person")[0]
    assert (hit.entry_id, hit.score, hit.method) == ("ofac:1", 1.0, EXACT)
    hit = screener.check("Example Trading Company", "organisation")[0]
    assert (hit.entry_id, hit.method) == ("ofac:2", EXACT)


def test_typos_and_sound_alikes_still_score_high(screener: Screener) -> None:
    typo = screener.check("Jonathan Micheal Doe", "person")[0]
    assert typo.entry_id == "ofac:1"
    assert typo.score > 0.9
    assert typo.method in (SPELLING, SOUND)


def test_a_dropped_middle_name_costs_a_little(screener: Screener) -> None:
    hit = screener.check("Johnathan Doe", "person")[0]
    assert hit.entry_id == "ofac:1"
    assert hit.score == pytest.approx(1 - matcher.MISSING_WORD_COST)


def test_each_listed_word_partners_only_one_word() -> None:
    # "Wilson & Wilson" must not use the single WILSON of "BOB WILSON" twice (found in step 3)
    one = from_rows([Row("os:9", "opensanctions", "organisation", "BOB WILSON")])
    hits = one.check("Wilson & Wilson", "organisation")
    assert hits[0].score < 0.9


def test_one_word_inside_a_longer_name_is_a_weak_match(screener: Screener) -> None:
    hits = screener.check("Johnathan Smith", "person")
    lone = next(h for h in hits if h.entry_id == "os:5")
    assert lone.score == pytest.approx(1 - matcher.MISSING_WORD_COST_ONE_WORD)


def test_other_alphabets_are_matched(screener: Screener) -> None:
    cyrillic = screener.check("Ivan Petrov", "person")[0]
    assert (cyrillic.entry_id, cyrillic.score) == ("os:3", 1.0)
    arabic = screener.check("Mohammed Abd Allah", "person")[0]
    assert arabic.entry_id == "os:4"
    assert arabic.method == ALPHABET
    assert arabic.score > 0.9  # "ABD" -> "BD": a two-letter skeleton counts 0.9


def test_skeletons_only_for_scripts_without_vowels(screener: Screener) -> None:
    hits = screener.check("Putin Vladimir", "person")
    potanin = next(h for h in hits if h.entry_id == "os:6")
    assert potanin.scores[ALPHABET] == 0.0  # Latin names never match by skeleton
    assert potanin.score < 0.95


def test_kind_filter_threshold_and_one_hit_per_entry(screener: Screener) -> None:
    assert screener.check("Example Trading", "person") == []
    assert all(h.score >= 0.9 for h in screener.check("Jon Doe", threshold=0.9))
    ids = [h.entry_id for h in screener.check("Johnathan Doe")]
    assert len(ids) == len(set(ids))
    assert screener.check("Zzyzx Qwerty") == []


def test_only_common_keys_still_find_the_rarest(
    screener: Screener, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(matcher, "COMMON_KEY", 0)  # every key counts as common
    assert screener.check("Johnathan Michael Doe", "person")[0].entry_id in {"ofac:1", "os:5"}


def test_the_second_check_clears_only_what_cannot_be_the_same_party(screener: Screener) -> None:
    alerts, cleared = screener.screen("Johnathan Michael Doe", "person", 0.9, birth_year=1990)
    assert [h.entry_id for h, _ in cleared] == ["ofac:1"]
    assert "listed person born 1960, 1961" in cleared[0][1]
    assert alerts == []
    alerts, cleared = screener.screen("Johnathan Michael Doe", "person", 0.9, birth_year=1962)
    assert [h.entry_id for h in alerts] == ["ofac:1"]  # within 2 years: an analyst looks
    alerts, _ = screener.screen("Johnathan Michael Doe", "person", 0.9)  # no birth year given
    assert [h.entry_id for h in alerts] == ["ofac:1"]
    alerts, cleared = screener.screen("Example Trading", "organisation", 0.9, country="us")
    assert alerts == []
    assert "only in cuba, ir" in cleared[0][1]
    alerts, _ = screener.screen("Example Trading", "organisation", 0.9, country="cuba")
    assert [h.entry_id for h in alerts] == ["ofac:2"]
    alerts, _ = screener.screen("Ivan Petrov", "person", 0.9, birth_year=1990)
    assert [h.entry_id for h in alerts] == ["os:3"]  # no listed birth year: never cleared
