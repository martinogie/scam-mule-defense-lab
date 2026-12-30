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

## 6. Amendment, 30 December 2026: a second check before the alert (after the tune results)

*Added after the tune half was run on names alone, and before the test half was run at all.
Decided by Martins on 30 December 2026 (option 1 of three; options in the step 3 report).*

**What the tune half showed** (`phase7_screening_tune_names_only.json`): no threshold meets the
budget on names alone. Even exact matches give 6.2 false alarms per 1,000, because common made-up
names ("William Wilson", "William Brown", "William Marshall") are spelled exactly like real
listed people. No name-only screen can tell such namesakes apart, so the rule as written would
pick 1.00 and catch only exact and reordered names (43%).

**What changes.** Banks don't stop at the name: they compare other identifying details. A name
hit is now **cleared automatically**, before it reaches an analyst, when:

- a listed person's every known birth year is more than 2 years from the customer's; or
- a listed organisation's every known country is outside the US and the customer is a US
  business.

Hits without those details on the list are never cleared. The lists hold them for most entries:
OpenSanctions birth dates for 76% of listed people and countries for 95% of organisations; OFAC
birth years are read from its remarks ("DOB 10 Dec 1948") and countries from its address file
(`ADD.CSV`, now downloaded too).

**In the test:** planted altered names carry the listed party's own first known birth year or
country, so they are never cleared wrongly. Made-up people get a birth year from ages 18-89 (even
spread); made-up businesses are US businesses.

**The rule stays the same, applied after the second check:** the lowest threshold whose false
alarms *left after the second check* stay within 2 per 1,000 on the tune half. The test half is
then run once at that threshold. Name hits before the second check are reported too.

**Matcher changes made while tuning** (all on the tune half; none seen on the test half):
sounds-alike codes raise a word's spelling score halfway to 1 instead of counting as a full match
("Yvonne"/"Fiona" share a code); a lone initial counts 0.9 against a word starting with it; a
two-letter consonant skeleton counts 0.9 ("Woods" and the Hebrew for "Daesh" both give "DS"); W
counts as a vowel in skeletons (Arabic writes long u as W).

**Limit added:** the second check is only as good as the customer's details. It assumes they are
accurate, as a bank checks at account opening.

## 7. Second amendment, 30 December 2026: counter-sanctions lists out, one matcher bug fixed

*Added after the tune half was rerun with the second check, and before the test half was run at
all. Decided under Martins' standing instruction of 30 December 2026 to follow my recommendations
and record each decision; he can reverse it.*

**What the rerun showed** (`phase7_screening_tune_with_counter_sanctions.json`): still no
threshold within budget; the lowest is 2.42 false alarms per 1,000 at 1.00, where only 43% of
altered names are caught. Reading the remaining false alarms showed two causes that are mistakes,
not limits of name screening:

1. **The wrong lists.** The exact namesakes ("William Brown", "William Marshall", "Timothy Perry")
   are on Russia's foreign ministry list of Americans barred from entering Russia (program
   `RU-MFA`). OpenSanctions' "sanctions" collection includes such **counter-sanctions**: lists
   published by Russia, Iran and China, aimed mostly at American and allied officials, companies
   and citizens (2,140 of Russia's 2,140 entries are linked to the US). A US bank does not screen
   its customers against them. Entries listed **only** by Russian, Iranian or Chinese programs are
   now left out (`intel.sanctions.counter_sanctions_only`); entries also on another list are
   kept. This removes 2,821 of 67,106 OpenSanctions entries (2,504 people, 317 organisations).
2. **A matcher bug.** "Wilson & Wilson" scored 1.0 against "BOB WILSON": both WILSONs were allowed
   to partner the same listed word. Word partners are now one-to-one (best pairs first).

**The rule stays the same**, applied after the second check, on the tune half: the lowest
threshold with at most 2 false alarms per 1,000. The tune half is rerun with both changes; the
test half is then run once at the chosen threshold. Both earlier tune results are kept as
evidence.
