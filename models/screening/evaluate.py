"""The altered-name test: how many listed names the screen catches, and how many false alarms it
raises on the simulated bank's made-up customers, at each threshold.

Plan: docs/experiments/phase7_screening_plan.md (written before the test half was run).

- **Two halves.** Listed entries are split in two by a fixed fingerprint of their id: the
  threshold is chosen on the "tune" half and tested once on the "test" half.
- **Altered names.** For a sample of listed people and organisations in a half, the entry's main
  Latin-letter name is turned into the name a customer or payee might give, then altered in one of
  the ways below. Each altered name is screened as a customer would be; it counts as caught if the
  same listed entry scores at or above the threshold. The alterations are the standard ones that
  public guidance on screening tests describes (spelling, order, missing parts, other alphabets);
  they say nothing about any real screening system.
- **Other alphabet.** For entries listed both in Latin letters and in another alphabet, the Latin
  name is screened against an index holding only the other-alphabet names, so the only way to
  catch it is to match across alphabets.
- **False alarms.** Made-up customers (people) and businesses, drawn with the simulator's own name
  generator (`scamsim.names`, Faker lists) from a different seed for each half. None is on any
  list, so every hit at or above the threshold is a false alarm.

Run it (the PC; about 15 minutes a half):
    uv run python -m models.screening.evaluate --half tune --on-pc
    uv run python -m models.screening.evaluate --half test --threshold <chosen> --on-pc
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from intel.sanctions import ListedName, read_names
from models.screening.matcher import BIRTH_YEAR_GAP, ORGANISATION, PERSON, Screener, from_rows
from scamsim import names as fake
from scamsim.schedule_guard import run_heavy_job

TUNE, TEST = "tune", "test"
SEEDS = {TUNE: 20261229, TEST: 20261230}  # different made-up customers for each half
ENTRIES_PER_KIND = 1_500  # listed entries sampled per kind (people, organisations) per half
FAKE_PEOPLE, FAKE_BUSINESSES = 50_000, 10_000
THRESHOLDS = tuple(round(0.80 + 0.01 * i, 2) for i in range(21))  # 0.80 ... 1.00
FALSE_ALARM_BUDGET_PER_1000 = 2.0  # the selection rule (plan, sections 3 and 6)
LIST_YEAR = 2026  # made-up customers' birth years are counted back from this

AS_LISTED, TYPO, DROPPED, REORDERED = "as listed", "typo", "dropped middle name", "reordered"
RESPELLED, INITIAL, ENDING, ALPHABET = (
    "respelled (sounds alike)",
    "first name as initial",
    "legal ending changed",
    "other alphabet",
)
# Common spelling variants of the same sound (public, generic examples).
RESPELLINGS = (
    ("PH", "F"), ("CK", "K"), ("OU", "U"), ("KH", "H"), ("MM", "M"), ("SS", "S"), ("LL", "L"),
    ("TT", "T"), ("EE", "I"), ("Q", "K"), ("Y", "I"), ("U", "OO"), ("O", "U"), ("E", "I"),
)  # fmt: skip
ENDINGS = ("LLC", "Ltd", "Inc", "Co", "Corp")


def half_of(entry_id: str) -> str:
    """A fixed coin toss per entry: the same entry is always in the same half."""
    return TUNE if hashlib.sha256(entry_id.encode()).digest()[0] % 2 == 0 else TEST


def as_written(name: str) -> list[str]:
    """How a customer would write a listed name: "DOE, John Michael" -> John Michael DOE."""
    if name.count(",") == 1:
        last, first = (p.strip() for p in name.split(","))
        name = f"{first} {last}"
    return name.replace(",", " ").split()


def _typo(word: str, rng: random.Random) -> str:
    i = rng.randrange(1, len(word) - 1)
    op = rng.choice(("swap", "drop", "double", "change"))
    if op == "swap":
        return word[:i] + word[i + 1] + word[i] + word[i + 2 :]
    if op == "drop":
        return word[:i] + word[i + 1 :]
    if op == "double":
        return word[:i] + word[i] + word[i:]
    letter = rng.choice([c for c in "ABCDEFGHIJKLMNOPRSTUVWZ" if c != word[i].upper()])
    return word[:i] + (letter if word[i].isupper() else letter.lower()) + word[i + 1 :]


def _respell(words: list[str]) -> list[str] | None:
    for old, new in RESPELLINGS:
        for i, w in enumerate(words):
            if old in w.upper() and len(w) >= 3:
                start = w.upper().index(old)
                swapped = (
                    w[:start] + (new if w[start].isupper() else new.lower()) + w[start + len(old) :]
                )
                return [*words[:i], swapped, *words[i + 1 :]]
    return None


def alterations(words: list[str], kind: str, rng: random.Random) -> dict[str, list[str]]:
    """The altered versions of one name that apply to it."""
    out: dict[str, list[str]] = {AS_LISTED: words, REORDERED: [words[-1], *words[:-1]]}
    long_words = [i for i, w in enumerate(words) if len(w) >= 4]
    if long_words:
        i = rng.choice(long_words)
        out[TYPO] = [*words[:i], _typo(words[i], rng), *words[i + 1 :]]
    if (respelled := _respell(words)) is not None:
        out[RESPELLED] = respelled
    if kind == PERSON and len(words) >= 3:
        out[DROPPED] = [words[0], *words[2:]]
    if kind == PERSON:
        out[INITIAL] = [words[0][0], *words[1:]]
    if kind == ORGANISATION:
        out[ENDING] = [*words, rng.choice(ENDINGS)]
    return out


def _latin_only(name: str) -> bool:
    return all(ord(c) <= 0x24F for c in name if c.isalpha())


@dataclass(frozen=True)
class Case:
    entry_id: str
    kind: str
    source: str
    alteration: str
    query: str
    # the planted customer's details: the listed party's own (its first known birth year or
    # country), so the second check sees the truth, as it would for an honest application
    birth_year: int | None = None
    country: str | None = None


def _details(r: ListedName) -> tuple[int | None, str | None]:
    year = next((int(p[:4]) for p in r.birth_date.split(";") if p[:4].isdigit()), None)
    country = next((c for c in r.countries.split(";") if c), None)
    return (year, None) if r.kind == PERSON else (None, country)


def cases(rows: Sequence[ListedName], half: str, seed: int) -> list[Case]:
    """Altered names of a sample of the half's listed people and organisations."""
    primary = {
        r.entry_id: r
        for r in rows
        if r.name_type == "primary" and _latin_only(r.name) and len(as_written(r.name)) >= 2
    }
    out: list[Case] = []
    rng = random.Random(seed)  # noqa: S311 - a test sample, not security
    for kind in (PERSON, ORGANISATION):
        pool = sorted(e for e, r in primary.items() if r.kind == kind and half_of(e) == half)
        for entry in rng.sample(pool, min(ENTRIES_PER_KIND, len(pool))):
            r = primary[entry]
            for alteration, words in alterations(as_written(r.name), kind, rng).items():
                out.append(Case(entry, kind, r.source, alteration, " ".join(words), *_details(r)))
    return out


