# Calibration: which real figures the simulator must match

The targets live in [`scamsim/calibration_targets.yaml`](../scamsim/calibration_targets.yaml):
90 of them (47 published, 1 ranking, 42 assumptions, all approved). Each has a value, a tolerance, a source and
a date. In Phase 2 every target becomes a CI test of the simulator's output; in Phase 1 a CI test
checks that every target is complete (`scamsim/tests/test_calibration.py`).

Check them yourself:

```
uv run python -m scamsim.calibration               # the file is complete and consistent
uv run python -m scamsim.calibration --check-data  # every published value recomputed from data/
```

On 30 Nov 2026 all 47 published values matched the clean data.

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
- **Who the customers are**: the **US Census Bureau** adult population by age (1 July 2025):
  18-29 20.5%, 30-39 17.2%, 40-49 15.8%, 50-59 14.8%, 60-69 15.2%, 70-79 11.0%, 80+ 5.5%. The
  bands line up with IC3 (60+) and the FTC Data Book (60-69, 70-79, 80+), so Phase 4 can check
  friction by age. Customers are 31.7% aged 60+, yet IC3 says people 60+ file 20% of complaints:
  scams pick victims unevenly by age, which step 4 builds in. **Where they live** follows the
  Census 2025 populations of the 925 metro and micro areas: 26.2% of Americans live in the 10
  largest metros (a target), so the simulated bank is national, like its other targets.
- **Payment rails** (matched since Phase 2 step 3, `uv run python -m scamsim.run`): the
  **Federal Reserve Payments Study** 2024 (cards are 79% of payments by
  number but 8% by value; ACH is 17% by number and 74% by value) and the cited RTP average.
  FedNow's average ($101,435) is dominated by business payments, so it isn't a retail target.
- **CFPB complaint stories are not used for the scam mix.** They are complaints filed after a
  dispute with a financial company, so they over-represent Zelle, Cash App and banks. CFPB is used
  for wording (the scam-type classifier and the labelling task) and for trends within CFPB data
  only ([ADR 0005](adr/0005-cfpb-stories-from-the-narratives-archive.md)).

## Tolerances

Shares of 10% or more: within 5 percentage points; smaller shares: within 2 points; dollar
averages and medians: within 30%; rail averages: within 20%. These are starting points: Phase 2
can tighten them once the simulator runs.

## Assumptions

No published figure exists for these. Each has a value, a range the simulator is tested across, and
a one-line reason. All 18 were approved by Martins on 29-30 Nov 2026.

### Prevalence and labels

| Target | Value | Range | Reason |
|---|---|---|---|
| `annual_scam_victim_rate` | 1.5% of customers a year | 0.5%-3% | About 0.6-0.8% of US adults report a fraud loss to the FTC or IC3 each year and many victims never report, so the true rate is likely higher. |
| `scam_reporting_rate_to_bank` | 50% | 30%-70% | No published US figure; victims seeking money back usually contact their bank, but shame and late discovery stop many. |
| `mislabelled_as_unauthorised_rate` | 10% | 5%-20% | Some victims describe authorised payments as unauthorised to fit Regulation E refund rules. |

**`annual_scam_victim_rate` drives the Phase 4 experiment's sample size.** The warning A/B test
needs about 275 scams per arm (about 14,000 flagged payments in total). How many scams the
simulated bank produces, and so how long the experiment must run, follows from this rate: at the
low end of its range (0.5%) the experiment needs about three times as long as at 1.5%.

### Reporting delay by scam type (replaces one overall median)

Delays within a type follow a log-normal shape with the median below and spread
`reporting_delay_spread` (1.0, range 0.7-1.3: most victims report near the median, a few
months later). The last column is the share of that type's labels arriving after the 60-day label
maturity window, at that median and spread. (`share_reported_after_30_days` was dropped: these delays imply it.)

