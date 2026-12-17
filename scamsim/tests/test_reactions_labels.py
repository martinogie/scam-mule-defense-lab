"""Step 6: the bank's decisions, how people react, what the bank learns, and that no truth leaks."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from scamsim.agents.fraudsters import SETTINGS as FRAUD
from scamsim.agents.fraudsters import FraudstersPlugin
from scamsim.agents.mules import MulesPlugin
from scamsim.agents.population import BusinessesPlugin, CustomersPlugin, OutsidePlugin
from scamsim.agents.scammers import ScammersPlugin, report_delays
from scamsim.bank import HOLD_CENTS, WARN_CENTS, Action, Bank, arm_of
from scamsim.calibration import load_targets
from scamsim.config import load_config
from scamsim.engine import DayResult, MemorySink, Simulation
from scamsim.events import Claim, EventBatch, EventType, Rail
from scamsim.identity import (
    CONTROLLER_DEVICE,
    CONTROLLER_IP,
    CUSTOMER_DEVICE,
    FRAUD_DEVICE,
    HOME_IP,
)
from scamsim.labels import (
    BANK_DECISION_COLUMNS,
    BANK_EVENT_COLUMNS,
    KNOWN_MULE_COLUMNS,
    TRACE_DAYS,
    TRUTH_EVENT_COLUMNS,
    KnownMules,
    Pseudonyms,
    bank_decisions,
    bank_events,
    truth_events,
)
from scamsim.randomness import stream
from scamsim.reaction_report import leak_problems, learning_split, main, pending_learning
from scamsim.scam_groups import INVESTMENT_ROMANCE, PURCHASE_JOB_INVOICE
from scamsim.scams import TYPES
from scamsim.schedule_guard import CHICAGO
from scamsim.world import NAMESPACE_SIZE, AccountKind, prefix_code

RUN = replace(load_config("dev"), customers=20_000, businesses=1_000, months=3)
DAY = 86_400
TUESDAY_MORNING = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)


@pytest.fixture(scope="module")
def run() -> dict[str, Any]:
    p = {
        "customers": CustomersPlugin(),
        "scammers": ScammersPlugin(),
        "mules": MulesPlugin(),
        "fraudsters": FraudstersPlugin(),
    }
    plugins = [p["customers"], BusinessesPlugin(), OutsidePlugin(), p["scammers"], p["mules"]]
    sim = Simulation(RUN, [*plugins, p["fraudsters"]])
    sink = MemorySink()
    world = sim.run(sink)
    assert sim.bank is not None
    return {"world": world, "days": sink.days, "bank": sim.bank, **p}


def events_from(days: list[DayResult], plugin: str, kind: EventType) -> list[tuple[int, ...]]:
    out: list[tuple[int, ...]] = []
    for r in days:
        e = r.events
        mine = np.array([r.plugins[s] == plugin for s in r.source], dtype=bool)
        for k in np.flatnonzero(mine & (e.event_type == kind)).tolist():
            out.append(
                (
                    int(e.ts[k]),
                    int(e.account_id[k]),
                    int(e.counterparty_id[k]),
                    int(e.amount_cents[k]),
                    int(e.rail[k]),
                    int(e.claim[k]),
                )
            )
    return out


# --- The bank's stand-in rules -------------------------------------------------------------------


def batch(rows: list[tuple[int, int, int, int, int, int]]) -> EventBatch:
    """rows: (ts, type, payer, payee, cents, rail)"""
    cols = list(zip(*rows, strict=True))
    return EventBatch.of(
        ts=cols[0],
        event_type=cols[1],
        account_id=cols[2],
        counterparty_id=cols[3],
        amount_cents=cols[4],
        rail=cols[5],
        claim=[int(Claim.SCAM) if t == EventType.REPORT else -1 for t in cols[1]],
    )


def test_the_bank_warns_holds_and_blocks_first_payments(run: dict[str, Any]) -> None:
    world = run["world"]
    me = int(world.accounts.ids(kind=AccountKind.CUSTOMER)[0])
    shop, stranger, crook = (int(x) for x in world.accounts.ids(kind=AccountKind.EXTERNAL)[:3])
    bank = Bank(world, seed=1)
    pay, new = int(EventType.PAYMENT), int(EventType.NEW_PAYEE)
    wire, card = int(Rail.WIRE), int(Rail.CARD)
    b = batch(
        [
            (0, new, me, stranger, 0, -1),
            (60, pay, me, stranger, WARN_CENTS, wire),  # first payment, $1,000: warn
            (120, pay, me, stranger, HOLD_CENTS, wire),  # first payment, $10,000: hold
            (180, pay, me, shop, HOLD_CENTS, wire),  # not a new payee: allowed
            (240, pay, me, stranger, HOLD_CENTS, card),  # card can be disputed: not looked at
        ]
    )
    action, arm, group = bank.decide(b)
    assert action.tolist() == [Action.ALLOW, Action.WARN, Action.HOLD, Action.ALLOW, Action.ALLOW]
    assert arm[1] == arm[2] == bank.arm(me)
    assert arm[0] == -1
    # The bank's scam-group guess (Phase 4 step 1): first payment, $1,000, no call -> purchase/
    # job/invoice; the second payment to the same payee -> investment/romance; none if allowed.
    assert group.tolist() == [-1, PURCHASE_JOB_INVOICE, INVESTMENT_ROMANCE, -1, -1]
    # A report names the crook; payments to them are blocked from the next step, not this one.
    report = batch([(300, int(EventType.REPORT), me, crook, 500, wire)])
    bank.learn(report)
    later = batch([(400, pay, me, crook, 500, wire)])
    assert bank.decide(later)[0].tolist() == [Action.ALLOW]
    bank.commit(400)
    assert bank.decide(later)[0].tolist() == [Action.BLOCK]
    # A disputed card payment doesn't put the shop on the blocklist (chargebacks handle it).
    bank.learn(batch([(450, int(EventType.REPORT), me, shop, 500, card)]))
    bank.commit(450)
    assert bank.decide(batch([(460, pay, me, shop, 500, wire)]))[0].tolist() == [Action.ALLOW]
    # The new payee is remembered after the step, but only for a day.
    bank.commit(500)
    assert (
        bank.decide(batch([(DAY - 100, pay, me, stranger, WARN_CENTS, wire)]))[0][0] == Action.WARN
    )
    assert (
        bank.decide(batch([(DAY + 100, pay, me, stranger, WARN_CENTS, wire)]))[0][0] == Action.ALLOW
    )


def test_each_customer_keeps_one_arm_and_the_arms_are_balanced() -> None:
    accounts = np.arange(30_000, dtype=np.int64) + 10**12
    arms = arm_of(accounts, seed=7)
    assert np.array_equal(arms, arm_of(accounts, seed=7))
    shares = np.bincount(arms, minlength=3) / len(arms)
    assert np.allclose(shares, 1 / 3, atol=0.015)
    assert not np.array_equal(arms, arm_of(accounts, seed=8))


def test_the_run_records_decisions_with_sticky_arms(run: dict[str, Any]) -> None:
    d = run["bank"].decisions
    assert len(d) > 50
    assert set(d.action) <= {Action.WARN, Action.HOLD, Action.BLOCK}
    seen: dict[int, int] = {}
    for account, arm in zip(d.account, d.arm, strict=True):
        assert seen.setdefault(account, arm) == arm
    # Blocked payments never go ahead; most warned ones do.
    acts, went = np.array(d.action), np.array(d.went_ahead)
    assert not went[acts == Action.BLOCK].any()
    assert went[acts == Action.WARN].mean() > 0.5


# --- Scam victims and scammers react -------------------------------------------------------------


def test_warned_victims_sometimes_stop_and_sometimes_go_ahead(run: dict[str, Any]) -> None:
    out = [o for _, act, _, o in run["scammers"].outcomes if act == Action.WARN]
    assert out
    stopped = sum(o.startswith("stopped") for o in out)
    assert 0 < stopped < len(out)


def test_blocked_scammers_move_to_a_new_payee_in_smaller_payments(run: dict[str, Any]) -> None:
    s = run["scammers"]
    assert s.adaptations, "expected some blocks in three months"
    c = s.plan.cases
    news = {(int(c.victim[k]), new) for k, _, _, new, _, _ in s.adaptations}
    new_payees = {(e[1], e[2]) for e in events_from(run["days"], "scammers", EventType.NEW_PAYEE)}
    for k, _, old, new, parts, _ in s.adaptations:
        assert new != old
        assert 2 <= parts <= 3
        assert s.blocks[k] >= 1
    # Each adaptation tells the victim about the new payee first (unless the case ended first).
    assert len(news & new_payees) >= len(news) // 2


def test_reports_only_name_payments_that_went_ahead(run: dict[str, Any]) -> None:
    pays = events_from(run["days"], "scammers", EventType.PAYMENT)
    blocked = {
        (a, p, ts)
        for a, p, ts, act, went in zip(
            run["bank"].decisions.account,
            run["bank"].decisions.counterparty,
            run["bank"].decisions.ts,
            run["bank"].decisions.action,
            run["bank"].decisions.went_ahead,
            strict=True,
        )
        if not went
    }
    first_paid: dict[tuple[int, int], int] = {}
    for ts, payer, payee, *_ in pays:
        if (payer, payee, ts) not in blocked:
            first_paid.setdefault((payer, payee), ts)
    reports = events_from(run["days"], "scammers", EventType.REPORT)
    assert reports
    for ts, victim, payee, cents, _, claim in reports:
        assert first_paid[(victim, payee)] <= ts
        assert cents > 0
        assert claim in (Claim.SCAM, Claim.UNAUTHORISED)


def test_about_half_of_victims_will_report_and_some_call_it_unauthorised(
    run: dict[str, Any],
) -> None:
    s = run["scammers"]
    n = len(s.will_report)  # per case; allow four standard errors of a coin toss
    assert s.will_report.mean() == pytest.approx(0.5, abs=4 * np.sqrt(0.25 / n))
    assert (s.claim == Claim.UNAUTHORISED).mean() == pytest.approx(0.10, abs=4 * np.sqrt(0.09 / n))
    c = s.plan.cases
    delay = s.report_delay / DAY
    by = {i: float(np.median(delay[c.type == i])) for i in np.unique(c.type).tolist()}
    romance = next(i for i, t in enumerate(TYPES) if t.id == "romance")
    n_romance = int((c.type == romance).sum())
    if n_romance:
        # Romance victims take months to realise (setting: median 45 days, log-normal spread 1.0).
        # The median of a small run's few cases is noisy: allow four standard errors (log scale).
        assert by[romance] > 45 * np.exp(-4 * 1.25 / np.sqrt(n_romance))


# --- Genuine customers' wrong disputes -----------------------------------------------------------


def test_genuine_customers_sometimes_dispute_their_own_card_payments(run: dict[str, Any]) -> None:
    disputes = events_from(run["days"], "customers", EventType.REPORT)
    assert disputes
    cards = {
        (e[1], e[2], e[3])
        for e in events_from(run["days"], "customers", EventType.PAYMENT)
        if e[4] in (Rail.CARD, Rail.CREDIT_CARD)
    }
    hits = sum((a, p, c) in cards for _, a, p, c, _, _ in disputes)
    assert hits / len(disputes) > 0.9  # each names a real earlier card payment
    share_unauthorised = np.mean([d[5] == Claim.UNAUTHORISED for d in disputes])
    assert 0.4 < share_unauthorised <= 1.0


# --- Unauthorised fraud --------------------------------------------------------------------------


def test_fraud_volumes_follow_the_settings(run: dict[str, Any]) -> None:
    f = run["fraudsters"]
    years = RUN.days / 365.25
    expected_cards = FRAUD.card_victims_per_year * RUN.customers * years
    n_cards = int((f.kind == 0).sum())
    assert abs(n_cards - expected_cards) < 4 * np.sqrt(expected_cards) + 5
    assert f.will_report.mean() > 0.8


def test_fraud_reports_are_fast_and_unauthorised(run: dict[str, Any]) -> None:
    reports = events_from(run["days"], "fraudsters", EventType.REPORT)
    assert reports
    assert {r[5] for r in reports} == {int(Claim.UNAUTHORISED)}
    logins = events_from(run["days"], "fraudsters", EventType.LOGIN)
    assert len(logins) == int((run["fraudsters"].kind == 1).sum()) or logins == []


def test_a_warning_reaches_the_criminal_but_a_call_reaches_the_customer() -> None:
    f = FraudstersPlugin()
    f._last_case = np.array([0, 1, 2], dtype=np.int64)
    f._rejected = set()
    f.stopped = np.zeros(3, dtype=bool)
    f.will_report = np.zeros(3, dtype=bool)
    f.report_delay = np.full(3, 10 * DAY, dtype=np.int64)
    action = np.array([Action.WARN, Action.HOLD, Action.BLOCK], dtype=np.int8)
    go = f.react(SimpleNamespace(), np.array([0, 1, 2]), action, np.zeros(3, dtype=np.int8))  # type: ignore[arg-type]
    assert go.tolist() == [True, False, False]
    assert f.stopped.tolist() == [False, True, True]
    assert f.will_report[1]
    assert f.report_delay[1] == 3600


# --- What the bank learns about mules ------------------------------------------------------------


def test_other_banks_send_notices_about_this_banks_mules(run: dict[str, Any]) -> None:
    notices = events_from(run["days"], "mules", EventType.BANK_NOTICE)
    assert notices
    mules = set(run["mules"].roster.account.tolist())
    first_in = run["mules"].first_in
    for ts, account, counterparty, cents, _, claim in notices:
        assert account in mules
        assert counterparty == -1
        assert cents > 0
        assert claim == Claim.RECEIVED_FRAUD
        assert first_in.get(account, ts) < ts


def test_known_mules_come_only_from_reports_and_notices(run: dict[str, Any]) -> None:
    world = run["world"]
    known = KnownMules()
    for r in run["days"]:
        known.write_day(r, world)
    assert known.first
    reported: dict[int, int] = {}
    noticed: dict[int, int] = {}
    for r in run["days"]:
        e = r.events
        for k in np.flatnonzero(e.event_type == EventType.REPORT).tolist():
            reported.setdefault(int(e.counterparty_id[k]), int(e.ts[k]))
        for k in np.flatnonzero(e.event_type == EventType.BANK_NOTICE).tolist():
            noticed.setdefault(int(e.account_id[k]), int(e.ts[k]))
    for account, (when, how) in known.first.items():
        if how == 1:
            assert reported[account] + TRACE_DAYS * DAY == when
            assert world.accounts.kind(np.array([account]))[0] in (
                AccountKind.CUSTOMER,
                AccountKind.BUSINESS,
            )
        else:
            assert noticed[account] == when
    # Late and incomplete: some mules that took scam money are never learned in the run.
    used = set(run["mules"].first_in)
    assert used - set(known.first)


# --- No truth leaks into the bank-visible tables -------------------------------------------------


def test_bank_tables_have_exactly_the_allowed_columns(run: dict[str, Any]) -> None:
    ids = Pseudonyms(RUN.seed)
    r = run["days"][-1]
    assert tuple(bank_events(r, ids)) == BANK_EVENT_COLUMNS
    assert tuple(bank_decisions(run["bank"].decisions, ids)) == BANK_DECISION_COLUMNS
    known = KnownMules()
    for day in run["days"]:
        known.write_day(day, run["world"])
    assert tuple(known.table(ids)) == KNOWN_MULE_COLUMNS
    assert tuple(truth_events(r)) == TRUTH_EVENT_COLUMNS
    assert "source" not in BANK_EVENT_COLUMNS


def test_no_bank_visible_table_shows_any_truth(run: dict[str, Any]) -> None:
    world, ids = run["world"], Pseudonyms(RUN.seed)
    for r in run["days"][::5]:
        assert leak_problems(bank_events(r, ids), world, BANK_EVENT_COLUMNS) == []
    assert (
        leak_problems(bank_decisions(run["bank"].decisions, ids), world, BANK_DECISION_COLUMNS)
        == []
    )
    known = KnownMules()
    for r in run["days"]:
        known.write_day(r, world)
    assert leak_problems(known.table(ids), world, KNOWN_MULE_COLUMNS) == []


def test_the_leak_check_catches_truth_when_it_is_there(run: dict[str, Any]) -> None:
    world, ids = run["world"], Pseudonyms(RUN.seed)
    r = run["days"][-1]
    table = bank_events(r, ids)
    raw = dict(table, account=r.events.account_id)
    assert any("raw account" in p for p in leak_problems(raw, world, BANK_EVENT_COLUMNS))
    with_source = dict(table, source=truth_events(r)["source"])
    problems = leak_problems(with_source, world, BANK_EVENT_COLUMNS)
    assert any("unexpected columns" in p for p in problems)
    assert any("truth field" in p for p in problems)
    raw_devices = dict(table, device=r.events.device)
    if (r.events.device >= 0).any():
        assert any(
            "raw identifiers" in p for p in leak_problems(raw_devices, world, BANK_EVENT_COLUMNS)
        )


def auc(pos: np.ndarray, neg: np.ndarray) -> float:
    """Chance a random positive scores above a random negative (0.5 = no separation)."""
    values = np.concatenate([pos, neg])
    ranks = values.argsort().argsort() + 1
    return float((ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def test_neutral_numbers_do_not_separate_mules_from_customers() -> None:
    """Raw numbers give the owner away (each plug-in and identity type has its own number block);
    neutral numbers must not. Large blocks of real-looking numbers, so chance can't hide a leak."""
    ids = Pseudonyms(RUN.seed)
    pairs = {
        "accounts": (prefix_code("M") * NAMESPACE_SIZE, prefix_code("C") * NAMESPACE_SIZE),
        "devices": (CONTROLLER_DEVICE, CUSTOMER_DEVICE),
        "addresses": (CONTROLLER_IP, HOME_IP),
        "takeover devices": (FRAUD_DEVICE, CUSTOMER_DEVICE),
    }
    for name, (bad, good) in pairs.items():
        b = bad + np.arange(1, 20_001, dtype=np.int64)
        g = good + np.arange(1, 200_001, dtype=np.int64)
        assert auc(b.astype(float), g.astype(float)) == 1.0, name  # raw: perfectly separable
        assert auc(ids(b).astype(float), ids(g).astype(float)) == pytest.approx(0.5, abs=0.02), name
        # Nor do simple patterns (odd/even, last digits) separate them.
        assert np.mean(ids(b) % 2) == pytest.approx(np.mean(ids(g) % 2), abs=0.02), name
        assert np.mean(ids(b) % 1000 < 100) == pytest.approx(0.1, abs=0.01), name