def alphabet_cases(rows: Sequence[ListedName], half: str, seed: int) -> list[Case]:
    """Latin names of entries that are also listed in another alphabet (Arabic, Cyrillic...)."""
    latin: dict[str, ListedName] = {}
    other: set[str] = set()
    for r in rows:
        if half_of(r.entry_id) != half:
            continue
        if _latin_only(r.name):
            if r.name_type == "primary" or r.entry_id not in latin:
                latin[r.entry_id] = r
        else:
            other.add(r.entry_id)
    pool = sorted(e for e in other if e in latin and len(as_written(latin[e].name)) >= 2)
    picked = random.Random(seed).sample(  # noqa: S311 - not security
        pool, min(2 * ENTRIES_PER_KIND, len(pool))
    )
    return [
        Case(
            e,
            latin[e].kind,
            latin[e].source,
            ALPHABET,
            " ".join(as_written(latin[e].name)),
            *_details(latin[e]),
        )
        for e in picked
    ]


def target_score(screener: Screener, case: Case) -> float:
    """The best score the case's own listed entry gets as an alert (0 if not found or cleared)."""
    alerts, _ = screener.screen(case.query, case.kind, 0.0, case.birth_year, case.country)
    return max((h.score for h in alerts if h.entry_id == case.entry_id), default=0.0)


@dataclass(frozen=True)
class Customer:
    name: str
    kind: str
    birth_year: int | None
    country: str | None


def fake_population(seed: int) -> list[Customer]:
    """Made-up customers (with a birth year, ages 18-89) and US businesses, from the
    simulator's name generator."""
    rng = np.random.default_rng(seed)
    people = fake.draw_people(FAKE_PEOPLE, rng)
    born = LIST_YEAR - rng.integers(18, 90, size=FAKE_PEOPLE)
    businesses = fake.draw_businesses(FAKE_BUSINESSES, rng)
    return [Customer(people.full(i), PERSON, int(born[i]), None) for i in range(FAKE_PEOPLE)] + [
        Customer(businesses.full(i), ORGANISATION, None, "us") for i in range(FAKE_BUSINESSES)
    ]


def top_scores(screener: Screener, c: Customer) -> tuple[float, float, str]:
    """(best name score, best score left after the second check, that listed name)."""
    alerts, cleared = screener.screen(c.name, c.kind, 0.0, c.birth_year, c.country)
    name_only = max([h.score for h in alerts] + [h.score for h, _ in cleared], default=0.0)
    return (
        name_only,
        (alerts[0].score if alerts else 0.0),
        (alerts[0].listed_name if alerts else ""),
    )