| Scam type | Median days | Range | After 60 days | Reason |
|---|---|---|---|---|
| `impersonation_bank` | 1 | 0.5-3 | 0.0% | Victims usually learn within a day, when the real bank calls back or the account is found empty. |
| `impersonation_government` | 2 | 1-5 | 0.0% | Fear-driven and fast; it unravels within days when the victim tells family or the bank. |
| `impersonation_business` | 2 | 1-5 | 0.0% | The fake order, refund or account problem is checked with the real company within days. |
| `tech_support` | 2 | 1-7 | 0.0% | Remote access and new charges are noticed quickly; some victims are hit again before reporting. |
| `other_scam` | 7 | 2-30 | 1.6% | A mix (prizes, family emergencies, extortion); most unravel within a week or two. |
| `purchase_non_delivery` | 10 | 7-21 | 3.7% | The victim waits for the delivery window to pass before deciding the goods aren't coming. |
| `job` | 14 | 7-30 | 7.3% | Realised when the fake check bounces or pay never arrives, usually one to four weeks later. |
| `invoice_redirection_bec` | 21 | 7-45 | 14.7% | Found when the real supplier chases the unpaid invoice, often at the next 30-day payment cycle. |
| `romance` | 45 | 30-90 | **38.7%** | The relationship continues after each payment; victims often see the truth only after months. |
| `investment` | 60 | 30-90 | **50.0%** | Fake platforms show gains until withdrawal is blocked; pig-butchering schemes run for months. |
| `unauthorised_fraud` | 3 | 1-14 | 0.1% | Not a scam: alerts and statements reveal stolen-card or takeover payments within days to weeks. |

### Money mules

| Target | Value | Range | Reason |
|---|---|---|---|
| `mule_account_share` | 0.2% of accounts | 0.1%-0.5% | No public US figure; FinCEN's 27,563 funnel-account SARs in 2024 show mule activity is real but rare. |
| `mule_median_forwarding_hours` | 6 hours | 1-48 | Mules move money fast to beat recalls and freezes; no published median. |
| `mule_young_account_share` | 60% | 40%-80% | The blueprint's stylised fact says MOST mule accounts are young, so above half; no public US figure. |

**"Young" means opened within the 12 months before the account's first scam payment.** The
definition lives in one place, `scamsim.calibration.YOUNG_ACCOUNT_MONTHS` (12), which this target
and the Phase 2 stylised-fact test both use, so they can't drift apart.

### Population assumptions (Phase 2 step 2): approved by Martins (30 Nov 2026)

| Target | Value | Range | Reason |
|---|---|---|---|
| `customer_young_account_share` | 10% of customer accounts opened within the last 12 months | 5%-15% | No public figure for a mid-sized US bank; a working guess of about one account in ten turning over a year, kept well below the 60% of mule accounts so "young" is a real but imperfect signal. As many customers leave as join, so the share stays steady for all 24 months. |
| `digital_primary_share` | 70% bank mainly by app or online | 60%-80% | FDIC household surveys show most US households now bank mainly by mobile app or online; that survey isn't loaded as data here. Lower for older customers. |
| `business_share_under_5_staff` | 60% of small-business customers have 1-4 staff | 50%-70% | Census business statistics show most US employer firms have fewer than 5 employees; those tables aren't loaded as data here. |

### Unauthorised fraud and wrong disputes (Phase 2 step 6): approved by Martins (1 Dec 2026)

The FTC figures are **only a lower bound**, not an estimate: FTC Consumer Sentinel Data Book 2024, identity
theft types (p. 14), divided by 269.8 million US adults (Census, 1 July 2025). Most card fraud is handled by
the card issuer (the customer calls the number on the card, the charge is reversed and a new card is sent)
and is never reported to the FTC; the same goes for most takeovers, which the bank deals with directly. So
the true rates sit well above these floors, and the approved values (1% and 0.1% a year) are deliberately
several times higher. No published figure exists for wrong disputes.

