from __future__ import annotations

from datetime import UTC, datetime, timedelta

import psycopg
import pytest

from casemgmt import calls, fill, summaries
from casemgmt.audit import verify
from casemgmt.queue import NewItem, item
from intel.sanctions import ListedName
from models.screening.matcher import Hit

T0 = datetime(2025, 1, 1, tzinfo=UTC)


# --- call answers ---------------------------------------------------------------------------------


def test_call_answers_follow_who_really_paid() -> None:
    assert calls.answer("customers", "1").shows == "genuine"
    assert calls.answer("businesses", "1").shows == "genuine"
    assert calls.answer("fraudsters", "1").shows == "unauthorised"
    assert calls.answer("mules", "1").shows == "genuine"  # a mule's story sounds genuine
    coached = calls.answer("scammers", "1", scam_type="romance", coached=True)
    told = calls.answer("scammers", "1", scam_type="romance", coached=False)
    assert coached.shows == "genuine"
    assert told.shows == "scam"
    assert coached.text != told.text
    assert calls.answer("customers", "7") == calls.answer("customers", "7")  # repeatable


def test_every_scam_type_has_both_answers() -> None:
    assert set(calls.COACHED) == set(calls.UNCOACHED)


@pytest.mark.parametrize(
    ("source", "scam_type"), [("aliens", None), ("scammers", None), ("scammers", "lottery")]
)
def test_unknown_sources_and_scam_types_are_refused(source: str, scam_type: str | None) -> None:
    with pytest.raises(ValueError, match="unknown"):
        calls.answer(source, "1", scam_type=scam_type)


def test_the_analyst_stops_only_what_the_call_shows() -> None:
    assert fill.hold_outcome(calls.CallAnswer("x", "scam")) == "stopped"
    assert fill.hold_outcome(calls.CallAnswer("x", "unauthorised")) == "stopped"
    assert fill.hold_outcome(calls.CallAnswer("x", "genuine")) == "released"


def test_the_victims_running_scam_case_is_used() -> None:
    cases = {5: [(1, "romance", True), (10, "investment", False)]}
    assert fill.scam_case_of(5, 3 * fill.DAY, cases) == ("romance", True)
    assert fill.scam_case_of(5, 11 * fill.DAY, cases) == ("investment", False)
    with pytest.raises(LookupError):
        fill.scam_case_of(6, 0, cases)


# --- summaries ------------------------------------------------------------------------------------

FEATURES = {
    "rail": 4.0,
    "secs_since_payee_added": 360.0,
    "first_payment_to_payee": 1.0,
    "prior_payments_to_payee": 0.0,
    "amount_vs_usual": 2.3,
    "on_call": 1.0,
    "remote_access": 1.0,
    "pasted": 1.0,
    "new_device_login_24h": 1.0,
    "payee_reported_before": 1.0,
    "payer_account_age_days": 812.0,
}


def test_held_payment_summary_reads_the_facts() -> None:
    text = summaries.held_payment(721_159, FEATURES, 0.934, ["the payee was added (log)"])
    assert text.startswith("Held $7,211.59 by RTP. First payment to this payee (payee added 6")
    assert "About 10 times this customer's usual payment." in text
    assert "on a phone call while paying; a remote-access app was running" in text
    assert "Someone has reported a payment to this payee before." in text
    assert text.endswith("Chance of a scam report: 93.4%. Top reasons: the payee was added.")


def test_held_payment_summary_for_a_known_payee() -> None:
    f = FEATURES | {
        "first_payment_to_payee": 0.0,
        "prior_payments_to_payee": 3.0,
        "amount_vs_usual": 0.0,
        "on_call": -1.0,
        "remote_access": 0.0,
        "pasted": 0.0,
        "new_device_login_24h": 0.0,
        "payee_reported_before": 0.0,
        "rail": 9.0,
    }
    text = summaries.held_payment(100, f, 0.5, [])
    assert text == (
        "Held $1.00 by an unknown rail. Payment 4 to this payee. "
        "Customer's account is 812 days old. Chance of a scam report: 50.0%."
    )


@pytest.mark.parametrize(
    ("seconds", "words"), [(-1, "(payee)"), (7200, "2 hours"), (5 * 86400, "5 days")]
)
def test_how_long_ago_the_payee_was_added(seconds: float, words: str) -> None:
    f = FEATURES | {"secs_since_payee_added": seconds}
    assert words in summaries.held_payment(100, f, 0.5, [])


def test_mule_and_sanctions_summaries() -> None:
    assert summaries.mule_review(0.87, 40, 6, 1_250_00, 0.9) == (
        "Mule review: score 0.870. Account 40 days old. 6 different people paid in $1,250.00 in"
        " the last 7 days; 90% of money in left again within a day."
    )
    assert "1 person paid in" in summaries.mule_review(0.5, 40, 1, 100, 0.0)
    s = summaries.sanctions_hit(
        "Jon Doe", "new customer", "DOE, John", "ofac", "close spelling", 0.95, [1970], ["ir"]
    )
    assert "on the OFAC list (born 1970; countries IR), by close spelling, score 0.95." in s
    bare = summaries.sanctions_hit("A", "new payee", "B", "os", "exact", 1.0, [], [])
    assert "(no birth year or country listed)" in bare


