# Calibration: which real figures the simulator must match

The targets live in [`scamsim/calibration_targets.yaml`](../scamsim/calibration_targets.yaml):
52 of them (43 published, 1 ranking, 8 assumptions). Each has a value, a tolerance, a source and
a date. In Phase 2 every target becomes a CI test of the simulator's output; in Phase 1 a CI test
checks that every target is complete (`scamsim/tests/test_calibration.py`).

Check them yourself:

```
uv run python -m scamsim.calibration               # the file is complete and consistent
uv run python -m scamsim.calibration --check-data  # every published value recomputed from data/
```

On 28 Nov 2026 all 43 published values matched the clean data.

## Which source sets what

- **The scam mix** (the share of each scam type, by dollars and by count) comes from **FBI IC3
  2025**, within the six IC3 crime types that map to a simulated type: Investment, BEC,
  Tech/Customer Support, Confidence/Romance, Government Impersonation, Employment. Bank
  impersonation has no IC3 category; the FTC's ranking (bank impersonators had the largest share
  of ~$1bn business impersonation, June 2026) is a separate ranking target.
- **The size of losses** comes from IC3 (average loss per complaint, by type) and the **FTC Data
  Book 2024** (median loss and the share of reports with a loss). The gap between average and
  median is the long tail.
- **Older victims**: IC3 2025 (people 60+ file 20% of complaints but suffer 37% of losses; 6% of
  them lost over $100,000).
- **Payment rails**: the **Federal Reserve Payments Study** 2024 (cards are 79% of payments by
  number but 8% by value; ACH is 17% by number and 74% by value) and the cited RTP average.
  FedNow's average ($101,435) is dominated by business payments, so it isn't a retail target.
- **Suspicious activity reports**: **FinCEN SAR Stats** 2024, for the AML work in Phase 7.
- **CFPB complaint stories are not used for the scam mix.** They are complaints filed after a
  dispute with a financial company, so they over-represent Zelle, Cash App and banks. CFPB is used
  for wording (the scam-type classifier and the labelling task) and for trends within CFPB data
  only ([ADR 0005](adr/0005-cfpb-stories-from-the-narratives-archive.md)).

## Tolerances

Shares of 10% or more: within 5 percentage points; smaller shares: within 2 points; dollar
averages and medians: within 30%; rail averages: within 20%. These are starting points: Phase 2
can tighten them once the simulator runs.

## Assumptions awaiting approval

No published figure exists for these. Each has a proposed value, a range the simulator is tested
across, and a one-line reason. They stay `status: proposed` until Martins approves them.

| Target | Proposed | Range | Reason |
|---|---|---|---|
| `annual_scam_victim_rate` | 1.5% of customers a year | 0.5%-3% | About 0.6-0.8% of US adults report a fraud loss to the FTC or IC3 each year and many victims never report, so the true rate is likely higher. |
| `scam_reporting_rate_to_bank` | 50% | 30%-70% | No published US figure; victims seeking money back usually contact their bank, but shame and late discovery stop many. |
| `median_reporting_delay_days` | 2 days | 1-14 | Most victims realise within days, when the payee vanishes or a promised withdrawal fails. |
| `share_reported_after_30_days` | 15% | 5%-30% | Long cons (investment, romance) run for weeks before victims see the truth. |
| `mislabelled_as_unauthorised_rate` | 10% | 5%-20% | Some victims describe authorised payments as unauthorised to fit Regulation E refund rules. |
| `mule_account_share` | 0.2% of accounts | 0.05%-0.5% | No public US figure; FinCEN's 27,563 funnel-account SARs in 2024 show mule activity is real but rare. |
| `mule_median_forwarding_hours` | 6 hours | 1-48 | Mules move money fast to beat recalls and freezes; no published median. |
| `mule_young_account_share` | 50% | 30%-70% | The blueprint's stylised fact that most mules are young accounts; no public US figure. |
