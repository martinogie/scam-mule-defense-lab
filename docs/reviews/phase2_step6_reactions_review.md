# Phase 2 step 6: reactions and labels review

Output of `uv run python -m scamsim.reaction_report --size full --months 4` (seed 20261129, 1 Dec 2026).
All figures come from the **calibrated simulation**. The warning effects are hidden model settings (no
published figure); the reporting rate, delays and mislabel share are approved assumptions in
`scamsim/calibration_targets.yaml`. The bank's rules here are a **stand-in** (warn on a first payment of
$1,000+, hold at $10,000+, block payees named in a report) so that people have something to react to;
the real decision policy comes in Phase 4.

How to read it:
- **Sections 1-3 and 8 are truth-side** (only the simulator knows them). The truth is kept in
  `scamsim/truth/`; `scamsim/tests/test_truth.py` checks that nothing in models/, features/, serving/,
  streaming/, casemgmt/, the bank (`scamsim/bank.py`) or the bank-visible tables (`scamsim/labels.py`)
  imports it. The final check (Phase 4) reads it through the same package.
- **Section 4 compares truth with what the bank sees.** The delay table is computed per paid scam
  case from its planned report delay, so it includes reports that land after the 4-month window.
- **Small samples:** 214 warned scam payments in 4 months. Per-type and per-age stop rates rest on
  3-58 payments each and are noisy (e.g. 70-79: 0 of 15). The hidden effects in section 1 are the
  truth; section 2 is one noisy draw from it. Phase 4's experiment runs on the full 24 months.

