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
  session_payee_pasted_genuine                    0.15        0.05-0.3     0.150
  session_payee_pasted_scam                        0.6        0.4-0.85     0.616

  Online payments measured: genuine 2,127,421, scam 1,540
  signal                              genuine     scam   lift
  on a phone call                        5.0%    37.4%    7.5
  remote-access app running              0.5%    10.8%   21.6
  payee details pasted                  15.0%    61.6%    4.1
  over 60 s on the confirm screen        3.3%    24.8%    7.6
```

How hard it stays: online scam payments are about 1 in 1,400 here. Even the strongest single signal,
a remote-access app (21.6 times more common on scam payments), would flag about 10,600 genuine payments
for 166 scam ones in these 4 months. The model in steps 5-7 has to combine signals with payment context.

Who gets which profile:
- **Genuine customers and businesses:** the genuine rates.
- **Scam victims:** on a call 85% when coached (the scammer on the line), otherwise 15%. Remote access 60% for
  tech-support scams, otherwise 5%. Confirm-screen median 40 s. Details pasted 60%.
- **Mules forwarding money and account-takeover criminals:** genuine rates, except details are pasted at the scam
  rate (no new assumption).
