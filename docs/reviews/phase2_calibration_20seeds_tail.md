# Phase 2 step 8: tail-driven targets on 20 seeds

`uv run python -m scamsim.calibrate --size full --seeds 20 --tail-only`: 24 months, 200,000 customers, seeds [20261129, 20261130, 20261131, 20261132, 20261133, 20261134, 20261135, 20261136, 20261137, 20261138, 20261139, 20261140, 20261141, 20261142, 20261143, 20261144, 20261145, 20261146, 20261147, 20261148].
**Result: 18 of 18 simulated targets within tolerance on the average.**
Seeds were run two at a time and saved one by one after a Windows Update restart (13 Dec 2026); each seed is deterministic, so the figures are the same as one run.


All figures come from the **calibrated simulation**. Each target is judged by the **average**
across seeds (Martins' rule, 1 Dec 2026; tail-driven targets on 20 seeds, rule of 2 Dec 2026);
the min-max across seeds is shown as a range.
Tolerances are the approved ones, never widened. Run time per seed: 173.9 min, 174.0 min, 164.5 min, 164.1 min, 159.2 min, 158.8 min, 156.6 min, 156.4 min, 159.2 min, 158.4 min, 165.7 min, 164.9 min, 164.4 min, 163.7 min, 162.6 min, 162.7 min, 158.3 min, 157.6 min, 159.5 min, 160.5 min.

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
| frps_average_check | published | 2653 | 2122.4 - 3183.6 | 2305 | 2283 - 2328 | OK |

## Warning experiment: eligible scam cases per arm (Phase 4 sample size)

Stand-in policy: warn on a first payment of $1,000-$9,999 to a new payee on a final rail.
Arms here come from the stand-in hash; Phase 4 assigns them evenly within strata (decided).
Need: about 275 scam cases per arm.

| seed | arm A | arm B | arm C | smallest arm | total cases | warned payments |
|---|---|---|---|---|---|---|
| 20261129 | 316 | 298 | 339 | 298 | 953 | 1,460 |
| 20261130 | 334 | 330 | 287 | 287 | 951 | 1,394 |
| 20261131 | 345 | 318 | 317 | 317 | 980 | 1,480 |
| 20261132 | 313 | 351 | 316 | 313 | 980 | 1,488 |
| 20261133 | 325 | 350 | 279 | 279 | 954 | 1,431 |
| 20261134 | 334 | 316 | 339 | 316 | 989 | 1,507 |
| 20261135 | 289 | 343 | 319 | 289 | 951 | 1,445 |
| 20261136 | 341 | 302 | 289 | 289 | 932 | 1,382 |
| 20261137 | 338 | 369 | 306 | 306 | 1,013 | 1,531 |
| 20261138 | 281 | 318 | 314 | 281 | 913 | 1,391 |
| 20261139 | 334 | 338 | 344 | 334 | 1,016 | 1,533 |
| 20261140 | 337 | 319 | 327 | 319 | 983 | 1,499 |
| 20261141 | 322 | 310 | 334 | 310 | 966 | 1,472 |
| 20261142 | 334 | 291 | 320 | 291 | 945 | 1,390 |
| 20261143 | 337 | 340 | 341 | 337 | 1,018 | 1,504 |
| 20261144 | 345 | 319 | 309 | 309 | 973 | 1,492 |
| 20261145 | 305 | 312 | 316 | 305 | 933 | 1,416 |
| 20261146 | 345 | 326 | 326 | 326 | 997 | 1,518 |
| 20261147 | 316 | 331 | 312 | 312 | 959 | 1,472 |
| 20261148 | 351 | 341 | 310 | 310 | 1,002 | 1,514 |

Smallest arm across seeds: 279 - 337 cases (need about 275).
