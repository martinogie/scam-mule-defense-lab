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
