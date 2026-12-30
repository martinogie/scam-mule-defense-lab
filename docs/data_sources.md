# Real-data sources (Phases 1 and 7)

Every file is fetched through `intel/download.py`, which writes a receipt (address, time, SHA-256,
size, licence, and whether it was fetched by script or saved by hand). Raw and clean data live in
`data/` (git-ignored). Checked on 28-29 Nov 2026.

| Source | How | Licence | What is extracted | Command |
|---|---|---|---|---|
| CFPB complaint stories (Narratives Archive, exports 5-21) | script | CC0 / public domain ([ADR 0005](adr/0005-cfpb-stories-from-the-narratives-archive.md)) | 224,012 scam-relevant stories, 1 Sep 2023 to 14 Aug 2026 | `uv run python -m intel.cfpb` |
| FBI IC3 2025 Internet Crime Report (PDF) | script | US government work | crime types x (all / 60+) x 2023-2025 x complaints / losses; headline totals | `uv run python -m intel.ic3` |
| Federal Reserve Payments Study, July 2026 data release (Excel) | script | US government work | Table 1: noncash payments by type, 2015 / 2018 / 2021 / 2024 | `uv run python -m intel.fed` |
| FedNow Service volume and value statistics (web page) | script | US government work | annual 2023-2025 and quarterly to 2026 Q3 | `uv run python -m intel.fed` |
| US Census Bureau, Vintage 2025 population estimates by single year of age (CSV) | script | US government work | US adults by age band (18-29 ... 80+), 1 July 2025: the simulated customers' age profile; the 925 metro and micro areas with population (cbsa-est2025) and map position (2025 Gazetteer), where customers live (committed copy: `scamsim/reference/metro_areas.csv`) | `uv run python -m intel.census --update-reference` |
| RTP (The Clearing House) | **cited only** | private: figures cited, files never copied | annual totals 2023-2026 in `intel/reference/rtp_totals.yaml` | (part of `intel.fed`) |
| FTC Consumer Sentinel Data Book 2024 (released March 2025; no 2025 edition yet) | **by hand** (PDF) | US government work | Top 10 fraud categories with losses (p. 8); all categories and subcategories 2022-2024 (App. B2 p. 85, B3 pp. 86-89); identity theft types (p. 14) | `uv run python -m intel.by_hand` then `uv run python -m intel.ftc` |
| FTC press release, 15 June 2026: imposter scams in 2025 | **by hand** (saved web page) | US government work | 2025 imposter, business and government impersonation and total fraud losses, with "nearly" / "about" kept; bank impersonation as a statement (largest share, no bank-only figure) | `uv run python -m intel.ftc` |
| FinCEN SAR Stats, Filing Trend Data workbook, depository institutions 2014-2024 | **by hand** (Excel, from fincen.gov) | US government work | filings per year (Exhibit 1); by suspicious activity category and type (Exhibit 5); by product type (Exhibit 8) | `uv run python -m intel.fincen` |
| OFAC Specially Designated Nationals (SDN) list, Sanctions List Service (`SDN.CSV`, `ALT.CSV`), published 18 Dec 2026 (Phase 7) | script | US government work | 17,736 listed people and organisations (ships and aircraft left out) with 37,770 names incl. aliases; matched only against simulated names | `uv run python -m intel.sanctions` |
| OpenSanctions "sanctions" collection (`targets.simple.csv`), retrieved 30 Dec 2026 (Phase 7) | script | **CC BY-NC 4.0**: non-commercial use, source credited; the data is never committed or republished | 64,285 listed people and organisations from many countries' sanctions lists, 278,247 names incl. aliases (many in their original alphabets); sanctions lists only, no politically exposed persons or crime lists; entries listed only by Russian, Iranian or Chinese counter-sanctions programs (aimed at American and allied people and firms, e.g. `RU-MFA`) are left out, as a US bank does not screen against them (2,821 entries) | `uv run python -m intel.sanctions` |

## Why some sources are by hand

