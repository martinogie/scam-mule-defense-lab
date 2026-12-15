# Phase 3 step 4: leakage checks

All figures come from the **calibrated simulation** (full size, seed 20261129, 24 months).

**Pass bar for the label-shuffle check** (approved by Martins on 11 Dec 2026 and written here before the check was run): labels are shuffled among each day's mature payments before the 2% sampling, a LightGBM is trained on that sample, and the tune month (month 15) is scored, over 5 shuffles:
- shuffled model against **shuffled** tune labels: average AUC between **0.45 and 0.55**;
- shuffled model against **real** tune labels: average AUC **below 0.75**.

1. **Labels shuffled** (full size; the real model scores AUC 0.998 on the same month): against shuffled tune labels: average AUC 0.501 (shuffles: 0.520, 0.495, 0.500, 0.505, 0.485; bar 0.45-0.55); against real tune labels: average AUC 0.645 (shuffles: 0.670, 0.687, 0.688, 0.611, 0.569; bar below 0.75). **PASS**
2. **Time shuffled** (dev size, 12 months; each account's event times shuffled among its own events, features rebuilt offline, the same LightGBM trained on days 1-243 and scored on the rest against labels from the real times): AUC 0.961 shuffled against 0.995 in real order (43 reported among 321,162 test payments). With only the 16 features that depend on the order of events: AUC 0.958 shuffled against 0.985 in real order. The time-order features lose their power when time is shuffled, as they should; the full model keeps much of its power because the session signals, amount and rail don't depend on time order.
3. **No future data:** features for the first 10 days are identical whether or not later days exist (features/tests/test_features.py::test_features_use_no_future).
4. **Live and offline match:** every feature agrees to within 1e-6 between the live and offline code (features/tests/test_features.py::test_live_and_offline_features_match).
5. **No truth in training:** models/scam/train.py and data.py never read the truth folder, and nothing in features/ or models/ imports scamsim.truth (models/scam/tests/test_leakage.py, scamsim/tests/test_truth.py).
6. **Label maturity:** a payment is used only once 60 days have passed, and labelled only by a report within those 60 days (models/scam/tests/test_data.py).
