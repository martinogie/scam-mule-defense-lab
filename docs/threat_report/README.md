# docs/threat_report/

Threat intelligence report from real CFPB, FTC, FBI IC3 and FinCEN data (Phase 1, step 8).

## What each source is used for

- **CFPB complaint stories** are complaints people filed after a dispute with a financial company,
  so they lean heavily towards Zelle, Cash App and banks. The report uses them for **wording**
  (how victims describe each scam) and for **trends within the CFPB data**, never for how common
  each scam type is overall. They come from the frozen CFPB Narratives Archive and stop in
  mid-2026 ([ADR 0005](../adr/0005-cfpb-stories-from-the-narratives-archive.md)); the last months
  are incomplete and must not be read as a fall in scams.
- **The scam mix** (which types are most common, by count and by dollars) comes from **FTC
  Consumer Sentinel** and **FBI IC3**, which also cover the years after mid-2026.
- Complaint campaigns (template letters, mostly January 2025) are shown separately, so a wave of
  identical letters isn't mistaken for a wave of scams.