```text
Reactions and labels in 'full' (seed 20261129, 4 months)

1. The hidden true effect of each warning arm
  Kept in scamsim/truth/warning_effects.yaml (package scamsim.truth).
  Read only by the simulator's agents and the final check; analysis code may not import it
  (scamsim/tests/test_truth.py). Chance a warned scam victim stops the payment:
  scam type                     A generic  B specific  C + 30-min delay
  investment                          12%         18%               24%
  romance                             10%         15%               20%
  impersonation_government            22%         36%               45%
  impersonation_bank                  24%         40%               50%
  impersonation_business              20%         32%               40%
  tech_support                        20%         32%               42%
  job                                 18%         28%               34%
  purchase_non_delivery               22%         30%               33%
  invoice_redirection_bec             25%         38%               48%
  Coached victims (scammer on the phone, 70% of impersonation and tech-support cases): x0.5. Age 60-69/70-79/80+: x0.95/x0.9/x0.85.
  Genuine customers giving up when warned: A 3%, B 4%, C 8%; released after a call 97%.

2. How warned scam victims react (this run)
  Warned scam payments: 214; stopped 47, went ahead 167
  by scam type                  warned  stopped  went ahead
  investment                        20      25%         75%
  romance                            3      33%         67%
  impersonation_government          16       6%         94%
  impersonation_bank                58      21%         79%
  impersonation_business            40      18%         82%
  tech_support                      37      14%         86%
  job                               28      50%         50%
  purchase_non_delivery              5      20%         80%
  invoice_redirection_bec            7      14%         86%
  by age band                   warned  stopped
  18-29                             57      32%
  30-39                             46      13%
  40-49                             26      35%
  50-59                             32      19%
  60-69                             25      20%
  70-79                             15       0%
  80+                                6      33%
  coached by the scammer           110      14%
  not coached                      104      31%
  All outcomes: blocked: scammer adapted 227; went ahead despite the warning 167; released after the call 41; bank's call uncovered the scam 38; stopped: realised it was a scam 24; stopped, but talked round: tries again later 23; blocked: scammer gave up 23

3. Scammer adaptation after a block
  Blocks the scammer adapted to: 227. Every one moved to a new payee (a fresh account), split the
  rest into 2-3 smaller payments, and 60% also switched rail. The gang stops using the blocked
  account for its other victims too. After a second block in the same case, the scammer gives up.
  Example: a tech support scam. On 06 Jan at 10:00 the bank blocked the victim's payment to an account it had on its blocklist (reported by another victim). Within hours the scammer gave a new account, and the victim sent the money in 3 smaller payments by p2p.

4. True vs bank-visible scam labels
  Victims who ever tell the bank: 51% (target 50%, range 30%-70%)
  reporting delay by scam type  median days  target  after 60 days
  investment                           57.5      60          48.3%
  romance                              28.4      45          23.1%
  impersonation_government              2.0       2           0.0%
  impersonation_bank                    0.8       1           0.0%
  impersonation_business                1.7       2           0.0%
  tech_support                          2.8       2           0.0%
  job                                  13.4      14           5.1%
  purchase_non_delivery                10.8      10           4.3%
  invoice_redirection_bec              14.8      21           7.1%
  Scam reports recorded as unauthorised: 12.4% (target 10%, range 5%-20%)
  Reports the bank received in the run (one per reported payment): 2,745
    from scam victims 575; from unauthorised-fraud victims 1,950; wrong disputes 220 (8%)
    Wrong disputes: genuine payments reported as fraud (a model setting, 0.4% of customers a year; no target).
  Many reports arrive after the run ends (long delays): the bank never sees them in this window.

5. When the bank learns an account is a mule
  Mules that received scam money: 145; the bank learned of 108 by the end of the run
  Never learned (in this window): 26%
    learned from a customer's report, traced: 16
    learned from another bank's notice: 92
  Days from the mule's first scam money to the bank knowing (10th/25th/50th/75th/90th): 7 / 10 / 17 / 23 / 34

6. Unauthorised fraud (the contrast case)
  stolen card           669 cases,  2,359 payments, $     351,861; reported so far 584
  account takeover       52 cases,     99 payments, $     192,373; reported so far 21
  Reported: 91% of cases (refund right); median delay 3.1 days (target 3); always labelled 'unauthorised'
  How it differs from scams: the criminal sends the money, not the customer; stolen cards are bursts of card
  payments at unfamiliar shops; takeovers start with a login from a new device and address; reports come fast.

7. Leakage check of the bank-visible tables
  Checked 18 weekly event tables, the decisions table (1,475 rows) and the known-mule table.
  No truth found in any bank-visible table.

8. Whose payments the bank's stand-in rules stopped (truth side, for the review)
  who was paying                warned   held  blocked
  genuine customer                 724     77        0
  scam victim                      217     79      257
  mule                               0      0       46
  unauthorised-fraud victim         32      0       43
  (A scam victim's or fraud victim's genuine payments count under their group. Mules here are
  this bank's own customers who forward money; blocks hit their forwards to reported accounts.)
```

## Two problems found and fixed while building this step

1. **Bank blocked honest shops.** In a first version, a genuine customer's wrong dispute of a card
   payment at a local business put that business on the blocklist, and other customers' honest P2P
   payments to it were then blocked (42 of 168 blocks in a 2-month full-size run). Now only reports of
   final payments (wire, P2P, instant) feed the blocklist. Disputed card payments go through
   chargebacks. Genuine customers blocked: 0 (section 8).
2. **Payments to a closed account (from step 5).** Friends paying an event organiser over the next four
   days kept paying after the organiser closed the account, and the engine stopped the run. Payments
   still owed now skip customers who have left, on both sides. Regression test in
   `scamsim/tests/test_behaviour.py`.

## Settings with no published target (model settings, written down here)
- Wrong disputes: 0.4% of customers a year dispute one of their own genuine card payments, 1-30 days
  later; 70% call it unauthorised.
- Unauthorised fraud: stolen card 1% of customers a year (1-6 card payments, median $90, over 2
  days); account takeover 0.1% of online customers a year (new device and address, new payee, 1-3
  instant/P2P payments, median $1,500 each); 92% reported; reporting delay uses the approved
  `median_reporting_delay_days_unauthorised_fraud` (3 days).
- How the bank learns about mules: a customer's report naming one of this bank's accounts is traced in
  2 days; for victims at other banks, 50% report, after a median of 5 days, and their bank's notice
  follows 2-20 days later.
