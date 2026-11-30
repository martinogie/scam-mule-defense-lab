# Scam threat report: DRAFT

Draft built 2026-11-30 from real public data by `uv run python -m intel.threat_report`; every figure below is computed from the clean data, with its source. Not legal advice. Sources and their limits are listed at the end.

## Key findings

1. **Reported scam losses keep climbing.** The FBI's IC3 received 1,008,597 complaints in 2025 reporting $20.88B in losses (FBI IC3 2025 Internet Crime Report, p. 6); the FTC reported about $16 billion lost to fraud in 2025 (FTC, June 2026).
2. **Investment scams dominate, with the largest growth in dollars:** $8.65B in 2025, +89% since 2023 (IC3 pp. 25-26). Cryptocurrency was involved in $11.37B of losses across 181,565 complaints (IC3 p. 52).
3. **Impersonation is surging.** IC3 government-impersonation losses rose 102% from 2023 to 2025; tech/customer-support scams 131%. The FTC reports nearly $1 billion lost to business impersonators in 2025, with bank impersonators the largest share, and about $920 million to government impersonators (FTC, June 2026).
4. **Older people lose the most.** People aged 60+ filed 20% of IC3 complaints but suffered 37% of losses ($7.75B); 12,444 of them lost more than $100,000 (IC3 pp. 6, 44). Banks' elder-financial-exploitation reports tripled in five years (FinCEN).
5. **The money increasingly moves on instant, irrevocable rails.** FedNow payments grew 459% from 2024 to 2025 and RTP payment value 490% (Federal Reserve; RTP cited). Once sent, these payments can't be pulled back, so decisions must come before the money moves.

## Which scams are growing (FBI IC3, losses)

| Crime type | 2023 | 2024 | 2025 | Change 2023-2025 |
|---|---|---|---|---|
| Investment | $4.57B | $6.57B | $8.65B | +89% |
| BEC | $2.95B | $2.77B | $3.05B | +3% |
| Tech/Customer Support | $925M | $1.46B | $2.13B | +131% |
| Confidence/Romance | $653M | $672M | $929M | +42% |
| Government Impersonation | $394M | $406M | $798M | +102% |
| Non-Payment/Non-Delivery | $310M | $785M | $503M | +63% |
| Employment | $70M | $264M | $363M | +417% |
| Real Estate | $145M | $174M | $275M | +89% |
| Lottery/Sweepstakes/Inheritance | $95M | $102M | $194M | +105% |

Source: FBI IC3 2025 Internet Crime Report, three-year loss table, p. 26. Employment (job) scams grew fastest in percentage terms from a small base; BEC is large but flat. Non-Payment/Non-Delivery also counts sellers who were never paid.

### FTC reports of imposter and job scams (counts of reports, not losses)

| Subcategory | 2022 | 2023 | 2024 | Change 2022-2024 |
|---|---|---|---|---|
| Business Imposters | 399,753 | 475,110 | 450,104 | +13% |
| Government Imposters | 197,496 | 228,202 | 265,975 | +35% |
| Romance Scams | 69,582 | 65,717 | 59,490 | -15% |
| Tech Support Scams | 89,593 | 91,234 | 69,221 | -23% |
| Job Scams & Employment Agencies | 71,562 | 85,533 | 104,946 | +47% |

Source: FTC Consumer Sentinel Network Data Book 2024, Appendix B3, pp. 86-87. Reports and losses can move apart: FTC romance-scam reports fell while IC3 romance losses rose, so fewer reports do not mean less harm.

## Who is hit hardest: people aged 60+ (FBI IC3, 2025)

| Crime type | Losses, 60+ | Share of that type's losses |
|---|---|---|
| Investment | $3.52B | 41% |
| Tech/Customer Support | $1.04B | 49% |
| Confidence/Romance | $584M | 63% |
| BEC | $568M | 19% |
| Government Impersonation | $413M | 52% |

Source: FBI IC3 2025 Internet Crime Report, pp. 26 and 48.