def curve(
    scored: Sequence[tuple[Case, float]],
    alarms: Sequence[float],
    name_only: Sequence[float] = (),
) -> list[dict[str, object]]:
    """Catches (overall and by alteration) and false alarms per 1,000 at each threshold: after
    the second check, and on names alone."""
    by_type: dict[str, list[float]] = defaultdict(list)
    for case, score in scored:
        by_type[case.alteration].append(score)
    rows = []
    for t in THRESHOLDS:
        caught = {k: round(float(np.mean([s >= t for s in v])), 4) for k, v in by_type.items()}
        row: dict[str, object] = {
            "threshold": t,
            "caught": round(float(np.mean([s >= t for _, s in scored])), 4),
            "caught_by_alteration": dict(sorted(caught.items())),
            "false_alarms_per_1000": round(1000 * float(np.mean([a >= t for a in alarms])), 3),
        }
        if name_only:
            row["name_hits_per_1000_before_second_check"] = round(
                1000 * float(np.mean([a >= t for a in name_only])), 3
            )
        rows.append(row)
    return rows


def choose(
    points: Iterable[dict[str, object]], budget: float = FALSE_ALARM_BUDGET_PER_1000
) -> float:
    """The selection rule: the lowest threshold whose false alarms (after the second check) stay
    within the budget (lowest = catches the most). If none does, the highest threshold."""
    ok = [p for p in points if float(p["false_alarms_per_1000"]) <= budget]  # type: ignore[arg-type]
    if not ok:
        return THRESHOLDS[-1]
    return min(float(p["threshold"]) for p in ok)  # type: ignore[arg-type]


def evaluate(
    half: str,
    rows: Sequence[ListedName],
    threshold: float | None = None,
    population: Callable[[int], list[Customer]] = fake_population,
    log: Callable[[str], None] = print,
) -> dict[str, object]:
    seed = SEEDS[half]
    start = time.time()
    screener = from_rows(rows)
    other = from_rows(r for r in rows if not _latin_only(r.name))
    log(f"indexes built in {time.time() - start:.0f} s")
    scored = [(c, target_score(screener, c)) for c in cases(rows, half, seed)]
    scored += [(c, target_score(other, c)) for c in alphabet_cases(rows, half, seed)]
    log(f"{len(scored)} altered names screened ({time.time() - start:.0f} s)")
    pop = population(seed)
    tops = [top_scores(screener, c) for c in pop]
    log(f"{len(pop)} made-up customers screened ({time.time() - start:.0f} s)")
    points = curve(scored, [a for _, a, _ in tops], [n for n, _, _ in tops])
    chosen = choose(points) if threshold is None else threshold
    at = next(p for p in points if p["threshold"] == chosen)
    by_source: dict[str, list[float]] = defaultdict(list)
    for case, score in scored:
        by_source[f"{case.source}/{case.kind}"].append(score)
    examples = sorted(
        ((a, c.name, listed) for (_, a, listed), c in zip(tops, pop, strict=True) if a >= chosen),
        reverse=True,
    )[:10]
    return {
        "note": (
            "Real sanctions lists (OFAC SDN, OpenSanctions); altered names built from them; "
            "false alarms counted on made-up (Faker) customers. Not a test of any real system."
        ),
        "half": half,
        "threshold": chosen,
        "threshold_was": "chosen by the rule" if threshold is None else "fixed in advance",
        "false_alarm_budget_per_1000": FALSE_ALARM_BUDGET_PER_1000,
        "birth_year_gap": BIRTH_YEAR_GAP,
        "at_threshold": at,
        "caught_by_list_and_kind": {
            k: round(float(np.mean([s >= chosen for s in v])), 4)
            for k, v in sorted(by_source.items())
        },
        "altered_names": len(scored),
        "cases_by_alteration": {
            k: sum(c.alteration == k for c, _ in scored)
            for k in sorted({c.alteration for c, _ in scored})
        },
        "made_up_customers": len(pop),
        "false_alarm_examples": [
            {"score": a, "made_up_name": n, "listed_name": listed} for a, n, listed in examples
        ],
        "curve": points,
        "seconds": round(time.time() - start),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Altered-name test for sanctions screening.")
    parser.add_argument("--half", choices=(TUNE, TEST), required=True)
    parser.add_argument("--threshold", type=float, help="fixed threshold (the test half)")
    parser.add_argument("--out", type=Path)
    parser.add_argument(
        "--on-pc", action="store_true", help="PC-only job: allowed in a quiet window"
    )
    args = parser.parse_args(argv)
    if args.half == TEST and args.threshold is None:
        parser.error("the test half needs the threshold chosen on the tune half (--threshold)")
    out = args.out or Path(f"docs/experiments/phase7_screening_{args.half}.json")

    def work() -> None:
        result = evaluate(args.half, read_names(), args.threshold)
        text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
        out.write_text(text, encoding="utf-8", newline="\n")
        at = result["at_threshold"]
        print(f"{args.half}: threshold {result['threshold']}: {at}")

    if args.on_pc:
        work()
        return 0
    return run_heavy_job("Sanctions screening evaluation", work)


if __name__ == "__main__":  # pragma: no cover - thin command-line wrapper
    sys.exit(main())