| Target | Value | Range | Reason |
|---|---|---|---|
| `stolen_card_victims_per_year` | 1% of retail customers a year | 0.3%-3% | FTC floor 0.035% a year (existing credit cards 52,428 + debit card/EFT/ACH 42,041 reports in 2024); few victims report to the FTC. |
| `account_takeover_victims_per_year` | 0.1% of online-banking customers a year | 0.03%-0.5% | FTC floor 0.007% (bank existing accounts 17,645), 0.014% with online payment accounts (37,442); rarer than card theft. |
| `wrong_disputes_per_year` | 0.4% of retail customers a year | 0.1%-1% | No published figure (forgotten purchases, family members, "friendly fraud"); keeps wrong disputes under a tenth of all reports. |

### Session signals (Phase 3 step 1): approved by Martins (2 Dec 2026)

Recorded on online payments (P2P, RTP, FedNow, wire) by this bank's own customers. No published US
rates are loaded, so all ten are assumptions. Review: `docs/reviews/phase3_step1_session_review.md`.

| Target | Value | Range | Reason |
|---|---|---|---|
| `session_on_call_genuine` | 5% | 2%-10% | People sometimes pay while talking to the person they pay. |
| `session_on_call_scam_coached` | 85% | 60%-95% | The coaching scammer talks the victim through the payment. |
| `session_on_call_scam_other` | 15% | 5%-30% | Message-led scams (romance, investment, purchase) sometimes include calls. |
| `session_remote_access_genuine` | 0.5% | 0.1%-2% | IT help or a relative helping from afar; rare. |
| `session_remote_access_tech_support` | 60% | 30%-80% | Tech-support scams usually start with a remote-access tool. |
| `session_remote_access_scam_other` | 5% | 1%-15% | Some bank-impersonation and investment scams use screen sharing. |
| `session_confirm_median_seconds_genuine` | 20 s | 10-40 s | A quick check, then confirm (log-normal, sigma 0.6). |
| `session_confirm_median_seconds_scam` | 40 s | 20-90 s | Victims hesitate or wait for the scammer's go-ahead. |
| `session_payee_pasted_genuine` | 35% | 20%-50% | Copying details from invoices, messages and P2P handles is common, so pasting alone says little (heavy overlap). Revised from 15% on 2 Dec 2026 after Martins' review. |
| `session_payee_pasted_scam` | 60% | 40%-85% | Scammers send details to copy; mules and takeover criminals paste too. |

### Genuine new payees (Phase 2 correction): approved by Martins (7 Dec 2026)

Added after the Phase 3 diagnosis (`docs/reviews/phase3_diagnosis_verdict.md`) found genuine first
payments too easy to tell apart from scams. Both are measured on **personal** customers' genuine
first payments to a payee, after a 60-day warm-up (at the start of a run every payment is a "first").

| Target | Value | Range | Reason |
|---|---|---|---|
| `genuine_first_payee_elsewhere_low_fan_in_share` | 50% | 40%-75% | A friend, private seller or landlord at another bank is usually paid by one or two of a bank's customers; a few popular payees are paid by many. Share of first payments to a person elsewhere whose payee had 2 or fewer earlier payers here. |
| `genuine_first_payment_2k_fast_share` | 30% | 15%-50% | Large first payments go mostly by ACH or check, but a real minority by wire or instant payment, so a fast large first payment is no proof of a scam. Share of first payments of $2,000+ by wire, P2P, RTP or FedNow. |

### Payee timing (timing fix): approved by Martins (11 Dec 2026)

Added after the new-payee timing check (`docs/reviews/phase3_payee_timing.md`) found the timing too
clean: payees from before the run had no "added" date, and no payee was ever added a week or more
before it was paid. Payees set up before the run now carry a setup record (the bank sees them as
"added long ago"); any other genuine electronic payment to a payee not yet set up gets a setup
record minutes before (`scamsim/payees.py`). Checks and direct debits need none. P2P payments to
local businesses now go mostly (80%) to a business the customer already uses (one of their usual
payees), not a random one each time (approved by Martins, 11 Dec 2026: people pay the same
hairdresser or cleaner again and again); without this, payees set up on the spot swamped the
"added more than 24 hours before" share.