## How the money moves: instant payments

- FedNow: 1,505,250 payments in 2024, 8,413,402 in 2025; 6,376,467 payments worth $370.86B in 2026:Q3 alone (Federal Reserve, FedNow statistics).
- RTP: 342,638,985 payments worth $246.44B in 2024; 447,207,091 worth $1.45T in 2025 (The Clearing House, cited).

## What banks report: suspicious activity reports (FinCEN, depository institutions)

All filings: 839,314 in 2014, 1,116,400 in 2019, 2,037,214 in 2024 (+143% over ten years).

| Activity named in the report | 2019 | 2024 | Change |
|---|---|---|---|
| Elder financial exploitation | 33,918 | 108,172 | +219% |
| Account takeover | 42,825 | 82,807 | +93% |
| Wire | 47,746 | 121,359 | +154% |
| ACH | 88,858 | 204,927 | +131% |
| Check | 228,469 | 521,036 | +128% |
| Funnel account | 12,421 | 27,563 | +122% |
| Transaction(s) below CTR threshold | 222,005 | 453,645 | +104% |

Source: FinCEN SAR Stats, Filing Trend Data (depository institutions), Exhibits 1 and 5. One report can name several activities.

## What complainants write: CFPB stories (trends within the CFPB data only)

224,012 scam-relevant complaint stories received 2023-09-01 to 2026-08-14 (CFPB Narratives Archive; ADR 0005). Stories per year, with and without campaign template letters: 2024: 49,289 (49,289 without templates); 2025: 121,655 (89,706 without templates).

- 32,036 stories (148 templates) were campaign letters, almost all in January 2025, so they are shown separately: a wave of identical letters is not a wave of scams.
- By product: Checking or savings account 96,858; Money transfer, virtual currency, or money service 87,880; Credit card 28,988; Prepaid card 10,286.
- Most-named companies (non-template stories): Block, Inc. 12%; JPMORGAN CHASE & CO. 9%; BANK OF AMERICA, NATIONAL ASSOCIATION 7%; WELLS FARGO & COMPANY 7%; Chime Financial Inc 6%. Being named in complaints does not show wrongdoing; large providers get more complaints because they have more customers.
- The scam-type classifier is not yet accurate enough to publish a CFPB scam-type breakdown: on 38 randomly chosen stories it was right 53% of the time (95% range 37%-68%), against 42% for the keyword rules (docs/classifier_results.md).

CFPB stories are complaints filed after a dispute with a financial company, so they lean towards Zelle, Cash App and banks. They show how victims describe scams and how complaints move over time, not how common each scam type is. Stories end on 14 August 2026, and the last weeks are incomplete.

## What this means for the lab

- The simulator's scam mix, loss sizes, older-victim share and payment rails are calibrated to these sources (scamsim/calibration_targets.yaml, docs/calibration.md).
- Investment and romance scams run for weeks, so many of their labels arrive late: decisions must be made before the truth is known, and models must be trained on mature labels only.
- Bank impersonation leads business impersonation (FTC), so 'safe account' requests and one-time-code sharing are key signals; who pressed send decides whether Regulation E applies.
- Instant rails remove the chance to recall a payment: the sending bank's decision in the moment is the main defence, and the receiving bank's mule detection the second.

## Sources and limits

- FBI IC3 2025 Internet Crime Report (April 2026): complaints, not all crime; one complaint can name several crime types.
- FTC Consumer Sentinel Network Data Book 2024 (March 2025; no 2025 edition yet) and FTC press release, 15 June 2026: unverified consumer reports; 2025 figures are rounded by the FTC.
- FinCEN SAR Stats (depository institutions, 2014-2024): counts of reports, not confirmed crimes.
- Federal Reserve Payments Study and FedNow statistics; RTP figures cited from The Clearing House.
- CFPB Consumer Complaint Database Narratives Archive (to 14 Aug 2026): complaints, not the scam mix.
- All figures are real public data; nothing in this report comes from the simulator.
