"""Phase 3 step 1: session signals (on a call, remote access, confirm-screen time, pasted payee)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import numpy as np
import pytest

import scamsim.agents  # noqa: F401 - registers the built-in plug-ins
import scamsim.session as session
from scamsim.calibration import load_targets, within
from scamsim.config import load_config
from scamsim.engine import MemorySink, Simulation
from scamsim.events import SESSION_COLUMNS, EventBatch, EventType, Rail
from scamsim.randomness import stream
from scamsim.session import SESSION_RAILS, SETTINGS, Profile, has_session, with_sessions
from scamsim.world import AccountKind

TARGETS = load_targets()
SMALL = replace(load_config("dev"), customers=20_000, businesses=1_000, months=3)
DAY = 86_400


@pytest.fixture(scope="module")
def run() -> dict[str, Any]:
    sim = Simulation(SMALL)
    sink = MemorySink()
    sim.run(sink)
    return {"sim": sim, "days": sink.days}


def test_the_settings_are_the_proposed_assumptions() -> None:
    pairs = {
        "session_on_call_genuine": SETTINGS.on_call_genuine,
        "session_on_call_scam_coached": SETTINGS.on_call_coached,
        "session_on_call_scam_other": SETTINGS.on_call_scam,
        "session_remote_access_genuine": SETTINGS.remote_genuine,
        "session_remote_access_tech_support": SETTINGS.remote_tech_support,
        "session_remote_access_scam_other": SETTINGS.remote_scam,
        "session_confirm_median_seconds_genuine": SETTINGS.confirm_genuine_s,
        "session_confirm_median_seconds_scam": SETTINGS.confirm_scam_s,
        "session_payee_pasted_genuine": SETTINGS.pasted_genuine,
        "session_payee_pasted_scam": SETTINGS.pasted_scam,
    }
    for target_id, value in pairs.items():
        t = TARGETS.get(target_id)
        assert value == t.value
        assert within(t, value)


def test_rates_match_the_profile_on_a_large_sample(run: dict[str, Any]) -> None:
    world = run["sim"].world
    me = int(world.accounts.ids(kind=AccountKind.CUSTOMER)[0])
    other = int(world.accounts.ids(kind=AccountKind.PERSON_ELSEWHERE)[0])
    n = 200_000
    batch = EventBatch.of(
        ts=np.zeros(n),
        event_type=np.full(n, int(EventType.PAYMENT)),
        account_id=np.full(n, me),
        counterparty_id=np.full(n, other),
        amount_cents=np.full(n, 5_000),
        rail=np.full(n, int(Rail.P2P)),
    )
    out = with_sessions(batch, world, stream(1, "s"), SETTINGS.genuine())
    assert np.mean(out.on_call) == pytest.approx(SETTINGS.on_call_genuine, abs=0.005)
    assert np.mean(out.remote_access) == pytest.approx(SETTINGS.remote_genuine, abs=0.002)
    assert np.mean(out.pasted) == pytest.approx(SETTINGS.pasted_genuine, abs=0.005)
    median = TARGETS.get("session_confirm_median_seconds_genuine")
    assert within(median, float(np.median(out.confirm_s)))
    scam = with_sessions(batch, world, stream(2, "s"), replace(SETTINGS.criminal()))
    assert np.mean(scam.pasted) == pytest.approx(SETTINGS.pasted_scam, abs=0.005)


def test_only_online_payments_by_our_own_accounts_carry_signals(run: dict[str, Any]) -> None:
    world = run["sim"].world
    me = int(world.accounts.ids(kind=AccountKind.CUSTOMER)[0])
    outside = int(world.accounts.ids(kind=AccountKind.PERSON_ELSEWHERE)[0])
    shop = int(world.accounts.ids(kind=AccountKind.MERCHANT)[0])
    batch = EventBatch.of(
        ts=[0, 1, 2, 3, 4],
        event_type=[EventType.PAYMENT, EventType.PAYMENT, EventType.PAYMENT, EventType.LOGIN, 0],
        account_id=[me, me, outside, me, me],
        counterparty_id=[outside, shop, me, -1, outside],
        amount_cents=[100, 100, 100, 0, 100],
        rail=[Rail.RTP, Rail.CARD, Rail.P2P, -1, Rail.ACH],
    )
    assert has_session(batch, world).tolist() == [True, False, False, False, False]
    out = with_sessions(batch, world, stream(3, "s"), Profile(1.0, 1.0, 20.0, 1.0))
    assert out.on_call.tolist() == [1, -1, -1, -1, -1]
    assert out.confirm_s[0] > 0
    assert not out.problems(0)


def test_every_plugin_fills_every_session_payment(run: dict[str, Any]) -> None:
    """Whether a payment carries signals must not reveal who made it (genuine, scam, mule...)."""
    world = run["sim"].world
    seen: dict[str, list[int]] = {}
    for r in run["days"]:
        e = r.events
        eligible = has_session(e, world)
        for k in np.flatnonzero(eligible).tolist():
            seen.setdefault(r.plugins[r.source[k]], []).append(int(e.on_call[k]))
        assert np.all(e.on_call[~eligible] == -1)
    assert {"customers", "scammers"} <= set(seen)
    for name, flags in seen.items():
        assert -1 not in flags, name


def test_scam_payments_show_the_signals_more_often(run: dict[str, Any]) -> None:
    world = run["sim"].world
    rate: dict[str, list[float]] = {"customers": [], "scammers": []}
    for r in run["days"]:
        e = r.events
        eligible = has_session(e, world)
        for name in rate:
            mine = eligible & (r.source == r.plugins.index(name))
            if mine.any():
                rate[name].append(float(e.on_call[mine].mean()))
    assert np.mean(rate["scammers"]) > 3 * np.mean(rate["customers"])


def test_signals_change_no_other_random_draw(monkeypatch: pytest.MonkeyPatch) -> None:
    tiny = replace(load_config("dev"), customers=3_000, businesses=150, months=1)
    with_signals = MemorySink()
    Simulation(tiny).run(with_signals, days=10)
    for module in ("population", "scammers", "mules", "fraudsters"):
        monkeypatch.setattr(f"scamsim.agents.{module}.with_sessions", lambda b, *_: b)
    without = MemorySink()
    Simulation(tiny).run(without, days=10)
    for a, b in zip(with_signals.days, without.days, strict=True):
        for name in a.events.columns():
            if name not in SESSION_COLUMNS:
                assert np.array_equal(getattr(a.events, name), getattr(b.events, name)), name
    assert session.SESSION_RAILS == SESSION_RAILS


def test_the_review_runs(capsys: pytest.CaptureFixture[str]) -> None:
    from datetime import datetime

    from scamsim.schedule_guard import CHICAGO
    from scamsim.session_report import main

    assert (
        main(["--size", "dev", "--months", "1"], now=datetime(2026, 12, 1, 9, tzinfo=CHICAGO)) == 0
    )
    out = capsys.readouterr().out
    assert "session_on_call_genuine" in out
    assert "lift" in out
