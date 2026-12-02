# Phase 3 step 1: session signals review

Output of the session review on a full-size run, 4 months (seed 20261129, 2 Dec 2026), from
`scamsim.session_report` (`lines_for`). All figures come from the **calibrated simulation**. The ten
rates are **proposed assumptions** (no published US figures are loaded) awaiting Martins' approval.

What the signals are: on payments a customer of this bank makes online (P2P, RTP, FedNow, wire), the
app records whether the phone was on a call, whether a remote-access app was running, the seconds on
the confirm screen, and whether the payee's details were pasted. Every plug-in follows the same rule
for which payments carry them, so their presence reveals nothing (test_session.py checks). They come
from their own random streams: a run with and without them is identical in every other column
(test_session.py), so every Phase 2 calibration result still stands.

```text
Session signals in 'full' (seed 20261129, 4 months)
  assumption                                  proposed           range  measured
  session_on_call_genuine                         0.05        0.02-0.1     0.050
  session_on_call_scam_coached                    0.85        0.6-0.95     0.865
  session_on_call_scam_other                      0.15        0.05-0.3     0.149
  session_remote_access_genuine                  0.005      0.001-0.02     0.005
  session_remote_access_tech_support               0.6         0.3-0.8     0.567
  session_remote_access_scam_other                0.05       0.01-0.15     0.039
  session_confirm_median_seconds_genuine            20           10-40    20.000
  session_confirm_median_seconds_scam               40           20-90    39.000
  session_payee_pasted_genuine                    0.35         0.2-0.5     0.350
  session_payee_pasted_scam                        0.6        0.4-0.85     0.616

  Online payments measured: genuine 2,127,421, scam 1,540
  signal                              genuine     scam   lift
  on a phone call                        5.0%    37.4%    7.5
  remote-access app running              0.5%    10.8%   21.6
  payee details pasted                  35.0%    61.6%    1.8
  over 60 s on the confirm screen        3.3%    24.8%    7.6

  Each cell: expected from the settings / measured in this run.
  payments by                        n        on a call       remote app           pasted  confirm s (median)
  genuine customers          2,127,421   5.0% /  5.0%   0.5% /  0.5%  35.0% / 35.0%       20 /     20
  investment                       473  15.0% / 16.1%   5.0% /  3.8%  60.0% / 61.7%       40 /     40
  romance                           40  15.0% / 12.5%   5.0% /  2.5%  60.0% / 65.0%       40 /     43
  impersonation_government         203  64.0% / 58.6%   5.0% /  3.0%  60.0% / 62.1%       40 /     38
  impersonation_bank               105  64.0% / 68.6%   5.0% /  4.8%  60.0% / 66.7%       40 /     36
  impersonation_business           205  64.0% / 63.9%   5.0% /  4.4%  60.0% / 59.5%       40 /     41
  tech_support                     203  64.0% / 61.1%  60.0% / 56.7%  60.0% / 62.1%       40 /     41
  job                               71  15.0% / 11.3%   5.0% /  7.0%  60.0% / 57.7%       40 /     42
  purchase_non_delivery            210  15.0% / 17.1%   5.0% /  3.3%  60.0% / 61.0%       40 /     40
  invoice_redirection_bec           30  15.0% / 16.7%   5.0% /  3.3%  60.0% / 56.7%       40 /     34

  Confirm-screen overlap:
    scam payments faster than the genuine median (20 s): 13%
    genuine payments slower than the scam median (39 s): 13%
    scam payments inside the genuine middle 80% (9-43 s): 56%
```

How hard it stays: online scam payments are about 1 in 1,400 here. Even the strongest single signal,
a remote-access app (21.6 times more common on scam payments), would flag about 10,600 genuine payments
for 166 scam ones in these 4 months. Pasted payee details overlap heavily (35% of genuine payments, 62% of scam ones). The model in steps 5-7 has to combine signals with payment context.

Against Martins' expectations (2 Dec 2026):
- **Phone calls high for impersonation and tech support, low for investment, romance and purchase:** yes. The
  coached types are on a call 59-69% of the time (64% expected: 70% of their cases are coached at 85%, the rest
  at 15%); the other types 11-17%.
- **Remote access mainly tech support:** yes. 57% for tech support, 2.5%-7% for the other types, 0.5% for genuine.
- **Pasted payee details common for genuine payments too (heavy overlap):** yes after a revision. The first
  proposal (15% of genuine payments) gave a lift of 4.1. It is now 35% (range 20%-50%), against 62% for
  scam payments, a lift of 1.8.
- **Confirm-screen time overlapping:** yes. 56% of scam payments fall inside the genuine middle 80% (9-43 s);
  13% of scam payments are faster than the genuine median.

The per-type cells rest on 30-473 scam payments each (romance 40, invoice redirection 30), so they wobble
around the settings-level value.

Who gets which profile:
- **Genuine customers and businesses:** the genuine rates.
- **Scam victims:** on a call 85% when coached (the scammer on the line), otherwise 15%. Remote access 60% for
  tech-support scams, otherwise 5%. Confirm-screen median 40 s. Details pasted 60%.
- **Mules forwarding money and account-takeover criminals:** genuine rates, except details are pasted at the scam
  rate (no new assumption).