def test_neutral_numbers_in_the_run_do_not_separate_mules(run: dict[str, Any]) -> None:
    ids = Pseudonyms(RUN.seed)
    mules = run["mules"].roster.account
    customers = run["world"].accounts.ids(kind=AccountKind.CUSTOMER)
    customers = customers[~np.isin(customers, mules)]
    score = auc(ids(mules).astype(float), ids(customers).astype(float))
    assert abs(score - 0.5) < 4 * np.sqrt(1 / (12 * len(mules)))  # four standard errors


def test_neutral_numbers_are_stable_and_distinct() -> None:
    ids = Pseudonyms(5)
    x = np.arange(100_000, dtype=np.int64) * 7 + 10**12
    a = ids(x)
    assert np.array_equal(a, ids(x))
    assert len(np.unique(a)) == len(x)
    assert (a >= 0).all()
    assert ids(np.array([-1]))[0] == -1
    assert not np.array_equal(a, Pseudonyms(6)(x))


# --- The order of plug-ins still never matters, and the review runs -------------------------------


def test_order_of_plug_ins_still_never_matters_with_the_bank() -> None:
    small = replace(load_config("dev"), customers=4_000, businesses=200, months=1)

    def everyone() -> list[Any]:
        return [
            CustomersPlugin(),
            BusinessesPlugin(),
            OutsidePlugin(),
            ScammersPlugin(),
            MulesPlugin(),
            FraudstersPlugin(),
        ]

    sinks = (MemorySink(), MemorySink())
    sims = []
    for plugins, sink in zip((everyone(), everyone()[::-1]), sinks, strict=True):
        sim = Simulation(small, plugins)
        sim.run(sink)
        sims.append(sim)
    for x, y in zip(sinks[0].days, sinks[1].days, strict=True):
        assert x.events.same_as(y.events)
    banks = [sim.bank for sim in sims]
    assert banks[0] is not None
    assert banks[1] is not None
    assert banks[0].decisions == banks[1].decisions


