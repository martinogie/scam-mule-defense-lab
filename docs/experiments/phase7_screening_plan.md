# Phase 7 step 3: sanctions screening test plan

*Written 29 December 2026, before any screening result was computed. Code:
`models/screening/evaluate.py`; matcher: ADR 0009.*

The lists are real (OFAC SDN list published 18 Dec 2026; OpenSanctions sanctions collection,
retrieved 30 Dec 2026). The customers are made up (the simulator's Faker name generator). No real
private person is screened.

## 1. What is measured

- **Caught:** the share of altered listed names whose own listed entry scores at or above the
  threshold.
- **False alarms per 1,000:** the share of made-up customers and businesses with any hit at or
  above the threshold. None of them is on any list, so every such hit is a false alarm.
- Both across thresholds 0.80 to 1.00 in steps of 0.01: the catches-versus-false-alarms curve.

## 2. The data

- **Two halves of the lists.** Each listed entry goes to the "tune" or the "test" half by a fixed
  fingerprint of its id (SHA-256, first byte even or odd). The threshold is chosen on the tune half
  only. The test half is run **once**, with the threshold fixed in advance.
- **Altered names**, per half: up to 1,500 listed people and 1,500 listed organisations whose main
  name is in Latin letters with at least two words, sampled with a fixed seed. Each name is first
  written as a customer would write it ("DOE, John" becomes "John DOE"), then:
  1. as listed (the control);
  2. one typo (two letters swapped, one dropped, one doubled or one changed);
  3. words reordered;
  4. respelled with a common sound-alike spelling (for example "PH" as "F", "OU" as "U");
  5. people: the first name as an initial;
  6. people with three or more words: the middle name dropped;
  7. organisations: a legal ending added ("LLC", "Ltd", ...).
- **Other alphabet**, per half: up to 3,000 entries listed both in Latin letters and in another
  alphabet. The Latin name is screened against an index holding only the other-alphabet names, so
  it can only be caught by matching across alphabets.
- **Made-up customers:** 50,000 people and 10,000 businesses from the simulator's name generator,
  with a different seed for each half (tune 20261229, test 20261230). People are checked against
  listed people and businesses against listed organisations, as customers will be.

## 3. The selection rule (fixed now)

**The threshold is the lowest one (of 0.80, 0.81, ..., 1.00) at which the tune half's made-up
customers raise at most 2 false alarms per 1,000.** The lowest such threshold catches the most.
If none qualifies, the threshold is 1.00.

Why 2 per 1,000: screening the bank's 250,000 customers at that rate gives about 500 alerts once,
then about one alert a week from new joiners (about 25,000 a year) and a handful a day from new
payees. A small fraud-ops team can review that. A real bank sets this budget from its own staffing
and risk appetite; this one is an assumption, written down before the results.

## 4. What is reported

- The curve for the tune half, the chosen threshold, and catches by alteration type and by list
  (OFAC / OpenSanctions, people / organisations).
- The test half's catches and false alarms at that threshold, from its one run, side by side
  with the tune half's.
- Up to 10 of the highest-scoring false alarms, to show what they look like.

## 5. Limits stated in advance

- The made-up customers are pairings of common US first and last names (Faker). A real US bank's
  customers are more varied; with more Arabic, Russian or Chinese names among them, false alarms
  would be higher. The false-alarm figure is a lower bound for a real customer base.
- The alterations are the kinds public guidance on screening tests describes. They are not a model
  of how anyone actually changes their name, and catches on them are not a promise about any
  real case.
- Birth dates and countries are not used for scoring (ADR 0009); a real screen would use them to
  clear many false alarms.
