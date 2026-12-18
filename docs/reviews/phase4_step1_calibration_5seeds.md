# Phase 4 step 1: calibration recheck on 5 seeds

`uv run python -m scamsim.calibrate --size full --seeds 5`: 24 months, 200,000 customers, seeds [20261129, 20261130, 20261131, 20261132, 20261133].
**Result: 85 of 86 simulated targets within tolerance on the average.**
Phase 4 step 1 recheck. Seeds were run two at a time and saved one by one; each seed is deterministic, so the figures are the same as one run.


All figures come from the **calibrated simulation**. Each target is judged by the **average**
across seeds (Martins' rule, 1 Dec 2026; tail-driven targets on 20 seeds, rule of 2 Dec 2026);
the min-max across seeds is shown as a range.
Tolerances are the approved ones, never widened. Run time per seed: 111.8 min, 112.0 min, 110.2 min, 110.3 min, 86.2 min.

| target | kind | target value | tolerance | average | min - max | judged |
|---|---|---|---|---|---|---|
| ic3_loss_share_investment | published | 0.5433 | 0.4933 - 0.5933 | 0.535 | 0.4701 - 0.5859 | OK |
| ic3_loss_share_bec | published | 0.1914 | 0.1414 - 0.2414 | 0.1735 | 0.1554 - 0.1952 | OK |
| ic3_loss_share_tech_support | published | 0.1341 | 0.0841 - 0.1841 | 0.1282 | 0.1041 - 0.1476 | OK |
| ic3_loss_share_romance | published | 0.0584 | 0.0384 - 0.0784 | 0.08152 | 0.0647 - 0.09634 | OUT |
| ic3_loss_share_government_impersonation | published | 0.0501 | 0.0301 - 0.0701 | 0.0547 | 0.0447 - 0.06072 | OK |
| ic3_loss_share_job | published | 0.0228 | 0.0028 - 0.0428 | 0.02708 | 0.01832 - 0.04636 | OK |
| ic3_count_share_investment | published | 0.3232 | 0.2732 - 0.3732 | 0.3275 | 0.3161 - 0.3366 | OK |
| ic3_count_share_bec | published | 0.1097 | 0.0597 - 0.1597 | 0.1058 | 0.099 - 0.1126 | OK |
| ic3_count_share_tech_support | published | 0.2116 | 0.1616 - 0.2616 | 0.2125 | 0.2035 - 0.2235 | OK |
| ic3_count_share_romance | published | 0.1026 | 0.0526 - 0.1526 | 0.102 | 0.09723 - 0.1084 | OK |
| ic3_count_share_government_impersonation | published | 0.1436 | 0.0936 - 0.1936 | 0.1415 | 0.1306 - 0.1514 | OK |
| ic3_count_share_job | published | 0.1093 | 0.0593 - 0.1593 | 0.1107 | 0.1066 - 0.114 | OK |
| ic3_average_loss_investment | published | 118500 | 82950 - 154050 | 1.028e+05 | 8.621e+04 - 1.241e+05 | OK |
| ic3_average_loss_bec | published | 123005 | 86103.5 - 159906 | 1.023e+05 | 9.528e+04 - 1.07e+05 | OK |
| ic3_average_loss_tech_support | published | 44664 | 31264.8 - 58063.2 | 3.768e+04 | 3.233e+04 - 4.478e+04 | OK |
| ic3_average_loss_romance | published | 40126 | 28088.2 - 52163.8 | 4.978e+04 | 4.375e+04 - 5.493e+04 | OK |
| ic3_average_loss_government_impersonation | published | 24610 | 17227 - 31993 | 2.444e+04 | 2.002e+04 - 3.228e+04 | OK |
| ic3_average_loss_job | published | 14701 | 10290.7 - 19111.3 | 1.512e+04 | 1.088e+04 - 2.602e+04 | OK |
| ftc_median_loss_investment | published | 9196 | 6437.2 - 11954.8 | 9540 | 8258 - 1.093e+04 | OK |
| ftc_median_loss_imposter | published | 800 | 560 - 1040 | 901.3 | 863.2 - 938.7 | OK |
| ftc_median_loss_online_shopping | published | 130 | 91 - 169 | 132.8 | 123.2 - 142.3 | OK |
| ftc_median_loss_job | published | 2250 | 1575 - 2925 | 2512 | 2140 - 2911 | OK |
| ftc_share_reporting_loss_imposter | published | 0.22 | 0.17 - 0.27 | 0.1932 | 0.1914 - 0.195 | OK |
| ftc_share_reporting_loss_investment | published | 0.79 | 0.74 - 0.84 | 0.79 | 0.79 - 0.79 | OK |
| ic3_60plus_share_of_losses | published | 0.3711 | 0.3211 - 0.4211 | 0.4188 | 0.3951 - 0.4481 | OK |
| ic3_60plus_share_of_complaints | published | 0.1996 | 0.1496 - 0.2496 | 0.2337 | 0.2281 - 0.2408 | OK |
| ic3_60plus_share_lost_over_100k | published | 0.0618 | 0.0418 - 0.0818 | 0.08145 | 0.0621 - 0.1035 | OK |
| ftc_business_to_government_impersonation_ratio | published | 1.087 | 0.8696 - 1.3044 | 0.8841 | 0.7106 - 0.9613 | OK |
| ftc_bank_impersonation_largest_business_share | ranking | bank first | | | | OK |
| frps_count_share_cards | published | 0.7934 | 0.7634 - 0.8234 | 0.7945 | 0.7938 - 0.7954 | OK |
| frps_count_share_ach | published | 0.1677 | 0.1377 - 0.1977 | 0.1625 | 0.1616 - 0.1633 | OK |
| frps_count_share_checks | published | 0.0389 | 0.0089 - 0.0689 | 0.04299 | 0.04288 - 0.04307 | OK |
| frps_value_share_cards | published | 0.0821 | 0.0521 - 0.1121 | 0.08897 | 0.08752 - 0.09042 | OK |
| frps_value_share_ach | published | 0.7433 | 0.7133 - 0.7733 | 0.7215 | 0.7182 - 0.7262 | OK |
| frps_value_share_checks | published | 0.1746 | 0.1446 - 0.2046 | 0.1896 | 0.1863 - 0.1913 | OK |
| frps_average_credit_card | published | 97 | 77.6 - 116.4 | 96.67 | 96.6 - 96.72 | OK |
| frps_average_debit_card | published | 41 | 32.8 - 49.2 | 42.91 | 42.84 - 42.97 | OK |
| frps_average_ach | published | 2622 | 2097.6 - 3146.4 | 2333 | 2300 - 2376 | OK |
| frps_average_check | published | 2653 | 2122.4 - 3183.6 | 2316 | 2300 - 2328 | OK |
| rtp_average_payment | published | 3252 | 2276.4 - 4227.6 | 2747 | 2739 - 2754 | OK |
| census_adult_share_18_29 | published | 0.2049 | 0.1849 - 0.2249 | 0.2048 | 0.2038 - 0.2055 | OK |
| census_adult_share_30_39 | published | 0.172 | 0.152 - 0.192 | 0.1721 | 0.1703 - 0.1733 | OK |
| census_adult_share_40_49 | published | 0.1576 | 0.1376 - 0.1776 | 0.1577 | 0.157 - 0.1585 | OK |
| census_adult_share_50_59 | published | 0.1479 | 0.1279 - 0.1679 | 0.1479 | 0.1469 - 0.1488 | OK |
| census_adult_share_60_69 | published | 0.152 | 0.132 - 0.172 | 0.1518 | 0.151 - 0.1531 | OK |
| census_adult_share_70_79 | published | 0.1102 | 0.0902 - 0.1302 | 0.11 | 0.1085 - 0.1119 | OK |
| census_adult_share_80plus | published | 0.0555 | 0.0355 - 0.0755 | 0.05579 | 0.05527 - 0.05638 | OK |
| census_share_top10_metros | published | 0.2624 | 0.2424 - 0.2824 | 0.2615 | 0.2601 - 0.2621 | OK |
| annual_scam_victim_rate | assumption | 0.015 | 0.005 - 0.03 | 0.01469 | 0.01456 - 0.0149 | OK |
| scam_reporting_rate_to_bank | assumption | 0.5 | 0.3 - 0.7 | 0.4945 | 0.4838 - 0.5035 | OK |
| median_reporting_delay_days_impersonation_bank | assumption | 1 | 0.5 - 3 | 1.008 | 0.9293 - 1.061 | OK |
| median_reporting_delay_days_impersonation_government | assumption | 2 | 1 - 5 | 2.025 | 1.955 - 2.107 | OK |
| median_reporting_delay_days_impersonation_business | assumption | 2 | 1 - 5 | 1.963 | 1.901 - 2.042 | OK |
| median_reporting_delay_days_tech_support | assumption | 2 | 1 - 7 | 2.011 | 1.876 - 2.063 | OK |
| median_reporting_delay_days_other_scam | assumption | 7 | | | | not simulated |
| median_reporting_delay_days_purchase_non_delivery | assumption | 10 | 7 - 21 | 9.888 | 9.64 - 10.15 | OK |
| median_reporting_delay_days_job | assumption | 14 | 7 - 30 | 13.99 | 12.82 - 15.88 | OK |
| median_reporting_delay_days_invoice_redirection_bec | assumption | 21 | 7 - 45 | 20.42 | 18.33 - 21.67 | OK |
| median_reporting_delay_days_romance | assumption | 45 | 30 - 90 | 43.73 | 39.61 - 47.79 | OK |
| median_reporting_delay_days_investment | assumption | 60 | 30 - 90 | 58.68 | 56.93 - 60.49 | OK |
| median_reporting_delay_days_unauthorised_fraud | assumption | 3 | 1 - 14 | 3.043 | 2.981 - 3.096 | OK |
| reporting_delay_spread | assumption | 1 | 0.7 - 1.3 | 1.001 | 0.9922 - 1.011 | OK |
| mislabelled_as_unauthorised_rate | assumption | 0.1 | 0.05 - 0.2 | 0.09975 | 0.09091 - 0.1049 | OK |
| mule_account_share | assumption | 0.002 | 0.001 - 0.005 | 0.002264 | 0.002249 - 0.00228 | OK |
| mule_median_forwarding_hours | assumption | 6 | 1 - 48 | 5.936 | 5.846 - 5.99 | OK |
| mule_young_account_share | assumption | 0.6 | 0.4 - 0.8 | 0.5348 | 0.5272 - 0.5454 | OK |
| customer_young_account_share | assumption | 0.1 | 0.05 - 0.15 | 0.1002 | 0.09984 - 0.1007 | OK |
| digital_primary_share | assumption | 0.7 | 0.6 - 0.8 | 0.7001 | 0.6994 - 0.7006 | OK |
| business_share_under_5_staff | assumption | 0.6 | 0.5 - 0.7 | 0.5959 | 0.5913 - 0.5998 | OK |
| stolen_card_victims_per_year | assumption | 0.01 | 0.003 - 0.03 | 0.008078 | 0.00778 - 0.008191 | OK |
| account_takeover_victims_per_year | assumption | 0.001 | 0.0003 - 0.005 | 0.0008111 | 0.0007362 - 0.0008613 | OK |
| wrong_disputes_per_year | assumption | 0.004 | 0.001 - 0.01 | 0.00356 | 0.003477 - 0.003715 | OK |
| session_on_call_genuine | assumption | 0.05 | 0.02 - 0.1 | 0.05 | 0.04992 - 0.05008 | OK |
| session_on_call_scam_coached | assumption | 0.85 | 0.6 - 0.95 | 0.8498 | 0.8347 - 0.8646 | OK |
| session_on_call_scam_other | assumption | 0.15 | 0.05 - 0.3 | 0.149 | 0.1461 - 0.1511 | OK |
| session_remote_access_genuine | assumption | 0.005 | 0.001 - 0.02 | 0.004999 | 0.004963 - 0.005021 | OK |
| session_remote_access_tech_support | assumption | 0.6 | 0.3 - 0.8 | 0.5877 | 0.558 - 0.606 | OK |
| session_remote_access_scam_other | assumption | 0.05 | 0.01 - 0.15 | 0.0511 | 0.04785 - 0.05503 | OK |
| session_confirm_median_seconds_genuine | assumption | 20 | 10 - 40 | 20 | 20 - 20 | OK |
| session_confirm_median_seconds_scam | assumption | 40 | 20 - 90 | 40 | 40 - 40 | OK |
| session_payee_pasted_genuine | assumption | 0.35 | 0.2 - 0.5 | 0.3499 | 0.3497 - 0.3501 | OK |
| session_payee_pasted_scam | assumption | 0.6 | 0.4 - 0.85 | 0.5987 | 0.5946 - 0.6018 | OK |
| genuine_first_payee_elsewhere_low_fan_in_share | assumption | 0.5 | 0.4 - 0.75 | 0.6238 | 0.6228 - 0.6244 | OK |
| genuine_first_payment_2k_fast_share | assumption | 0.3 | 0.15 - 0.5 | 0.2806 | 0.2797 - 0.2817 | OK |
| genuine_first_payee_added_over_24h_share | assumption | 0.25 | 0.15 - 0.4 | 0.2155 | 0.2152 - 0.2158 | OK |
| genuine_first_payee_added_7d_share | assumption | 0.08 | 0.03 - 0.15 | 0.07518 | 0.07486 - 0.07543 | OK |
| scam_first_payee_added_over_24h_share | assumption | 0.08 | 0.04 - 0.15 | 0.07916 | 0.06926 - 0.08521 | OK |

## Warning experiment: eligible scam cases per arm (Phase 4 sample size)

Stand-in policy: warn on a first payment of $1,000-$9,999 to a new payee on a final rail.
Arms here come from the stand-in hash; Phase 4 assigns them evenly within strata (decided).
Need: about 275 scam cases per arm.

| seed | arm A | arm B | arm C | smallest arm | total cases | warned payments |
|---|---|---|---|---|---|---|
| 20261129 | 314 | 297 | 340 | 297 | 951 | 1,460 |
| 20261130 | 335 | 330 | 287 | 287 | 952 | 1,399 |
| 20261131 | 344 | 318 | 317 | 317 | 979 | 1,476 |
| 20261132 | 313 | 350 | 316 | 313 | 979 | 1,489 |
| 20261133 | 324 | 348 | 279 | 279 | 951 | 1,431 |

Smallest arm across seeds: 279 - 317 cases (need about 275).