def test_the_review_runs(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--size", "dev", "--months", "1"], now=TUESDAY_MORNING) == 0
    out = capsys.readouterr().out
    for heading in ("1. The hidden true effect", "4. True vs bank-visible", "7. Leakage check"):
        assert heading in out
    assert "No truth found in any bank-visible table." in out


# --- Review fixes (#32): settings-level delays, the mule-learning split ---------------------------


def test_reporting_delay_medians_match_the_targets_at_the_settings_level() -> None:
    """Checked on many simulated victims (a single run has too few romance victims to judge)."""
    targets = load_targets()
    for i, t in enumerate(TYPES):
        d = report_delays(np.full(200_000, i), stream(1, f"delays-{t.id}")) / DAY
        median = targets.get(f"median_reporting_delay_days_{t.id}").value
        assert np.median(d) == pytest.approx(median, rel=0.02), t.id


def test_mules_split_into_learned_later_and_never() -> None:
    known = {1: (50, 2), 2: (150, 1), 3: (120, 2)}  # mule -> (when learned, how)
    pending = {4: 300, 3: 110}
    within, later, never = learning_split([1, 2, 3, 4, 5], known, pending, run_end=100)
    assert within == [1]
    assert later == [2, 3, 4]  # learned after the end, or a notice/report already on its way
    assert never == [5]


def test_pending_learning_finds_notices_and_reports_still_to_come(run: dict[str, Any]) -> None:
    pending = pending_learning(run["mules"], run["scammers"], run["world"])
    mules = set(run["mules"].roster.account.tolist())
    assert set(pending) <= mules
    assert all(when >= RUN.days * DAY - 30 * DAY for when in pending.values())


def test_takeovers_keep_happening_after_the_bank_blocks_earlier_drops(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Regression (Dec 2026): all takeovers once shared 20 drop accounts, so the bank's blocklist
    (payees named in reports) had stopped every takeover by month 8 of a full run. Each takeover now
    pays its own fresh drop, so blocking one doesn't stop the others."""
    from scamsim.agents import fraudsters

    monkeypatch.setattr(
        fraudsters, "SETTINGS", replace(fraudsters.SETTINGS, takeover_victims_per_year=0.05)
    )
    f = FraudstersPlugin()
    cfg = replace(load_config("dev"), customers=10_000, businesses=200, months=3)
    sim = Simulation(cfg, [CustomersPlugin(), BusinessesPlugin(), OutsidePlugin(), f])
    sim.run(MemorySink())
    takeover = np.flatnonzero(f.kind == 1)
    assert len(takeover) > 40  # enough cases for reports to reach the blocklist mid-run
    drops = f.drop[takeover]
    assert len(np.unique(drops)) == len(drops)  # one fresh drop per case
    # Nearly no takeover is stopped (a hold on a rare $10k+ first payment is the only way).
    assert f.stopped[takeover].mean() < 0.05


def test_scam_reports_name_a_type_mostly_the_true_one(run: dict[str, Any]) -> None:
    """Phase 4 step 1: scam reports name a scam type (wrong about 10% of the time); other events
    carry none; the bank's decisions record its scam-group guess."""
    sc = run["scammers"]
    scam_claims = sc.claim == int(Claim.SCAM)
    named = sc.reported_type[scam_claims]
    assert (named >= 0).all()
    assert (sc.reported_type[~scam_claims] == -1).all()
    right = (named == sc.plan.cases.type[scam_claims]).mean()
    assert 0.85 < right < 0.95
    for r in run["days"]:
        e = r.events
        report = (e.event_type == EventType.REPORT) & (e.claim == int(Claim.SCAM))
        assert (e.reported_type[report] >= 0).all()
        assert (e.reported_type[~report] == -1).all()
    d = run["bank"].decisions
    assert len(d.group) == len(d.action)
    assert set(d.group) <= {0, 1, 2}  # every decision the bank made has a guess
