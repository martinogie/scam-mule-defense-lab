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

4. **Costs approved as proposed** (docs/reviews/phase4_cost_proposal.md, local until Phase 4 step 6).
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