| Target | Value | Range | Reason |
|---|---|---|---|
| `genuine_first_payee_added_over_24h_share` | 25% | 15%-40% | Many people set up a payee ahead of paying it (a landlord before rent is due, a tradesperson before the job). Personal customers' genuine first electronic payments to a payee added during the run, after the 60-day warm-up. |
| `genuine_first_payee_added_7d_share` | 8% | 3%-15% | A minority set up a payee a week or more ahead. Same payments as above. |
| `scam_first_payee_added_over_24h_share` | 8% | 4%-15% | Most victims are coached to add and pay at once; in long scams the payee is sometimes set up days or weeks earlier. |

**Structural check:** every genuine electronic payment (ACH, wire, P2P, RTP, FedNow; not checks or
direct debits to billers) by the bank's customers or businesses has a setup record. A full
calibration run stops if any does not; a dev run checks it in CI (`scamsim/tests/test_payee_setup.py`).

### Mule review (Phase 5): approved by Martins (22 Dec 2026)

These describe the bank's fraud team, not the simulator, so no simulated figure is checked against
them. The mule-detection scoring (`models/mule`) uses them for its daily review queue.

| Target | Value | Range | Reason |
|---|---|---|---|
| `review_accounts_per_day` | 10 | 5-25 | About one analyst-day of account reviews at a mid-sized bank. |
| `review_confirms_true_mule_rate` | 90% | 75%-100% | Some mules look ordinary for a while, so a review does not always catch them. |
| `review_wrong_freeze_rate` | 2% | 0%-5% | Reviewers sometimes err on the side of caution with an account that looks like a mule. |

## How the targets are checked (Martins' decision, 1 Dec 2026, for Phase 2 step 8)

- **In CI, the calibration settings are checked exactly**, with no randomness: a large fixed
  calibration sample (for example 400,000 simulated scam victims) is drawn from the settings and
  every target is compared with its tolerance.
- **CI also runs a small dev-size simulation** for structure and stylised facts: the same seed gives
  the same run, ACH, wires and checks move only in business hours on business days, mule accounts
  are mostly young, new payees come before first payments, and so on. **Tail-driven figures (below)
  are never tested on a single small run.**
- **The full run uses 5 seeds.** Each target is judged by the **average across the 5 seeds**, and the
  min-max spread across seeds is reported as a range.
- **Tolerances are not widened** to make single runs pass.
- **Rule adopted 2 December 2026 (Martins), after the 5-seed full run missed one tail-driven target**
  (romance share of losses, 8.15% against 3.84%-7.84%, while the settings give 5.8%): **tail-driven
  targets are judged on the average of 20 seeds; all other targets on the average of 5 seeds.** The
  tail-driven targets are the 18 below (also `TAIL_DRIVEN` in `scamsim/calibrate.py`):
  - average loss per case by type: `ic3_average_loss_investment`, `_bec`, `_tech_support`, `_romance`,
    `_government_impersonation`, `_job`;
  - share of losses by type: `ic3_loss_share_investment`, `_bec`, `_tech_support`, `_romance`,
    `_government_impersonation`, `_job`;
  - `ic3_60plus_share_of_losses`, `ic3_60plus_share_lost_over_100k`;
  - `ftc_business_to_government_impersonation_ratio` and the bank-impersonation ranking
    (`ftc_bank_impersonation_largest_business_share`);
  - `frps_average_ach`, `frps_average_check`.

  The 20-seed check: `uv run python -m scamsim.calibrate --size full --seeds 20 --tail-only` (no
  output files, outside the quiet windows) writes `docs/reviews/phase2_calibration_20seeds_tail.md`
  beside the 5-seed report, which is kept as it is. Tolerances are still never widened.
