# Phase 2 step 8: tail-driven targets on 20 seeds

`uv run python -m scamsim.calibrate --size full --seeds 20 --tail-only --on-pc` (run on Martins' PC, 2 Dec 2026, no output files): 24 months, 200,000 customers, seeds [20261129, 20261130, 20261131, 20261132, 20261133, 20261134, 20261135, 20261136, 20261137, 20261138, 20261139, 20261140, 20261141, 20261142, 20261143, 20261144, 20261145, 20261146, 20261147, 20261148].
**Result: 18 of 18 simulated targets within tolerance on the average.**

All figures come from the **calibrated simulation**. Each target is judged by the **average**
across seeds (Martins' rule, 1 Dec 2026; tail-driven targets on 20 seeds, rule of 2 Dec 2026);
the min-max across seeds is shown as a range. The 5-seed report (phase2_calibration_5seeds.md) is kept as it is.
Tolerances are the approved ones, never widened. Run time per seed: 7.1 min, 5.6 min, 5.6 min, 5.8 min, 5.7 min, 5.7 min, 5.7 min, 5.7 min, 5.7 min, 5.6 min, 5.7 min, 5.6 min, 5.7 min, 5.6 min, 5.6 min, 5.6 min, 5.7 min, 5.6 min, 5.6 min, 5.6 min.

| target | kind | target value | tolerance | average | min - max | judged |
|---|---|---|---|---|---|---|
| ic3_loss_share_investment | published | 0.5433 | 0.4933 - 0.5933 | 0.5467 | 0.4641 - 0.6035 | OK |
| ic3_loss_share_bec | published | 0.1914 | 0.1414 - 0.2414 | 0.1755 | 0.1361 - 0.2453 | OK |
| ic3_loss_share_tech_support | published | 0.1341 | 0.0841 - 0.1841 | 0.1351 | 0.09385 - 0.1927 | OK |
| ic3_loss_share_romance | published | 0.0584 | 0.0384 - 0.0784 | 0.06656 | 0.04258 - 0.1043 | OK |
| ic3_loss_share_government_impersonation | published | 0.0501 | 0.0301 - 0.0701 | 0.0507 | 0.03256 - 0.06877 | OK |
| ic3_loss_share_job | published | 0.0228 | 0.0028 - 0.0428 | 0.02546 | 0.01712 - 0.04636 | OK |
| ic3_average_loss_investment | published | 118500 | 82950 - 154050 | 1.053e+05 | 8.621e+04 - 1.241e+05 | OK |
| ic3_average_loss_bec | published | 123005 | 86103.5 - 159906 | 9.993e+04 | 7.059e+04 - 1.392e+05 | OK |
| ic3_average_loss_tech_support | published | 44664 | 31264.8 - 58063.2 | 3.922e+04 | 2.811e+04 - 5.524e+04 | OK |
| ic3_average_loss_romance | published | 40126 | 28088.2 - 52163.8 | 4.014e+04 | 2.476e+04 - 6.262e+04 | OK |
| ic3_average_loss_government_impersonation | published | 24610 | 17227 - 31993 | 2.225e+04 | 1.365e+04 - 3.25e+04 | OK |
| ic3_average_loss_job | published | 14701 | 10290.7 - 19111.3 | 1.446e+04 | 9951 - 2.602e+04 | OK |
| ic3_60plus_share_of_losses | published | 0.3711 | 0.3211 - 0.4211 | 0.3977 | 0.3179 - 0.4521 | OK |
| ic3_60plus_share_lost_over_100k | published | 0.0618 | 0.0418 - 0.0818 | 0.08002 | 0.0621 - 0.1035 | OK |
| ftc_business_to_government_impersonation_ratio | published | 1.087 | 0.8696 - 1.3044 | 0.9956 | 0.4923 - 1.488 | OK |
| ftc_bank_impersonation_largest_business_share | ranking | bank first | | | | OK |
| frps_average_ach | published | 2622 | 2097.6 - 3146.4 | 2315 | 2278 - 2372 | OK |
| frps_average_check | published | 2653 | 2122.4 - 3183.6 | 2268 | 2242 - 2298 | OK |

## Warning experiment: eligible scam cases per arm (Phase 4 sample size)

Stand-in policy: warn on a first payment of $1,000-$9,999 to a new payee on a final rail.
Arms here come from the stand-in hash; Phase 4 assigns them evenly within strata (decided).
Need: about 275 scam cases per arm.

| seed | arm A | arm B | arm C | smallest arm | total cases | warned payments |
|---|---|---|---|---|---|---|
| 20261129 | 327 | 312 | 370 | 312 | 1,009 | 1,549 |
| 20261130 | 346 | 320 | 303 | 303 | 969 | 1,455 |
| 20261131 | 351 | 335 | 308 | 308 | 994 | 1,505 |
| 20261132 | 340 | 346 | 328 | 328 | 1,014 | 1,544 |
| 20261133 | 359 | 345 | 323 | 323 | 1,027 | 1,542 |
| 20261134 | 333 | 337 | 327 | 327 | 997 | 1,501 |
| 20261135 | 290 | 341 | 304 | 290 | 935 | 1,428 |
| 20261136 | 349 | 340 | 305 | 305 | 994 | 1,475 |
| 20261137 | 357 | 391 | 307 | 307 | 1,055 | 1,634 |
| 20261138 | 300 | 348 | 305 | 300 | 953 | 1,433 |
| 20261139 | 331 | 330 | 329 | 329 | 990 | 1,483 |
| 20261140 | 340 | 357 | 351 | 340 | 1,048 | 1,607 |
| 20261141 | 323 | 318 | 335 | 318 | 976 | 1,479 |
| 20261142 | 340 | 310 | 334 | 310 | 984 | 1,465 |
| 20261143 | 337 | 359 | 319 | 319 | 1,015 | 1,526 |
| 20261144 | 371 | 313 | 336 | 313 | 1,020 | 1,593 |
| 20261145 | 338 | 346 | 335 | 335 | 1,019 | 1,535 |
| 20261146 | 344 | 314 | 317 | 314 | 975 | 1,494 |
| 20261147 | 334 | 346 | 319 | 319 | 999 | 1,542 |
| 20261148 | 335 | 355 | 337 | 335 | 1,027 | 1,594 |

Smallest arm across seeds: 290 - 340 cases (need about 275).

## Notes

- **Romance share of losses:** 6.66% on the 20-seed average (target 5.84%, tolerance 3.84%-7.84%). On the 5-seed average it
  was 8.15% (a recorded miss, kept in phase2_results.md). Seeds still range from 4.3% to 10.4%, which is why these
  targets are judged on 20 seeds.
- **Closest to an edge:** `ic3_60plus_share_lost_over_100k` averages 8.00% against a tolerance up to 8.18%.
- **Phase 4 sample size:** across all 20 seeds the smallest arm has 290-340 eligible scam cases (need about 275).