# --- sanctions items ------------------------------------------------------------------------------


def listed(entry: str, kind: str, name: str, born: str = "", countries: str = "") -> ListedName:
    return ListedName(entry, "ofac", kind, name, "primary", countries, born, "")


def test_the_analyst_confirms_only_when_a_detail_agrees() -> None:
    hit = Hit("e", "ofac", "X", 0.97, "exact", {}, (1970,), ("ir",))
    assert fill.sanctions_outcome(hit, 1971, None) == "confirmed"
    assert fill.sanctions_outcome(hit, None, "ir") == "confirmed"
    assert fill.sanctions_outcome(hit, 1990, "us") == "cleared"
    assert fill.sanctions_outcome(hit, None, None) == "cleared"


def test_screening_new_names_finds_the_planted_ones(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = [
        listed(e, "person", n, born)
        for e, n, born in [
            ("ofac-10", "Abdul Rahman Karimov", "1961"),
            ("ofac-11", "Viktor Sergeyevich Petrenko", "1955"),
            ("ofac-12", "Hassan Ali Nouri", "1949"),
        ]
    ]
    rows = [r for r in rows if fill_half(r)]  # only the test half's entries can be planted
    monkeypatch.setattr(fill, "NEW_PEOPLE", 50)
    monkeypatch.setattr(fill, "NEW_BUSINESSES", 10)
    monkeypatch.setattr(fill, "PLANTED", 2)
    names = fill.screened_names(rows)
    planted = [n for n in names if n.planted_entry]
    assert len(names) == 60 + len(planted)
    assert 0 < len(planted) <= 2
    assert {n.planted_entry for n in planted} <= {r.entry_id for r in rows}
    hits = fill.sanctions_hits(T0, (0, 30), 0.9, rows)
    found = [p for p in hits if p.truth == "planted"]
    assert len(found) <= len(planted)
    for p in hits:
        assert p.item.kind == "sanctions_hit"
        assert p.analyst_outcome in ("confirmed", "cleared")
        assert T0 <= p.item.raised_at < T0 + timedelta(days=31)


def fill_half(r: ListedName) -> bool:
    from models.screening.evaluate import TEST, half_of

    return half_of(r.entry_id) == TEST


# --- writing, setting aside, the simulated analyst ------------------------------------------------


OTHER_OUTCOME = {"mule_freeze": "frozen", "sanctions_hit": "cleared"}


def prepared(i: int, kind: str = "held_payment", truth: str = "customers") -> fill.Prepared:
    answer = calls.answer(truth, str(i)) if kind == "held_payment" else None
    return fill.Prepared(
        NewItem(kind, f"ref-{i}", f"A-{i}", T0 + timedelta(hours=i), f"item {i}", 100 * i),
        truth=truth,
        answer=answer,
        analyst_outcome=fill.hold_outcome(answer) if answer else OTHER_OUTCOME[kind],
    )


def test_fill_writes_sets_aside_and_works_the_rest(
    db: psycopg.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    items = [prepared(i, truth="fraudsters" if i == 3 else "customers") for i in range(1, 21)]
    items += [prepared(100 + i, "mule_freeze", "mule") for i in range(12)]
    items += [prepared(200 + i, "sanctions_hit", "namesake") for i in range(3)]
    assert fill.write(db, items) == {"held_payment": 20, "mule_freeze": 12, "sanctions_hit": 3}
    assert fill.write(db, items) == {}  # filling again adds nothing
    sample = fill.set_aside(db)
    assert {k: len(v) for k, v in sample.items()} == {
        "held_payment": 15,
        "mule_freeze": 10,
        "sanctions_hit": 3,
    }
    assert fill.set_aside(db) == sample  # made once
    assert fill.work_the_rest(db) == 5 + 2 + 0
    assert fill.work_the_rest(db) == 0
    martins = {i for ids in sample.values() for i in ids}
    rows = db.execute(
        "select item_id, status, outcome, decided_by from fraud_ops.item_state"
    ).fetchall()
    for item_id, status, outcome, by in rows:
        if item_id in martins:
            assert status == "open"
        else:
            assert (status, by) == ("decided", fill.ANALYST)
            assert outcome is not None
    third = item(db, 3)
    assert third is not None
    if 3 not in martins:
        assert third["outcome"] == "stopped"  # the stolen login was stopped
    assert verify(db).ok


def test_batches() -> None:
    items = [prepared(i) for i in range(5)]
    assert [len(b) for b in fill.batched(items, 2)] == [2, 2, 1]


def test_simulated_time_starts_at_the_runs_first_midnight() -> None:
    assert fill.sim_time(T0, 86_400 + 60) == datetime(2025, 1, 2, 0, 1, tzinfo=UTC)
