# Phase 4 step 2: the bank's live policy inside scamsim

17 Dec 2026. All figures come from the **calibrated simulation** (synthetic data).

## What was built

- **`scamsim/live_bank.py`:** the live policy.
  - It scores each payment as it happens with the frozen Phase 3 model and its Phase 4
    calibration.
  - It sorts each payment into a risk band, then holds, warns or allows it.
  - It deals the warning arms in balanced blocks.
  - Details are in `docs/experiments/README.md`.
- **`scamsim/engine.py`:**
  - **Deciding in time order.** With the live bank, each intra-day step's events from all
    plug-ins are decided together, in time order. So a payment is scored only on what happened
    before it.
  - **Checkpoints.** The whole run is saved at the end of every month; `resume` carries on from
    there.
  - Runs with the stand-in bank are unchanged.
- **`scamsim/live_run.py`:** the runner for the timing run now and the experiment in step 4.
- **`models/scam/live_bands.py`:** the proposed band cut-offs, measured on the tune months only.
  Output: `docs/model_cards/scam_phase4_bands.json`.
- **Two small changes:**
  - Decisions now record the risk band and score (-1 under the stand-in bank).
  - The run fingerprint is now a hash of per-table hashes, so a checkpoint can save it. Old
    fingerprints are not comparable with new ones.

## Evidence

**Tests:** 628 pass, with 98% coverage. They include:
- **Same features live and offline:** with nothing stopped, the features the bank used at decision
  time are exactly the offline features built afterwards from the written run, on every one of
  more than 10,000 payments in a small one-month run.
- **Resume:** a run stopped part-way through month 2 and resumed from its month 1 checkpoint gives
  the same fingerprint and row counts as a run that never stopped.
- **The policy:**
  - very-high-risk payments are always held, with no arm;
  - the bank acts only on final rails;
  - warm-up warnings are arm A;
  - arms are sticky, and balanced to within one customer in each stratum.

**One-month timing run (full size, 200,000 customers, live policy, seed 20261129):**

| Measure | Value |
|---|---|
| Time for the month, incl. setup | 3.1 min |
| Checkpoint file | 0.36 GB, saved in 10 s |
| Warned payments per arm | A 4,527 / B 4,535 / C 4,549 |
| Held (very high) | 2,704 payments |
| Distinct scam cases warned (truth) | A 10 / B 17 / C 10 |
| Distinct scam cases held / blocked (truth) | 124 / 19 |

This first month starts with an empty memory, so later months will be somewhat slower.

**Run-time estimate for step 4** (to be redone with the length the power calculation sets):
- About 3-5 min per simulated month.
- A 20-month run (warm-up + experiment + the 60-day window) would take about 1-2 hours.

**Disk** (checked in step 4 before the run):
- About 250 MB per month written, so about 5 GB for 20 months.
- The Phase 3 feature folder (2.2 GB) is on disk. The one-full-run rule needs a decision before
  step 4.

## For the power calculation (step 3, review stop 1)

The proposed cut-offs are Phase 3's alert budgets: hold the top 0.1%, warn the next 0.9%. With
them, the holds catch most scam cases:
- On the tune months: about 195 scam cases a month in the held band, and about 52 in the warned
  bands.
- In the timing month: 124 held, and 37 warned across all three arms.

At about 50 warned scam cases a month (about 17 per arm), reaching about 275 per arm needs roughly
16 months of experiment. Step 3 will set out the options. The cut-offs stay **proposed** until
then.
