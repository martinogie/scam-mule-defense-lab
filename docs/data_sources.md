# Real-data sources (Phase 1)

Every file is fetched through `intel/download.py`, which writes a receipt (address, time, SHA-256,
size, licence, and whether it was fetched by script or saved by hand). Raw and clean data live in
`data/` (git-ignored). Checked on 28-29 Nov 2026.

| Source | How | Licence | What is extracted | Command |
|---|---|---|---|---|
| CFPB complaint stories (Narratives Archive, exports 5-21) | script | CC0 / public domain ([ADR 0005](adr/0005-cfpb-stories-from-the-narratives-archive.md)) | 224,012 scam-relevant stories, 1 Sep 2023 to 14 Aug 2026 | `uv run python -m intel.cfpb` |
| FBI IC3 2025 Internet Crime Report (PDF) | script | US government work | crime types x (all / 60+) x 2023-2025 x complaints / losses; headline totals | `uv run python -m intel.ic3` |
| Federal Reserve Payments Study, July 2026 data release (Excel) | script | US government work | Table 1: noncash payments by type, 2015 / 2018 / 2021 / 2024 | `uv run python -m intel.fed` |
| FedNow Service volume and value statistics (web page) | script | US government work | annual 2023-2025 and quarterly to 2026 Q3 | `uv run python -m intel.fed` |
| RTP (The Clearing House) | **cited only** | private: figures cited, files never copied | annual totals 2023-2026 in `intel/reference/rtp_totals.yaml` | (part of `intel.fed`) |
| FTC Consumer Sentinel (Data Book, press releases, category definitions) | **by hand** | US government work | pending: files not in yet | `uv run python -m intel.by_hand` |
| FinCEN SAR Stats | **by hand** | US government work | pending: file not in yet | `uv run python -m intel.by_hand` |

## Why some sources are by hand

On 29 Nov 2026 `ftc.gov` refused every scripted request (even its home page), the FTC's Tableau
dashboards have data download switched off, and `sarstats.fincen.gov` refused the connection. This
project does not disguise its requests to get around a site's rules. A person saves those files
in a browser into `data/hand/<source>/`; `intel.by_hand` registers them with "by hand" receipts.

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

FTC and FinCEN figures are added to this list once their files are in.
