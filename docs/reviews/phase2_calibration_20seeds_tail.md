# Phase 2 step 8: tail-driven targets on 20 seeds

`uv run python -m scamsim.calibrate --size full --seeds 20 --tail-only`: 24 months, 200,000 customers, seeds [20261129, 20261130, 20261131, 20261132, 20261133, 20261134, 20261135, 20261136, 20261137, 20261138, 20261139, 20261140, 20261141, 20261142, 20261143, 20261144, 20261145, 20261146, 20261147, 20261148].
**Result: 18 of 18 simulated targets within tolerance on the average.**

All figures come from the **calibrated simulation**. Each target is judged by the **average**
across seeds (Martins' rule, 1 Dec 2026; tail-driven targets on 20 seeds, rule of 2 Dec 2026);
the min-max across seeds is shown as a range.
Tolerances are the approved ones, never widened. Run time per seed: 55.2 min, 56.6 min, 57.9 min, 57.0 min, 45.1 min, 58.2 min, 57.1 min, 61.1 min, 24.2 min, 49.8 min, 30.5 min, 42.7 min, 36.0 min, 50.7 min, 27.4 min, 47.3 min, 53.1 min, 42.4 min, 52.1 min, 34.2 min.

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
| frps_average_ach | published | 2622 | 2097.6 - 3146.4 | 2320 | 2283 - 2376 | OK |
| frps_average_check | published | 2653 | 2122.4 - 3183.6 | 2305 | 2282 - 2327 | OK |

## Warning experiment: eligible scam cases per arm (Phase 4 sample size)

Stand-in policy: warn on a first payment of $1,000-$9,999 to a new payee on a final rail.
Arms here come from the stand-in hash; Phase 4 assigns them evenly within strata (decided).
Need: about 275 scam cases per arm.

| seed | arm A | arm B | arm C | smallest arm | total cases | warned payments |
|---|---|---|---|---|---|---|
| 20261129 | 337 | 316 | 366 | 316 | 1,019 | 1,549 |
| 20261130 | 361 | 311 | 304 | 304 | 976 | 1,480 |
| 20261131 | 341 | 315 | 316 | 315 | 972 | 1,437 |
| 20261132 | 335 | 357 | 347 | 335 | 1,039 | 1,536 |
| 20261133 | 359 | 346 | 296 | 296 | 1,001 | 1,511 |
| 20261134 | 333 | 353 | 334 | 333 | 1,020 | 1,527 |
| 20261135 | 300 | 340 | 324 | 300 | 964 | 1,454 |
| 20261136 | 357 | 320 | 318 | 318 | 995 | 1,487 |
| 20261137 | 363 | 361 | 283 | 283 | 1,007 | 1,496 |
| 20261138 | 311 | 364 | 314 | 311 | 989 | 1,466 |
| 20261139 | 342 | 345 | 341 | 341 | 1,028 | 1,585 |
| 20261140 | 327 | 338 | 350 | 327 | 1,015 | 1,528 |
| 20261141 | 328 | 320 | 346 | 320 | 994 | 1,468 |
| 20261142 | 329 | 294 | 316 | 294 | 939 | 1,367 |
| 20261143 | 313 | 335 | 325 | 313 | 973 | 1,446 |
| 20261144 | 387 | 337 | 333 | 333 | 1,057 | 1,549 |
| 20261145 | 323 | 335 | 341 | 323 | 999 | 1,481 |
| 20261146 | 350 | 345 | 312 | 312 | 1,007 | 1,537 |
| 20261147 | 356 | 299 | 312 | 299 | 967 | 1,472 |
| 20261148 | 370 | 328 | 368 | 328 | 1,066 | 1,624 |

Smallest arm across seeds: 283 - 341 cases (need about 275).