On 29 Nov 2026 `ftc.gov` refused every scripted request (even its home page) and the FTC's
Tableau dashboards have data download switched off; `sarstats.fincen.gov` refused the connection,
so FinCEN's official workbook was saved from fincen.gov instead. This project does not disguise
its requests to get around a site's rules. A person saves those files in a browser into
`data/hand/<source>/`; `intel.by_hand` registers them with "by hand" receipts.

## Spot-check list (compare with the originals)

Tick each one after checking it against the original document.

| # | Figure | Value extracted | Where to look | OK? |
|---|---|---|---|---|
| 1 | IC3 complaints, 2025 | 1,008,597 | IC3 2025 report, p. 6 | |
| 2 | IC3 reported losses, 2025 | $20.877 billion | IC3 2025 report, p. 6 | |
| 3 | IC3 Investment losses, 2025 | $8,648,617,756 | IC3 2025 report, p. 26 | |
| 4 | IC3 BEC losses, 2025 | $3,046,598,558 | IC3 2025 report, p. 26 | |
| 5 | IC3 Tech/Customer Support losses, 2025 | $2,134,675,818 | IC3 2025 report, p. 26 | |
| 6 | IC3 Government Impersonation complaints, 2025 | 32,424 | IC3 2025 report, p. 25 | |
| 7 | IC3 people 60+ who lost over $100,000 | 12,444 | IC3 2025 report, p. 44 | |
| 8 | IC3 Investment losses, people 60+, 2025 | $3,519,296,354 | IC3 2025 report, p. 48 | |
| 9 | Fed Payments Study, all noncash payments, 2024 | 236.61 billion payments, $140.01 trillion | `FRPS_CY2024_IDR_data.xlsx`, sheet "Table 1", row 6 | |
| 10 | Fed Payments Study, ACH, 2024 | 39.68 billion payments, $104.06 trillion | `FRPS_CY2024_IDR_data.xlsx`, sheet "Table 1", row 23 | |
| 11 | FedNow settled payments, 2025 | 8,413,402 payments, $853,411,108,511 | frbservices.org FedNow statistics page, annual table | |
| 12 | RTP settled payments, 2025 (cited) | 447,207,091 payments, $1,454,393,393,360 | theclearinghouse.org RTP Annual Statistics | |
| 13 | FTC Investment Related, 2024 | 118,960 reports, $5,697M lost, median $9,196 | FTC Data Book 2024, p. 8 (Top 10 Fraud Categories) | |
| 14 | FTC Imposter Scams, 2024 | 845,806 reports, $2,952M lost, median $800 | FTC Data Book 2024, p. 8 | |
| 15 | FTC Business Imposters, 2024 | 450,104 reports | FTC Data Book 2024, App. B3, p. 87 | |
| 16 | FTC Romance Scams, 2024 | 59,490 reports | FTC Data Book 2024, App. B3, p. 87 | |
| 17 | FTC identity theft, Credit Card / Existing Accounts, 2024 | 52,428 reports | FTC Data Book 2024, p. 14 | |
| 18 | FTC imposter-scam losses, 2025 | $3.5 billion | FTC release, 15 June 2026, 2nd paragraph | |
| 19 | FTC business / government impersonation losses, 2025 | nearly $1 billion / about $920 million (2024: $866M / $789M) | FTC release, 15 June 2026 | |
| 20 | FTC bank impersonation, 2025 | largest share of ~$1bn business impersonation (no bank-only figure) | FTC release, 15 June 2026 | |
| 21 | FinCEN SAR filings, depository institutions, 2024 | 2,037,214 | FinCEN workbook, sheet "Exhibit 1", row 27 | |
| 22 | FinCEN elder financial exploitation, 2024 | 108,172 filings | FinCEN workbook, sheet "Exhibit 5", row 84 | |
| 23 | FinCEN account takeover, 2024 | 82,807 filings | FinCEN workbook, sheet "Exhibit 5", row 81 | |
| 24 | FinCEN structuring: transactions below CTR threshold, 2024 | 453,645 filings | FinCEN workbook, sheet "Exhibit 5", row 118 | |

FTC page numbers are the printed page numbers (one less than the PDF viewer's page count).
