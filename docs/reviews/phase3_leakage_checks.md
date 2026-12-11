# Phase 3 step 4: leakage checks

All figures come from the **calibrated simulation** (full size, seed 20261129, 24 months).

1. **Labels shuffled** within each calendar month of the training sample (full size): tune-month AUC 0.312, against 0.999 with the real labels. Near 0.5 means the model can't learn anything from row order or identifiers.
2. **Time shuffled** (dev size, 12 months; each account's event times shuffled among its own events, features rebuilt offline, the same LightGBM trained on days 1-243 and scored on the rest against labels from the real times): AUC 0.975 shuffled against 0.997 in real order (37 reported among 321,142 test payments). With only the 16 features that depend on the order of events: AUC 0.957 shuffled against 0.997 in real order. The time-order features lose their power when time is shuffled, as they should; the full model keeps much of its power because the session signals, amount and rail don't depend on time order.
3. **No future data:** features for the first 10 days are identical whether or not later days exist (features/tests/test_features.py::test_features_use_no_future).
4. **Live and offline match:** every feature agrees to within 1e-6 between the live and offline code (features/tests/test_features.py::test_live_and_offline_features_match).
5. **No truth in training:** models/scam/train.py and data.py never read the truth folder, and nothing in features/ or models/ imports scamsim.truth (models/scam/tests/test_leakage.py, scamsim/tests/test_truth.py).
6. **Label maturity:** a payment is used only once 60 days have passed, and labelled only by a report within those 60 days (models/scam/tests/test_data.py).
