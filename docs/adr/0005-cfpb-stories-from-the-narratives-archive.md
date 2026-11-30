# ADR 0005: CFPB stories come from the frozen Narratives Archive

- **Status:** accepted (29 Nov 2026). Proposed 28 Nov 2026.
- **Deciders:** Martins Ogiekpolor

## Context

Phase 1 needs real scam stories in the victims' own words: to build the scam-type classifier, for
Martins to label 200 of them, and to describe how scams are told. The planned source was the CFPB
Consumer Complaint Database, whose public API used to return each complaint's story (the
"consumer complaint narrative").

That changed on **14 August 2026**. The CFPB announced it would stop its discretionary
publication of complaint narratives and the visualisations built from them, describing
unverified narratives as having minimal use and often causing confusion
([CFPB newsroom](https://www.consumerfinance.gov/about-us/newsroom/the-cfpb-to-cease-discretionary-publication-of-complaint-narratives-and-visualizations/);
summary in [Consumer Finance Monitor, 18 Aug 2026](https://www.consumerfinancemonitor.com/2026/08/18/cfpb-ends-publication-of-consumer-complaint-narratives-and-data-visualizations/)).

Checked on 27-28 Nov 2026:

- The live API refuses the story field (`"complaint_what_happened" is not a valid choice`), and a
  text search for "zelle scam" returns no complaints.
- The live bulk file (`complaints.csv.zip`) has 15 columns and no story column.
- The CFPB published every previously released story as the
  [Consumer Complaint Database Narratives Archive](https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/)
  in its FOIA Reading Room: 21 ZIP files ("CCDB Export 1" to "21"), covering complaints received
  1 December 2011 to 14 August 2026, each with a "Consumer complaint narrative" column. Personal
  details were already removed by the CFPB (shown as XXXX).

## What matters

1. Real stories, from an official source, that anyone can download and check.
2. Results that can be reproduced exactly.
3. Enough recent stories to reflect today's scams (instant payments, crypto, impersonation).
4. Honesty about what the stories can and can't tell us.

## Options considered

| Option | Strengths | Weaknesses |
|---|---|---|
| **Narratives Archive, exports 5-21** (1 Sep 2023 to 14 Aug 2026, 17 files, about 0.83 GB), chosen | Official CFPB source. Frozen, so a re-run gives the same data. About three years of recent stories: 224,012 scam-relevant ones with a story. | Stops in mid-2026. One more step than an API call (download ZIPs, then filter). |
| Narratives Archive, all 21 exports (from Dec 2011) | Longest history | Older stories describe older scams; 1.33 GB to download for little gain in Phase 1 |
| Live CFPB API or bulk file | Simplest, updated daily | No longer contains any story text |
| Third-party copies of the stories (scraped datasets, packages) | Sometimes easier to load | Not official; unknown changes; harder to defend in a review |
| No CFPB stories: FTC and IC3 tables only | Fewer moving parts | No story text at all, so no classifier and no labelling task |

## Decision

Use exports 5 to 21 of the CFPB Narratives Archive: complaints received **1 September 2023 to
14 August 2026**. `intel/cfpb.py` downloads them through the download helper (a receipt with the
SHA-256 fingerprint and licence for each file), keeps scam-relevant complaints that have a story,
and writes them to `data/clean/cfpb/` (git-ignored: story text is never committed).

## Consequences

- **Fully reproducible.** The archive is frozen and every file's SHA-256 is recorded, so anyone
  running `uv run python -m intel.cfpb` gets the same 224,012 stories (28 Nov 2026 run).
- **CFPB trends stop in mid-2026.** No story received after 14 August 2026 will ever be
  published, and the last weeks before that are thin because stories were released with a delay
  (no stories from August 2026; July 2026 is low). The last months must not be read as a fall in
  scams. Later years come from FTC Consumer Sentinel and FBI IC3, which keep publishing.
- **CFPB stories are not the scam mix.** They are complaints people filed after a dispute with a
  financial company, so they lean heavily towards Zelle, Cash App and banks. CFPB is used for
  wording (the classifier, the labelling task) and for trends within the CFPB data, not for how
  common each scam type is. The simulator's scam mix comes from FTC and IC3.
- **Complaint campaigns are marked, not deleted.** In January 2025 one Cash App letter appears
  10,012 times and one Zelle letter 4,320 times. A story is marked a template when 20 or more
  stories share its text or its first 200 characters (32,036 stories, 148 templates). Each
  template counts once for sampling and model training.
- If the CFPB ever resumes publishing stories, this ADR is revisited.

## Conclusion

The CFPB stopped publishing complaint stories on 14 August 2026, so I use its official Narratives Archive: about 224,000 scam-related stories from September 2023 to August 2026. Because the archive is frozen, anyone can re-download exactly the same files and reproduce my results. The trade-offs are that CFPB trends stop in mid-2026, so later trends come from the FTC and FBI, and that CFPB stories are complaints made after a dispute with a bank, so I use them for wording and trends, never for the scam mix the simulator must match. I would revisit this if the CFPB resumed publishing stories.
