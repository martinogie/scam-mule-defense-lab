# ADR 0009: Sanctions screening: four ways to match a name, best one wins

- **Status:** proposed (29 Dec 2026)
- **Deciders:** Martins Ogiekpolor
- **Builds on:** ADR 0006 (sanctions screening belongs to this project), Phase 7 plan (approved
  29 Dec 2026)

The lists are real (OFAC SDN and OpenSanctions' sanctions lists, `intel/sanctions.py`). The names
screened are the simulator's made-up names (Faker): no real private person is ever screened.

## Context

A bank must not pay or serve anyone on a sanctions list. Phase 7 screens every customer when they
join and every new payee's name. The same person is written in many ways: "DOE, John" and "John
Doe"; "Jon Doe" (a typo); "Muhammad" and "Mohammed" (the same sound); "Иван Петров" and "Ivan
Petrov" (another alphabet); "محمد" (Arabic, where short vowels are usually not written). A screen
that only catches exact names misses most of these. A screen that flags everything close drowns
analysts in false alarms: every "Mohammed" on the list would flag every customer called Mohammed.

The lists hold 84,842 listed people and organisations with 321,486 names (30 Dec 2026), 92,456 of
them in other alphabets.

## What matters

1. **Catch altered names:** typos, reordered words, dropped middle names, sound-alikes and other
   alphabets.
2. **Few false alarms** per 1,000 customers: each one costs an analyst's time and annoys a customer.
3. **Explainable:** every hit says which listed name it matched and how, so an analyst can judge it.
4. **Fast enough** for 250,000 customers in a batch and one new payee at a time in a payment.
5. **Free and open licences** that suit an MIT repository.

## Options considered

- **Exact match only.** Simple and fast, no false alarms from near-matches, but misses every typo
  and every other spelling.
- **One fuzzy score** (for example Levenshtein distance on the whole name). Catches typos, but
  "Mohammed" vs "Muhammad" and other alphabets score low, and word order changes the score.
- **Four scores, the best one wins (chosen):** exact (same words, any order), close spelling
  (Jaro-Winkler per word), sounds alike (metaphone code per word) and other alphabet (consonant
  skeleton per word, only for scripts that leave vowels out). Each catches a different kind of
  alteration; the hit records which one matched.
- **A trained model** (learning which pairs are the same person). Needs labelled pairs, which
  don't exist here except the ones we make up, and is harder to explain to an analyst.
- **OpenSanctions' own matcher** (yente / nomenklatura). Strong, but a large service with its own
  index; screening is a small, explainable part of this project.

## Decision

- **Tidying** (`models/screening/names.py`): other alphabets to Latin letters with `anyascii`
  (ISC licence; `unidecode` is GPL), capitals, accents and punctuation removed, titles dropped, and
  for organisations legal endings ("LLC", "Ltd") dropped. Words compared in any order.
- **Candidates** (`models/screening/matcher.py`): every listed name is indexed by each word's
  three keys (the word, its metaphone code, its consonant skeleton). A name to check gets the
  listed names sharing a key. Keys shared by more than 2,000 listed names (like "MOHAMMED") only
  count when nothing rarer is there, so a common first name alone doesn't pull in thousands.
- **Scores**, each 0 to 1, best one wins:
  - exact: the same words;
  - close spelling: each word of the shorter name against its best partner (Jaro-Winkler);
  - sounds alike: the share of words with the same metaphone code;
  - other alphabet: the share of words with the same consonant skeleton, only when one of the two
    names is written in Arabic, Hebrew, Persian or a similar script (for Latin names the skeleton
    would make "PUTIN" equal "POTANIN").
  - A longer name's extra words cost 0.08 each (a dropped middle name), or 0.25 each when the
    shorter name is a single word ("JOHN" inside "JOHN DOE" is weak evidence).
- **Kind:** customers who are people are checked against listed people, businesses against listed
  organisations; payees against both.
- **Threshold:** chosen in step 3 on half of the listed names (altered-name test, false alarms on
  the made-up customers), written down before it is tested once on the other half.
- Codes shorter than two letters (initials) keep the word itself, so "DOE" can't match the initial
  "D" by sound.

## Consequences

- Each hit carries the listed entry, the listed name, the four scores and the method that won, so
  the fraud-ops queue (step 5) can show an analyst why a name was flagged.
- Speed on the PC: building the index takes about 20 seconds; one check takes a few milliseconds.
- Transliteration is only as good as `anyascii`: Chinese names come out as run-together syllables
  ("JinZhengEn"), so Chinese-script names will mostly be caught through their Latin aliases on the
  lists, not their own script. Step 3 reports results by alteration type and script.
- Birth dates and countries on the lists are not used for scoring; the analyst sees them when
  reviewing a hit.
- The lists change: `intel.sanctions --refresh` downloads them again; results state the list date.

## Conclusion

_To be written by Martins in his own words._
