# docs/experiments/

Analysis plans and power calculations, committed BEFORE an experiment runs (Phase 4 warning A/B
test).

## Decisions already made for the Phase 4 warning experiment (Martins, 1 Dec 2026)

1. **Balanced randomisation.** Each customer keeps one arm for the whole experiment (sticky), but
   arms are assigned evenly within strata of risk band x scam type, as the blueprint specifies, so
   the three arms come out close to equal. A plain hash of the account number (the Phase 2 stand-in)
   is not enough: in a 24-month run it gave 327 / 312 / 370 warned scam cases per arm.
2. **Its own deployment period.** The experiment runs in a separate simulated deployment period,
   after Phase 3, with the trained Phase 3 model live and deciding who is flagged. Its length is set
   by the power calculation (about 275 scam cases per arm to detect 18% -> 28%). It does not reuse
   or change the Phase 3 train / tune / test split (months 1-14 / 15-18 / 19-24).
3. **Sample size evidence from Phase 2.** With the stand-in policy (warn on a first payment of
   $1,000-$9,999 on a final rail), one 24-month full-size run gave 1,549 eligible scam payments and
   1,009 distinct scam cases (smallest arm 312). Step 8's 5-seed run reports the per-arm counts for
   every seed as a range (docs/reviews/phase2_step6_reactions_review.md has the first run).

## Decisions for Phase 4 (Martins, 16 Dec 2026)

4. **Costs approved as proposed** (docs/reviews/phase4_cost_proposal.md).
   - **The three warning stop rates** stay placeholders until the experiment measures them.
   - **Scale-up from reported to true scams:** the model's probability counts only reported scams.
     It is multiplied by 2.0 (range 1.5-3x) and capped at 1.0.
5. **What the policy minimises:** the cost to everyone (bank + customer).
   - The bank's own cost is shown beside it.
   - Results are reported under all three refund regimes: US today, a voluntary refund, and a
     UK-style 50/50 split.
   - Places where the bank's own cost and the total cost point to different actions are
     highlighted.
6. **Balance:** arms are balanced by risk band x *predicted* scam group. Results are reported by the
   type the customer later names in their report.
7. **The predicted scam group:** a fixed rule (scamsim/scam_groups.py), approved exactly as written
   and not changed after it was measured.

   | Group | Rule |
   |---|---|
   | Impersonation | on a call, or remote access |
   | Investment / romance | otherwise, paid this payee before, or $5,000 or more |
   | Purchase / job / invoice | the rest |

   On the tune months (15-18) it puts 60% of scam payments in the right group, against 51% for
   always guessing the biggest group. By true group:

   | True group | Right |
   |---|---|
   | Impersonation | 69% |
   | Investment / romance | 62% |
   | Purchase / job / invoice | 38% |

   **Limitation:** purchase, job and invoice scams are identified only 38% of the time, and are
   often guessed as investment / romance. A rule using the payer's account type (business) might
   help invoice redirection. That is recorded here, not changed.
8. **A wrong guess weakens the scam-specific warning** (hidden simulator setting).
   - An arm B warning written for the wrong group works like the generic warning x 0.9
     (range 0.7-1.0).
   - Arm C also keeps the delay's own benefit.
9. **Reports name a scam type.** A hidden 10% of them (range 5-20%) name the wrong type.

## The bank's live policy (Phase 4 step 2; cut-offs decided at stop 1)

`scamsim/live_bank.py` replaces the Phase 2 stand-in rules for Phase 4 runs. Phase 2 and 3 runs
are unchanged.

- **Live scoring.** Every scored payment is scored as it happens with the frozen Phase 3 model
  plus its Phase 4 calibration. The features use only earlier events.
  - With nothing stopped, the features at decision time equal the offline features exactly.
    `scamsim/tests/test_live_bank.py` checks this on every payment of a small run.
  - One known difference: a payment the bank stopped stays in its memory as an attempt.
- **Risk bands.** These are Phase 3's alert budgets, turned into fixed probability cut-offs on the
  tune months (`models/scam/live_bands.py` -> `docs/model_cards/scam_phase4_bands.json`):

  | Band | Share of scored payments | Action |
  |---|---|---|
  | very high | top 0.1% | always held and called, never randomised |
  | high | next 0.4% | warned (experiment) |
  | elevated | next 0.5% | warned (experiment) |
  | low | the rest | allowed |

  - The bank acts only on wire, P2P, RTP and FedNow, as the stand-in did. Payees named in reports
    are still blocked.
  - **Status:** decided at review stop 1 (Martins, 17 Dec 2026): the cut-offs are kept as
    proposed and the hold cut-off is not raised. The `status` field in the JSON file still says
    proposed, because it was written before the decision.
- **Arms.** A customer is assigned at their first warned payment in the experiment and keeps the
  arm.
  - Arms are dealt in shuffled blocks of A, B and C within each stratum of risk band (elevated,
    high) x predicted scam group, so each stratum's arms differ by at most one customer.
  - Before the experiment starts (the warm-up), every warning is arm A and nobody is assigned.
- **Checkpoints.** The run is saved at the end of every month. If the PC stops, it resumes from
  there with identical output. At most one simulated month is lost.

## Analysis plan

- `docs/experiments/phase4_warning_experiment_plan.md`: the FINAL analysis plan and power
  calculation, approved at review stop 1 (17 Dec 2026) and committed before any experiment run.

## Phase 5: mule detection (22 Dec 2026)

Plans committed before fitting: `docs/model_cards/mule_selection_rule.md` (the candidates, their fixed
settings and the rule) and `phase5_payee_risk_plan.md` (step 7). Results, all from the calibrated
simulation:

| File | What it holds |
|---|---|
| `phase5_step1.json` | the run, the mules and when the bank learns about them |
| `phase5_features.json` | the daily feature build (rows, time, size) |
| `phase5_lightgbm.json`, `phase5_graphsage.json` | how each model was trained |
| `phase5_tune.json` | the review queue on the tune months (15-18) for every candidate |
| `phase5_frozen.json` | the choice, with the SHA-256 of the model and of the rule |
| `phase5_test_<seed>.json` | the one-time test (months 19-24), one file per seed |
| `phase5_payee_risk.json` | step 7: payee mule risk in the scam model, tune months and fresh seed |
| `phase5_payee_banks.json` | step 7 decision: share of victims' scam dollars paid to accounts at this bank (seed 20261129) |
