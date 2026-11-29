# Calibration: which real figures the simulator must match

The calibration targets themselves live in `scamsim/calibration_targets.yaml` (Phase 1, step 6).
Each target has a source, a date, a value and a tolerance, and each one is a CI test. This page
records the rules for choosing them.

## Which source sets what

- **The scam mix** (the share of each scam type, by count and by dollars) comes from **FTC
  Consumer Sentinel** and **FBI IC3**. These are the closest public figures to "all reported
  scams" in the US.
- **CFPB complaint stories are not used for the scam mix.** They are complaints filed after a
  dispute with a financial company, so they over-represent Zelle, Cash App and banks. CFPB is used
  for wording (the scam-type classifier and the labelling task) and for trends within CFPB data
  only ([ADR 0005](adr/0005-cfpb-stories-from-the-narratives-archive.md)).
- Where no published figure exists (for example how long victims take to report), the target is
  written down as an **assumption**, with a proposed starting value, a range and a one-line
  reason, approved by Martins before it is used.
