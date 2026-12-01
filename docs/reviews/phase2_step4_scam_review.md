# Phase 2 step 4: scam review

Output of `uv run python -m scamsim.scam_report --size full --months 3` (seed 20261129, 1 Dec 2026).
All figures are from the **calibrated simulation**; the targets are real FBI IC3 2025 and FTC figures.
Names are fake (Faker lists) and describe nobody.

```text
Scams in 'full' (seed 20261129, 24 months): 6,194 victims who paid

1. Who gets scammed: victims and losses by age (this run)
  Age     customers  victims  losses   average loss
  18-29      20.5%    24.3%   18.7%        $23,576
  30-39      17.2%    20.5%   15.7%        $23,405
  40-49      15.7%    16.7%   12.4%        $22,748
  50-59      14.7%    15.6%   11.1%        $21,782
  60-69      15.3%    11.7%   22.7%        $59,193
  70-79      10.9%     7.9%   13.0%        $50,597
  80+         5.6%     3.4%    6.5%        $57,894
  Settings check:
  OK  Share of all complaints filed by people aged 60+                    22.4%  target 20.0%
  OK  Share of all reported losses suffered by people aged 60+            38.4%  target 37.1%
  OK  Share of complainants aged 60+ who lost more than $100,000 (th       7.9%  target 6.2%
  This run:
  OK  Share of all complaints filed by people aged 60+                    23.0%  target 20.0%
  OUT Share of all reported losses suffered by people aged 60+            42.1%  target 37.1%
  OK  Share of complainants aged 60+ who lost more than $100,000 (th       7.9%  target 6.2%
  Victims a year: 1.46% of retail customers (assumption 1.50%)

2. Loss per victim (this run)
  6,194 victims; total $212,508,853; average $34,309; median $779
  10th / 25th / 50th / 75th / 90th / 99th percentile: $47 / $146 / $779 / $6,900 / $40,483 / $716,564; largest $3,000,000
  21.4% lost over $10,000 and 5.4% over $100,000; the top 1% of victims carry 50% of all dollars, the top 10% 90%
  Settings check:
  OK  Average loss per investment-scam complaint, 2025                 $103,230  target $118,500
  OK  Average loss per BEC complaint, 2025                             $102,326  target $123,005
  OK  Average loss per tech/customer support complaint, 2025            $35,348  target $44,664
  OK  Average loss per romance-scam complaint, 2025                     $33,661  target $40,126
  OK  Average loss per government-impersonation complaint, 2025         $20,764  target $24,610
  OK  Average loss per job-scam complaint, 2025                         $14,784  target $14,701
  OK  Median loss on investment-scam reports with a loss, 2024 (long     $9,515  target $9,196
  OK  Median loss on imposter-scam reports with a loss, 2024               $883  target $800
  OK  Median loss on online-shopping fraud reports with a loss, 2024       $134  target $130
  OK  Median loss on business and job opportunity reports with a los     $2,535  target $2,250
  This run:
  OK  Average loss per investment-scam complaint, 2025                 $103,700  target $118,500
  OK  Average loss per BEC complaint, 2025                              $94,762  target $123,005
  OK  Average loss per tech/customer support complaint, 2025            $32,259  target $44,664
  OK  Average loss per romance-scam complaint, 2025                     $49,996  target $40,126
  OK  Average loss per government-impersonation complaint, 2025         $25,364  target $24,610
  OK  Average loss per job-scam complaint, 2025                         $11,251  target $14,701
  OK  Median loss on investment-scam reports with a loss, 2024 (long     $7,830  target $9,196
  OK  Median loss on imposter-scam reports with a loss, 2024               $839  target $800
  OK  Median loss on online-shopping fraud reports with a loss, 2024       $132  target $130
  OK  Median loss on business and job opportunity reports with a los     $2,716  target $2,250

3. Scam mix (within the six IC3 types)
  Settings check:
  OK  Investment scams' share of complaints among the six modelled s      32.3%  target 32.3%
  OK  Investment scams' share of losses among the six modelled scam       55.5%  target 54.3%
  OK  BEC share of complaints among the six modelled scam types           11.0%  target 11.0%
  OK  Business email compromise share of losses among the six modell      18.7%  target 19.1%
  OK  Tech/customer support share of complaints among the six modell      21.1%  target 21.2%
  OK  Tech/customer support scams' share of losses among the six mod      12.4%  target 13.4%
  OK  Romance share of complaints among the six modelled scam types       10.3%  target 10.3%
  OK  Romance scams' share of losses among the six modelled scam typ       5.8%  target 5.8%
  OK  Government impersonation share of complaints among the six mod      14.3%  target 14.4%
  OK  Government impersonation share of losses among the six modelle       4.9%  target 5.0%
  OK  Job scams' share of complaints among the six modelled scam typ      11.0%  target 10.9%
  OK  Job scams' share of losses among the six modelled scam types         2.7%  target 2.3%
  This run:
  OK  Investment scams' share of complaints among the six modelled s      32.9%  target 32.3%
  OK  Investment scams' share of losses among the six modelled scam       56.0%  target 54.3%
  OK  BEC share of complaints among the six modelled scam types           10.8%  target 11.0%
  OK  Business email compromise share of losses among the six modell      16.8%  target 19.1%
  OK  Tech/customer support share of complaints among the six modell      21.3%  target 21.2%
  OK  Tech/customer support scams' share of losses among the six mod      11.3%  target 13.4%
  OK  Romance share of complaints among the six modelled scam types        9.3%  target 10.3%
  OK  Romance scams' share of losses among the six modelled scam typ       7.7%  target 5.8%
  OK  Government impersonation share of complaints among the six mod      15.1%  target 14.4%
  OK  Government impersonation share of losses among the six modelle       6.3%  target 5.0%
  OK  Job scams' share of complaints among the six modelled scam typ      10.7%  target 10.9%
  OK  Job scams' share of losses among the six modelled scam types         2.0%  target 2.3%
  Approaches that end in a loss (settings):
  OK  Share of imposter-scam reports where money was lost (most cont      19.3%  target 22.0%
  OK  Share of investment-scam reports where money was lost, 2024         79.0%  target 79.0%

4. Bank impersonation (FTC: banks are the largest slice of business impersonation)
  OK  settings check: banks 68% of business-impersonation losses; next largest brand 10%
  OK  this run: banks 60% of business-impersonation losses; next largest brand 13%
  OK  Business-impersonation losses / government-impersonation losse      0.985  target 1.09

5. How each scam unfolds (this run)
  Type                         contact to   payments  first to    test     main rails
                               1st payment  (median)  last (days) payment
  Investment                      34.4 d        6       47.1      99%   wire 35%, ach 25%, rtp 20%
  Romance                         69.5 d        4       40.0      98%   p2p 35%, wire 35%, rtp 30%
  Government impersonation         0.7 d        2        0.7       0%   rtp 40%, p2p 30%, wire 30%
  Bank impersonation               0.7 d        1        0.0       0%   rtp 50%, p2p 25%, fednow 15%
  Business impersonation           1.6 d        2        0.0       0%   p2p 50%, rtp 30%, card 20%
  Tech support                     0.7 d        2        8.0      39%   wire 45%, rtp 35%, p2p 20%
  Job                             12.7 d        2        0.3       0%   p2p 60%, rtp 40%
  Purchase (never delivered)       2.4 d        1        0.0       0%   p2p 55%, card 45%
  Invoice redirection (BEC)       17.5 d        2        1.1       0%   wire 65%, ach 35%

   One example per type:
   - Investment: Denise Horne, 45, Hilo, contacted 14 Nov 2025. 08 Dec 07:32 adds a new payee; 08 Dec 08:01 pays $392 by wire; 15 Dec 08:43 pays $1,331 by rtp; 23 Dec 08:41 adds a new payee; 23 Dec 08:59 pays $2,262 by wire; 05 Jan 09:03 pays $3,846 by ach. Lost $7,830 in all.
   - Romance: Nicole Bell, 34, North Port, contacted 13 Feb 2026. 26 May 09:53 adds a new payee; 26 May 10:00 pays $40 by wire; 07 Jun 08:48 pays $79 by p2p; 23 Jun 10:40 pays $115 by rtp; 01 Jul 11:19 pays $166 by wire; 13 Jul 08:59 adds a new payee; 13 Jul 09:27 pays $241 by wire; 20 Jul 10:03 pays $349 by p2p; 07 Aug 17:17 pays $507 by wire; 22 Aug 07:04 pays $735 by p2p. Lost $2,231 in all.
   - Government impersonation: Cindy Turner, 32, St. Louis, contacted 08 Aug 2025. 08 Aug 18:30 adds a new payee; 08 Aug 18:51 pays $256 by rtp; 11 Aug 10:00 pays $256 by wire. Lost $511 in all.
   - Bank impersonation: Gail Torres, 58, Ogden, contacted 24 Dec 2026. 24 Dec 16:49 adds a new payee; 24 Dec 17:09 pays $1,614 by p2p. Lost $1,614 in all.
   - Business impersonation: Natalie Lopez, 22, Jonesboro, contacted 13 May 2026 posing as a tech company. 15 May 15:12 adds a new payee; 15 May 15:34 pays $613 by p2p. Lost $613 in all.
   - Tech support: Christine Blanchard, 54, Virginia Beach, contacted 11 Dec 2026. 11 Dec 12:34 adds a new payee; 11 Dec 12:41 pays $385 by p2p; 21 Dec 10:00 pays $501 by wire. Lost $886 in all.
   - Job: Tara Luna, 29, Appleton, contacted 22 Oct 2025. 04 Nov 10:00 receives a $2,997 check (fake); 05 Nov 14:46 adds a new payee; 05 Nov 15:11 pays $2,725 by rtp. Lost $2,725 in all.
   - Purchase (never delivered): Erin Bush, 21, Oxnard, contacted 22 Jul 2026. 22 Jul 16:47 adds a new payee; 22 Jul 16:53 pays $132 by p2p. Lost $132 in all.
   - Invoice redirection (BEC): Velasquez Inc (1 staff), contacted 26 Sep 2026. 09 Oct 07:40 adds a new payee; 09 Oct 08:00 pays $26,906 by wire. Lost $26,906 in all.

6. Overlap: scam and genuine payments (3 month(s) run day by day)
   'Looks like a scam' = $1,000 or more, on a fast and final rail (wire, P2P, RTP, FedNow),
   to a payee added in the 24 hours before.
  Scam payments: 1,205; 248 look like scams, 957 (79%) look ordinary (small, repeat payments to a payee already added, or card and ACH)
  Genuine payments of $1,000+ on final rails: 106,782; 799 look like scams (house deposits, first payments to new people)
  Of all payments that look like scams, 76% are genuine
```
