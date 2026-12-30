# Phase 7 step 3: sanctions screening results

*30 December 2026. Plan and selection rule: `docs/experiments/phase7_screening_plan.md` (written
before any result; two amendments, sections 6 and 7, each committed before the run it affected).
Matcher: ADR 0009. Results: `docs/experiments/phase7_screening_{tune,test}.json`.*

**What this is.** The lists are real: OFAC's SDN list and OpenSanctions' sanctions collection
(retrieved 30 Dec 2026). The names screened are not: altered copies of listed names, to measure
what the screen catches, and 60,000 made-up customers (Faker names: 50,000 people, 10,000 US
businesses), to measure false alarms. No real private person was screened. This is a test of
this project's matcher, not of any real screening system.

## Headline

| | Tune half | Test half (run once) |
|---|---|---|
| Threshold (chosen by the rule on the tune half) | 0.92 | 0.92 |
| Altered names caught | **87.6%** (18,665 names) | **87.4%** (18,714 names) |
| False alarms per 1,000 customers, after the second check | **1.77** | **2.05** |
| Name hits per 1,000 before the second check | 20.4 | 21.8 |

The test half confirms the tune half: the share caught is the same within 0.2 points. False alarms
came out at 2.05 per 1,000 on the test half, **just over the 2.0 budget** (about 17 more alarms
than the budget allows on 60,000 customers). The rule was applied as written and is not changed
after the test.

The second check (birth year for people, country for businesses) clears about 9 in 10 name hits
before an analyst sees them: 21.8 per 1,000 became 2.05.

## The curve (test half)

| Threshold | Caught | False alarms / 1,000 (after the check) | Name hits / 1,000 (before) |
|---|---|---|---|
| 0.85 | 90.0% | 17.9 | 114.3 |
| 0.88 | 89.5% | 7.0 | 55.1 |
| 0.90 | 88.8% | 3.9 | 35.0 |
| 0.91 | 87.7% | 2.6 | 27.4 |
| **0.92** | **87.4%** | **2.05** | **21.8** |
| 0.93 | 80.2% | 1.5 | 15.0 |
| 0.95 | 79.3% | 0.65 | 9.2 |
| 0.97 | 71.7% | 0.28 | 5.7 |
| 1.00 | 42.8% | 0.08 | 3.8 |

The jump from 0.93 to 0.92 is mostly dropped middle names: one missing word costs 0.08, so such
a name scores exactly 0.92 (caught: 17% at 0.93, 98% at 0.92). Typos (87% to 95%) and other
alphabets (27% to 38%) also gain there.

## By kind of alteration (test half, threshold 0.92)

| Alteration | Caught |
|---|---|
| As listed | 99.8% |
| Reordered words | 99.8% |
| Legal ending changed (organisations) | 99.9% |
| Dropped middle name | 98.2% |
| Respelled, sounds alike | 96.6% |
| Typo | 94.7% |
| First name as an initial | 84.9% |
| **Other alphabet** (Arabic, Cyrillic, Chinese... against the Latin name) | **38.2%** |

By list: OFAC people 99.1%, OFAC organisations 98.5%, OpenSanctions people 84.4%, OpenSanctions
organisations 84.4%. OpenSanctions has many more names that are long, foreign-script or both,
where the "other alphabet" cases sit.

## What changed on the way (all on the tune half; the test half was untouched until the end)

1. **Names alone could not meet the budget** (`phase7_screening_tune_names_only.json`): even
   exact matches gave 6.2 false alarms per 1,000. Martins chose a **second check** (amendment 1).
2. With it, still 2.42 per 1,000 at best (`phase7_screening_tune_with_counter_sanctions.json`).
   The remaining namesakes were on **counter-sanctions lists**: Russia's list of Americans barred
   from entering Russia (`RU-MFA`), and Iranian and Chinese lists aimed at American people and
   firms. A US bank doesn't screen against these; entries listed only by them were left out
   (2,821 entries). One **matcher bug** was fixed (a word could partner two words) (amendment 2).
3. Then the rule chose 0.92.

Each amendment was committed before the run it affected; the plan and git history show the order.
The amendments were tuning on the tune half, which is what it is for; the honest check is the
test half, run once at the end.

## Limits

- **Other alphabets are weak** (38%): a name written in Arabic or Chinese is caught mostly through
  the Latin aliases the lists already hold, not by transliteration. A production screen would add
  per-script transliteration rules.
- **False alarms are a lower bound.** The made-up customers have common US (mostly English and
  Spanish) names from Faker. A real customer base with more Arabic, Russian or Chinese names would
  meet more namesakes on these lists.
- **The second check is only as good as the details.** It assumes the bank's birth years and
  countries are correct, and a listed person without a birth year (about a quarter of
  OpenSanctions' people) can never be cleared by it. In the fraud-ops queue (step 5), a fixed
  analyst rule that *confirms* when one detail agrees wrongly confirmed 5 of 9 namesakes (a
  made-up birth year landed within 2 years of a listed one): one agreeing detail is evidence, not
  proof.
- The alterations are the ones listed in the plan; real evasion is not modelled (hard rule 7).

## Decision needed (Martins)

ADR 0009's conclusion, in your own words. The test half's 2.05 per 1,000 is over the 2.0 budget
by 0.05: my recommendation is to keep 0.92 and record the miss, as with the Phase 2 romance
figure, rather than move the threshold after seeing the test.