- **Rule for rechecking after Phase 4 step 1 (Martins, 16 Dec 2026; written here before the run).**
  - **The change being checked:** Phase 4 step 1 changes how the simulator behaves. Scam-specific
    warnings for the wrong scam group work less well, and scam reports name a type.
  - **The rule:**
    1. Rerun the 5-seed check (all targets).
    2. Run the 20-seed check only if any tail-driven target's 5-seed average is **outside its
       tolerance, or within 10% of a tolerance limit**.
    3. Otherwise the 5-seed check is enough.
  - **What "within 10%" means here:** the stricter of the two possible readings, which triggers the
    20-seed check more often. It counts measured against the limit's own value:
    - above 0.9 x the upper limit;
    - or below 1.1 x the lower limit.
  - **Example:** for `ic3_60plus_share_lost_over_100k` (tolerance 0.0418-0.0818), any average above
    0.0736 triggers the 20-seed check.
  - **Results:** the 5-seed result goes to `docs/reviews/phase4_step1_calibration_5seeds.md`.
  - **Outcome (17 Dec 2026):**
    - **5 seeds:** 85 of 86 targets OK on the average. The romance loss share (8.15%) was outside
      its tolerance, and 6 other tail-driven targets were within 10% of a limit. So the rule
      triggered the 20-seed check.
    - **20 seeds:** 18 of 18 tail-driven targets OK on the average (romance 6.66%). Report:
      `docs/reviews/phase4_step1_calibration_20seeds_tail.md`.
    - **Closest to its limit:** `ic3_60plus_share_lost_over_100k`, 0.0800 against an upper limit of
      0.0818.
    - **Nothing changed:** no settings, targets or tolerances.
- **Where the quiet windows apply (Martins, 2 Dec 2026):** they protect the shared Oracle VM and
  Databricks. A run on Martins' own PC may go ahead inside a window with `--on-pc`, which is never
  used on the VM or Databricks. The 20-seed check was run this way.

**How it is built (step 8):**
- `scamsim/calibrate.py` maps every target to its CI check (`CI_CHECKS`), and
  `scamsim/tests/test_calibrate.py::test_every_target_has_a_ci_check` fails if a target has none.
  Scam figures and the bank-impersonation ranking: `test_scams.py` (large sample). Rails:
  `test_behaviour.py` (dev month). Population: `test_population.py`. Mules: `test_mules.py` and
  `test_calibrate.py` (hold times, large sample). Labels, unauthorised fraud and wrong disputes:
  `test_calibrate.py` and `test_reactions_labels.py` (large samples). `median_reporting_delay_days_other_scam`
  is not simulated ("other scam" is not one of the nine simulated types).
- `uv run python -m scamsim.calibrate --size full --seeds 5` runs the 5 seeds (base seed and the next
  four), measures every target in each run, and writes `docs/reviews/phase2_calibration_5seeds.md`:
  average, min-max and OK/OUT per target, plus the warning experiment's eligible scam cases per arm
  for every seed. It checks the quiet windows before each seed and writes a partial report if one begins.

### Tail-driven figures, and why they swing between seeds

Scam losses have a very long tail: in a full 24-month run, the top 1% of victims carry about half of
all scam dollars and the top 10% about 90%. A figure built from **sums or averages of dollars** is
therefore decided by a handful of very large cases (up to the $3 million cap), and moves noticeably
from one seed to the next even though the settings are unchanged. Medians and counts are not.

| Figure (target id) | Why it swings |
|---|---|
| Average loss per case, by type (`ic3_average_loss_*`, 6) | One very large case moves the average of a few hundred to a few thousand victims |
| Share of losses by type (`ic3_loss_share_*`, 6) | The same: the biggest few cases decide which type holds the most dollars |
| 60+ share of losses (`ic3_60plus_share_of_losses`) | Depends on whether the largest cases happen to fall on older or younger victims |
| 60+ who lost over $100,000 (`ic3_60plus_share_lost_over_100k`) | Counts the top of the tail among a few hundred older victims |
| Business / government impersonation losses (`ftc_business_to_government_impersonation_ratio`) | A ratio of two tail-driven sums |
| Bank share of business impersonation (the FTC ranking) | Also a ratio of sums, though the ranking itself held on every seed tried |
| Average ACH and check payment (`frps_average_ach`, `frps_average_check`) | Driven by large supplier invoices from the bigger small businesses (milder) |

Robust figures (checked on single runs where useful): every count share, every median, the shares
of reports with a loss, the 60+ share of complaints, the rail count shares and card averages, and
the population figures.
